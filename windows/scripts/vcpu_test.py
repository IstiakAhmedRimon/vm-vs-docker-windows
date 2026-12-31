"""DIAGNOSTIC ONLY. Test 3 configured vCPUs with 2 usable by the guest (nr_cpus=2).

    python windows/scripts/vcpu_test.py apply      clean shutdown, then set 3 vCPUs and nothing else
    python windows/scripts/vcpu_test.py boots      ten boots; stops at the first failure
    python windows/scripts/vcpu_test.py load       three sysbench runs, then ab at 10, 50 and 100
"""
import datetime
import json
import re
import subprocess
import sys
import time

import run_benchmarks as rb
import stall_trial as st
from clock_check import OUT, SSH, VBOX_LOG, timer_lines
from kicker_test import LOCKUPS

DIR = OUT / "third-vcpu-test"
STARTED = DIR / "started.txt"
LIMIT = 40 * 60
PAGE_LIMIT = 75     # same limit as the kicker test; a good boot needs about 21 s


def save(name, record):
    record = {"diagnostic_only": True, "test": name, "time": datetime.datetime.now().astimezone().isoformat(), **record}
    line = st.redact(json.dumps(record))
    print(line, flush=True)
    with open(DIR / "summary.jsonl", "a", encoding="utf-8", newline="\n") as f:
        f.write(line + "\n")


def check_settings():
    diff = sorted(set(st.settings()) ^ set(st.BASE.read_text(encoding="utf-8").splitlines()))
    if diff != ["cpus=2", "cpus=3"]:
        raise RuntimeError(f"settings differ from the baseline in more than the CPU count: {diff}")


def check_time():
    used = time.time() - float(STARTED.read_text())
    if used > LIMIT:
        raise RuntimeError(f"40 minute limit reached ({used / 60:.1f} min)")


def ssh(cmd, timeout=30):
    p = subprocess.run(SSH + [cmd], capture_output=True, text=True, timeout=timeout)
    if p.returncode:
        raise RuntimeError(f"ssh exit {p.returncode}: {p.stderr.strip()[-200:]}")
    return p.stdout.strip()


def log_lines():
    """Timer lag lines count for the rule; missed heartbeats are recorded beside them."""
    text = VBOX_LOG.read_text(encoding="utf-8", errors="replace")
    return timer_lines(), [x for x in text.splitlines() if "Flatlined" in x]


def boot(r):
    check_settings()
    st.vbox("startvm", st.VM, "--type", "headless")
    t = time.monotonic()
    while time.monotonic() - t < PAGE_LIMIT:
        if rb.page_ok("VirtualBox", 1):
            r["page_ok_s"] = round(time.monotonic() - t, 2)
            break
        time.sleep(0.2)
    else:
        raise RuntimeError(f"no correct page within {PAGE_LIMIT} s")
    guest = ssh("nproc; cat /sys/devices/system/cpu/online; cat /proc/cmdline; awk '/MemTotal/{print $2}' /proc/meminfo").splitlines()
    r.update(nproc=guest[0], online=guest[1], nr_cpus_arg="nr_cpus=2" in guest[2], mem_total_kib=int(guest[3]))
    if (r["nproc"], r["online"], r["nr_cpus_arg"]) != ("2", "0-1", True):
        raise RuntimeError("guest does not have exactly 2 CPUs")


def finish(r):
    r["lockups"] = int(ssh(LOCKUPS + " || true") or -1)
    r["shutdown"] = st.shutdown()
    r["timer_lines"], r["missed_heartbeats"] = log_lines()
    if r["lockups"] != 0 or r["timer_lines"]:
        raise RuntimeError("lockup or timer lag line")


def failed(r, name, e):
    r["error"] = str(e)
    if 'VMState="poweroff"' not in st.info():
        subprocess.run([str(st.VBOX), "controlvm", st.VM, "screenshotpng", str(DIR / f"{name}-failed.png")],
                       capture_output=True, timeout=30)
    (DIR / f"{name}-VBox.log").write_text(st.redact(VBOX_LOG.read_text(encoding="utf-8", errors="replace")),
                                          encoding="utf-8", newline="\n")


def apply():
    if not STARTED.exists():
        STARTED.write_text(f"{time.time()}\n")
    if "nr_cpus=2" not in ssh("grep -hs nr_cpus /etc/default/grub.d/99-benchmark-nr-cpus.cfg && grep -c 'nr_cpus=2' /boot/grub/grub.cfg || true"):
        raise RuntimeError("nr_cpus=2 is not configured in the guest")
    print(st.shutdown())
    st.vbox("modifyvm", st.VM, "--cpus", "3")
    check_settings()
    save("apply", {"changed": "cpus 2 -> 3 only"})
    return 0


def boots():
    for n in range(1, 11):
        r = {"boot": n, "clean": False}
        try:
            check_time()
            boot(r)
            finish(r)
            r["clean"] = True
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
            failed(r, f"boot-{n:02d}", e)
        save("boot", r)
        if not r["clean"]:
            print("BOOTS FAIL")
            return 1
    print("BOOTS PASS")
    return 0


def load():
    r = {"passed": False}
    try:
        check_time()
        boot(r)
        time.sleep(20)
        known = set(OUT.glob("clock-check-sysbench-*"))
        p = subprocess.run([sys.executable, str(rb.ROOT / "windows/scripts/clock_check.py"), "sysbench", "--runs", "3"],
                           capture_output=True, text=True, timeout=180)
        print(st.redact(p.stdout + p.stderr), flush=True)
        for f in set(OUT.glob("clock-check-sysbench-*")) - known:
            target = DIR / f.name
            f.rename(target)
            if target.suffix == ".json":
                d = json.loads(target.read_text(encoding="utf-8"))
                r.update(longest_pause_s=d["longest_pause_s"], worst_drift_pct=d["worst_drift_pct"])
        r["web"] = []
        for c in rb.CONCURRENCY:
            time.sleep(2)
            p = subprocess.run([str(rb.AB), "-q", "-n", "5000", "-c", str(c), "-s", "30", "http://127.0.0.1:8081/"],
                               capture_output=True, text=True, timeout=180)
            (DIR / f"load-web-c{c}.txt").write_text(p.stdout + p.stderr, encoding="utf-8", newline="\n")
            w = rb.parse_ab(p.stdout)
            r["web"].append({"concurrency": c, "problem": rb.ab_problem(w, 5000, p.returncode), **w})
        finish(r)
        if "longest_pause_s" not in r:
            raise RuntimeError("clock check gave no result")
        r["passed"] = (r["longest_pause_s"] < 0.5 and r["worst_drift_pct"] < 1
                       and not any(w["problem"] for w in r["web"]))
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
        failed(r, "load", e)
    save("load", r)
    print("LOAD", "PASS" if r["passed"] else "FAIL")
    return 0 if r["passed"] else 1


if __name__ == "__main__":
    DIR.mkdir(exist_ok=True)
    sys.exit({"apply": apply, "boots": boots, "load": load}[sys.argv[1]]())
