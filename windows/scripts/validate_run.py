"""Check an official Windows run against handover section 15. Reads the run folder, never writes to it.

    python windows/scripts/validate_run.py results/windows/<run> <output folder>

Every value is recalculated from the raw text logs with its own parser (nothing is imported
from run_benchmarks.py) and compared with raw_results.csv. Stalled runs are flagged, not removed.
"""
import ast
import csv
import math
import re
import statistics as st
import sys
from pathlib import Path

RUN, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
if OUT == RUN or RUN in OUT.parents:
    sys.exit("the output folder must be outside the run folder")
ENVS = {"VirtualBox": "disk_vdi_file_length", "DockerDesktop": "disk_image_plus_rw"}
PAGE_SHA = "7a303135d547283065657909a776bdc3bde0564c189147a931e397fc8a43fd9b"
CONF_SHA = "f9ea18ab08eecbdb028a5f83a356d64f8ed239b482d432c9c304d26b0e68ddab"
lines, problems = [], []


def say(text=""):
    lines.append(text)


def need(ok, text):
    say(("ok    " if ok else "FAIL  ") + text)
    if not ok:
        problems.append(text)


def read(name):
    return (RUN / name).read_text(encoding="utf-8")


def table(name):
    with open(RUN / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def field(text, label):
    """The text after 'label:' on the first line that starts with the label."""
    for line in text.splitlines():
        if line.strip().startswith(label + ":"):
            return line.split(":", 1)[1].strip()
    return None


def first_number(text, label):
    return float(field(text, label).split()[0].rstrip("s%"))


raw, starts, trials = table("raw_results.csv"), table("starts.csv"), table("trials.csv")
good = {(r["environment"], int(r["run"])): int(r["trial"]) for r in trials if r["result"] == "valid"}
recalc, web, cpu_info, warm_ok, ab_ok, verify_ok = {}, {}, {}, 0, 0, 0

for (env, run), trial in good.items():
    tag = f"run-{run:02d}-{env}-trial{trial:02d}"
    # startup: from the text file of the one successful start of this trial
    s = [x for x in starts if x["environment"] == env and x["trial"] == str(trial) and x["result"] == "success"]
    if len(s) == 1:
        t = read(f"run-{run:02d}-{env}-start{int(s[0]['attempt']):02d}.txt")
        recalc[env, run, "startup_time", 0] = float(re.search(r"^seconds_to_correct_page=(.+)$", t, re.M).group(1))
    # memory: medians of the raw samples
    m = dict(x.split("=", 1) for x in read(f"{tag}-memory.txt").splitlines() if "=" in x)
    before, active = ast.literal_eval(m["free_mib_before"]), ast.literal_eval(m["free_mib_active"])
    need(len(before) == len(active) == 5, f"{tag}: 5 memory samples before and 5 after")
    recalc[env, run, "idle_memory_host_delta", 0] = st.median(before) - st.median(active)
    # disk: bytes
    d = [int(x) for x in re.findall(r"_bytes=(\d+)", read(f"{tag}-disk.txt"))]
    recalc[env, run, ENVS[env], 0] = sum(d) / 1048576
    # cpu
    c = read(f"{tag}-cpu.txt")
    recalc[env, run, "cpu_throughput", 0] = first_number(c, "events per second")
    total, seconds = first_number(c, "total number of events"), first_number(c, "total time")
    avg, sd = map(float, field(c, "events (avg/stddev)").split("/"))
    cpu_info[env, run] = (total, seconds, avg, sd, first_number(c, "max"))
    need(abs(total / seconds - recalc[env, run, "cpu_throughput", 0]) < 0.01 * total / seconds and "exit=0" in c,
         f"{tag}: sysbench exit 0 and events / time agrees with events per second")
    # web
    for conc in (0, 10, 50, 100):
        name = f"{tag}-web-c{conc}.txt" if conc else f"{tag}-warmup.txt"
        w = read(name)
        n, clients = (5000, conc) if conc else (100, 10)
        times = [x for x in w.splitlines() if x.startswith("Time per request:")]
        pct = {int(a): int(b) for a, b in re.findall(r"^\s*(\d+)%\s+(\d+)", w, re.M)}
        clean = (first_number(w, "Complete requests") == n and first_number(w, "Failed requests") == 0
                 and "Non-2xx" not in w and first_number(w, "Document Length") == 3480 and "\nexit=0\n" in w
                 and first_number(w, "Concurrency Level") == clients
                 and re.search(rf"ab\.exe -q -n {n} -c {clients} -s 30 http://127\.0\.0\.1:80(80|81)/$", w.splitlines()[0]))
        if not conc:
            warm_ok += bool(clean)
            continue
        ab_ok += bool(clean)
        if not clean:
            problems.append(f"{name} is not clean")
        rps, mean = first_number(w, "Requests per second"), float(times[0].split(":")[1].split()[0])
        recalc[env, run, "web_throughput", conc] = rps
        recalc[env, run, "web_mean_latency", conc] = mean
        recalc[env, run, "web_p95_latency", conc] = float(pct[95])
        web[env, run, conc] = (rps, mean, pct)
        need(abs(conc * 1000 / rps - mean) < 0.01 * mean, f"{name}: mean latency agrees with concurrency / throughput")
    v = read(f"{tag}-verify.txt")
    verify_ok += PAGE_SHA in v and CONF_SHA in v

say()
need(len(raw) == 130, f"raw_results.csv has 130 rows (found {len(raw)})")
keys = [(r["study_id"], r["environment"], int(r["run"]), r["metric"], int(r["concurrency"] or 0)) for r in raw]
need(len(set(keys)) == len(keys), "every row has a unique key")
need(all(r["value"] and math.isfinite(float(r["value"])) for r in raw), "every value is a finite number, none missing")
need(all(r["status"] == "ok" for r in raw), "every row has status ok")
need(all(float(r["value"]) > 0 for r in raw if r["metric"] in ("startup_time", "cpu_throughput", "web_throughput")),
     "startup and throughput values are above zero")
need(len(good) == 10 and len(trials) == 10, f"10 trials, 10 valid (found {len(trials)}, {len(good)} valid)")
need(not (RUN / "invalid_results.csv").exists(), "no invalid_results.csv")
need(ab_ok == 30, f"30 measured ab logs: 5000 complete, 0 failed, 0 non-2xx, length 3480, exit 0 (found {ab_ok})")
need(len(list(RUN.glob("*-web-c*.txt"))) == 30, "exactly 30 measured ab logs exist, none skipped")
need(warm_ok == 10, f"10 warm-up logs: 100 complete, 0 failed (found {warm_ok})")
need(verify_ok == 10, f"page and nginx.conf hashes correct inside all 10 trials (found {verify_ok})")
need((RUN / "raw_results.csv").read_bytes() == (RUN / "all_observations.csv").read_bytes(), "raw_results.csv equals all_observations.csv")
order = [(int(r["run"]), r["environment"]) for r in trials]
need(order == [(n, e) for n in range(1, 6) for e in (list(ENVS) if n % 2 else list(ENVS)[::-1])], "round order is VM-Docker, Docker-VM, ...")

# compare; the CSV keeps 6 decimals, so half of the last digit is the allowed difference
worst, bad = 0.0, 0
csv_values = {k[1:]: float(r["value"]) for k, r in zip(keys, raw)}
need(set(csv_values) == set(recalc), f"the CSV and the raw logs hold the same {len(recalc)} values")
for k in sorted(set(csv_values) & set(recalc)):
    diff = abs(csv_values[k] - recalc[k])
    worst = max(worst, diff)
    if diff > 5.1e-7:
        bad += 1
        problems.append(f"{k}: csv {csv_values[k]} raw {recalc[k]}")
need(bad == 0, f"recalculated from raw logs: {len(recalc) - bad} of {len(recalc)} match, largest difference {worst:.1e} (rounding)")

drift = table("clock_drift.csv")
need(len(drift) == 10 and all(abs(float(r["drift_pct"])) <= 1 for r in drift),
     f"uptime clock drift within 1% in all 10 trials (worst {max(abs(float(r['drift_pct'])) for r in drift):.4f}%)")
for r in drift:
    if abs(float(r["drift_wall_clock_pct"])) > 1:
        say(f"NOTE  {r['trial']}: the wall clock of the guest moved {r['drift_wall_clock_pct']}% against Windows (the fixed rule uses the uptime clock)")

say("\nSTARTS")
for env in ENVS:
    s = [x for x in starts if x["environment"] == env]
    f = sum(x["result"] == "failure" for x in s)
    say(f"{env}: {len(s)} starts, {len(s) - f} good, {f} failed, failure rate {100 * f / len(s):.1f}%")

say("\nALL VALUES (rounds 1 to 5; sample SD, n-1)")
say(f"{'metric':<25}{'environment':<15}" + "".join(f"{'r' + str(i):>10}" for i in range(1, 6)) + "".join(f"{x:>10}" for x in ("mean", "SD", "min", "max")))
rows = []
for metric, conc in [("startup_time", 0), ("idle_memory_host_delta", 0), ("disk", 0), ("cpu_throughput", 0)] + \
        [(m, c) for m in ("web_throughput", "web_mean_latency", "web_p95_latency") for c in (10, 50, 100)]:
    for env in ENVS:
        name = ENVS[env] if metric == "disk" else metric
        x = [recalc[env, r, name, conc] for r in range(1, 6)]
        s = (st.mean(x), st.stdev(x), min(x), max(x))
        rows.append([name, conc or "", env, *x, *s])
        say(f"{name + (f' @{conc}' if conc else ''):<25}{env:<15}" + "".join(f"{v:>10.3f}" for v in [*x, *s]))

say("\nSTALL FLAGS (flagged only, every run stays in the data)")
flags = []
for (env, run), (total, seconds, avg, sd, longest) in sorted(cpu_info.items()):
    hit = sd > 0.1 * avg
    say(f"cpu {env} r{run}: {total:.0f} events, per thread {avg:.0f} +/- {sd:.0f}, longest event {longest:.2f} ms{'   <-- STALL: uneven threads' if hit else ''}")
    if hit:
        flags.append(("cpu", env, run, "", f"per-thread events {avg:.0f} +/- {sd:.0f}"))
for (env, run, conc), (rps, mean, pct) in sorted(web.items()):
    hit = pct[95] >= 500
    say(f"web {env} r{run} @{conc}: {rps:.2f} req/s, p50 {pct[50]}, p95 {pct[95]}, p99 {pct[99]}, longest {pct[100]} ms{'   <-- STALL: p95 at 500 ms or more' if hit else ''}")
    if hit:
        flags.append(("web", env, run, conc, f"p50 {pct[50]} ms, p95 {pct[95]} ms"))
for f in sorted(RUN.glob("*trial*-vbox-notes.txt")):
    for line in f.read_text(encoding="utf-8").splitlines():
        if re.search(r"Giving up|Flatlined", line):
            say(f"VBox.log {f.name[:26]}: {line}")

say(f"\n{'VALIDATION PASSED' if not problems else 'VALIDATION FAILED'}: {len(problems)} problems, {len(flags)} stalled runs flagged")
lines += [f"  - {p}" for p in problems]

OUT.mkdir(parents=True, exist_ok=True)
(OUT / "validation.txt").write_text(f"{RUN.name}\n" + "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
for name, head, body in (("statistics.csv", ["metric", "concurrency", "environment", "r1", "r2", "r3", "r4", "r5", "mean", "sample_sd", "min", "max"], rows),
                         ("stall_flags.csv", ["test", "environment", "run", "concurrency", "reason"], flags)):
    with open(OUT / name, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(head)
        w.writerows(body)
print("\n".join(lines))
sys.exit(bool(problems))
