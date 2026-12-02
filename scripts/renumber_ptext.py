"""Where a parent holds several <div n="ptext"> siblings (all with the same citation value), turn them into
<div type="part" n="1">, n="2" ... Numbers start after the highest numeric n already used by a sibling, so they never
clash. Edits data/ in place, line by line (no reformatting). general.xsl applies the same rule to new files. Idempotent."""
import glob, re
from lxml import etree
NS = {"t": "http://www.tei-c.org/ns/1.0"}
TAG = re.compile(r"<div\b[^>]*>")
log = ["file\tparent\tparts\tfirst_n"]
for f in sorted(glob.glob("data/*/*/*lat[0-9].xml")):
    t = etree.parse(f)
    edits = {}
    for par in t.xpath("//t:text//*[count(t:div[@n='ptext']) > 1]", namespaces=NS):
        kids = par.xpath("t:div", namespaces=NS)
        nums = [int(k.get("n")) for k in kids if (k.get("n") or "").isdigit()]
        n0 = max(nums) if nums else 0
        for i, k in enumerate([k for k in kids if k.get("n") == "ptext"], 1):
            edits[k.sourceline] = n0 + i
        log.append("%s\t%s\t%d\t%d" % (f, par.get("n") or etree.QName(par).localname, len([k for k in kids if k.get("n") == "ptext"]), n0 + 1))
    if not edits:
        continue
    lines = open(f, encoding="utf-8").read().split("\n")
    for ln, n in edits.items():
        m = TAG.search(lines[ln - 1])
        tag = m.group(0)
        new = re.sub(r'\sn="ptext"', ' n="%d"' % n, tag)
        new = re.sub(r'\stype="[^"]*"', ' type="part"', new) if re.search(r'\stype="', new) else new.replace("<div", '<div type="part"', 1)
        lines[ln - 1] = lines[ln - 1].replace(tag, new, 1)
    open(f, "w", encoding="utf-8").write("\n".join(lines))
if len(log) > 1:
    open("reports/renumbered_ptext.tsv", "a").write("\n".join(log[1:]) + "\n")
print(len(log) - 1, "parents renumbered")
