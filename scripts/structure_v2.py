"""citeStructure pass 2 (idempotent).

A. citation values are normalised in the data itself (scripts/normalize_n.py, general.xsl); `use="@n"` stays plain.
   The delimiter is switched if a (normalised) value contains it.
B. editions with no citation scheme and > MIN_WORDS words get a computed one:
     default tree  = the logical structure, unnumbered units numbered with use="position()"
                     (nested div levels, then paragraphs; or lines when the text is one big paragraph with <lb/>)
     "page" tree   = dap:self-closing(milestone[@unit='page']) with the stripped @n (Keil / Lindsay pages)
C. reports/duplicate_refs.tsv: duplicate (parent, ref) pairs with their line numbers.
Usage: python -I scripts/structure_v2.py [--check]
"""
import re, sys, glob
from lxml import etree

NS = {"t": "http://www.tei-c.org/ns/1.0"}
T = "{http://www.tei-c.org/ns/1.0}"
STRIP = "@n"
MIN_WORDS = 1500
DELIMS = [".", ":", "|", "/", "~"]
check = "--check" in sys.argv


def strip(v):
    return re.sub(r"[\s  -​ 　]+", "", v or "")


def insert_decls(text, block):
    m = re.search(r"<encodingDesc\b[^>]*>", text)
    if m:
        return text[:m.end()] + "\n" + block + text[m.end():]
    m = re.search(r"</teiHeader>", text)
    return text[:m.start()] + "      <encodingDesc>\n" + block + "\n      </encodingDesc>\n   " + text[m.start():]


def body_of(tree):
    return tree.xpath("//t:text/t:body", namespaces=NS)[0]


def logical_block(tree, delim):
    b = body_of(tree)
    divs = b.xpath(".//t:div", namespaces=NS)
    ps = b.xpath(".//t:p", namespaces=NS)
    lbs = b.xpath(".//t:lb", namespaces=NS)
    sections = [d for d in divs if d.getparent() is b or etree.QName(d.getparent()).localname == "div"]
    depth = max([len(list(d.iterancestors(T + "div"))) for d in sections] or [-1]) + 1
    lines = []
    if depth == 0 and len(ps) <= 3 and len(lbs) > 50:
        return '      <refsDecl n="default" default="true">\n        <citeStructure match="/TEI/text/body//dap:self-closing(lb)" use="position()" unit="line"/>\n      </refsDecl>', "line"
    open_tags, closers = [], []
    unit_names = ["section", "subsection", "subsubsection", "part"]
    for k in range(depth):
        match = "/TEI/text/body/div" if k == 0 else "./div"
        d = ' delim="%s"' % delim if k else ""
        open_tags.append('<citeStructure match="%s" use="position()" unit="%s"%s>' % (match, unit_names[min(k, 3)], d))
    if ps:
        # paragraphs direct children of the deepest div when that covers (almost) all of them
        if depth:
            direct = sum(len(d.xpath("t:p", namespaces=NS)) for d in sections if not d.xpath("t:div", namespaces=NS))
            pm = "./p" if direct >= 0.95 * len(ps) else ".//p"
            open_tags.append('<citeStructure match="%s" use="position()" unit="paragraph" delim="%s"/>' % (pm, delim))
            closers = ["</citeStructure>"] * depth
        else:
            open_tags = ['<citeStructure match="/TEI/text/body//p" use="position()" unit="paragraph"/>']
    else:
        open_tags[-1] = open_tags[-1][:-1] + "/>"
        closers = ["</citeStructure>"] * (depth - 1)
    out, ind = [], 8
    for i, tg in enumerate(open_tags):
        out.append(" " * (ind + 2 * i) + tg)
    n = len(open_tags)
    for j, c in enumerate(closers):
        out.append(" " * (ind + 2 * (len(closers) - 1 - j)) + c)
    return '      <refsDecl n="default" default="true">\n' + "\n".join(out) + "\n      </refsDecl>", "logical"


def page_block(tree):
    b = body_of(tree)
    if len(b.xpath(".//t:milestone[@unit='page']", namespaces=NS)) < 2:
        return ""
    return ('      <refsDecl n="page">\n        <citeStructure match="/TEI/text/body//dap:self-closing(milestone[@unit=\'page\']])" '
            'use="%s" unit="page"/>\n      </refsDecl>' % STRIP)


def pick_delim(tree):
    vals = [strip(e.get("n")) for e in body_of(tree).xpath(".//t:div[@n]|.//t:p[@n]", namespaces=NS)]
    for d in DELIMS:
        if not any(d in v for v in vals):
            return d
    return "|"


stats = {"strip": 0, "delim_changed": 0, "new": 0}
longs = {l.split("\t")[1] for l in open("reports/no_citestructure.tsv").read().splitlines()[1:] if "REVIEW" in l}
dups = ["file\tline\tref\toccurrences\tkind"]

for f in sorted(glob.glob("data/*/*/*lat[0-9].xml")):
    text = open(f, encoding="utf-8").read()
    orig = text
    tree = etree.parse(f)
    if "<citeStructure" in text:
        if 'use="@n"' in text:
            delim = pick_delim(tree)
            text = text.replace('use="@n"', 'use="%s"' % STRIP)
            if delim != "." and 'delim="."' in text:
                text = text.replace('delim="."', 'delim="%s"' % delim)
                stats["delim_changed"] += 1
            stats["strip"] += 1
    elif f in longs:
        delim = pick_delim(tree)
        block, kind = logical_block(tree, delim)
        pg = page_block(tree)
        text = insert_decls(text, block + ("\n" + pg if pg else ""))
        stats["new"] += 1
    if text != orig and not check:
        open(f, "w", encoding="utf-8").write(text)
    # duplicates (after stripping)
    t2 = tree if (check or text == orig) else etree.parse(f)
    seen = {}
    for e in body_of(t2).xpath(".//t:div[@n]|.//t:p[@n]|.//t:milestone[@unit='page'][@n]", namespaces=NS):
        key = (None if etree.QName(e).localname == "milestone" else t2.getpath(e.getparent()), etree.QName(e).localname, strip(e.get("n")))
        seen.setdefault(key, []).append(e)
    has_page = "unit='page'" in text
    for (par, name, v), es in seen.items():
        if name == "milestone" and not has_page:
            continue
        if len(es) > 1 or v == "":
            dups.append("%s\t%d\t%s\t%d\t%s" % (f, es[1 if len(es) > 1 else 0].sourceline, repr(v), len(es), name))
open("reports/duplicate_refs.tsv", "w").write("\n".join(dups) + "\n")
print(stats, len(dups) - 1, "duplicate/empty refs")
