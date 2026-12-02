"""reports/bad_refs.tsv: editions with a citeStructure whose div/p @n is empty or not \\w+ (breaks Dapytains refs)."""
import re, sys, glob
from lxml import etree
NS = {"t": "http://www.tei-c.org/ns/1.0"}
out = ["file\tbad_count\texamples"]
for f in sorted(glob.glob("data/*/*/*lat1.xml")):
    t = etree.parse(f)
    if not t.xpath("//t:citeStructure", namespaces=NS):
        continue
    bad = [(e.get("n") or "") for e in t.xpath("//t:body//*[self::t:div or self::t:p][@n]", namespaces=NS)[1:]]
    bad = [n for n in bad if not re.fullmatch(r"\w+", n)]
    if bad:
        out.append("%s\t%d\t%s" % (f, len(bad), "; ".join(repr(b) for b in list(dict.fromkeys(bad))[:4])))
open("reports/bad_refs.tsv", "w").write("\n".join(out) + "\n")
print(len(out) - 1, "editions with bad n values")
