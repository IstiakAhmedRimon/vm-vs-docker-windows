"""Windows benchmark: VirtualBox VM against Docker Desktop container.

    python windows/scripts/run_benchmarks.py --check          start both once, verify, smoke test; no dataset
    python windows/scripts/run_benchmarks.py --run --pilot    one full round, labelled pilot, not in the dataset
    python windows/scripts/run_benchmarks.py --run            five valid rounds (official)
    python windows/scripts/run_benchmarks.py --apps           only list open apps; exit code 4 if --run would refuse

Fixed rules (also in windows/PROGRESS.md):
- A start without the correct page in 180 s is a failed start. Clean shutdown is tried for
  30 s, then only the benchmark VM/container is forced off, then 20 s wait, then retry.
- At most 25 VM starts in total. If reached, partial data is kept and marked incomplete.
- A VM freeze, or clock drift above 1% during sysbench, makes the whole trial invalid; it is
  kept in invalid_results.csv and the whole trial is repeated.
- ab timeouts and failed requests are recorded as they are and do not make a trial invalid.
- Slow valid runs are never dropped and missing values are never filled in.
"""
import argparse
import csv
import ctypes
import hashlib
import http.client
import json
import os
import queue
import re
import shutil
import statistics
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

from clock_check import SSH, VBOX_LOG, free_ram_mib
from stall_trial import BASE, VBOX, VM, redact, settings, vbox

ROOT = Path(__file__).resolve().parents[2]
AB = Path(r"D:\tools\apache-ab\ab.exe")
CONTAINER = "benchmark-container-win"
IMAGE = "vm-docker-benchmark:windows-1.0"
KINDS = ("VirtualBox", "DockerDesktop")
URL_PORT = {"VirtualBox": 8081, "DockerDesktop": 8080}
PAGE_SHA = "7a303135d547283065657909a776bdc3bde0564c189147a931e397fc8a43fd9b"
CONF_SHA = "f9ea18ab08eecbdb028a5f83a356d64f8ed239b482d432c9c304d26b0e68ddab"
PAGE_LEN = 3480
MIB = 1048576
SYSBENCH = "LC_ALL=C sysbench cpu --cpu-max-prime=20000 --threads=2 --time=10 --events=0 run"
CONCURRENCY = (10, 50, 100)
REQUESTS = 5000
START_TIMEOUT, CLEAN_STOP, RETRY_WAIT, SETTLE = 180, 30, 20, 20
NORMAL_STOP = 90        # end of a trial; a healthy VM needs about 4 to 25 s
FREEZE_AFTER = 60       # no page or no SSH for this long after a good start is a freeze
AB_TIMEOUT = 300
DRIFT_LIMIT = 1.0
MAX_STARTS = 25
ROW = ["study_id", "host_id", "run", "environment", "metric", "concurrency", "value", "unit", "method", "trial", "status"]

OUT = None
STUDY = None
STARTS = {k: 0 for k in KINDS}
TRIALS = {k: 0 for k in KINDS}


class Invalid(Exception):
    """The current trial cannot be used and must be repeated."""


class LimitReached(Exception):
    """No more start attempts are allowed."""


# ---------- parsers (tested by test_parsers.py) ----------

def number(text, pattern):
    m = re.search(pattern, text, re.M)
    return float(m.group(1)) if m else None


def parse_sysbench(text):
    return {"events_per_s": number(text, r"^\s*events per second:\s+([\d.]+)"),
            "total_time_s": number(text, r"^\s*total time:\s+([\d.]+)s")}


def parse_ab(text):
    return {
        "complete": number(text, r"^Complete requests:\s+(\d+)"),
        "failed": number(text, r"^Failed requests:\s+(\d+)"),
        "non_2xx": number(text, r"^Non-2xx responses:\s+(\d+)") or 0.0,
        "length": number(text, r"^Document Length:\s+(\d+)"),
        "rps": number(text, r"^Requests per second:\s+([\d.]+)"),
        "mean_ms": number(text, r"^Time per request:\s+([\d.]+)\s+\[ms\]\s+\(mean\)\s*$"),
        "p95_ms": number(text, r"^\s*95%\s+(\d+)"),
    }


def ab_problem(r, requests, exit_code):
    """Empty string when the ab run is clean, otherwise the reason."""
    if exit_code != 0:
        return f"ab exit code {exit_code}"
    if r["complete"] != requests:
        return f"complete={r['complete']}"
    if r["failed"] != 0:
        return f"failed={r['failed']}"
    if r["non_2xx"] != 0:
        return f"non-2xx={r['non_2xx']}"
    if r["length"] != PAGE_LEN:
        return f"document length={r['length']}"
    return ""


# ---------- output ----------

def say(text):
    line = redact(f"{datetime.now():%H:%M:%S} {text}")
    print(line, flush=True)
    with open(OUT / "console.log", "a", encoding="utf-8", newline="\n") as f:
        f.write(line + "\n")


def save(name, text):
    (OUT / name).write_text(redact(str(text)).replace("\r", ""), encoding="utf-8", newline="\n")


def append(name, row, fields=None):
    path = OUT / name
    new = not path.exists()
    with open(path, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fields or list(row), lineterminator="\n")
        if new:
            w.writeheader()
        w.writerow({k: redact(v) if isinstance(v, str) else v for k, v in row.items()})
        f.flush()
        os.fsync(f.fileno())


def run(args, timeout=60, log=None, check=True):
    p = subprocess.run([str(a) for a in args], capture_output=True, text=True, timeout=timeout,
                       encoding="utf-8", errors="replace", env=dict(os.environ, WSL_UTF8="1"))
    if log:
        save(log, f"$ {subprocess.list2cmdline([str(a) for a in args])}\n{p.stdout}{p.stderr}\nexit={p.returncode}\n")
    if check and p.returncode:
        raise RuntimeError(f"exit {p.returncode}: {args[0]} {p.stderr.strip()[:300]}")
    return p.stdout


# ---------- control of the two environments ----------

def is_running(kind):
    if kind == "VirtualBox":
        return 'VMState="poweroff"' not in vbox("showvminfo", VM, "--machinereadable")
    return run(["docker", "inspect", "-f", "{{.State.Running}}", CONTAINER]).strip() == "true"


def guest(kind, command, timeout=60, log=None, check=True):
    prefix = SSH if kind == "VirtualBox" else ["docker", "exec", CONTAINER, "sh", "-c"]
    return run([*prefix, command], timeout, log, check)


def page_ok(kind, timeout):
    c = http.client.HTTPConnection("127.0.0.1", URL_PORT[kind], timeout=timeout)
    try:
        c.request("GET", "/", headers={"Connection": "close"})
        r = c.getresponse()
        return r.status == 200 and hashlib.sha256(r.read()).hexdigest() == PAGE_SHA
    except (OSError, http.client.HTTPException):
        return False
    finally:
        c.close()


def clean_stop(kind, seconds):
    """True when the environment stopped by itself within the limit."""
    t = time.monotonic()
    if kind == "DockerDesktop":
        try:
            run(["docker", "stop", "-t", seconds, CONTAINER], timeout=seconds + 30, check=False)
        except subprocess.TimeoutExpired:
            pass
        return not is_running(kind)
    pressed = -99.0
    while time.monotonic() - t < seconds:
        if not is_running(kind):
            time.sleep(2)
            return True
        if time.monotonic() - pressed > 12:
            subprocess.run([str(VBOX), "controlvm", VM, "acpipowerbutton"], capture_output=True, timeout=30)
            pressed = time.monotonic()
        time.sleep(1)
    return not is_running(kind)


def force_off(kind, reason):
    say(f"FORCED OFF {kind} only: {reason}")
    append("forced-off.csv", {"time": datetime.now().astimezone().isoformat(), "environment": kind, "reason": reason})
    if kind == "VirtualBox":
        subprocess.run([str(VBOX), "controlvm", VM, "poweroff"], capture_output=True, timeout=60)
    else:
        run(["docker", "kill", CONTAINER], timeout=60, check=False)
    end = time.monotonic() + 30
    while is_running(kind):
        if time.monotonic() > end:
            raise RuntimeError(f"{kind} is still running after a forced stop")
        time.sleep(1)


def recover(kind, reason):
    if is_running(kind):
        if clean_stop(kind, CLEAN_STOP):
            say(f"{kind} stopped cleanly after: {reason}")
        else:
            force_off(kind, reason)
    time.sleep(RETRY_WAIT)


def vbox_log_notes(tag, full):
    text = VBOX_LOG.read_text(encoding="utf-8", errors="replace") if VBOX_LOG.exists() else ""
    save(f"{tag}-vbox-notes.txt", "\n".join(x for x in text.splitlines() if re.search(
        r"Giving up|Flatlined|fall back to NEM|APIC emulation mode|Halt method|Guru|error", x)) + "\n")
    if full:
        save(f"{tag}-VBox.log", text)


def free_samples():
    s = []
    for _ in range(5):
        s.append(free_ram_mib())
        time.sleep(1)
    return s


def start_once(kind, run_no, trial):
    """One start attempt. Returns (seconds, baseline free-memory samples) or None if it failed."""
    if STARTS[kind] >= LIMIT[kind]:
        raise LimitReached(f"{LIMIT[kind]} {kind} start attempts used")
    STARTS[kind] += 1
    n = STARTS[kind]
    tag = f"run-{run_no:02d}-{kind}-start{n:02d}"
    if any(is_running(k) for k in KINDS):
        raise RuntimeError("both environments must be stopped before a start")
    run(["docker", "version"], timeout=60)      # keep the Docker engine awake in both conditions
    time.sleep(3)
    before = free_samples()
    wall = datetime.now().astimezone().isoformat()
    seconds, note = None, ""
    t0 = time.perf_counter()
    try:
        if kind == "VirtualBox":
            vbox("startvm", VM, "--type", "headless", timeout=90)
        else:
            run(["docker", "start", CONTAINER], timeout=90)
        cli = time.perf_counter() - t0
        while time.perf_counter() - t0 < START_TIMEOUT:
            if page_ok(kind, min(1, max(0.1, START_TIMEOUT - (time.perf_counter() - t0)))):
                seconds = time.perf_counter() - t0
                break
            time.sleep(0.2)
        else:
            note = f"no correct page in {START_TIMEOUT} s"
    except (RuntimeError, subprocess.TimeoutExpired) as e:
        cli, note = time.perf_counter() - t0, f"start command failed: {e}"
    ok = seconds is not None
    append("starts.csv", {"study_id": STUDY, "run": run_no, "trial": trial, "environment": kind, "attempt": n, "time": wall,
                          "result": "success" if ok else "failure", "seconds": f"{seconds:.6f}" if ok else "",
                          "start_command_s": f"{cli:.3f}", "note": note})
    save(f"{tag}.txt", f"started={wall}\nstart_command_s={cli:.6f}\nresult={'success' if ok else 'failure'}\n"
         f"seconds_to_correct_page={seconds}\nexpected_sha256={PAGE_SHA}\nnote={note}\n"
         f"windows_free_mib_before={before}\n")
    if ok:
        say(f"{kind} start {n}: success, {seconds:.3f} s")
        return seconds, before
    say(f"{kind} start {n}: FAILURE, {note}")
    if kind == "VirtualBox":
        subprocess.run([str(VBOX), "controlvm", VM, "screenshotpng", str(OUT / f"{tag}-screen.png")],
                       capture_output=True, timeout=30)
        vbox_log_notes(tag, full=True)
    recover(kind, note)
    return None


def start_until_ok(kind, run_no, trial):
    while True:
        r = start_once(kind, run_no, trial)
        if r:
            return r


def assert_alive(kind, where):
    """A freeze is no correct page, or no shell answer, for FREEZE_AFTER seconds."""
    for what, test in (("page", lambda: page_ok(kind, 5)), ("shell", lambda: shell_ok(kind))):
        end = time.monotonic() + FREEZE_AFTER
        while not test():
            if time.monotonic() > end:
                raise Invalid(f"{kind} froze: no {what} for {FREEZE_AFTER} s ({where})")
            time.sleep(1)


def shell_ok(kind):
    try:
        guest(kind, "true", timeout=20)
        return True
    except (RuntimeError, subprocess.TimeoutExpired):
        return False


# ---------- measurements ----------

class Clock:
    """Guest uptime against the Windows clock, over one open session (same method for both)."""

    def __init__(self, kind):
        loop = "while read x; do echo $(cut -d' ' -f1 /proc/uptime) $(date +%s.%N); done"
        args = [*SSH, loop] if kind == "VirtualBox" else ["docker", "exec", "-i", CONTAINER, "sh", "-c", loop]
        self.p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  text=True, bufsize=1)
        self.q = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.p.stdout:
            self.q.put((time.perf_counter(), line))

    def sync(self):
        best = None
        for _ in range(5):
            t = time.perf_counter()
            self.p.stdin.write("x\n")
            self.p.stdin.flush()
            end, line = self.q.get(timeout=30)
            up, real = map(float, line.split())
            if best is None or end - t < best["rtt"]:
                best = {"host": (t + end) / 2, "rtt": end - t, "uptime": up, "real": real}
        return best

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(5)
        except (OSError, subprocess.TimeoutExpired):
            self.p.kill()


def cpu(kind, tag, add):
    clock = Clock(kind)
    try:
        a = clock.sync()
        t = time.perf_counter()
        out = guest(kind, SYSBENCH, timeout=120, log=f"{tag}-cpu.txt")
        command_s = time.perf_counter() - t
        b = clock.sync()
    except (queue.Empty, OSError, RuntimeError, subprocess.TimeoutExpired) as e:
        assert_alive(kind, "during sysbench")
        raise Invalid(f"sysbench gave no usable result: {type(e).__name__}") from e
    finally:
        clock.close()
    r = parse_sysbench(out)
    host = b["host"] - a["host"]
    drift = {c: 100 * ((b[c] - a[c]) - host) / host for c in ("uptime", "real")}
    append("clock_drift.csv", {"trial": tag, "environment": kind, "windows_s": f"{host:.4f}",
                               "guest_s": f"{b['uptime'] - a['uptime']:.4f}", "drift_pct": f"{drift['uptime']:.4f}",
                               "drift_wall_clock_pct": f"{drift['real']:.4f}", "error_bound_ms": f"{500 * (a['rtt'] + b['rtt']) + 10:.1f}",
                               "sysbench_total_s": r["total_time_s"], "command_windows_s": f"{command_s:.4f}"})
    say(f"  clock drift during sysbench: {drift['uptime']:+.3f}%")
    if r["events_per_s"] is None:
        raise Invalid("events per second missing in the sysbench output")
    add("cpu_throughput", r["events_per_s"], "events/s", "sysbench CPU, 2 threads, prime 20000, 10 s")
    if abs(drift["uptime"]) > DRIFT_LIMIT:
        raise Invalid(f"clock drift {drift['uptime']:+.3f}% is above {DRIFT_LIMIT}%")


def ports_in_use():
    """Distinct local TCP ports in the Windows dynamic range, all states, and those in TIME_WAIT."""
    used, waiting = set(), set()
    for line in run(["netstat", "-ano", "-p", "tcp"], timeout=60).splitlines():
        f = line.split()
        if len(f) >= 4 and f[0] == "TCP":
            port = int(f[1].rsplit(":", 1)[1])
            if PORTS[0] <= port < PORTS[0] + PORTS[1]:
                used.add(port)
                if f[3] == "TIME_WAIT":
                    waiting.add(port)
    return len(used), len(waiting)


def ab(kind, requests, concurrency, log):
    url = f"http://127.0.0.1:{URL_PORT[kind]}/"
    args = [str(AB), "-q", "-n", str(requests), "-c", str(concurrency), "-s", "30", url]
    before = ports_in_use()
    t = time.perf_counter()
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=AB_TIMEOUT, encoding="utf-8", errors="replace")
        text, code = p.stdout + p.stderr, p.returncode
    except subprocess.TimeoutExpired as e:
        text = "".join(x.decode(errors="replace") if isinstance(x, bytes) else x or "" for x in (e.stdout, e.stderr))
        code = f"killed after {AB_TIMEOUT} s"
    seconds = time.perf_counter() - t
    after = ports_in_use()
    save(log, f"$ {subprocess.list2cmdline(args)}\n{text}\nexit={code}\nwall_s={seconds:.3f}\n")
    r = parse_ab(text)
    problem = ab_problem(r, requests, code)
    append("web_runs.csv", {"log": log, "environment": kind, "requests": requests, "concurrency": concurrency,
                            "status": problem or "ok", "wall_s": f"{seconds:.3f}", **r,
                            "ports_before": before[0], "ports_after": after[0], "time_wait_after": after[1],
                            "dynamic_ports": PORTS[1]})
    return r, problem


def web(kind, tag, add):
    _, problem = ab(kind, 100, 10, f"{tag}-warmup.txt")
    if problem:
        say(f"  warm-up problem, recorded as it is: {problem}")
        assert_alive(kind, "web warm-up")
    for c in CONCURRENCY:
        time.sleep(2)
        r, problem = ab(kind, REQUESTS, c, f"{tag}-web-c{c}.txt")
        if problem:
            say(f"  web @{c}: problem, recorded as it is: {problem}")
            assert_alive(kind, f"web test, concurrency {c}")
        for metric, key, unit in (("web_throughput", "rps", "requests/s"), ("web_mean_latency", "mean_ms", "ms"),
                                  ("web_p95_latency", "p95_ms", "ms")):
            add(metric, r[key], unit, "ApacheBench 2.3 on Windows, 5000 requests, no keep-alive", c, problem or "ok")


def memory_and_disk(kind, tag, before, add):
    active = free_samples()
    add("idle_memory_host_delta", statistics.median(before) - statistics.median(active), "MiB",
        "Windows free physical memory before start minus after 20 s idle; medians of 5 samples; not PSS")
    save(f"{tag}-memory.txt", f"free_mib_before={before}\nfree_mib_active={active}\n")
    run(["powershell", "-NoProfile", "-Command",
         "Get-Process VBoxHeadless,VBoxSVC,vmmemWSL,vmmem -ErrorAction SilentlyContinue | "
         "Select-Object Id,ProcessName,WorkingSet64,PrivateMemorySize64 | ConvertTo-Json"],
        log=f"{tag}-memory-processes.txt", check=False)
    if kind == "VirtualBox":
        guest(kind, "free -m; uptime", timeout=60, log=f"{tag}-memory-guest.txt", check=False)
        info = vbox("showvminfo", VM, "--machinereadable")
        vdi = Path(re.search(r'^"SATA-0-0"="(.+)"$', info, re.M).group(1).replace("\\\\", "\\"))
        size = vdi.stat().st_size
        save(f"{tag}-disk.txt", f"vdi={vdi}\nvdi_file_length_bytes={size}\n")
        add("disk_vdi_file_length", size / MIB, "MiB", "VDI file length")
    else:
        run(["docker", "stats", "--no-stream", "--format", "{{json .}}", CONTAINER], log=f"{tag}-memory-docker-stats.txt", check=False)
        image = int(run(["docker", "image", "inspect", "-f", "{{.Size}}", IMAGE]))
        rw = int(run(["docker", "inspect", "--size", "-f", "{{.SizeRw}}", CONTAINER]))
        save(f"{tag}-disk.txt", f"image_bytes={image}\nwritable_layer_bytes={rw}\n")
        add("disk_image_plus_rw", (image + rw) / MIB, "MiB", "Docker reported image size plus writable layer")


def verify_guest(kind, tag):
    out = guest(kind, "sha256sum /etc/nginx/nginx.conf /var/www/html/index.html; dpkg-query -W nginx sysbench; uname -r; nproc; cat /proc/cmdline",
                log=f"{tag}-verify.txt")
    if CONF_SHA not in out or PAGE_SHA not in out:
        raise RuntimeError(f"{kind}: page or nginx.conf hash is wrong; stop and investigate")
    if kind == "VirtualBox" and ("nr_cpus" in out or "\n2\n" not in out):
        raise RuntimeError("VM must have 2 CPUs and no nr_cpus boot option")
    return sorted(x for x in out.splitlines() if x.startswith(("nginx", "sysbench")))


def one_trial(kind, run_no):
    """Repeat the whole trial until it is valid."""
    while True:
        TRIALS[kind] += 1
        trial = TRIALS[kind]
        say(f"=== round {run_no}: {kind}, trial {trial} ===")
        seconds, before = start_until_ok(kind, run_no, trial)
        tag = f"run-{run_no:02d}-{kind}-trial{trial:02d}"
        rows = []

        def add(metric, value, unit, method, concurrency="", status="ok"):
            rows.append({"study_id": STUDY, "host_id": "windows-i7-10700", "run": run_no, "environment": kind,
                         "metric": metric, "concurrency": concurrency, "value": "" if value is None else f"{value:.6f}",
                         "unit": unit, "method": method, "trial": trial, "status": status})
            append("all_observations.csv", rows[-1], ROW)       # saved at once, in case of a crash
            say(f"  {metric}{f' @{concurrency}' if concurrency else ''}: {'missing' if value is None else f'{value:.3f}'} {unit}")

        reason = ""
        try:
            add("startup_time", seconds, "s", "Start command to HTTP 200 with the correct page; successful start")
            time.sleep(SETTLE)
            assert_alive(kind, "after 20 s idle")
            memory_and_disk(kind, tag, before, add)
            cpu(kind, tag, add)
            web(kind, tag, add)
            assert_alive(kind, "after the web tests")
            verify_guest(kind, tag)
            if not clean_stop(kind, NORMAL_STOP):
                if page_ok(kind, 5):
                    force_off(kind, "ignored clean shutdown but still served the page; trial kept")
                else:
                    raise Invalid(f"{kind} froze: no page and no clean shutdown in {NORMAL_STOP} s")
        except Invalid as e:
            reason = str(e)
        except subprocess.TimeoutExpired as e:
            reason = f"command timeout: {e.cmd[0]}"
        except RuntimeError as e:       # a command failed: freeze, or a real error that must stop the run
            try:
                assert_alive(kind, f"after a failed command: {e}")
            except Invalid as frozen:
                reason = str(frozen)
            else:
                raise
        if kind == "VirtualBox":
            vbox_log_notes(tag, full=bool(reason))
        append("trials.csv", {"study_id": STUDY, "run": run_no, "environment": kind, "trial": trial,
                              "result": "invalid" if reason else "valid", "reason": reason})
        for r in rows:
            append("invalid_results.csv" if reason else "raw_results.csv", r, ROW)
        if not reason:
            say(f"{kind} trial {trial}: VALID")
            time.sleep(RETRY_WAIT)
            return
        say(f"{kind} trial {trial}: INVALID, {reason}")
        recover(kind, reason)


# ---------- preflight and summary ----------

def open_apps():
    """(apps that block --run, apps that only give a warning), as process names."""
    tasks = {x.split('","')[0].strip('"').lower() for x in run(["tasklist", "/FO", "CSV", "/NH"]).splitlines() if x}
    block = sorted(x for x in tasks if x in ("code.exe", "claude.exe", "chrome.exe", "slack.exe") or x.startswith("notion"))
    return block, sorted(tasks & {"msedge.exe", "firefox.exe"})


def apps_closed():
    """Print the open apps. True when --run may start."""
    block, warn = open_apps()
    if warn:
        print(f"Warning, better closed: {', '.join(warn)}", flush=True)
    print(f"Close these first: {', '.join(block)}" if block else "No blocking app is open.", flush=True)
    return not block


def stop_after_ctrl_c():
    """Clean shutdown only, never forced. A VM that ignores it is left on and reported."""
    for kind in KINDS:
        for _ in range(3):      # VirtualBox refuses commands for a moment while a VM is starting
            try:
                if not is_running(kind):
                    say(f"{kind} is off")
                    break
                say(f"stopping {kind} cleanly, up to 120 s; please wait")
                if clean_stop(kind, 120):
                    say(f"{kind} stopped cleanly")
                else:
                    say(f"{kind} IGNORED the clean shutdown and is STILL RUNNING")
                break
            except (RuntimeError, subprocess.TimeoutExpired) as e:
                say(f"{kind}: {e}")
                time.sleep(5)
        else:
            say(f"{kind}: state unknown, check it by hand")


def preflight():
    problems = []

    def need(ok, text):
        say(("ok   " if ok else "FAIL ") + text)
        if not ok:
            problems.append(text)

    need(AB.is_file(), f"ApacheBench at {AB}")
    for f, h in (("web/index.html", PAGE_SHA), ("web/nginx.conf", CONF_SHA)):
        need(hashlib.sha256((ROOT / f).read_bytes()).hexdigest() == h, f"{f} hash")
    others = [x for x in run(["docker", "ps", "--format", "{{.Names}}"]).split() if x != CONTAINER]
    need(not others, f"no other running containers {others}")
    vms = [x for x in vbox("list", "runningvms").splitlines() if VM not in x]
    need(not vms, "no other running VMs")
    need(not is_running("VirtualBox"), "VM is powered off")
    need(not is_running("DockerDesktop"), "container is stopped")
    need(sorted(settings()) == sorted(BASE.read_text(encoding="utf-8").splitlines()), "VM settings equal the baseline")
    hc = json.loads(run(["docker", "inspect", CONTAINER], log="container-inspect.json.txt"))[0]
    h = hc["HostConfig"]
    need((h["NanoCpus"], h["Memory"], h["MemorySwap"], h["RestartPolicy"]["Name"]) == (2 * 10**9, 2 * 1024**3, 2 * 1024**3, "no")
         and not hc["Mounts"], "container limits: 2 CPU, 2 GiB, no extra swap, no restart, no mounts")
    busy = [p for p in URL_PORT.values() if port_open(p)]
    need(not busy, f"ports 8080 and 8081 are free {busy}")
    c_free = shutil.disk_usage("C:\\").free / 1024**3
    need(c_free >= 25, f"C: free {c_free:.1f} GiB (at least 25)")
    kick = "vm_timer_kicker" in run(["powershell", "-NoProfile", "-Command",
                                     "(Get-CimInstance Win32_Process -Filter \"Name='pwsh.exe'\").CommandLine"], check=False)
    need(not kick, "timer kicker is not running")
    apps = sum(open_apps(), [])
    say(f"note: open apps that can disturb a run: {apps or 'none'}")
    m = run(["netsh", "int", "ipv4", "show", "dynamicport", "tcp"], log="dynamic-ports.txt")
    PORTS[:] = [int(x) for x in re.findall(r":\s*(\d+)", m)[:2]]
    cim = float(run(["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory"])) / 1024
    save("memory-method-check.txt", f"Win32_OperatingSystem.FreePhysicalMemory={cim:.1f} MiB\nGlobalMemoryStatusEx available={free_ram_mib():.1f} MiB\n")
    for name, args in (("docker-version.txt", ["docker", "version"]), ("docker-info.txt", ["docker", "info"]),
                       ("wsl-version.txt", ["wsl", "--version"]), ("wsl-list.txt", ["wsl", "--list", "--verbose"]),
                       ("virtualbox-version.txt", [VBOX, "--version"]), ("vbox-showvminfo.txt", [VBOX, "showvminfo", VM, "--machinereadable"]),
                       ("image-inspect.json.txt", ["docker", "image", "inspect", IMAGE]), ("ab-version.txt", [AB, "-V"]),
                       ("power-plan.txt", ["powercfg", "/getactivescheme"])):
        run(args, log=name, check=False)
    cfg = Path.home() / ".wslconfig"
    save("wslconfig.txt", cfg.read_text() if cfg.exists() else "absent (WSL defaults)\n")
    scripts = Path(__file__).parent
    save("methodology.json", json.dumps({
        "study_id": STUDY, "date": datetime.now().astimezone().isoformat(), "official": STUDY.startswith("windows-"),
        "git_commit": run(["git", "-C", ROOT, "rev-parse", "HEAD"]).strip(),
        "git_dirty": bool(run(["git", "-C", ROOT, "status", "--porcelain", "--untracked-files=no"]).strip()),
        "script_sha256": {f: hashlib.sha256((scripts / f).read_bytes()).hexdigest()
                          for f in ("run_benchmarks.py", "stall_trial.py", "clock_check.py")},
        "rules": __doc__, "order": "odd rounds VirtualBox first, even rounds DockerDesktop first",
        "limits": {"start_timeout_s": START_TIMEOUT, "clean_stop_s": CLEAN_STOP, "wait_after_stop_s": RETRY_WAIT,
                   "settle_s": SETTLE, "max_starts": LIMIT, "drift_pct": DRIFT_LIMIT, "freeze_after_s": FREEZE_AFTER,
                   "ab_timeout_s": AB_TIMEOUT},
        "sysbench": SYSBENCH, "requests": REQUESTS, "concurrency": CONCURRENCY, "polling_s": 0.2,
        "client": str(AB), "endpoints": {k: f"http://127.0.0.1:{p}/" for k, p in URL_PORT.items()},
        "open_apps": apps, "dynamic_ports": PORTS}, indent=1) + "\n")
    if problems:
        raise RuntimeError("preflight failed: " + "; ".join(problems))
    say("PREFLIGHT PASSED")


def port_open(port):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
    try:
        c.connect()
        return True
    except OSError:
        return False
    finally:
        c.close()


def rows_of(name):
    path = OUT / name
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def summary():
    lines = [f"{STUDY} summary"]
    starts, trials = rows_of("starts.csv"), rows_of("trials.csv")
    for k in KINDS:
        s = [r for r in starts if r["environment"] == k]
        bad = sum(r["result"] == "failure" for r in s)
        t = [r["result"] for r in trials if r["environment"] == k]
        lines.append(f"{k}: starts={len(s)} failed={bad} failure_rate={100 * bad / len(s) if s else 0:.1f}% "
                     f"valid_trials={t.count('valid')} invalid_trials={t.count('invalid')}")
    groups = {}
    for r in rows_of("raw_results.csv"):
        groups.setdefault((r["metric"], int(r["concurrency"] or 0), r["environment"]), []).append(r["value"])
    for (m, c, k), v in sorted(groups.items()):
        x = [float(y) for y in v if y]
        sd = f"{statistics.stdev(x):.4f}" if len(x) > 1 else "n/a"
        mean = f"{statistics.mean(x):.4f}" if x else "missing"
        lines.append(f"{m}{f' @{c}' if c else ''} {k}: n={len(x)} missing={len(v) - len(x)} mean={mean} sd={sd}")
    save("summary.txt", "\n".join(lines) + "\n")
    print("\n".join(lines), flush=True)


def check():
    versions = {}
    for kind in KINDS:
        start_until_ok(kind, 0, 0)
        time.sleep(5)
        assert_alive(kind, "check")
        versions[kind] = verify_guest(kind, f"check-{kind}")
        r, problem = ab(kind, 1000, 10, f"check-{kind}-ab.txt")
        say(f"{kind} smoke ab (not a result): complete={r['complete']} failed={r['failed']} "
            f"non2xx={r['non_2xx']} length={r['length']} status={problem or 'ok'}")
        if problem:
            raise RuntimeError(f"{kind} smoke test: {problem}")
        guest(kind, SYSBENCH.replace("--time=10", "--time=3"), log=f"check-{kind}-sysbench.txt")
        if not clean_stop(kind, NORMAL_STOP):
            recover(kind, "no clean stop in check")
    if versions["VirtualBox"] != versions["DockerDesktop"]:
        raise RuntimeError(f"package versions differ: {versions}")
    say(f"versions match: {versions['VirtualBox']}")
    say("CHECK PASSED; both environments are stopped")


LIMIT = {k: MAX_STARTS for k in KINDS}
PORTS = [49152, 16384]


def main():
    global OUT, STUDY
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--run", action="store_true")
    mode.add_argument("--apps", action="store_true")
    ap.add_argument("--pilot", action="store_true", help="with --run: one round, kept out of the dataset")
    args = ap.parse_args()
    if args.pilot and not args.run:
        ap.error("--pilot needs --run")
    if args.apps:
        return 0 if apps_closed() else 4
    if args.run and not apps_closed():
        print("REFUSED: nothing was started and no results folder was created.")
        return 4
    label = "check" if args.check else "pilot" if args.pilot else "windows"
    STUDY = f"{label}-{datetime.now():%Y%m%d-%H%M%S}"
    OUT = ROOT / "results" / "windows" / STUDY
    OUT.mkdir(parents=True)
    rounds = 1 if args.pilot else 5
    if label != "windows":
        LIMIT.update({k: 8 for k in KINDS})
        save("NOT-A-RESULT.txt", f"{label}: kept out of the dataset\n")
    save("INCOMPLETE.txt", "This run has not finished. Replaced by COMPLETE.txt at the end.\n")
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)      # no sleep while this runs
    began = time.monotonic()
    code = 0
    try:
        preflight()
        if args.check:
            check()
        else:
            for n in range(1, rounds + 1):
                for kind in KINDS if n % 2 else KINDS[::-1]:
                    one_trial(kind, n)
        (OUT / "INCOMPLETE.txt").unlink()
        save("COMPLETE.txt", f"{label}: finished {datetime.now().astimezone().isoformat()}\n")
        say("FINISHED")
    except LimitReached as e:
        save("INCOMPLETE.txt", f"Stopped: {e}. Partial data kept.\n")
        say(f"STOPPED, INCOMPLETE: {e}")
        code = 3
    except KeyboardInterrupt:
        save("INCOMPLETE.txt", "Stopped: KeyboardInterrupt (Ctrl+C). Partial data kept.\n")
        say("STOPPED BY CTRL+C, INCOMPLETE")
        try:
            stop_after_ctrl_c()
        except KeyboardInterrupt:
            say("second Ctrl+C: shutdown not finished, the VM or container may still be running")
        code = 1
    except Exception as e:
        save("INCOMPLETE.txt", f"Stopped: {type(e).__name__}: {e}. Partial data kept.\n")
        say(f"STOPPED, INCOMPLETE: {type(e).__name__}: {e}. The VM or container may still be running.")
        code = 1
    say(f"minutes: {(time.monotonic() - began) / 60:.1f}")
    if args.run:
        summary()
    print(f"output: {OUT}")
    return code


if __name__ == "__main__":
    sys.exit(main())
