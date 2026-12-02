"""One-off numbering fixes found by HookTest + per-text diagnosis (reports/text_reports/*.json).
Each edit is (file id, line, expected old @n, new @n); the line must be a <div> with that @n, else the script stops.
Edits are in place and line-based (no reformatting). Log: reports/fix_numbering_log.tsv. Re-running is a no-op."""
import glob, re, sys

EDITS = {
 "stoa0125a.stoa001": [(728, "I", "III")],
 "dlt000613.dlt000613": [(582, "14", "13")],
 "stoa0232a.stoa001": [(259, "10", "8")],
 "stoa0040a.stoa002": [(468, "20", "27"), (855, "143", "147")],
 "stoa0058.stoa003": [(1302, "7", "8"), (1425, "2", "3")],
 "dlt000617.dlt000617": [(434, "6", "3")],
 "phi1374.phi001": [(428, "5.2", "5.3")],
 # Mythographus Vaticanus II: slipped 230; three appendices all n="index"; nested pair 290
 "dlt000566.dlt000566": [(1046, "230", "231"), (1234, "index", "indexa"), (1239, "index", "indexb"), (1456, "290", "290a")],
 # Codex Iustinianus aside, Digesta: book 13 has two chapters n=6; section slips (gap-filling where the gap shows the intended number, else a-suffix)
 "dlt000616.dlt000616": [(9010, "6", "7"), (1774, "1", "1a"), (5350, "1", "1a"), (25629, "16", "16a"),
                         (26532, "26", "25"), (27650, "12", "13"), (33864, "35", "35a"), (38260, "203", "203a")],
 # Palladius: 30, 32(stray, abridged copy of the following), 31, 31, 33. Nothing is deleted: the full 'Quem pulmonariam' becomes 32, the stray copy 32a.
 "stoa0218.stoa002": [(480, "32", "32a"), (497, "31", "32")],
}
ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}


def roman(s):
    n = 0
    for a, b in zip(s, s[1:] + " "):
        v = ROMAN[a]
        n += -v if ROMAN.get(b, 0) > v else v
    return n


def path(i):
    return glob.glob("data/*/*/%s.digilibLT-lat1.xml" % i)[0]


def apply(i, edits, log):
    f = path(i)
    L = open(f, encoding="utf-8").read().split("\n")
    for ln, old, new in edits:
        s = L[ln - 1]
        if re.search(r'<div\b[^>]* n="%s"' % re.escape(new), s):
            continue                                   # already done
        assert re.search(r'<div\b[^>]* n="%s"' % re.escape(old), s), (i, ln, s)
        L[ln - 1] = s.replace('n="%s"' % old, 'n="%s"' % new, 1)
        log.append((i, ln, old, new))
    open(f, "w", encoding="utf-8").write("\n".join(L))


def gaius(log):
    i = "dlt000640.dlt000640"
    f = path(i)
    L = open(f, encoding="utf-8").read().split("\n")
    for k, s in enumerate(L):
        m = re.search(r'<div type="cap" n="(\d+)">', s)
        if m:
            h = re.search(r"TITVLVS\s+([IVXL]+)\.", L[k + 1])
            assert h, (k, L[k + 1])
            n = str(roman(h.group(1)))
            if n != m.group(1):
                L[k] = s.replace('n="%s"' % m.group(1), 'n="%s"' % n, 1)
                log.append((i, k + 1, m.group(1), n))
    open(f, "w", encoding="utf-8").write("\n".join(L))


def codex(log):
    """Lib 6, chapter 62: sections 2-5 were left outside the chapter. Move the chapter's closing </div> after section 5."""
    i = "dlt000615.dlt000615"
    f = path(i)
    L = open(f, encoding="utf-8").read().split("\n")
    c = next(k for k, s in enumerate(L) if '<div type="chapter" n="62">' in s and 'DE HEREDITATIBVS DECVRIONVM' in L[k + 1])
    close = next(k for k in range(c + 1, len(L)) if L[k] == "            </div>")      # the chapter's (indent 12)
    if not L[close + 1].startswith('            <div type="section" n="2">'):
        return                                                                       # already fixed
    end = next(k for k in range(close + 1, len(L)) if L[k] == "         </div>")     # closes the lib
    for k in range(close + 1, end):
        L[k] = "   " + L[k]
    del L[close]                                                                      # now sections are inside; re-add the close before the lib's
    L.insert(end - 1, "            </div>")
    open(f, "w", encoding="utf-8").write("\n".join(L))
    log.append((i, close + 1, "chapter 62 closed early", "sections 2-5 moved inside"))


log = []
for i, e in EDITS.items():
    apply(i, e, log)
gaius(log)
codex(log)
if log:
    with open("reports/fix_numbering_log.tsv", "a") as fh:
        for r in log:
            fh.write("\t".join(map(str, r)) + "\n")
print(len(log), "edits")
