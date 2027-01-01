"""Build docs/Windows_Results.docx, docs/Windows_Results.pdf and graphs/windows/*.png.

    python windows/scripts/make_results_doc.py

Every number comes from raw_results.csv or from a saved log; a missing log line stops the script.
Uses only the Python standard library, Microsoft Edge (SVG to PNG) and WPS Office (DOCX to PDF).
The run folder is only read.
"""
import csv
import json
import math
import os
import re
import statistics as st
import struct
import subprocess
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[2]
RUN_ID = "windows-20261231-160907"
RUN = ROOT / "results/windows" / RUN_ID
META = ROOT / "windows/metadata"
SHOTS = ROOT / "screenshots/windows"
GRAPHS = ROOT / "graphs/windows"
DOCX, PDF = ROOT / "docs/Windows_Results.docx", ROOT / "docs/Windows_Results.pdf"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
VM, DK = "VirtualBox", "DockerDesktop"
NAME = {VM: "VM", DK: "Docker"}
COLOR = {VM: "#2a78d6", DK: "#eb6834"}


# ---------------------------------------------------------------- data from the logs

def text(path):
    return Path(path).read_text(encoding="utf-8-sig", errors="replace")


def find(pattern, source, group=1):
    m = re.search(pattern, source, re.M)
    if not m:
        raise SystemExit(f"not found in the log: {pattern}")
    return m.group(group).strip()


def rows(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


raw = rows(RUN / "raw_results.csv")
assert len(raw) == 130 and {r["study_id"] for r in raw} == {RUN_ID}


def values(env, metric, conc=""):
    x = {int(r["run"]): float(r["value"]) for r in raw
         if (r["environment"], r["metric"], r["concurrency"]) == (env, metric, str(conc))}
    assert sorted(x) == [1, 2, 3, 4, 5], (env, metric, conc)
    return [x[i] for i in range(1, 6)]


# label, unit, metric for VM, metric for Docker, concurrency, decimals of one value, decimals of mean/SD
METRICS = [("Startup time", "s", "startup_time", "startup_time", "", 3, 3),
           ("Windows free-memory change", "MiB", "idle_memory_host_delta", "idle_memory_host_delta", "", 1, 1),
           ("Disk use", "MiB", "disk_vdi_file_length", "disk_image_plus_rw", "", 1, 1),
           ("CPU speed (sysbench)", "events/s", "cpu_throughput", "cpu_throughput", "", 2, 2)]
for label, unit, metric, d1, d2 in (("Web speed", "requests/s", "web_throughput", 2, 2), ("Mean latency", "ms", "web_mean_latency", 2, 2),
                                    ("p95 latency", "ms", "web_p95_latency", 0, 2)):
    METRICS += [(f"{label}, {c} clients", unit, metric, metric, c, d1, d2) for c in (10, 50, 100)]


def series(m, env):
    return values(env, m[2] if env == VM else m[3], m[4])


def stats(x):
    return st.mean(x), st.stdev(x), min(x), max(x)


def f(x, d):
    s = f"{x:,.{d}f}"
    return s.replace("-", "\u2212") if float(s.replace(",", "")) else s.lstrip("-")


def mean(env, metric, conc=""):
    return st.mean(values(env, metric, conc))


starts, trials = rows(RUN / "starts.csv"), rows(RUN / "trials.csv")
S = {e: [r for r in starts if r["environment"] == e] for e in (VM, DK)}
FAIL = {e: sum(r["result"] == "failure" for r in S[e]) for e in S}
flags = rows(META / f"official-validation-{RUN_ID[8:]}/stall_flags.csv")
STALL = {(r["test"], int(r["run"]), r["concurrency"]) for r in flags}
assert {r["environment"] for r in flags} == {VM}
cpu_stall = sorted(r for t, r, c in STALL if t == "cpu")
cpu_ok = [r for r in range(1, 6) if r not in cpu_stall]
web_stall = [k for k in STALL if k[0] == "web"]
vm_cpu, dk_cpu = values(VM, "cpu_throughput"), values(DK, "cpu_throughput")
method = json.loads(text(RUN / "methodology.json"))
lim = method["limits"]
forced = rows(RUN / "forced-off.csv")
ab_logs = sorted(RUN.glob("*-web-c*.txt"))
ab_total = sum(int(find(r"^Complete requests:\s+(\d+)", text(p))) for p in ab_logs)
ab_failed = sum(int(find(r"^Failed requests:\s+(\d+)", text(p))) for p in ab_logs)


def median_ms(env, conc):
    return [int(find(r"^\s*50%\s+(\d+)", text(p))) for p in sorted(RUN.glob(f"*{env}*-web-c{conc}.txt"))]


med_slow, med_10 = median_ms(VM, 50) + median_ms(VM, 100), median_ms(VM, 10)
handover, progress = text(ROOT / "docs/PROJECT_HANDOVER.md"), text(ROOT / "windows/PROGRESS.md")
title = find(r"^- Title: \*\*(.+?)\*\*", handover)
team = re.findall(r"([A-Z][A-Za-z ]+?) \((\d{9})\)", find(r"^- Students: (.+)$", handover))
assert len(team) == 2 and all(i in text(ROOT / "web/index.html") for _, i in team)
run_date = datetime.fromisoformat(method["date"])
ended = datetime.fromisoformat(find(r"finished (\S+)", text(RUN / "COMPLETE.txt")))
minutes = find(r"minutes: ([\d.]+)", text(RUN / "console.log"))

host, sec = text(META / "host-specs.txt"), text(META / "security-20261231/security-config.txt")
wsl, dver = text(RUN / "wsl-version.txt"), text(RUN / "docker-version.txt")
vbox, vinfo = text(RUN / "virtualbox-version.txt"), text(RUN / "vbox-showvminfo.txt")
hc = json.loads(re.search(r"^\[.*^\]", text(RUN / "container-inspect.json.txt"), re.M | re.S).group(0))[0]
v_vm, v_dk = text(RUN / "run-01-VirtualBox-trial01-verify.txt"), text(RUN / "run-01-DockerDesktop-trial01-verify.txt")
nginx, sysb = find(r"^nginx\t(.+)$", v_vm), find(r"^sysbench\t(.+)$", v_vm)
assert nginx == find(r"^nginx\t(.+)$", v_dk) and sysb == find(r"^sysbench\t(.+)$", v_dk)
ubuntu = re.findall(r'^PRETTY_NAME="(.+)"$', sec, re.M)
assert len(ubuntu) == 2 and ubuntu[0] == ubuntu[1]
kernel_vm, kernel_dk = find(r"^(\d\S+-generic)$", v_vm), find(r"^(\S+WSL2)$", v_dk)
ram = [int(x) for x in re.findall(r"^\S+\s+(8589934592)\s", host, re.M)]
disks = re.findall(r"^\d\s+(\S+(?: \S+)?)\s+(SSD|HDD)\s+(\S+)\s+(\d+)", host, re.M)
issue = find(r"(https://github\.com/VirtualBox/virtualbox/issues/\d+)", text(ROOT / "windows/VIRTUALBOX_FINDING.md"))

# diagnostics for section 8, all from before the official run
clock = text(META / "clock-check-sysbench-20261231-111817.txt")
pauses = [float(x) for x in find(r"guest pauses over 0\.5 s: \[(.+)\]", clock).split(",")]
wsl_gap = find(r"plain busy loop on all 16 CPUs 5s: wakeups=\d+ max_gap=([\d.]+)s", text(META / "stall-diagnosis.txt"))
vm_gap = find(r"plain busy loop on all 2 CPUs 5s: wakeups=\d+ max_gap=([\d.]+)s", text(META / "stall-diagnosis.txt"))
rescue = find(r"after kicker start: http=200 after ([\d.]+) s", text(META / "kicker-test/rescue-of-hung-boot.txt"))
drift = max(abs(float(r["drift_pct"])) for r in rows(RUN / "clock_drift.csv"))
nem = find(r"(Attempting fall back to NEM: VT-x is not available)", text(RUN / "run-01-VirtualBox-trial01-vbox-notes.txt"))

watch_s = find(r"time\.sleep\((0\.\d+)\)", text(ROOT / "windows/scripts/clock_check.py"))
kick_ms = find(r"about every (\d+) ms through", progress)
stall_ms = find(r"pct\[95\] >= (\d+)", text(ROOT / "windows/scripts/validate_run.py"))
vdi_gib = find(r"2048 MiB RAM, BIOS, (\d+) GiB dynamic VDI", progress)
sb = dict(re.findall(r"--([a-z-]+)=(\d+)", method["sysbench"]))
rounds = len({r["run"] for r in raw})

# the table of fixes: read from the finding, and checked against the test logs
finding = text(ROOT / "windows/VIRTUALBOX_FINDING.md")
fixes = [[c.strip().replace("`", "") for c in line.strip("|").split("|")] for line in
         finding.split("## Every fix tried")[1].split("### ")[0].splitlines() if line.startswith("| ")][1:]
assert len(fixes) == 8
jl = lambda p: [json.loads(x) for x in text(META / p).splitlines()]
tries = [t for t in jl("stall-trials/summary.jsonl") if t["name"] not in ("paravirt-none", "x2apic-off")]   # these two never started
kick = [b for t in jl("kicker-test/summary.jsonl") for b in t.get("boots", []) if "page_ok_s" in b]
third = [b for b in jl("third-vcpu-test/summary.jsonl") if b["test"] == "boot"]
for row in fixes[1:]:
    word = next(w for w in ("hyperv", "none", "legacy", "minimal", "x2APIC", "kicker", "3 vCPUs") if w in row[0].split("(same")[0])
    if word == "kicker":
        got = len(kick), sum(b["clean"] for b in kick)
    elif word == "3 vCPUs":
        got = len(third), sum(b["clean"] for b in third)
    else:
        t = [x for x in tries if x["change"] and word.lower() in " ".join(x["change"])]
        got = len(t), sum("ssh_ready_s" in x for x in t)
    assert got == (int(row[1]), int(row[2])), (row, got)


# ---------------------------------------------------------------- graphs

INK, SOFT, GRID, AXIS = "#191919", "#555555", "#e7e7e7", "#9a9a9a"


def t(x, y, s, size=14, anchor="start", fill=INK, weight=400, extra=""):
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" fill="{fill}" font-weight="{weight}" stroke="#fff" stroke-width="3" paint-order="stroke" stroke-linejoin="round" {extra}>{escape(s)}</text>'


def line(x1, y1, x2, y2, color, w):
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="{w}"/>'


pool, renders = ThreadPoolExecutor(4), []     # Edge renders up to 4 graphs at the same time


def save_png(name, w, h, body):
    GRAPHS.mkdir(parents=True, exist_ok=True)
    out = GRAPHS / f"{name}.png"
    renders.append(pool.submit(render, out, w, h, body))
    return out


def render(out, w, h, body):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        page = Path(tmp) / "g.html"
        page.write_text(f'<!DOCTYPE html><meta charset="utf-8"><body style="margin:0;background:#fff"><svg xmlns="http://www.w3.org/2000/svg" '
                        f'width="{w}" height="{h}" font-family="Segoe UI, sans-serif">{body}</svg></body>', encoding="utf-8")
        out.unlink(missing_ok=True)
        subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={tmp}\\p", "--force-device-scale-factor=3",
                        f"--window-size={w},{h}", f"--screenshot={out}", page.as_uri()], capture_output=True, timeout=90, check=True)
    assert out.exists(), out


def scale(lo, hi, a, b, log):
    g = math.log10 if log else float
    return lambda v: a + (g(v) - g(lo)) / (g(hi) - g(lo)) * (b - a)


def tick(v):
    return f"{v:,g}".replace("-", "\u2212")


def two_rows(name, heading, axis, metric, lo, hi, ticks, log=False, d=1, unit=""):
    """Mean with SD for VM and Docker, and the 5 rounds as small dots. Bars on a linear axis, points on a log axis."""
    w, h, left, right, top, bottom = 700, 272, 78, 640, 58, 206
    x = scale(lo, hi, left, right, log)
    b = [t(14, 24, heading, 17, weight=600), t(14, 43, "Large mark = mean, line = \u00b11 sample SD, small dots = the 5 rounds", 12.5, fill=SOFT)]
    for v in ticks:
        b += [line(x(v), top, x(v), bottom, GRID, 1), t(x(v), bottom + 18, tick(v), 13, "middle", SOFT)]
    b.append(line(left if log else x(0), top, left if log else x(0), bottom, AXIS, 1.2))
    b.append(t((left + right) / 2, bottom + 42, axis + (" \u2013 LOGARITHMIC SCALE" if log else ""), 14, "middle", INK))
    for i, env in enumerate((VM, DK)):
        y, data = top + 28 + i * 74, series(metric, env)
        m, sd, low, high = stats(data)
        b.append(t(left - 12, y + 5, NAME[env], 15, "end", weight=600))
        if log:
            assert m - sd > 0
        else:
            b.append(f'<rect x="{min(x(0), x(m)):.1f}" y="{y - 11}" width="{abs(x(m) - x(0)):.1f}" height="22" rx="3" fill="{COLOR[env]}"/>')
        for end in (m - sd, m + sd):
            b.append(line(x(end), y - 7, x(end), y + 7, INK, 1.8))
        b.append(line(x(m - sd), y, x(m + sd), y, INK, 1.8))
        if log:
            b.append(f'<circle cx="{x(m):.1f}" cy="{y}" r="7" fill="{COLOR[env]}" stroke="#fff" stroke-width="1.5"/>')
        for v in data:
            b.append(f'<circle cx="{x(v):.1f}" cy="{y + 24}" r="4" fill="{COLOR[env]}" fill-opacity="0.55" stroke="{INK}" stroke-width="0.7"/>')
        b.append(t(max(x(m + sd), x(high)) + 14, y + 5, f"{f(m, d)} \u00b1 {f(sd, d)}{unit}", 14, weight=600))
    return save_png(name, w, h, "".join(b))


def web_lines(name, heading, axis, metric, lo, hi, ticks, d):
    w, h, left, right, top, bottom = 700, 400, 84, 670, 76, 326
    y, xs = scale(lo, hi, bottom, top, True), {10: 190, 50: 377, 100: 564}
    b = [t(14, 24, heading, 17, weight=600)]
    for i, env in enumerate((VM, DK)):
        b += [f'<circle cx="{22 + i * 90}" cy="46" r="6" fill="{COLOR[env]}"/>', t(34 + i * 90, 51, NAME[env], 14)]
    b.append(t(210, 51, "Point = mean of 5 rounds, line through it = \u00b11 sample SD", 12.5, fill=SOFT))
    for v in ticks:
        b += [line(left, y(v), right, y(v), GRID, 1), t(left - 10, y(v) + 5, tick(v), 13, "end", SOFT)]
    b.append(line(left, bottom, right, bottom, AXIS, 1.2))
    b.append(t(20, (top + bottom) / 2, axis + " \u2013 LOGARITHMIC SCALE", 13.5, "middle", INK, extra=f'transform="rotate(-90 20 {(top + bottom) / 2})"'))
    b.append(t((left + right) / 2, bottom + 48, "Clients at the same time (concurrency)", 14, "middle"))
    for c, x in xs.items():
        b.append(t(x, bottom + 20, str(c), 14, "middle", SOFT))
    for env in (VM, DK):
        pts = " ".join(f"{x},{y(mean(env, metric, c)):.1f}" for c, x in xs.items())
        b.append(f'<polyline points="{pts}" fill="none" stroke="{COLOR[env]}" stroke-width="2.2"/>')
    for env in (VM, DK):
        other = DK if env == VM else VM
        for c, x in xs.items():
            m, sd, *_ = stats(values(env, metric, c))
            up, dn = y(m + sd), y(max(m - sd, lo))
            b += [line(x, up, x, dn, INK, 1.8), line(x - 6, up, x + 6, up, INK, 1.8), line(x - 6, dn, x + 6, dn, INK, 1.8)]
            b.append(f'<circle cx="{x}" cy="{y(m):.1f}" r="6" fill="{COLOR[env]}" stroke="#fff" stroke-width="1.5"/>')
            above = m > mean(other, metric, c)
            b.append(t(x + 8 if c == 10 else x, (up - 12) if above else (dn + 23), f(m, d), 13.5, "end" if c == 10 else "middle", weight=600))
    return save_png(name, w, h, "".join(b))


by_metric = {(m[2], m[4]): m for m in METRICS}
G = [
    (two_rows("01-startup", "Startup time", "Seconds until the correct web page", by_metric["startup_time", ""], 0.1, 100, [0.1, 1, 10, 100], True, 3, " s"),
     "Startup time of the successful starts. Failed VM starts have no time and are not in this graph."),
    (two_rows("02-memory", "Windows free-memory change", "MiB (linear scale)", by_metric["idle_memory_host_delta", ""], -100, 1200, range(0, 1201, 200), False, 1, " MiB"),
     "Memory: how much Windows free memory went down. The Docker rounds vary by more than their mean, and one is below zero."),
    (two_rows("03-disk", "Disk use", "MiB", by_metric["disk_vdi_file_length", ""], 100, 10000, [100, 1000, 10000], True, 1, " MiB"),
     "Disk use. The VM and Docker values use different methods (see section 3)."),
    (two_rows("04-cpu", "CPU speed", "Sysbench events per second (linear scale)", by_metric["cpu_throughput", ""], 0, 1600, range(0, 1601, 200), False, 1, ""),
     f"CPU speed. The VM rounds form two groups: rounds {' and '.join(map(str, cpu_ok))} without a stall, rounds "
     f"{', '.join(map(str, cpu_stall[:-1]))} and {cpu_stall[-1]} with a stall. The VM mean lies between the groups."),
    (web_lines("05-web-throughput", "Web speed", "Requests per second", "web_throughput", 50, 10000, [100, 1000, 10000], 1),
     "Web speed. Higher is better. All VM runs at 50 and 100 clients were stalled. Where no SD line is visible, it is smaller than the point."),
    (web_lines("06-web-mean-latency", "Mean web latency", "Milliseconds", "web_mean_latency", 1, 2000, [1, 10, 100, 1000], 2),
     "Mean latency. Lower is better. Where no SD line is visible, it is smaller than the point."),
    (web_lines("07-web-p95-latency", "p95 web latency", "Milliseconds", "web_p95_latency", 1, 3000, [1, 10, 100, 1000], 1),
     "p95 latency: 95% of the requests were at least this fast. ApacheBench gives whole milliseconds only."),
]

for job in renders:
    job.result()      # stops here if a graph failed


# ---------------------------------------------------------------- docx

W_ALL = 9548      # text width in twentieths of a point: A4 minus 2 cm margins
body, media = [], []
NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"')


def runs(s, bold=False):
    out = []
    for i, part in enumerate(re.split(r"\*\*", s)):
        if part:
            b = "<w:rPr><w:b/></w:rPr>" if bold or i % 2 else ""
            out.append(f'<w:r>{b}<w:t xml:space="preserve">{escape(part)}</w:t></w:r>')
    return "".join(out)


def para(s, style="", keep=False, extra=""):
    ppr = (f'<w:pStyle w:val="{style}"/>' if style else "") + ("<w:keepNext/>" if keep else "") + extra
    return f"<w:p><w:pPr>{ppr}</w:pPr>{runs(s)}</w:p>"


def p(s, style="", keep=False):
    body.append(para(s, style, keep))


def h(s, level=1, new_page=False):
    body.append(para(s, f"Heading{level}", extra="<w:pageBreakBefore/>" if new_page else ""))


def bullets(*items):
    for s in items:
        p(s, "Bullet")


count = {"Table": 0, "Figure": 0}


def caption(kind, s, keep):
    count[kind] += 1
    p(f"**{kind} {count[kind]}.** {s}", "Caption", keep)


def table(cap, head, data, widths, right_from=99, merge=False, small=False):
    """merge: an empty first cell continues the cell above it. right_from: first right-aligned column."""
    caption("Table", cap, True)
    total = sum(widths)
    widths = [round(x * W_ALL / total) for x in widths]
    x = [f'<w:tbl><w:tblPr><w:tblStyle w:val="Grid"/><w:tblW w:w="{sum(widths)}" w:type="dxa"/><w:tblInd w:w="90" w:type="dxa"/><w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid>'
         + "".join(f'<w:gridCol w:w="{v}"/>' for v in widths) + "</w:tblGrid>"]
    for n, row in enumerate([head, *data]):
        assert len(row) == len(widths), row
        x.append("<w:tr><w:trPr><w:cantSplit/>" + ("<w:tblHeader/>" if n == 0 else "") + "</w:trPr>")
        for c, cell in enumerate(row):
            pr = f'<w:tcW w:w="{widths[c]}" w:type="dxa"/>'
            if merge and c == 0 and n:
                pr += "<w:vMerge/>" if cell == "" else '<w:vMerge w:val="restart"/>'
            if n == 0:
                pr += '<w:shd w:val="clear" w:color="auto" w:fill="DCE6F2"/>'
            elif cell.endswith("*"):
                pr += '<w:shd w:val="clear" w:color="auto" w:fill="FBE9DD"/>'
            pr += '<w:vAlign w:val="center"/>'
            jc = '<w:jc w:val="right"/>' if c >= right_from else ""
            keep = "<w:keepNext/>" if n < len(data) else ""
            x.append(f'<w:tc><w:tcPr>{pr}</w:tcPr><w:p><w:pPr><w:pStyle w:val="{"CellSmall" if small else "Cell"}"/>{keep}{jc}</w:pPr>{runs(cell, n == 0)}</w:p></w:tc>')
        x.append("</w:tr>")
    body.append("".join(x) + "</w:tbl>")
    p("", "Gap")


def picture(path, cm, alt):
    data = Path(path).read_bytes()
    w, hgt = struct.unpack(">II", data[16:24])
    cx = round(cm * 360000)
    cy = round(cx * hgt / w)
    media.append(Path(path))
    n = len(media)
    return (f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="{n}" name="Picture {n}" descr="{escape(alt, {chr(34): "&quot;"})}"/>'
            '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic>'
            f'<pic:nvPicPr><pic:cNvPr id="{n}" name="{Path(path).name}"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="img{n}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')


def figure(cap, cm, *paths):
    body.append(f'<w:p><w:pPr><w:pStyle w:val="Picture"/><w:keepNext/></w:pPr>{"<w:r><w:t xml:space=\"preserve\">  </w:t></w:r>".join(picture(x, cm, cap) for x in paths)}</w:p>')
    caption("Figure", cap, False)


# ---------------------------------------------------------------- content

n_vm, n_dk = len(S[VM]), len(S[DK])
rate = 100 * FAIL[VM] / n_vm
ok_cpu, bad_cpu = [vm_cpu[r - 1] for r in cpu_ok], [vm_cpu[r - 1] for r in cpu_stall]
and_ = lambda x: ", ".join(map(str, x[:-1])) + " and " + str(x[-1])

p("Windows Results: VirtualBox VM and Docker Desktop", "Title")
p(title, "Subtitle")
p("Cloud Computing, United International University (UIU), Department of CSE", "Subtitle")
p("; ".join(f"**{n}** (ID {i})" for n, i in team), "Subtitle")
p(f"Date of the test: {run_date.day} {run_date:%B %Y}. Document updated: 1 January 2027", "Subtitle")
h("1. Purpose")
p(f"We compare one Linux virtual machine (VirtualBox) and one Linux container (Docker Desktop) on the same Windows 11 PC. Both serve the same web page with the "
  f"same limits: {find(r'^cpus=(\d+)', vinfo)} CPUs and {int(find(r'^memory=(\d+)', vinfo)) // 1024} GiB of memory. This document shows only the official run {RUN_ID}.")
p("**Main results**", keep=True)
bullets(
    f"**Startup:** the VM needed {f(mean(VM, 'startup_time'), 2)} s on average and Docker {f(mean(DK, 'startup_time'), 2)} s, counting successful starts only.",
    f"**Reliability:** {FAIL[VM]} of {n_vm} VM starts failed ({rate:.1f}%). {FAIL[DK]} of {n_dk} Docker starts failed.",
    f"**CPU:** without a stall the VM reached {f(st.mean(ok_cpu), 0)} events/s and Docker {f(st.mean(dk_cpu), 0)}. The VM stalled in {len(cpu_stall)} of 5 rounds and then reached only {f(min(bad_cpu), 0)} to {f(max(bad_cpu), 0)}.",
    f"**Web:** with 10 clients the VM reached {f(mean(VM, 'web_throughput', 10), 0)} requests/s and Docker {f(mean(DK, 'web_throughput', 10), 0)}. "
    f"With 50 and 100 clients the VM stalled in every round and reached about {f(mean(VM, 'web_throughput', 50), 0)} and {f(mean(VM, 'web_throughput', 100), 0)}, while Docker stayed at about {f(mean(DK, 'web_throughput', 50), 0)} and {f(mean(DK, 'web_throughput', 100), 0)}.",
    "**Meaning:** these VM results include a VirtualBox problem on this PC (section 8). They do not show that virtual machines are always slower.")

h("2. Test setup")
table("The PC", ["Item", "Value"], [
    ["Processor", f"{find(r'^Name\s+: (Intel.+)$', host)}, {find(r'^NumberOfCores\s+: (\d+)', host)} cores, {find(r'^NumberOfLogicalProcessors\s+: (\d+)', host)} threads"],
    ["Memory", f"{len(ram)} x {ram[0] // 2**30} GiB, {int(find(r'^CsTotalPhysicalMemory\s+: (\d+)', host)) / 2**30:.1f} GiB visible to Windows"],
    ["Disks", "; ".join(f"{int(size) / 1e9:.0f} GB {kind} ({model}, {bus})" for model, kind, bus, size in disks) + ". The VM disk and the Docker data are on the SSD (drive C:)"],
    ["Mainboard", f"{find(r'^Manufacturer\s+: (.+)$', host)} {find(r'^Model\s+: (.+)$', host)}"],
    ["Power plan", find(r"\((\w+)\)", text(RUN / "power-plan.txt"))]], [22, 78])
table("Software", ["Software", "Version"], [
    ["Windows", find(r"^(Microsoft Windows 11 .+)$", sec)],
    ["WSL 2", f"{find(r'^WSL version: (.+)$', wsl)}, kernel {find(r'^Kernel version: (.+)$', wsl)}"],
    ["Docker", f"Docker Desktop {find(r'Docker Desktop (\S+)', dver)}, Engine {find(r'Engine (\d\S*?),', sec)}"],
    ["VirtualBox", find(r"^(\d+\.\d+\.\d+r\d+)", vbox)],
    ["Linux in both", f"{ubuntu[0]}; kernel {kernel_vm} in the VM, {kernel_dk} for the container"],
    ["Web server in both", f"Nginx {nginx}"], ["CPU test in both", f"Sysbench {sysb}"],
    ["Web test client", f"ApacheBench {find(r'Version ([\d.]+)', text(RUN / 'ab-version.txt'))} on Windows, the same program for both"]], [22, 78])
c = hc["HostConfig"]
ports = {k: re.search(rf'"{k},tcp,([\d.]+),(\d+),,(\d+)"', vinfo).groups() for k in ("web", "ssh")}
bind = c["PortBindings"]["80/tcp"][0]
table("Settings of the VM and the container", ["Setting", "VM", "Container"], [
    ["Name", find(r'^name="(.+)"', vinfo), hc["Name"].strip("/")],
    ["CPU", f"{find(r'^cpus=(\d+)', vinfo)} virtual CPUs", f"limit of {c['NanoCpus'] / 1e9:g} CPUs"],
    ["Memory", f"{find(r'^memory=(\d+)', vinfo)} MiB, swap off", f"limit of {c['Memory'] // 2**20} MiB, no extra swap"],
    ["Web address", f"{ports['web'][0]}:{ports['web'][1]}", f"{bind['HostIp']}:{bind['HostPort']}"],
    ["Network", f"{find(r'^nic1=\"(.+)\"', vinfo).upper()} with port forwarding", f"Docker {c['NetworkMode']} network with a published port"],
    ["Disk or image", f"dynamic VDI file, up to {vdi_gib} GiB", hc["Config"]["Image"]],
    ["Sharing with Windows", f"shared clipboard {find(r'^clipboard=\"(.+)\"', vinfo)}, no shared folders", "no mounts" if not hc["Mounts"] else "mounts"]], [22, 39, 39])
p("WSL 2 and the Windows security feature Memory Integrity stayed on during the test. Running VirtualBox next to WSL 2 is part of the experiment.")

h("3. Method")
order = [" then ".join(NAME[r["environment"]] for r in trials if r["run"] == str(n) and r["result"] == "valid") for n in range(1, 6)]
bullets(
    f"**Time:** {run_date:%H:%M} to {ended:%H:%M}, {minutes} minutes. The run was started automatically, so that nobody had to use the PC.",
    "**Order of the 5 rounds:** " + "; ".join(f"round {i} {o}" for i, o in enumerate(order, 1)) + ".",
    "**One at a time:** the other environment was fully off. Docker Desktop itself stayed on during the whole run.",
    f"**One round for one environment:** start, wait {lim['settle_s']} s, measure memory and disk, CPU test, web tests, clean stop.",
    f"**Failed start:** no correct web page within {lim['start_timeout_s']} s. The start is counted, the environment is stopped and started again.",
    f"**Valid round:** the clock of the VM or container must agree with Windows within {lim['drift_pct']:g}% during the CPU test. The largest difference was {drift:.3f}%. Slow runs are kept.")
table("What was measured and how", ["Metric", "How it was measured"], [
    ["Startup time", f"From the start command until Windows gets the correct page (HTTP 200 and matching SHA-256). Checked every {method['polling_s']} s."],
    ["Windows free-memory change", f"Free memory of Windows before the start minus free memory after {lim['settle_s']} s idle. Middle value of 5 samples each time."],
    ["Disk use", "VM: length of the VDI file. Docker: image size plus the writable layer. These are two different methods."],
    ["CPU speed", f"Sysbench inside the VM or container: {sb['threads']} threads, prime limit {sb['cpu-max-prime']}, {sb['time']} s. Events per second."],
    ["Web speed", f"ApacheBench on Windows: {method['requests']} requests with {and_(method['concurrency'])} clients, a new connection for each request."],
    ["Mean and p95 latency", "From the same ApacheBench runs. p95 means that 95% of the requests were at least this fast."]], [25, 75])
p(f"All {len(raw)} values were calculated again from the raw logs with a second program, and all of them matched. All {len(ab_logs)} measured web runs finished: "
  f"{ab_total:,} requests, {ab_failed} failed.")


def pairs(make):
    out = []
    for m in METRICS:
        for env in (VM, DK):
            out.append([f"{m[0]} ({m[1]})" if env == VM else "", NAME[env], *make(m, env)])
    return out


h("4. Main results", new_page=True)
p(f"Each line is calculated from {rounds} rounds. SD is the sample standard deviation (n \u2212 1). Lower is better for time, memory, disk and latency. Higher is better for CPU and web speed.")
table("Mean, sample SD, minimum and maximum", ["Metric", "", "Mean", "Sample SD", "Min", "Max"],
      pairs(lambda m, e: [f(v, m[6]) for v in stats(series(m, e))]), [36, 10, 14, 13, 13, 14], 2, True, True)
p(f"The VM CPU mean of {f(st.mean(vm_cpu), 2)} is a mix of two groups and describes neither of them (Figure 4). "
  f"The Docker memory SD is larger than its mean, so this method cannot measure the memory of the container well.")

h("5. All 5 values", new_page=True)
star = lambda m, e, r: "*" if e == VM and (("cpu", r, "") in STALL and m[2] == "cpu_throughput" or ("web", r, str(m[4])) in STALL) else ""
p(f"A star (*) marks a stalled run. It stays in all calculations. A CPU run is marked when the two threads did very different amounts of work. "
  f"A web run is marked when p95 is {stall_ms} ms or more. These two limits were chosen after the run, only to label the data. "
  f"{len(STALL)} runs are marked, all in the VM: {len(cpu_stall)} CPU runs and {len(web_stall)} web runs (each web run gives three values).")
table("Values of rounds 1 to 5", ["Metric", "", *(f"Round {i}" for i in range(1, 6))],
      pairs(lambda m, e: [f(v, m[5]) + star(m, e, r) for r, v in enumerate(series(m, e), 1)]), [34, 9, 12, 12, 12, 12, 12], 2, True, True)

h("6. Graphs", new_page=True)
p("The error lines show \u00b11 sample SD. Where the VM and Docker are very far apart, the axis is logarithmic: each step is 10 times the step before. The axis title says so.")
for path, cap in G:
    figure(cap, 14.6, path)

h("7. VM reliability")
good_s = [float(r["seconds"]) for r in S[VM] if r["result"] == "success"]
table("Start attempts in the official run", ["", "VM", "Docker"], [
    ["Start attempts", str(n_vm), str(n_dk)], ["Successful", str(n_vm - FAIL[VM]), str(n_dk - FAIL[DK])],
    ["Failed", str(FAIL[VM]), str(FAIL[DK])], ["Failure rate", f"{rate:.1f}%", f"{100 * FAIL[DK] / n_dk:.1f}%"],
    ["Forced off after a failed start", str(sum(r["environment"] == VM for r in forced)), str(sum(r["environment"] == DK for r in forced))]], [44, 28, 28])
table("Every start, in order", ["Round", "VM starts", "Docker starts"], [
    [str(n)] + [", ".join(f"no. {r['attempt']} " + (f"good ({float(r['seconds']):.2f} s)" if r["result"] == "success" else "**failed**") for r in S[e] if r["run"] == str(n)) for e in (VM, DK)]
    for n in range(1, 6)], [10, 62, 28])
fail_no = [int(r["attempt"]) for r in S[VM] if r["result"] == "failure"]
bullets(
    f"All {FAIL[VM]} failed VM starts stopped at the same place, \u201cLoading essential drivers\u201d. A picture of the VM screen was saved each time (Figure 12 shows one).",
    f"The failures came in two groups: starts {fail_no[0]} to {fail_no[3]} in round 3 and starts {fail_no[4]} to {fail_no[-1]} in round 4.",
    f"A good VM start took {min(good_s):.2f} to {max(good_s):.2f} s. A failed one costs more than {lim['start_timeout_s']} s, so the mean startup time alone makes the VM look better than it was.",
    f"The number of starts is small. The rate of {rate:.1f}% describes this run and is not a general failure rate of VirtualBox.")
assert fail_no == [3, 4, 5, 6, 8, 9, 10]

h("8. The VirtualBox problem")
p("Most numbers in this section come from tests done before the official run, to understand the problem. They are not part of the results above.")
h("What happens", 2)
p(f"WSL 2 and Memory Integrity need the Windows hypervisor. While it is active, VirtualBox cannot use the processor\u2019s virtualization directly and runs on top of the Windows hypervisor. The VirtualBox log says: \u201c{nem}\u201d. In this mode we saw two problems:")
bullets(
    f"**Timer stall.** When a program keeps the VM busy, the timers of the VM mostly stop and other work has to wait. A small task that should wake up every {watch_s} s was blocked for {min(pauses):.1f} to {max(pauses):.1f} s during {sb['time']} s CPU tests. "
    f"In a simple busy-loop test the longest pause was {vm_gap} s in the VM and {wsl_gap} s in WSL on the same PC. It is also the likely reason why the VM gets stuck during boot, at \u201cLoading essential drivers\u201d.",
    "**Boot freeze.** Twice the VM froze for good near the end of the boot and did not react to anything. This happened only in tests with a changed setup, not in the official run.")
h("Fixes that were tried", 2)
table("Every setting that was tested before the official run", ["Setting", "Boots", "Good", "Hung or frozen", "Longest pause under load", "Result"],
      [[x.replace("problem 1", "stuck at drivers").replace("problem 2", "boot freeze").replace("FAIL", "failed") for x in row] for row in fixes], [34, 8, 8, 18, 19, 13], small=True)
p(f"\u201cStuck at drivers\u201d is the boot screen \u201cLoading essential drivers\u201d. \u201cNot reached\u201d means that the test stopped before the CPU load. The timer kicker is our own small script that wakes the VM about every {kick_ms} ms from Windows. "
  "The numbers of boots are small, so the table does not rank the settings. No setting passed, so the official run used the normal settings.")
h("What is proven and what is only likely", 2)
table("How sure we are", ["Level", "Statement"], [
    ["Measured", "VirtualBox ran on the Windows hypervisor, as the log says."],
    ["", f"Under CPU load, a small task in the VM was blocked for up to {max(pauses):.1f} s. In the simple busy-loop test the longest pause was {vm_gap} s in the VM and {wsl_gap} s in WSL."],
    ["", f"{FAIL[VM]} of {n_vm} VM starts failed in the official run. The CPU test stalled in {len(cpu_stall)} of 5 rounds and the web test in {len(web_stall)} of {len(web_stall)} runs with 50 and 100 clients."],
    ["", f"With 50 and 100 clients the middle request took {min(med_slow)} to {max(med_slow)} ms, with 10 clients {min(med_10)} to {max(med_10)} ms."],
    ["Likely, not proven", f"The timer stall is the open VirtualBox issue {issue.rsplit('/', 1)[1]} ({issue}). It fits well, and one stuck boot continued {rescue} s after the kicker was started. There was no corrected VirtualBox version to prove it."],
    ["", "The boots that got stuck, the slow web runs and the uneven CPU threads come from this stall. This was not tested separately."],
    ["Unknown", "The cause of the boot freeze."]], [20, 80], merge=True)

h("9. Security configuration")
# every value is read from security-config.txt; a changed or missing line stops the script
sec_dk, sec_vm = sec.split("2. DOCKER ENGINE AND CONTAINER")[1].split("3. VIRTUALBOX VM (")
insp = find(r"^(Privileged=.+)$", sec_dk)
opt = lambda k: find(rf"(?:^| ){k}=(\S*)", insp)
caps = {k: find(r"^CapEff:\s+(\w+)$", x) for k, x in (("vm", sec_vm), ("dk", sec_dk))}
ncap = {k: bin(int(v, 16)).count("1") for k, v in caps.items()}
ns = {k: dict(re.findall(r" (\w+) -> \w+:\[(\d+)\]", x)) for k, x in (("vm", sec_vm), ("dk", sec_dk))}
worker = lambda x: (find(r"^\s*(\d+) root nginx$", x), find(r"^\s*(\d+) www-data nginx$", x))
assert [find(r"^Seccomp:\s+(\d)$", x) for x in (sec_vm, sec_dk)] == ["0", "2"] and "name=seccomp,profile=builtin" in sec_dk
assert [find(r"apparmor/parameters/enabled\"\n(\w)$", x) for x in (sec_vm, sec_dk)] == ["Y", "N"] and opt("AppArmor") == ""
assert find(r"/proc/1/attr/current\"\n(\w+)", sec_vm) == "unconfined"
assert (opt("Privileged"), opt("CapAdd"), opt("CapDrop"), opt("UsernsMode"), opt("Mounts"), opt("ReadonlyRootfs")) == ("false", "null", "null", '""', "[]", "false")
assert worker(sec_vm) == worker(sec_dk) == ("1", "2") and "uid=0(root)" in sec_dk and "uid=1000(ubuntu)" in sec_vm
assert set(ns["vm"]) == set(ns["dk"]) and ns["dk"]["user"] == ns["vm"]["user"]      # the fixed number of a kernel's first user namespace
assert "SharedFolder" not in sec_vm and 'draganddrop="disabled"' in sec_vm and 'usb="off"' in sec_vm and 'clipboard="disabled"' in sec_vm
fwd = {k: re.search(rf'"{k},tcp,([\d.]+),(\d+),,(\d+)"', sec_vm).groups() for k in ("web", "ssh")}
pub = json.loads(opt("Ports"))["80/tcp"][0]
p(f"These settings were read on {datetime.fromisoformat(find(r'inspection, (\S+)', sec)):%d %B %Y at %H:%M}, after the official run. Nothing was changed for it and no attack was tried. "
  "**This is a comparison of the configuration. It is not proof of which one is safer.**", keep=True)
table("Security configuration of the VM and the container", ["Item", "VM", "Container"], [
    ["Kernel", f"its own kernel, {find(r'uname -r\"\n(\S+)$', sec_vm)}", f"the WSL 2 kernel, {find(r'exec \S+ sh -c \"uname -r\"\n(\S+)$', sec_dk)}, shared with Docker Desktop"],
    ["AppArmor", "enabled in the kernel; process 1 is unconfined", "not enabled in the WSL 2 kernel, no profile"],
    ["Seccomp", "no filter on process 1", "filter on process 1, Docker\u2019s built-in profile"],
    ["Capabilities of process 1", f"{ncap['vm']} ({caps['vm']}), inside the VM", f"{ncap['dk']} ({caps['dk']}), none added or dropped by us"],
    ["Namespaces", "the normal ones of its own kernel", "its own cgroup, IPC, mount, network, PID, time and UTS namespaces; no separate user namespace"],
    ["User", "login as ubuntu (uid 1000), sudo asks for a password; Nginx master root, 2 workers www-data", "default user root (uid 0); Nginx master root, 2 workers www-data"],
    ["Privileged mode", "does not apply, this is a Docker setting", "off"],
    ["Mounts and sharing", "no shared folders; clipboard, drag-and-drop and USB off", "no mounts; its own file system is writable"],
    ["Network", f"{find(r'^nic1=\"(.+)\"', sec_vm).upper()}; {fwd['web'][0]}:{fwd['web'][1]} to port {fwd['web'][2]} and {fwd['ssh'][0]}:{fwd['ssh'][1]} to port {fwd['ssh'][2]} (SSH)",
     f"Docker {opt('NetworkMode')}; {pub['HostIp']}:{pub['HostPort']} to port 80"]], [20, 40, 40])
p(f"Process 1 is {find(r'/proc/1/comm\"\n(\w+)', sec_vm)} in the VM and {find(r'/proc/1/comm\"\n(\w+)', sec_dk)} in the container, so these lines do not compare the same program. "
  "Both web addresses are open only on this PC (127.0.0.1).")

h("10. Limitations")
bullets(
    "**One PC, one setup.** The results describe this PC with these versions. Another PC, another VirtualBox version or a PC without WSL 2 can behave differently. This is not proof that VMs are always slower or less reliable.",
    f"**Stalled runs are included.** {len(STALL)} VM runs stalled and none was removed. The VM means therefore show VirtualBox with this problem. In the {len(cpu_ok)} CPU rounds without a stall the VM was slightly faster than Docker ({f(st.mean(ok_cpu), 2)} and {f(st.mean(dk_cpu), 2)} events/s).",
    f"**Memory.** The method looks at the whole of Windows, so other programs change it. One Docker value is negative ({f(min(values(DK, 'idle_memory_host_delta')), 1)} MiB). WSL 2 already runs before the container starts, so its own memory is not counted for Docker, while the VM brings its whole system.",
    "**Disk.** The VDI file holds a full Ubuntu system and grows with use. The Docker value is the image size that Docker reports plus the writable layer, not the size of the WSL disk file. The two numbers answer different questions.",
    f"**Image.** The first proposal named nginx:alpine. We used an Ubuntu image ({hc['Config']['Image']}) with the same Nginx and Sysbench packages as the VM and the Linux study. The results are not valid for nginx:alpine.",
    "**Background programs.** Browsers, VS Code, Claude, Notion and Slack were closed. WhatsApp, Copilot, WPS Office helpers, NeatDM and Phone Link stayed open in the background. No Windows Update or Defender scan was recorded during the run, but a few small Windows tasks ran.",
    "**Five rounds.** This is a small number. We did no test for statistical significance.")
old = {}
for d in sorted((ROOT / "results/windows").glob("*-2026*")):
    if d.name != RUN_ID:
        done = sum(r["result"] == "valid" for r in rows(d / "trials.csv")) if (d / "trials.csv").exists() else 0
        old[d.name] = done
why = {
    "check-20261231-123247": "Test of the script. Not a measurement.",
    "pilot-20261231-124014": "Pilot. Planned from the start to stay out of the data.",
    "pilot-20261231-131719": "Second pilot with the final settings. Also planned to stay out.",
    "windows-20261231-134153": "Programs were open, Windows installed updates, another check ran at the same time, and it was stopped in round 3.",
    "windows-20261231-135157": "The script refused to start because the VM was still on. Nothing was measured.",
    "check-20261231-145309": "Test of the script after the Windows update. Not a measurement.",
    "windows-20261231-150912": "Programs were open. Stopped during the first VM start. No results.",
    "windows-20261231-154401": "Programs were open and other work disturbed the start. Stopped in round 1.",
}
assert set(old) == set(why), set(old) ^ set(why)
table("Earlier runs that are not used", ["Run", "Finished parts", "Why it is not used"],
      [[k, str(old[k]), why[k]] for k in sorted(old, key=lambda k: k.split("-", 1)[1])], [30, 13, 57], small=True)
p(f"One finished part is one full measurement of the VM or of Docker; the official run has {len(trials)}. All files of the earlier runs are kept. "
  "The run at 13:41 was excluded because of the disturbances, but some of its values had already appeared on the screen when this was decided.")

h("11. Screenshots", new_page=True)
p("Real screenshots from this PC. They are only made smaller to fit the page. Figures 8 to 10 were taken shortly before the official run. Figures 11 to 14 show the official run.")
figure(f"Settings: VirtualBox Manager with the running VM, {find(r'^memory=(\d+)', vinfo)} MB and {find(r'^cpus=(\d+)', vinfo)} processors.", 10.6, SHOTS / "03a-virtualbox-manager.png")
figure(f"Settings: Docker Desktop with the running container and its {c['Memory'] // 2**30} GB memory limit.", 15, SHOTS / "02b-docker-container-stats.png")
figure("The same web page from the container (port 8080, left) and from the VM (port 8081, right).", 8.2, SHOTS / "04a-web-page-docker-8080.png", SHOTS / "04b-web-page-vm-8081.png")
figure("Official run: the CPU results of all rounds. In the stalled VM rounds the second number of \u201cevents (avg/stddev)\u201d is very large, so the two threads did uneven work.", 13.6, SHOTS / "06c-official-sysbench-all-rounds.png")
figure("Official run: the screen of the VM at failed start 3, stuck at \u201cLoading essential drivers\u201d.", 10.5, SHOTS / "07d-official-vm-failed-start-3.png")
assert count["Figure"] == 12
figure(f"Official run: ApacheBench with 50 clients, VM, round 2. No request failed, but half of them took {median_ms(VM, 50)[1]} ms or more.", 14.2, SHOTS / "06d-official-vm-ab-c50-round2.png")
figure("Official run: all start attempts and the failure rates.", 14.2, SHOTS / "07b-official-status-failed-starts.png")
assert count["Figure"] == 14

# ---------------------------------------------------------------- write the files

FONT = '<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri" w:eastAsia="Calibri"/>'


def style(sid, name, size, before, after, bold=False, color="", ppr="", kind=""):
    return (f'<w:style w:type="paragraph" w:styleId="{sid}"{kind}><w:name w:val="{name}"/><w:qFormat/><w:pPr>{ppr}<w:spacing w:before="{before}" w:after="{after}" w:line="{264 if sid in ("Normal", "Bullet") else 240}" w:lineRule="auto"/>'
            f'{"<w:ind w:left=%s w:hanging=%s/>" % (chr(34) + "360" + chr(34), chr(34) + "360" + chr(34)) if sid == "Bullet" else ""}'
            f'{"<w:jc w:val=%scenter%s/>" % (chr(34), chr(34)) if sid in ("Title", "Subtitle", "Picture") else ""}'
            f'{"<w:outlineLvl w:val=%s%s%s/>" % (chr(34), int(sid[-1]) - 1, chr(34)) if sid.startswith("Heading") else ""}</w:pPr>'
            f'<w:rPr>{FONT}{"<w:b/>" if bold else ""}{f"<w:color w:val={chr(34)}{color}{chr(34)}/>" if color else ""}<w:sz w:val="{size}"/></w:rPr></w:style>')


num = '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>'
styles = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles {NS}><w:docDefaults><w:rPrDefault><w:rPr>{FONT}<w:sz w:val="22"/><w:lang w:val="en-US"/></w:rPr></w:rPrDefault></w:docDefaults>'
          + style("Normal", "Normal", 22, 0, 120, kind=' w:default="1"') + style("Title", "Title", 40, 0, 80, True, "1F3A5F") + style("Subtitle", "Subtitle", 22, 0, 40)
          + style("Heading1", "heading 1", 30, 260, 120, True, "1F3A5F", "<w:keepNext/>") + style("Heading2", "heading 2", 24, 160, 80, True, "1F3A5F", "<w:keepNext/>")
          + style("Bullet", "List Bullet", 22, 0, 80, ppr=num) + style("Caption", "caption", 20, 100, 120, color="333333") + style("Cell", "Table Cell", 20, 30, 30)
          + style("CellSmall", "Table Cell Small", 19, 20, 20) + style("Picture", "Picture", 22, 80, 0) + style("Gap", "Gap", 10, 0, 60)
          + '<w:style w:type="table" w:styleId="Grid"><w:name w:val="Table Grid"/><w:tblPr><w:tblBorders>'
          + "".join(f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="9AA5B1"/>' for s in ("top", "left", "bottom", "right", "insideH", "insideV"))
          + '</w:tblBorders><w:tblCellMar><w:left w:w="90" w:type="dxa"/><w:right w:w="90" w:type="dxa"/></w:tblCellMar></w:tblPr></w:style></w:styles>')
numbering = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:numbering {NS}><w:abstractNum w:abstractNumId="0"><w:multiLevelType w:val="singleLevel"/><w:lvl w:ilvl="0"><w:start w:val="1"/>'
             '<w:numFmt w:val="bullet"/><w:lvlText w:val="\u2022"/><w:lvlJc w:val="left"/><w:pPr><w:ind w:left="360" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum><w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>')
field = lambda s: f'<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> {s} </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>1</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r>'
footer = f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:ftr {NS}><w:p><w:pPr><w:jc w:val="center"/></w:pPr>{runs(f"Official run {RUN_ID}   |   Page ")}{field("PAGE")}{runs(" of ")}{field("NUMPAGES")}</w:p></w:ftr>'
document = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {NS}><w:body>{"".join(body)}<w:sectPr><w:footerReference w:type="default" r:id="ftr"/><w:pgSz w:w="11906" w:h="16838"/>'
            '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="567" w:footer="567" w:gutter="0"/></w:sectPr></w:body></w:document>')
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006"
rels = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="{PKG}/relationships"><Relationship Id="sty" Type="{REL}/styles" Target="styles.xml"/>'
        f'<Relationship Id="num" Type="{REL}/numbering" Target="numbering.xml"/><Relationship Id="ftr" Type="{REL}/footer" Target="footer1.xml"/>'
        + "".join(f'<Relationship Id="img{i}" Type="{REL}/image" Target="media/{i:02d}-{m.name}"/>' for i, m in enumerate(media, 1)) + "</Relationships>")
WML = "application/vnd.openxmlformats-officedocument.wordprocessingml"
types = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="{PKG}/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
         f'<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/><Override PartName="/word/document.xml" ContentType="{WML}.document.main+xml"/>'
         f'<Override PartName="/word/styles.xml" ContentType="{WML}.styles+xml"/><Override PartName="/word/numbering.xml" ContentType="{WML}.numbering+xml"/><Override PartName="/word/footer1.xml" ContentType="{WML}.footer+xml"/>'
         '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/></Types>')
top = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="{PKG}/relationships"><Relationship Id="doc" Type="{REL}/officeDocument" Target="word/document.xml"/>'
       f'<Relationship Id="core" Type="{PKG}/relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>')
core = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><cp:coreProperties xmlns:cp="{PKG}/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f'<dc:title>Windows Results: VirtualBox VM and Docker Desktop</dc:title><dc:creator>{escape(", ".join(n for n, _ in team))}</dc:creator></cp:coreProperties>')
with zipfile.ZipFile(DOCX, "w", zipfile.ZIP_DEFLATED) as z:
    for name, data in (("[Content_Types].xml", types), ("_rels/.rels", top), ("docProps/core.xml", core), ("word/document.xml", document), ("word/styles.xml", styles),
                       ("word/numbering.xml", numbering), ("word/footer1.xml", footer), ("word/_rels/document.xml.rels", rels)):
        z.writestr(name, data)
    for i, m in enumerate(media, 1):
        z.write(m, f"word/media/{i:02d}-{m.name}")

# WPS opens the finished DOCX read-only and exports it, so both files have the same content. It is not closed if the user has documents open in it.
ps = ("$w = New-Object -ComObject KWPS.Application; $mine = $w.Documents.Count -eq 0; try { $d = $w.Documents.Open($env:IN_DOCX, $false, $true); $d.ExportAsFixedFormat($env:OUT_PDF, 17); "
      "\"pages: $($d.ComputeStatistics(2))\"; $d.Close(0) } finally { if ($mine) { $w.Quit() } }")
PDF.unlink(missing_ok=True)
r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=180, env=dict(os.environ, IN_DOCX=str(DOCX), OUT_PDF=str(PDF)))
print(r.stdout.strip(), r.stderr.strip()[:500])
assert PDF.exists(), "PDF was not created"
print(f"{DOCX} {DOCX.stat().st_size} bytes\n{PDF} {PDF.stat().st_size} bytes\n{len(G)} graphs in {GRAPHS}")
