"""Make the default citeStructure reflect the real nesting (book > chapter, play > act > scene, ...).
The old single-level `body/div/div` cRefPattern-derived tree skipped the top level, so chapter numbers repeated
under every book. Where the top-level divs have no @n they are numbered 1..N (same rule as for other unnumbered levels).
Idempotent. Log: reports/fix_levels.tsv."""
import glob, re, sys
from lxml import etree

NS = {"t": "http://www.tei-c.org/ns/1.0"}
OLD = re.compile(r'<citeStructure match="/TEI/text/body/div/div" use="@n" unit="[^"]*" ?/>')

# id: (units top->down, number the top-level divs lacking @n?, extra per-level match predicate)
CFG = {
 # A: book level missing
 "stoa0058.stoa001": (["book", "chapter"], False),
 "stoa0058.stoa004": (["book", "chapter"], False),
 "stoa0108a.stoa001": (["book", "chapter"], False),
 "stoa0109b.stoa001": (["book", "chapter"], False),
 "stoa0124.stoa002": (["book", "chapter"], False),
 "stoa0146b.stoa001": (["book", "chapter"], False),
 "stoa0196c.stoa003": (["chapter", "paragraph"], False),
 "stoa0210a.stoa001": (["book", "chapter"], False),
 "stoa0220.stoa001": (["book", "chapter"], False),
 "stoa0233a.stoa0001": (["book", "chapter"], False),
 "stoa0324.stoa001": (["book", "chapter"], False),
 "stoa0271.stoa002": (["book", "letter"], False),
 "stoa0271.stoa006-010": (["oration", "section"], False),
 "stoa0357b.stoa001": (["oration", "scholion"], False),
 # B: top level has no @n: number it
 "stoa0329d.stoa001": (["goblet", "column"], True),
 "stoa0151a.stoa001": (["section", "chapter"], True),
 "stoa0159.stoa001": (["recension", "chapter"], True),
 "stoa0357b.stoa002": (["oration", "scholion"], True),
 "stoa0119a.stoa001": (["play", "act", "scene"], True),
}


def nest(units, ind="      "):
    out = []
    for k, u in enumerate(units):
        m = "/TEI/text/body/div" if k == 0 else "./div"
        d = "" if k == 0 else ' delim="."'
        out.append('%s%s<citeStructure match="%s" use="@n" unit="%s"%s%s>' % (ind, "  " * k, m, u, d, "/" if k == len(units) - 1 else ""))
    for k in range(len(units) - 2, -1, -1):
        out.append("%s%s</citeStructure>" % (ind, "  " * k))
    return "\n".join(out)


log = []
for i, (units, number) in CFG.items():
    f = glob.glob("data/*/*/%s.digilibLT-lat1.xml" % i)[0]
    txt = open(f, encoding="utf-8").read()
    if not OLD.search(txt):
        print("skip (already done)", i)
        continue
    if number:
        t = etree.parse(f)
        lines = txt.split("\n")
        k = 0
        for d in t.xpath("/t:TEI/t:text/t:body/t:div", namespaces=NS):
            k += 1
            if d.get("n") is None:
                ln = d.sourceline - 1
                lines[ln] = re.sub(r"<div\b([^>]*?)(/?)>", lambda m: '<div%s n="%d"%s>' % (m.group(1), k, m.group(2)), lines[ln], 1)
        txt = "\n".join(lines)
    txt = OLD.sub(lambda m: nest(units).lstrip(), txt, 1)
    open(f, "w", encoding="utf-8").write(txt)
    log.append("%s\t%s\t%s" % (i, ">".join(units), "numbered" if number else ""))
open("reports/fix_levels.tsv", "a").write("\n".join(log) + ("\n" if log else ""))
print(len(log), "files")
