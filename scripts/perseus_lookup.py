"""Look up unresolved urns.csv authors in Perseus catalog_data MADS records.
Usage: python -I scripts/perseus_lookup.py <catalog_data_dir>
Writes reports/perseus_candidates.tsv (author, candidates: ids, viaf, names). No automatic assignment."""
import csv, re, sys, unicodedata
from pathlib import Path
from lxml import etree

ROOT = Path(__file__).resolve().parent.parent
NS = {"m": "http://www.loc.gov/mads/v2"}


def toks(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(.*?\)", " ", s)
    return {t for t in re.findall(r"[a-z]{3,}", s) if t not in ("pseudo",)}


idx = []
for f in Path(sys.argv[1], "mads/PrimaryAuthors").rglob("*.mads.xml"):
    try:
        x = etree.parse(str(f))
    except Exception:
        continue
    names = [" ".join(n.itertext()).strip() for n in x.xpath("//m:namePart[not(@type)]", namespaces=NS)]
    ids = {"%s:%s" % (i.get("type"), (i.text or "").strip()) for i in x.xpath("//m:identifier", namespaces=NS)}
    ids = sorted(i for i in ids if re.match(r"(phi|stoa|tlg)", i.split(":")[0]) or "author" in i.split(":")[0])
    viaf = [a.get("valueURI") for a in x.xpath("//m:name[@authority='viaf']", namespaces=NS)]
    idx.append((set().union(*(toks(n) for n in names)) if names else set(), names[:1], ids, viaf, f.name))

rows = list(csv.reader(open(ROOT / "urns.csv"), delimiter="\t"))[1:]
authors = sorted({r[6] for r in rows if r and r[0] == ""})
with open(ROOT / "reports" / "perseus_candidates.tsv", "w") as out:
    out.write("author\tcandidate\tids\tviaf\tfile\n")
    for a in authors:
        t = toks(a)
        main = [x for x in t if len(x) > 4] or list(t)
        hits = [e for e in idx if main and all(m in e[0] for m in main[:1]) and len(t & e[0]) >= min(2, len(t))]
        if not hits:
            out.write("%s\t\t\t\t\n" % a)
        for h in hits[:6]:
            out.write("%s\t%s\t%s\t%s\t%s\n" % (a, h[1][0] if h[1] else "", ",".join(h[2]), ",".join(v or "" for v in h[3]), h[4]))
print(len(authors), "authors looked up")
