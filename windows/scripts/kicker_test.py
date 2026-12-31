"""DIAGNOSTIC ONLY. Test vm_timer_kicker.ps1 on benchmark-vbox with baseline settings.

    python windows/scripts/kicker_test.py web --requests 1000 --concurrency 10
    python windows/scripts/kicker_test.py start-kicker | stop-kicker
    python windows/scripts/kicker_test.py boots --first 1 --count 5
    python windows/scripts/kicker_test.py load
"""
import argparse
import concurrent.futures
import datetime
import hashlib
import http.client
import json
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import stall_trial as st
from clock_check import OUT, SSH, timer_lines

ROOT = Path(__file__).resolve().parents[2]
DIR = OUT / "kicker-test"
PAGE = hashlib.sha256((ROOT / "web" / "index.html").read_bytes()).hexdigest()
STATUS = Path(tempfile.gettempdir()) / "vm_timer_kicker.json"
STOP = Path(tempfile.gettempdir()) / "vm_timer_kicker.stop"
LOCKUPS = "journalctl -k -b --no-pager | grep -ciE 'soft lockup|rcu.*(stall|self-detected)|hung task'"


def fetch(timeout):
    c = http.client.HTTPConnection("127.0.0.1", 8081, timeout=timeout)
    try:
        c.request("GET", "/", headers={"Connection": "close"})
        r = c.getresponse()
        body = r.read()
        return r.status == 200 and hashlib.sha256(body).hexdigest() == PAGE
    finally:
        c.close()


def ssh(cmd, timeout=30):
    return subprocess.run(SSH + [cmd], capture_output=True, text=True, timeout=timeout).stdout.strip()


def kicker():
    try:
        return json.loads(STATUS.read_text())
    except (OSError, ValueError):
        return None


def save(name, record, lines):
    DIR.mkdir(exist_ok=True)
    stamp = f"{datetime.datetime.now():%Y%m%d-%H%M%S}"
    record = {"diagnostic_only": True, "name": name, "time": stamp, **record}
    (DIR / f"{stamp}-{name}.txt").write_text(
        st.redact("DIAGNOSTIC ONLY, NOT A RESULT\n" + "\n".join(lines) + "\n"), encoding="utf-8", newline="\n")
    with open(DIR / "summary.jsonl", "a", encoding="utf-8", newline="\n") as f:
        f.write(st.redact(json.dumps(record)) + "\n")


def web(requests, concurrency):
    """New connection per request, like ab without -k. This is not ab: do not compare the speed."""
    times, bad, lock = [], [], threading.Lock()

    def one(_):
        t = time.perf_counter()
        try:
            ok, why = fetch(30), "wrong status or body"
        except OSError as e:
            ok, why = False, type(e).__name__
        except http.client.HTTPException as e:
            ok, why = False, type(e).__name__
        with lock:
            times.append(1000 * (time.perf_counter() - t))
            if not ok:
                bad.append(why)

    start = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(concurrency) as pool:
        list(pool.map(one, range(requests)))
    r = {"requests": requests, "concurrency": concurrency, "failed": len(bad), "reasons": sorted(set(bad)),
         "seconds": round(time.perf_counter() - start, 2), "median_ms": round(statistics.median(times), 2),
         "p99_ms": round(sorted(times)[int(0.99 * len(times)) - 1], 2), "max_ms": round(max(times), 1)}
    print("web", json.dumps(r), flush=True)
    return r


def boots(first, count):
    lines, all_ok = [], True
    for n in range(first, first + count):
        r = {"boot": n, "clean": False}
        try:
            r["shutdown"] = st.shutdown()
            if sorted(set(st.settings()) ^ set(st.BASE.read_text(encoding="utf-8").splitlines())):
                raise RuntimeError("VM settings are not the baseline")
            k = kicker()
            if not k or k["attached"]:
                raise RuntimeError("kicker is not waiting for the VM")
            started = time.monotonic()
            st.vbox("startvm", st.VM, "--type", "headless")
            while time.monotonic() - started < 75:
                try:
                    if fetch(1):
                        r["page_ok_s"] = round(time.monotonic() - started, 2)
                        break
                except (OSError, http.client.HTTPException):
                    pass
                time.sleep(0.2)
            if "page_ok_s" not in r:
                shot = DIR / f"boot-{n:02d}-hang.png"
                st.vbox("controlvm", st.VM, "screenshotpng", str(shot))
                raise RuntimeError(f"no correct page within 75 s; see {shot.name}")
            k2 = kicker()
            r["kicks"] = k2["kicks"] - k["kicks"]
            if not k2["attached"] or r["kicks"] < 100:
                raise RuntimeError("kicker did not attach; this boot is not a test of it")
            r["lockups"] = int(ssh(LOCKUPS) or -1)
            r["vbox_timer_lines"] = len(timer_lines())
            r["clean"] = r["lockups"] == 0
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            r["error"] = str(e)
        lines.append(json.dumps(r))
        print(lines[-1], flush=True)
        all_ok &= r["clean"]
        if "error" in r:
            break
    lines.append("kicker: " + json.dumps(kicker()))
    print(lines[-1])
    save(f"boots-{first}", {"boots": [json.loads(x) for x in lines[:-1]], "all_clean": all_ok, "kicker": kicker()}, lines)
    return 0 if all_ok else 1


def load():
    lines = []

    def log(s):
        print(s, flush=True)
        lines.append(s)

    log("kicker before: " + json.dumps(kicker()))
    code = (Path(__file__).parent / "wakeup_test.py").read_text(encoding="utf-8")
    p = subprocess.run(SSH + ["timeout 80 python3 -"], input=code, capture_output=True, text=True, timeout=100)
    log(p.stdout.strip() + p.stderr.strip())
    known = set(OUT.glob("clock-check-sysbench-*"))
    p = subprocess.run([sys.executable, str(Path(__file__).parent / "clock_check.py"), "sysbench", "--runs", "3"],
                       capture_output=True, text=True, timeout=150)
    log(p.stdout.strip() + p.stderr.strip())
    clock = {}
    for f in set(OUT.glob("clock-check-sysbench-*")) - known:
        target = DIR / f.name
        f.rename(target)
        if target.suffix == ".json":
            d = json.loads(target.read_text(encoding="utf-8"))
            clock = {"longest_pause_s": d["longest_pause_s"], "worst_drift_pct": d["worst_drift_pct"]}
    webs = []
    for c in (10, 50, 100):
        webs.append(web(2000, c))
        log("web " + json.dumps(webs[-1]))
        time.sleep(2)
    lockups = int(ssh(LOCKUPS) or -1)
    ok = (bool(clock) and clock["longest_pause_s"] < 0.5 and clock["worst_drift_pct"] < 1
          and all(w["failed"] == 0 for w in webs) and lockups == 0)
    log(f"lockups this boot={lockups} VBox.log timer lines={len(timer_lines())}")
    log("kicker after: " + json.dumps(kicker()))
    log("LOAD " + ("PASS" if ok else "FAIL"))
    save("load", {**clock, "web": webs, "lockups": lockups, "passed": ok, "kicker": kicker()}, lines)
    return 0 if ok else 1


def start_kicker():
    k = kicker()
    if k and str(k["pid"]) in subprocess.run(["tasklist", "/FI", f"PID eq {k['pid']}", "/FI", "IMAGENAME eq pwsh.exe", "/NH"],
                                             capture_output=True, text=True, timeout=20).stdout:
        sys.exit(f"kicker already running, pid {k['pid']}")
    STOP.unlink(missing_ok=True)
    STATUS.unlink(missing_ok=True)
    subprocess.Popen(["pwsh", "-NoProfile", "-File", str(Path(__file__).parent / "vm_timer_kicker.ps1")],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)
    end = time.monotonic() + 20
    while time.monotonic() < end:
        if kicker():
            print("kicker started:", json.dumps(kicker()))
            return 0
        time.sleep(0.2)
    print("kicker did not start within 20 s")
    return 1


def stop_kicker():
    STOP.write_text("stop")
    time.sleep(3)
    k = kicker()
    print("kicker final:", json.dumps(k))
    save("kicker-final", {"kicker": k}, [json.dumps(k)])
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["web", "start-kicker", "stop-kicker", "boots", "load"])
    ap.add_argument("--requests", type=int, default=1000)
    ap.add_argument("--concurrency", type=int, default=10)
    ap.add_argument("--first", type=int, default=1)
    ap.add_argument("--count", type=int, default=5)
    a = ap.parse_args()
    DIR.mkdir(exist_ok=True)
    if a.mode == "web":
        r = web(a.requests, a.concurrency)
        save("web-only", {"web": [r], "kicker_running": False}, [json.dumps(r)])
        return 0 if r["failed"] == 0 else 1
    return {"start-kicker": start_kicker, "stop-kicker": stop_kicker,
            "boots": lambda: boots(a.first, a.count), "load": load}[a.mode]()


if __name__ == "__main__":
    sys.exit(main())
