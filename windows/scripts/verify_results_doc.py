"""Compare docs/Windows_Results.docx and .pdf with raw_results.csv, the start log and security-config.txt. Reads only.

    python windows/scripts/verify_results_doc.py

Nothing is imported from make_results_doc.py. The tables are read back out of the finished files.
"""
import csv
import re
import statistics as st
import sys
import zipfile
import zlib
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "results/windows/windows-20261231-160907"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
bad = []


def need(ok, text):
    print(("ok    " if ok else "FAIL  ") + text)
    if not ok:
        bad.append(text)


def number(s):
    return float(s.replace(",", "").replace("\u2212", "-").rstrip("*"))


def close(shown, exact):
    """The printed number must be the exact value rounded to its own number of decimals."""
    d = len(shown.rstrip("*").split(".")[1]) if "." in shown else 0
    return abs(number(shown) - exact) <= 0.5 * 10 ** -d + 1e-9


data = {}
with open(RUN / "raw_results.csv", encoding="utf-8", newline="") as f:
    for r in csv.DictReader(f):
        name = "disk" if r["metric"].startswith("disk") else r["metric"]
        data.setdefault((name, r["concurrency"], {"VirtualBox": "VM", "DockerDesktop": "Docker"}[r["environment"]]), {})[int(r["run"])] = float(r["value"])
LABEL = {"Startup": "startup_time", "Windows": "idle_memory_host_delta", "Disk": "disk", "CPU": "cpu_throughput", "Web": "web_throughput",
         "Mean": "web_mean_latency", "p95": "web_p95_latency"}


def key(label, env):
    m = re.search(r", (\d+) clients", label)
    return LABEL[label.split()[0]], m.group(1) if m else "", env


z = zipfile.ZipFile(ROOT / "docs/Windows_Results.docx")
for n in z.namelist():
    if n.endswith((".xml", ".rels")):
        ET.fromstring(z.read(n))
doc = ET.fromstring(z.read("word/document.xml"))
words = lambda e: "".join(x.text or "" for x in e.iter(W + "t"))
tables = [[[words(c) for c in row.findall(W + "tc")] for row in tb.findall(W + "tr")] for tb in doc.iter(W + "tbl")]
main = next(x for x in tables if x[0][2:] == ["Mean", "Sample SD", "Min", "Max"])
rounds = next(x for x in tables if x[0][2:] == [f"Round {i}" for i in range(1, 6)])
flags = set()
with open(ROOT / "windows/metadata/official-validation-20261231-160907/stall_flags.csv", encoding="utf-8", newline="") as f:
    flags = {(r["test"], int(r["run"]), r["concurrency"]) for r in csv.DictReader(f)}

checked, stars_ok = 0, True
for name, tb in (("mean, SD, min, max", main), ("5 values", rounds)):
    label, seen, wrong = "", set(), 0
    for row in tb[1:]:
        label = row[0] or label
        k = key(label, row[1])
        x = [data[k][i] for i in range(1, 6)]
        exact = [st.mean(x), st.stdev(x), min(x), max(x)] if tb is main else x
        wrong += sum(not close(s, e) for s, e in zip(row[2:], exact, strict=True))
        checked += len(exact)
        seen.add(k)
        if tb is rounds:
            for i, s in enumerate(row[2:], 1):
                kind = ("cpu", i, "") if k[0] == "cpu_throughput" else ("web", i, k[1])
                stars_ok &= s.endswith("*") == (k[2] == "VM" and k[0].startswith(("cpu", "web")) and kind in flags)
    need(wrong == 0 and seen == set(data), f"DOCX table '{name}': {len(tb) - 1} rows, every metric present, {wrong} wrong numbers")
need(stars_ok, "DOCX: the stars are exactly on the 13 flagged runs")
need(len(data) == 26 and sum(map(len, data.values())) == 130, "raw_results.csv has 26 groups and 130 values")
with open(RUN / "starts.csv", encoding="utf-8", newline="") as f:
    s = list(csv.DictReader(f))
count = lambda e, res=None: str(sum(r["environment"] == e and res in (None, r["result"]) for r in s))
rel = {r[0]: r[1:] for r in next(x for x in tables if x[1][0] == "Start attempts")}
need(rel["Start attempts"] == [count("VirtualBox"), count("DockerDesktop")] and rel["Failed"] == [count("VirtualBox", "failure"), count("DockerDesktop", "failure")],
     f"DOCX: starts {rel['Start attempts']} and failures {rel['Failed']} agree with starts.csv")

# the security table: the values must be in security-config.txt, in the part for that environment
sec = (ROOT / "windows/metadata/security-20261231/security-config.txt").read_text(encoding="utf-8")
part = dict(zip(("VM", "Container"), reversed(sec.split("2. DOCKER ENGINE AND CONTAINER")[1].split("3. VIRTUALBOX VM ("))))
st_tab = next(x for x in tables if x[0] == ["Item", "VM", "Container"])
need([r[0].split()[0] for r in st_tab[1:]] == ["Kernel", "AppArmor", "Seccomp", "Capabilities", "Namespaces", "User", "Privileged", "Mounts", "Network"], "DOCX: the security table has the 9 items")
for c, env in enumerate(("VM", "Container"), 1):
    row = {r[0].split()[0]: r[c] for r in st_tab[1:]}
    mask = re.search(r"\((\w{16})\)", row["Capabilities"]).group(1)
    ok = f"CapEff:\t{mask}" in part[env] and int(row["Capabilities"].split()[0]) == f"{int(mask, 16):b}".count("1")
    ok &= re.search(r"\d\.\d+\.\S+?(?=,|$)", row["Kernel"]).group(0) in part[env].splitlines()
    ok &= all(f"127.0.0.1,{x}," in part[env] or f'"HostIp":"127.0.0.1","HostPort":"{x}"' in part[env] for x in re.findall(r"127\.0\.0\.1:(\d+)", row["Network"]))
    need(ok, f"DOCX: kernel, capabilities and ports of the {env} agree with security-config.txt")

# embedded screenshots and graphs must be byte-identical to the originals
files = {p.read_bytes() for d in ("screenshots/windows", "graphs/windows") for p in (ROOT / d).glob("*.png")}
pics = [n for n in z.namelist() if n.startswith("word/media/")]
need(all(z.read(n) in files for n in pics), f"DOCX: all {len(pics)} pictures are unchanged copies of the files in screenshots/ and graphs/")

# ---- PDF: read the text with the fonts' own ToUnicode tables
pdf = (ROOT / "docs/Windows_Results.pdf").read_bytes()
objs = {}
for m in re.finditer(rb"(?<!\d)(\d+) 0 obj(.*?)endobj", pdf, re.S):
    objs[int(m.group(1))] = m.group(2)


def stream(o):
    m = re.search(rb"stream\r?\n(.*?)\r?\n?endstream", o, re.S)
    if not m:
        return b""
    return zlib.decompressobj().decompress(m.group(1)) if b"FlateDecode" in o.split(b"stream")[0] else m.group(1)


for o in list(objs.values()):
    if b"/ObjStm" in o:
        t = stream(o)
        first = int(re.search(rb"/First (\d+)", o).group(1))
        head = list(map(int, t[:first].split()))
        for i in range(0, len(head), 2):
            end = head[i + 3] if i + 3 < len(head) else len(t) - first
            objs.setdefault(head[i], t[first + head[i + 1]:first + end])


def cmap(o):
    out = {}
    t = stream(o).decode("latin-1")
    u = lambda h: bytes.fromhex(h).decode("utf-16-be", "replace")
    for block in re.findall(r"beginbfchar(.*?)endbfchar", t, re.S):
        for a, b in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", block):
            out[int(a, 16)] = u(b)
    for block in re.findall(r"beginbfrange(.*?)endbfrange", t, re.S):
        for a, b, c in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", block):
            for i in range(int(a, 16), int(b, 16) + 1):
                out[i] = chr(int(c, 16) + i - int(a, 16))
        for a, b, arr in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*\[(.*?)\]", block, re.S):
            for i, h in enumerate(re.findall(r"<([0-9A-Fa-f]+)>", arr)):
                out[int(a, 16) + i] = u(h)
    return out


def deref(b, name):
    m = re.search(rb"/" + name + rb"\s*(\d+) 0 R", b)
    return objs[int(m.group(1))] if m else b


text = ""
pages = [o for o in objs.values() if re.search(rb"/Type\s*/Page(?!s)", o)]
for o in pages:
    fonts = deref(deref(o, b"Resources"), b"Font")
    maps = {}
    for n, ref in re.findall(rb"/([^\s/<>\[\]]+)\s+(\d+) 0 R", fonts):
        fo = objs.get(int(ref), b"")
        tu = re.search(rb"/ToUnicode\s*(\d+) 0 R", fo)
        if tu:
            maps[n] = cmap(objs[int(tu.group(1))])
    c = re.search(rb"/Contents\s*(\[.*?\]|\d+ 0 R)", o, re.S).group(1)
    body = b"\n".join(stream(objs[int(x)]) for x in re.findall(rb"(\d+) 0 R", c))
    cur = {}
    for font, hexes, plain in re.findall(rb"/([^\s/]+)\s+[\d.]+\s+Tf|<([0-9A-Fa-f\s]+)>|\(((?:\\.|[^\\()])*)\)", body, re.S):
        if font:
            cur = maps.get(font, {})
        elif hexes:
            h = re.sub(rb"\s", b"", hexes).decode()
            text += "".join(cur.get(int(h[i:i + 4], 16), "") for i in range(0, len(h), 4))
        else:
            by = re.sub(rb"\\([\\()])", rb"\1", plain)
            text += "".join(cur.get(x, chr(x)) for x in by)
squash = lambda s: re.sub(r"\s", "", s)
ptext = squash(text)
missing = [row for tb in tables for row in tb for cell in row if cell and squash(cell) not in ptext]
rows_missing = [row for tb in (main, rounds) for row in tb[1:] if squash("".join(row[1:])) not in ptext]
paras = [squash(words(x)) for x in doc.iter(W + "p")]
lost = [x for x in paras if x and x not in ptext]
need(len(ptext) > 5000, f"PDF: text could be read ({len(pages)} pages, {len(ptext)} characters)")
need(not rows_missing, f"PDF: all {len(main) + len(rounds) - 2} rows of the two result tables are there with the same numbers in the same order")
need(not missing, "PDF: every cell of every DOCX table is there")
# WPS places list bullets and page breaks between lines, so a paragraph can be split by a footer
need(len(lost) <= 3, f"PDF: {len(paras) - len(lost)} of {len(paras)} DOCX paragraphs found as they are; not found in one piece: {[x[:50] for x in lost]}")
leak = re.compile(rb"rimon|@gmail|C:\\\\?Users", re.I)
need(not leak.search(pdf) and not any(leak.search(z.read(n)) for n in z.namelist() if n.endswith((".xml", ".rels"))) and not leak.search(text.encode()),
     "no Windows user name, email or user folder in the text or the file properties")
# whole words, from the DOCX: without spaces "mean and" would look like "nan"
left = re.findall(r"\{\{.*?\}\}|\b(?:None|nan|NaN|inf)\b", "\n".join(words(x) for x in doc.iter(W + "p")))
need(not left and "{{" not in ptext, f"no leftover placeholders {left}")
print(f"{checked} numbers in the two result tables checked against raw_results.csv")
print("ALL CHECKS PASSED" if not bad else f"{len(bad)} CHECKS FAILED")
sys.exit(bool(bad))
