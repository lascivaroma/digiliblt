"""stoa0329b.stoa001 (Itinerarium Antonini): in the Weiss edition the numbers of the old <div type="cap"> and
<p><milestone unit="par"> are in fact the PAGES and LINES of the print. Rebuild the body as
  <pb n="page"/> / <lb n="line"/> milestones, itinerary formulae "Place m. p. CLXXIIII," as <list><item> with
  <name type="place"> and <num type="distance" value=...>, everything else as running <p>;
  a trailing '-' at the end of a line becomes <lb break="no"/> on the next line.
Citation: page.line (self-closing pb > lb). A repeated page number (the print repeats 93, 423, 427, 431) gets an a-z suffix.
Usage: python -I scripts/itinerarium_weiss.py [--check]   (works on the committed pre-conversion state; not re-runnable)"""
import re, sys
from lxml import etree

F = "data/stoa0329b/stoa001/stoa0329b.stoa001.digilibLT-lat1.xml"
SRC = ".scratchpad/0329b.before.xml"       # copy of the pre-conversion edition (cap/p/milestone numbering)
TEI = "http://www.tei-c.org/ns/1.0"
NS = {"t": TEI}
ROM = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
DIST = re.compile(r"(?:m\.\s*p\.|stadia\s+num\.)\s*(?:<num\b[^>]*>[IVXLCDM]+</num>\s*)?(?:[IVXLCDM]+\b)?")


def roman(s):
    n = 0
    for a, b in zip(s, s[1:] + " "):
        v = ROM[a]
        n += -v if ROM.get(b, 0) > v else v
    return n


def inner(el, skip):
    out = (skip.tail or "")
    for c in skip.itersiblings():
        out += re.sub(r' xmlns="[^"]*"', "", etree.tostring(c, encoding="unicode"))
    return re.sub(r"\s+", " ", out).strip()


def suffix(n, seen):
    k, cand = 0, n
    while cand in seen:
        cand = n + chr(97 + k)
        k += 1
    seen.add(cand)
    return cand


def balanced(x):
    return len(re.findall(r"<(?!/)[^>]*[^/]>", x)) == len(re.findall(r"</", x))


def entries(s):
    """-> list of (kind, markup) for one line: 'item' for 'Place m. p. N,' units, 'text' for what is left."""
    out, pos = [], 0
    if not all(balanced(x) for x in re.split(DIST.pattern, s)):      # a distance inside <del>…</del>: keep the line whole
        return [("item", s)]
    for m in DIST.finditer(s):
        end = m.end()
        tail = re.match(r"[,.;]?(?:\s*<del>.*?</del>)*", s[end:])
        end += tail.end()
        place = s[pos:m.start()]
        d = s[m.start():m.end()]
        mm = re.match(r"(.*?)(\s*usque)?\s*$", place, re.S)
        name, usque = mm.group(1).strip(), (mm.group(2) or "")
        dd = re.match(r"(m\.\s*p\.|stadia\s+num\.)\s*(.*)$", d)
        prefix, num = dd.group(1), dd.group(2)
        if re.fullmatch(r"[IVXLCDM]+", num or ""):
            num = '<num type="distance" value="%d">%s</num>' % (roman(num), num)
        elif num and "<num" not in num:
            num = num
        else:
            num = num.replace("<num ", '<num type="distance" ', 1) if "<num" in num else num
        item = ('<name type="place">%s</name>%s %s %s%s' % (name, usque, prefix, num, s[m.end():end])).replace(" </", "</").rstrip() if name else \
               ('%s %s %s%s' % (usque.strip(), prefix, num, s[m.end():end])).strip()
        out.append(("item", item))
        pos = end
    rest = s[pos:].strip()
    if rest:
        out.append(("text", rest))
    return out


PLAIN = lambda x: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", x)).strip()
CAPS = r"[A-Z]{2,}"
# an all-capital prefix of a line: 'SARDINIA.', 'ITER TRACIAE.', 'Item DE DALMATIA IN MACEDONIAM, id est'
TITLE = re.compile(r"^(?P<item>Item\s+)?(?P<caps>(?:%s[.,:;]?\s+)*%s[.,:;]?)(?=\s|$)" % (CAPS, CAPS))
RUBRIC = {"DE", "ITEM", "INTER", "IN", "ITER", "INCIPIT", "PROVINCIAE"}
ROAD = re.compile(r"^(?:Via\s+)?[A-Z][a-z]+\.$")
COLON = re.compile(r"^(?:(?P<w>sic|\?)\s*)?:\s*(?P<rest>.*)$")
SNUM = re.compile(r"^(?P<n>[IVXLCDM]+)S\s*(?P<c>:)?$")


def split_title(s, open_title=False):
    """-> (title, rest) when the line starts with an all-capital run that is a heading, else (None, s).
    open_title: the previous line was a heading not yet closed by '.' or ':', so capitals continue it."""
    p = PLAIN(s)
    if p.startswith("Explicit"):
        return None, s
    if ROAD.match(p) and len(p) < 30:
        return s, ""
    m = TITLE.match(s)
    if not m or re.search(r"m\.\s*p\.|stadia", m.group(0)):
        return None, s
    words = re.findall(CAPS, m.group("caps"))
    if PLAIN(s).startswith("Explicit"):
        return None, s
    # a heading opens with a rubric word, or is a single province name closed by a full stop; other capitals
    # are the middle of a rubric broken over two lines ('PER MACEDONIAM ET / TRACHIAM') or capitalised place names
    if not (open_title or words[0] in RUBRIC or (len(words) == 1 and m.group("caps").endswith("."))):
        return None, s
    t = s[:m.end()].strip()
    return t, s[m.end():].strip()


def entry_item(body):
    return {"body": body}


def build():
    import subprocess, io
    src = subprocess.run(["git", "show", "HEAD:" + F], capture_output=True).stdout
    t = None
    try:
        t = etree.parse(io.BytesIO(src))
        assert t.xpath("//t:milestone[@unit='par']", namespaces=NS)
    except Exception:
        t = etree.parse(open(SRC, "rb"))
    body = t.xpath("/t:TEI/t:text/t:body", namespaces=NS)[0]
    top = body.xpath("t:div", namespaces=NS)[0]
    head = " ".join("".join(top.xpath("t:p[not(preceding-sibling::t:div)][1]", namespaces=NS)[0].itertext()).split())
    seen, lines, page_lines = set(), [], set()
    for cap in top.xpath("t:div[@type='cap']", namespaces=NS):
        pb = suffix(cap.get("n"), seen)
        page_lines = set()
        for p in cap.xpath("t:p", namespaces=NS):
            ms = p.xpath("t:milestone[@unit='par']", namespaces=NS)[0]
            lines.append({"pb": pb, "lb": suffix(ms.get("n"), page_lines), "s": inner(p, ms)})
            pb = None
    for a, b in zip(lines, lines[1:]):                       # trailing hyphen -> <lb break="no"/> on the next line
        if a["s"].endswith("-"):
            a["s"] = a["s"][:-1].rstrip()
            b["nobreak"] = True

    # ---- blocks: ('title', markup) | ('p', [markup]) | ('list', [item]) ; item = markup string
    blocks, cur = [], None

    def add(kind, m):
        nonlocal cur
        if kind in ("title",) or cur is None or cur[0] != kind:
            cur = [kind, []]
            blocks.append(cur)
        cur[1].append(m)
        if kind == "title":
            cur = None

    pending_title = None
    for ln in lines:
        mk = ""
        if ln["pb"] is not None:
            mk += '<pb n="%s"%s/>' % (ln["pb"], ' break="no"' if ln.get("nobreak") else "")
        mk += '<lb n="%s"%s/>' % (ln["lb"], ' break="no"' if ln.get("nobreak") else "")
        s = ln["s"]
        ti, rest = split_title(s, bool(blocks) and blocks[-1][0] == "title" and cur is None and pending_title is not None
                               and not re.search(r"[.:]$", PLAIN(blocks[-1][1][0])))
        if ti is not None:
            if pending_title is not None and not re.search(r"[.:]$", PLAIN(blocks[-1][1][0])):
                blocks[-1][1][0] += " " + mk + ti                    # a title running over two lines
            else:
                add("title", mk + ti)
                pending_title = ti
            s, mk = rest, ""
            pending_title = ti if not rest else None
            if not s:
                continue
        else:
            pending_title = None
        parts = entries(s) if DIST.search(s) else [("text", s)]
        for k, (kind, m) in enumerate(parts):
            add("list" if kind == "item" else "p", (mk if k == 0 else "") + m)

    # ---- repair: colon fragments, semis numerals, route headings. Nothing is dropped: the text of a fragment
    # ('sic:', ':', '?:') stays at the end of the heading it closes, with its lb/pb markers.
    LEAD = re.compile(r"((?:<(?:pb|lb)[^>]*/>)*)(.*)", re.S)
    out = []
    for b in blocks:
        kind, items = b
        if kind == "p" and out:
            joined = " ".join(items)
            lead, rest_all = LEAD.match(joined).groups()
            txt = PLAIN(rest_all)
            sn = SNUM.match(txt)
            if sn and out[-1][0] == "list" and re.search(r"m\.\s*p\.\s*$|stadia num\.\s*$", PLAIN(out[-1][1][-1])):
                n = roman(sn.group("n")) + 0.5
                out[-1][1][-1] = out[-1][1][-1].rstrip() + ' %s<num type="distance" value="%s">%sS</num>%s' % (lead, n, sn.group("n"), ":" if sn.group("c") else "")
                if sn.group("c"):
                    out[-1][1][-1] += "\0COLON"
                else:
                    continue
                joined = None
            else:
                m = COLON.match(txt)
                if m and not m.group("rest"):
                    # the fragment closes the heading that ends the previous list
                    out[-1][1][-1] = out[-1][1][-1].rstrip() + " " + lead + txt + "\0COLON"
                    joined = None
                elif m:                                         # 'sic: ubi Campania ...': the colon closes the heading, the rest is prose
                    out[-1][1][-1] = out[-1][1][-1].rstrip() + " " + lead + ("sic:" if m.group("w") == "sic" else ("?:" if m.group("w") else ":")) + "\0COLON"
                    b = ["p", [rest_all[m.start("rest"):] if False else rest_all.split(":", 1)[1].strip()]]
                    joined = "p"
            if joined is None or joined == "p":
                if out[-1][0] == "list" and out[-1][1][-1].endswith("\0COLON"):
                    last = out[-1][1].pop()[:-6]
                    if not out[-1][1]:                          # the list was only the heading: glue a preceding unpunctuated <p>
                        out.pop()
                        if out and out[-1][0] == "p" and not re.search(r"[.:;,]\s*$", PLAIN(out[-1][1][-1])):
                            last = " ".join(out.pop()[1]) + " " + last
                    out.append(["route", [last]])
                if joined == "p":
                    out.append(b)
                continue
        out.append(b)
    # ---- XML
    xml = ['      <body xml:lang="lat" n="%s">' % body.get("n"), "         <div>", "            <head>%s</head>" % head]
    open_sec = open_route = False

    def close(route_only=False):
        nonlocal open_sec, open_route
        if open_route:
            xml.append("            </div>")
            open_route = False
        if open_sec and not route_only:
            xml.append("         </div>")
            open_sec = False

    ind = lambda: "            " if not open_sec else "               "
    for kind, items in out:
        if kind == "title":
            close()
            xml.append('         <div type="section">')
            xml.append("            <head>%s</head>" % items[0])
            open_sec = True
            continue
        if kind == "route":
            close(route_only=True)
            if not open_sec:
                xml.append('         <div type="section">')
                open_sec = True
            xml.append('            <div type="route">')
            xml.append('               <head type="route">%s</head>' % re.sub(r'<name type="place">(.*?)</name>', r"\1", items[0]).replace('type="distance"', 'type="total"'))
            open_route = True
            continue
        pad = "               " if open_route else ("            " if open_sec else "            ")
        if open_route:
            pad = "                  "
        if kind == "p":
            xml.append("%s<p>%s</p>" % (pad, " ".join(items)))
        else:
            xml.append('%s<list type="itinerary">' % pad)
            xml += ["%s   <item>%s</item>" % (pad, i) for i in items]
            xml.append("%s</list>" % pad)
    close()
    xml += ["         </div>", "      </body>"]
    return "\n".join(xml), lines, out


if __name__ == "__main__":
    xml, lines, blocks = build()
    etree.fromstring('<r xmlns="%s">%s</r>' % (TEI, xml.replace("xml:lang", "xml:lang")))   # well-formed?
    if "--check" in sys.argv:
        import collections
        print(len(lines), "lines;", dict(collections.Counter(b[0] for b in blocks)))
        print(xml[:2500])
        sys.exit()
    txt = open(F, encoding="utf-8").read()
    a, b = txt.index("      <body "), txt.index("</body>") + len("</body>")
    txt = txt[:a] + xml + txt[b:]
    old = re.search(r'<refsDecl n="default" default="true">.*?</refsDecl>', txt, re.S).group(0)
    new = ('<refsDecl n="default" default="true">\n      <citeStructure match="/TEI/text/body//dap:self-closing(pb)" use="@n" unit="page">\n'
           '        <citeStructure match="dap:self-closing(lb)" use="@n" unit="line" delim="."/>\n      </citeStructure>\n      </refsDecl>')
    txt = txt.replace(old, new, 1)
    open(F, "w", encoding="utf-8").write(txt)
    print("rewritten")
