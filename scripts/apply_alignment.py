"""Apply reports/alignment_raw/align*.tsv (subagent VIAF/Biblissima results) to urns.csv and write
reports/missing_alignment.tsv. Only rows with an empty URN are touched. Idempotent."""
import csv, re
from glob import glob
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
al = {}
for f in sorted(glob(str(ROOT / "reports/alignment_raw/align*.tsv"))):
    for r in csv.DictReader(open(f), delimiter="\t"):
        al[r["author"]] = r

rows = list(csv.reader(open(ROOT / "urns.csv"), delimiter="\t"))
header, body = rows[0], [r for r in rows[1:] if r]


def norm_id(i):
    m = re.match(r"(phi|stoa|tlg)(\d+)([a-z]?)$", i.strip())
    if not m:
        return ""
    k, n, s = m.groups()
    return k + (n.zfill(4) if k in ("phi", "tlg") else n.zfill(4)) + s


def next_work(tg):
    used = [r[1] for r in body if r[0] == tg and r[1]]
    pre = re.sub(r"\d+$", "", used[0]) if used else re.match(r"[a-z]+", tg).group(0)
    n = 1
    while "%s%03d" % (pre, n) in used:
        n += 1
    return "%s%03d" % (pre, n)


prov = {}
report = []
for r in body:
    if r[0]:
        continue
    a = al.get(r[6])
    pid = norm_id(a["perseus_id"]) if a and a["confidence"] != "low" else ""
    if pid:
        r[0], r[1] = pid, next_work(pid)
        r[8] = "perseus id from alignment (%s)" % a["confidence"]
    else:
        stem = Path(r[5]).stem
        tg = prov.setdefault(r[6], stem)
        used = [x[1] for x in body if x[0] == tg and x[1]]
        r[0], r[1] = tg, "dlt%03d" % (len(used) + 1)
        r[8] = "provisional: no reliable Perseus id"

seen = set()
with open(ROOT / "reports/missing_alignment.tsv", "w") as o:
    o.write("author\tgroup URN\tmissing\tviaf\twikidata\tbiblissima\tconfidence\tnotes\n")
    for r in body:
        if r[6] in seen:
            continue
        a = al.get(r[6])
        if not a:
            continue
        seen.add(r[6])
        miss = []
        if r[8].startswith("provisional"):
            miss.append("URN")
        if not a["viaf"]:
            miss.append("VIAF")
        if not a["biblissima_id"]:
            miss.append("Biblissima")
        if miss or a["confidence"] != "high":
            o.write("\t".join([r[6], r[0], "+".join(miss) or "-", a["viaf"], a["wikidata_qid"], a["biblissima_id"], a["confidence"], a["notes"].replace("\t", " ")]) + "\n")

with open(ROOT / "urns.csv", "w") as fh:
    fh.write("\t".join(header) + "\n")
    for r in body:
        fh.write("\t".join(r) + "\n")
print(sum(1 for r in body if (r[8:9] or [""])[0].startswith("provisional: no")), "provisional,", sum(1 for r in body if (r[8:9] or [""])[0].startswith("perseus id")), "from perseus")
