"""Append new sources to urns.csv, reusing the textgroup of an author already present.
Usage: python -I scripts/match_urns.py   (idempotent)"""
import csv, re, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(.*?\)", "", s)
    s = re.sub(r"[^a-z ]", "", s)
    return " ".join(sorted(t for t in s.split() if t != "ps"))


rows = list(csv.reader(open(ROOT / "urns.csv"), delimiter="\t"))
header, body = rows[0], [r for r in rows[1:] if r]
known = {r[5] for r in body}
by_author = {}
for r in body:
    by_author.setdefault(norm(r[6]), []).append(r)

out, report = [], []
for r in list(csv.reader(open(ROOT / "sources.csv"), delimiter="\t"))[1:]:
    f, author, title = r[0], r[1], r[2]
    if f in known:
        continue
    key = norm(author)
    tg = wk = ""
    anon = key.startswith("anonym")
    if anon:
        tg = wk = Path(f).stem
    if not anon:
        tg = wk = ""
    if not anon and key in by_author:
        tg = by_author[key][0][0]
        used = {x[1] for x in body + out if x[0] == tg}
        n = 1
        while "%s%03d" % (re.sub(r"\d+$", "", sorted(used)[0]) if used else "phi", n) in used:
            n += 1
        prefix = re.sub(r"\d+$", "", sorted(used)[0]) if used else "phi"
        wk = "%s%03d" % (prefix, n)
        report.append((f, author, title, tg, wk))
    row = [tg, wk, "", "", "", f, author, title, "provisional: anonymous, dlt id (like dlt000386)" if anon else ("auto: author matched in urns.csv" if tg else "")]
    out.append(row)
    if tg and not anon:
        by_author.setdefault(key, []).append(row)

with open(ROOT / "urns.csv", "a") as fh:
    for row in out:
        fh.write("\t".join(row) + "\n")
print(len(out), "rows appended;", len(report), "matched to an existing author;", len(out) - len(report), "unresolved")
