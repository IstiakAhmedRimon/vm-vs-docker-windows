"""DIAGNOSTIC ONLY. Runs inside the VM: can a small task still wake up under CPU load?"""
import os
import shutil
import subprocess
import sys
import time

WATCH = (
    "import time,sys\nR=time.CLOCK_MONOTONIC_RAW\ne=time.clock_gettime(R)+float(sys.argv[1])\n"
    "l=time.clock_gettime(R);n=0;m=0\nwhile l<e:\n time.sleep(0.05);t=time.clock_gettime(R);n+=1;m=max(m,t-l);l=t\n"
    "print('wakeups=%d longest_pause=%.3fs'%(n,m))"
)
BUSY = "import time\ne=time.clock_gettime(4)+5\nwhile time.clock_gettime(4)<e: pass"


def timer_interrupts():
    with open("/proc/interrupts") as f:
        for line in f:
            if line.strip().startswith("LOC:"):
                return [int(x) for x in line.split()[1:] if x.isdigit()]
    return []


def case(name, seconds, commands):
    before = timer_interrupts()
    watcher = subprocess.Popen([sys.executable, "-c", WATCH, str(seconds + 1)], stdout=subprocess.PIPE, text=True)
    time.sleep(0.5)
    for p in [subprocess.Popen(c, stdout=subprocess.DEVNULL) for c in commands]:
        p.wait(timeout=60)
    out = watcher.communicate(timeout=60)[0].strip()
    print(f"{name}: {out} timer_interrupts={[b - a for a, b in zip(before, timer_interrupts())]}", flush=True)


if not shutil.which("sysbench"):
    sys.exit("sysbench missing")
SB = ["sysbench", "cpu", "--cpu-max-prime=20000", "--events=0"]
case("idle", 5, [])
case("1 thread", 5, [SB + ["--threads=1", "--time=5", "run"]])
case("2 threads", 10, [SB + ["--threads=2", "--time=10", "run"]])
case("busy loop", 5, [[sys.executable, "-c", BUSY]] * os.cpu_count())