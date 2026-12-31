"""DIAGNOSTIC ONLY. Try one VirtualBox setting on benchmark-vbox, always from the baseline.

    python windows/scripts/stall_trial.py save-baseline
    python windows/scripts/stall_trial.py trial NAME [--set OPTION VALUE]
    python windows/scripts/stall_trial.py verify-baseline
"""
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from clock_check import OUT, SSH, HOME

VBOX = Path(os.environ["ProgramFiles"]) / "Oracle" / "VirtualBox" / "VBoxManage.exe"
VM = "benchmark-vbox"
DIR = OUT / "stall-trials"
BASE = DIR / "baseline-showvminfo.txt"
RESTORE = [("--paravirt-provider", "default"), ("--x2apic", "on")]
ALLOWED = {"--paravirt-provider", "--x2apic"}
VOLATILE = re.compile(r'^(VMState|VMStateChangeTime|GuestMemoryBalloon|VideoMode|SessionName|VRDE|Guest|LogFldr|usb=)')
START, LIMIT = DIR / "started.txt", 45 * 60


def vbox(*a, timeout=60):
    p = subprocess.run([str(VBOX), *a], capture_output=True, text=True, timeout=timeout)
    if p.returncode:
        raise RuntimeError(f"{a}: {p.stderr.strip()}")
    return p.stdout


def info():
    return vbox("showvminfo", VM, "--machinereadable")


def redact(s):
    return s.replace(os.environ["USERNAME"], "<USER>").replace(os.environ["COMPUTERNAME"], "<HOST>")


def settings():
    return [x for x in redact(info()).splitlines() if not VOLATILE.match(x)]


def shutdown():
    if 'VMState="poweroff"' in info():
        return "already off"
    t = time.monotonic()
    pressed = -99.0
    while time.monotonic() - t < 150:
        if time.monotonic() - pressed > 12:  # a hung guest may miss the first one
            subprocess.run([str(VBOX), "controlvm", VM, "acpipowerbutton"], capture_output=True, timeout=30)
            pressed = time.monotonic()
        if 'VMState="poweroff"' in info():
            time.sleep(2)
            return f"clean shutdown in {time.monotonic() - t:.0f} s"
        time.sleep(1)
    raise RuntimeError("no clean shutdown within 150 s; VM left as it is")


def restore():
    for o, v in RESTORE:
        vbox("modifyvm", VM, o, v)
    now, base = settings(), BASE.read_text(encoding="utf-8").splitlines()
    diff = sorted(set(now) ^ set(base))
    if diff:
        raise RuntimeError(f"baseline differs: {diff}")


def boot():
    """Return the seconds until SSH answers. A normal boot takes about 15 s."""
    vbox("startvm", VM, "--type", "headless")
    t = time.monotonic()
    while time.monotonic() - t < 75:
        try:
            if subprocess.run(SSH + ["true"], capture_output=True, timeout=15).returncode == 0:
                return time.monotonic() - t
        except subprocess.TimeoutExpired:
            pass
        time.sleep(1)
    raise RuntimeError("boot hang: SSH did not answer within 75 s")


def trial(name, change):
    lines = ["DIAGNOSTIC ONLY, NOT A RESULT"]

    def log(s):
        print(s, flush=True)
        lines.append(redact(s))

    stamp = datetime.datetime.now()
    result = {"name": name, "change": change, "started": stamp.astimezone().isoformat(), "passed": False}
    log(f"trial={name} change={change} started={result['started']}")
    try:
        log(shutdown())
        restore()
        log("baseline confirmed before change")
        if change:
            vbox("modifyvm", VM, *change)
            if change[0] == "--x2apic":  # VirtualBox also turns the plain APIC off; keep it on
                vbox("modifyvm", VM, "--apic", "on")
            diff = sorted(set(settings()) ^ set(BASE.read_text(encoding="utf-8").splitlines()))
            log(f"settings that differ from the baseline: {diff}")
        ready = boot()
        result["ssh_ready_s"] = round(ready, 1)
        log(f"SSH ready after {ready:.0f} s; settling 20 s")
        time.sleep(20)
        code = (Path(__file__).parent / "wakeup_test.py").read_text(encoding="utf-8")
        p = subprocess.run(SSH + ["timeout 80 python3 -"], input=code, capture_output=True, text=True, timeout=100)
        log(p.stdout.strip() + p.stderr.strip())
        known = set(OUT.glob("clock-check-sysbench-*"))
        p = subprocess.run([sys.executable, str(Path(__file__).parent / "clock_check.py"), "sysbench", "--runs", "3"],
                           capture_output=True, text=True, timeout=150)
        log(p.stdout.strip() + p.stderr.strip())
        for f in set(OUT.glob("clock-check-sysbench-*")) - known:
            target = DIR / f"{stamp:%H%M%S}-{name}-{f.name}"
            f.rename(target)
            if target.suffix == ".json":
                d = json.loads(target.read_text(encoding="utf-8"))
                lock = len(d["guest_after"]["lockups"])
                result.update(longest_pause_s=d["longest_pause_s"], worst_drift_pct=d["worst_drift_pct"], lockups=lock,
                              timer_lines=len(d["new_timer_lines"]), clocksource=d["guest_after"]["clocksource"])
                result["passed"] = d["longest_pause_s"] < 0.5 and d["worst_drift_pct"] < 1 and lock == 0
    except (RuntimeError, subprocess.TimeoutExpired) as e:
        result["error"] = redact(str(e))
        log(f"ERROR: {e}")
    log("TRIAL " + ("PASS" if result["passed"] else "FAIL") + " " + json.dumps(result))
    (DIR / f"{stamp:%H%M%S}-{name}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    with open(DIR / "summary.jsonl", "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(result) + "\n")
    return 0


def main():
    cmd = sys.argv[1]
    DIR.mkdir(exist_ok=True)
    if cmd == "save-baseline":
        if BASE.exists():
            sys.exit("baseline already saved")
        print(shutdown())
        BASE.write_text("\n".join(settings()) + "\n", encoding="utf-8", newline="\n")
        copy = HOME / "VirtualBox VMs" / "benchmark-vbox-baseline.vbox"
        if not copy.exists():
            shutil.copy2(HOME / "VirtualBox VMs" / VM / f"{VM}.vbox", copy)
        START.write_text(f"{time.time()}\n")
        print("baseline saved:", len(settings()), "settings; exact .vbox copy kept outside the repo")
        return 0
    if cmd == "verify-baseline":
        print(shutdown())
        restore()
        print("baseline restored and verified: no differences")
        return 0
    used = time.time() - float(START.read_text())
    if used > LIMIT - 210:
        sys.exit(f"45 minute limit: {used / 60:.1f} min used, not starting another trial")
    print(f"{used / 60:.1f} of 45 min used")
    change = sys.argv[4:6] if len(sys.argv) > 3 and sys.argv[3] == "--set" else []
    if change and change[0] not in ALLOWED:
        sys.exit("setting not allowed")
    return trial(sys.argv[2], change)


if __name__ == "__main__":
    sys.exit(main())