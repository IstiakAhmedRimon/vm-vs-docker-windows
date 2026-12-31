"""DIAGNOSTIC ONLY, not a benchmark: compare the VM clock with the Windows clock.

    python windows/scripts/clock_check.py idle --seconds 300
    python windows/scripts/clock_check.py sysbench --runs 3

One SSH session stays open. Each sample asks the guest for its clocks and takes the
midpoint of the Windows perf_counter around the request, so half the round trip is
the error bound. A guest thread also records any pause in its own execution.
"""
import argparse
import base64
import ctypes
import datetime
import json
import os
import queue
import re
import statistics
import subprocess
import sys
import threading
import time
from pathlib import Path

HOME = Path.home()
OUT = Path(__file__).resolve().parents[1] / "metadata"
VBOX_LOG = HOME / "VirtualBox VMs" / "benchmark-vbox" / "Logs" / "VBox.log"
SSH = [
    "ssh", "-p", "2222", "-i", str(HOME / ".ssh" / "vm_benchmark_win"),
    "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "-o", "StrictHostKeyChecking=yes",
    "-o", "ServerAliveInterval=10", "-o", "ServerAliveCountMax=6",
    "-o", "UserKnownHostsFile=" + (HOME / ".ssh" / "known_hosts_vm_benchmark").as_posix(),
    "ubuntu@127.0.0.1",
]
SYSBENCH = "sysbench cpu --cpu-max-prime=20000 --threads=2 --time=10 --events=0 run"
DRIFT_LIMIT = 1.0  # percent

AGENT = r'''
import json, os, subprocess, sys, threading, time
RAW = time.CLOCK_MONOTONIC_RAW
gaps = []
longest = [0.0]
def watch():
    last = time.clock_gettime(RAW)
    while True:
        time.sleep(0.05)
        now = time.clock_gettime(RAW)
        longest[0] = max(longest[0], now - last)
        if now - last > 0.5:
            gaps.append(round(now - last, 3))
        last = now
threading.Thread(target=watch, daemon=True).start()
def clocks():
    return {"raw": time.clock_gettime(RAW), "mono": time.monotonic(), "real": time.time()}
def sh(cmd, limit=20):
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=limit)
    return p.stdout + p.stderr
for line in sys.stdin:
    cmd = line.strip()
    if cmd == "P":
        r = clocks()
    elif cmd == "S":
        a = clocks()
        out = sh("LC_ALL=C " + os.environ["DIAG_CMD"], 90)
        r = {"start": a, "end": clocks(), "out": out}
    elif cmd == "I":
        r = {
            "clocksource": sh("cat /sys/devices/system/clocksource/clocksource0/current_clocksource").strip(),
            "available": sh("cat /sys/devices/system/clocksource/clocksource0/available_clocksource").strip(),
            "ntp": sh("timedatectl show -p NTP -p NTPSynchronized").split(),
            "uptime": sh("cut -d' ' -f1 /proc/uptime").strip(),
            "load": sh("cat /proc/loadavg").strip(),
            "swap": sh("swapon --show --noheadings").strip(),
            "lockups": sh("journalctl -k -b --no-pager -o short-monotonic | grep -iE 'soft lockup|rcu.*stall|clocksource.*(unstable|skew)|hrtimer: interrupt took'").splitlines(),
        }
    elif cmd == "G":
        r = {"gaps": gaps, "longest": longest[0]}
    else:
        break
    print(json.dumps(r), flush=True)
'''


class Guest:
    def __init__(self):
        code = base64.b64encode(AGENT.encode()).decode()
        remote = f"DIAG_CMD='{SYSBENCH}' python3 -u -c \"import base64;exec(base64.b64decode('{code}'))\""
        self.p = subprocess.Popen(SSH + [remote], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True, bufsize=1)
        self.q = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.p.stdout:
            self.q.put((time.perf_counter(), line))
        self.q.put((time.perf_counter(), None))

    def ask(self, cmd, timeout=90):
        start = time.perf_counter()
        self.p.stdin.write(cmd + "\n")
        self.p.stdin.flush()
        end, line = self.q.get(timeout=timeout)
        if line is None:
            raise RuntimeError("SSH session ended: " + self.p.stderr.read())
        return start, end, json.loads(line)

    def sync(self):
        """Best of five requests: the one with the shortest round trip."""
        best = min((self.ask("P") for _ in range(5)), key=lambda s: s[1] - s[0])
        return {"host": (best[0] + best[1]) / 2, "rtt": best[1] - best[0], **best[2]}

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(10)
        except (OSError, subprocess.TimeoutExpired):
            self.p.kill()


class Memory(ctypes.Structure):
    _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
        (n, ctypes.c_ulonglong) for n in ("total", "avail", "tp", "ap", "tv", "av", "ae")]


def free_ram_mib():
    m = Memory()
    m.length = ctypes.sizeof(m)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.avail / 1048576


def cpu_times():
    v = [ctypes.c_ulonglong() for _ in range(3)]
    ctypes.windll.kernel32.GetSystemTimes(*(ctypes.byref(x) for x in v))
    idle, kernel, user = (x.value for x in v)
    return idle, kernel + user


def busy(a, b):
    total = b[1] - a[1]
    return 100 * (1 - (b[0] - a[0]) / total) if total else 0.0


def timer_lines():
    text = VBOX_LOG.read_text(encoding="utf-8", errors="replace")
    return [x for x in text.splitlines() if re.search(r"TM: .*(Giving up|catch-up)", x)]


def drift(a, b):
    host = b["host"] - a["host"]
    result = {"windows_s": host, "error_bound_s": (a["rtt"] + b["rtt"]) / 2}
    for clock in ("raw", "mono", "real"):
        guest = b[clock] - a[clock]
        result[clock + "_s"] = guest
        result[clock + "_drift_pct"] = 100 * (guest - host) / host
    return result


def show(label, d):
    return (f"{label}: windows={d['windows_s']:.4f}s guest_raw={d['raw_s']:.4f}s "
            f"drift raw={d['raw_drift_pct']:+.4f}% mono={d['mono_drift_pct']:+.4f}% "
            f"real={d['real_drift_pct']:+.4f}% (error bound {1000 * d['error_bound_s']:.1f} ms)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["idle", "sysbench"])
    ap.add_argument("--seconds", type=int, default=300)
    ap.add_argument("--runs", type=int, default=3)
    args = ap.parse_args()

    lines = ["DIAGNOSTIC ONLY, NOT A RESULT", f"mode={args.mode} started={datetime.datetime.now().astimezone().isoformat()}"]

    def log(s):
        print(s, flush=True)
        lines.append(s)

    before_log = timer_lines()
    guest = Guest()
    record = {"diagnostic_only": True, "mode": args.mode, "intervals": []}
    try:
        info = guest.ask("I")[2]
        log("guest before: " + json.dumps(info))
        if args.mode == "sysbench" and "sysbench" not in subprocess.run(
                SSH + ["command -v sysbench"], capture_output=True, text=True, timeout=30).stdout:
            log("sysbench is not installed in the VM")
            return 2
        cpu0, load, ram = cpu_times(), [], []
        first = prev = guest.sync()
        if args.mode == "idle":
            for k in range(args.seconds // 10):
                time.sleep(max(0, first["host"] + 10 * (k + 1) - time.perf_counter()))
                cpu1 = cpu_times()
                load.append(busy(cpu0, cpu1))
                cpu0 = cpu1
                ram.append(free_ram_mib())
                now = guest.sync()
                d = drift(prev, now)
                record["intervals"].append(d)
                if (k + 1) % 6 == 0 or abs(d["raw_drift_pct"]) > DRIFT_LIMIT:
                    log(show(f"t={10 * (k + 1)}s last 10 s", d) + f" cpu={load[-1]:.0f}% free_ram={ram[-1]:.0f}MiB")
                prev = now
        else:
            for k in range(args.runs):
                a = guest.sync()
                cpu0 = cpu_times()
                s, e, r = guest.ask("S")
                load.append(busy(cpu0, cpu_times()))
                ram.append(free_ram_mib())
                prev = guest.sync()
                d = drift(a, prev)
                total = re.search(r"total time:\s+([\d.]+)s", r["out"])
                eps = re.search(r"events per second:\s+([\d.]+)", r["out"])
                d.update(command_windows_s=e - s, command_guest_s=r["end"]["raw"] - r["start"]["raw"],
                         sysbench_total_s=float(total[1]) if total else None,
                         diagnostic_events_per_s=float(eps[1]) if eps else None, output=r["out"])
                record["intervals"].append(d)
                log(show(f"run {k + 1}", d))
                log(f"  sysbench total time={d['sysbench_total_s']}s; command guest={d['command_guest_s']:.4f}s "
                    f"windows={d['command_windows_s']:.4f}s; diagnostic events/s={d['diagnostic_events_per_s']}; "
                    f"cpu={load[-1]:.0f}% free_ram={ram[-1]:.0f}MiB")
                time.sleep(5)
        whole = drift(first, prev)
        after = guest.ask("I")[2]
        pauses = guest.ask("G")[2]
    finally:
        guest.close()

    gaps = pauses["gaps"]
    new_log = timer_lines()[len(before_log):]
    new_lock = after["lockups"][len(info["lockups"]):]
    worst = max(abs(d[c + "_drift_pct"]) for d in record["intervals"] + [whole] for c in ("raw", "mono", "real"))
    log(show("whole period", whole))
    log(f"worst drift in any interval or clock: {worst:.4f}% (limit {DRIFT_LIMIT}%)")
    log(f"windows cpu: median={statistics.median(load):.0f}% max={max(load):.0f}%; free RAM min={min(ram):.0f} MiB")
    log(f"longest guest pause: {pauses['longest']:.3f} s; pauses over 0.5 s: {gaps}")
    log(f"guest kernel lockup/clock lines this boot: before={len(info['lockups'])} new={len(new_lock)}")
    log(f"VBox.log timer lines this boot: before={len(before_log)} new={len(new_log)}")
    for x in info["lockups"] + new_lock + before_log + new_log:
        log("  " + x)
    log("guest after: " + json.dumps(after))
    clean = worst <= DRIFT_LIMIT and not new_lock and not new_log and not gaps
    log("VERDICT: " + ("CLEAN" if clean else "NOT CLEAN"))
    record.update(whole=whole, gaps=gaps, longest_pause_s=pauses["longest"], worst_drift_pct=worst, guest_before=info, guest_after=after, new_timer_lines=new_log,
                  new_lockups=new_lock, windows_cpu_pct=load, windows_free_ram_mib=ram, clean=clean)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    base = OUT / f"clock-check-{args.mode}-{stamp}"
    user = os.environ["USERNAME"]
    for ext, text in ((".txt", "\n".join(lines) + "\n"), (".json", json.dumps(record, indent=1) + "\n")):
        Path(str(base) + ext).write_text(text.replace(user, "<USER>"), encoding="utf-8", newline="\n")
    print("saved", base.name)
    return 0 if clean else 1


if __name__ == "__main__":
    sys.exit(main())
