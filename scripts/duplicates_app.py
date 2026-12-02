"""Build reports/app/{index.html,duplicates.json}: a viewer for duplicated citation values per edition."""
import csv, glob, json, re
from lxml import etree

NS = {"t": "http://www.tei-c.org/ns/1.0"}
T = "{http://www.tei-c.org/ns/1.0}"
titles, counts = {}, {}
for r in list(csv.reader(open("urns.csv"), delimiter="\t"))[1:]:
    if r and r[0] and r[1]:
        k = (r[0], r[1]); counts[k] = counts.get(k, 0) + 1
        titles["%s.%s.digilibLT-lat%d" % (r[0], r[1], counts[k])] = (r[7], r[6], r[5])
strip = lambda v: re.sub(r"\s+", "", v or "")
editions = []
for f in sorted(glob.glob("data/*/*/*lat[0-9].xml")):
    t = etree.parse(f)
    text = open(f, encoding="utf-8").read()
    body = t.xpath("//t:text/t:body", namespaces=NS)[0]
    has_page = "unit='page'" in text
    groups = {}
    for e in body.xpath(".//t:div[@n]|.//t:p[@n]|.//t:milestone[@unit='page'][@n]", namespaces=NS):
        name = etree.QName(e).localname
        if name == "milestone" and not has_page:
            continue
        parent = None if name == "milestone" else e.getparent()
        groups.setdefault((None if parent is None else t.getpath(parent), name, strip(e.get("n"))), []).append(e)
    out = []
    for (pid, name, v), es in groups.items():
        if len(es) < 2:
            continue
        par = es[0].getparent()
        path = [strip(a.get("n")) for a in reversed(list(par.iterancestors(T + "div"))) if a.get("n")] + ([strip(par.get("n"))] if etree.QName(par).localname == "div" and par.get("n") else [])
        occ = []
        for e in es:
            txt = " ".join("".join(e.itertext()).split())
            occ.append({"line": e.sourceline, "text": txt[:160], "len": len(txt), "tag": name})
        out.append({"value": v, "parent": ".".join(path), "kind": "page" if name == "milestone" else name, "count": len(es), "occ": occ})
    if out:
        ed = f.split("/")[-1][:-4]
        ti = titles.get(ed.replace(".xml", ""), ("", "", ""))
        editions.append({"file": f, "urn": "urn:cts:latinLit:" + ed, "title": ti[0], "author": ti[1], "source": ti[2],
                         "dups": sorted(out, key=lambda d: (d["parent"], d["value"])), "total": sum(d["count"] - 1 for d in out)})
editions.sort(key=lambda e: -e["total"])
json.dump(editions, open("reports/app/duplicates.json", "w"), ensure_ascii=False)
print(len(editions), "editions,", sum(e["total"] for e in editions), "extra duplicated elements")
