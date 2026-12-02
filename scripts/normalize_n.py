"""Pre-normalise citation values in data/: strip every whitespace character from all @n attributes inside <body>
(empty values are dropped, since they cannot be cited). general.xsl does the same for newly generated files.
Reports changes in reports/normalized_n.tsv. Idempotent."""
import glob, re
ATTR = re.compile(r'(\s)n="([^"]*)"')
WS = re.compile(r"[\s  -​ 　]+")
log = ["file\tchanged\tdropped_empty\texamples"]
for f in sorted(glob.glob("data/*/*/*lat[0-9].xml")):
    t = open(f, encoding="utf-8").read()
    a, b = t.find("<body"), t.rfind("</body>")
    if a < 0:
        continue
    changed = dropped = 0
    ex = []
    def fix(m):
        global changed, dropped
        v = WS.sub("", m.group(2))
        if v == "":
            dropped += 1
            return ""
        if v == m.group(2):
            return m.group(0)
        changed += 1
        if len(ex) < 3:
            ex.append("%r->%r" % (m.group(2), v))
        return '%sn="%s"' % (m.group(1), v)
    body = ATTR.sub(fix, t[a:b])
    if changed or dropped:
        open(f, "w", encoding="utf-8").write(t[:a] + body + t[b:])
        log.append("%s\t%d\t%d\t%s" % (f, changed, dropped, "; ".join(ex)))
if len(log) > 1:
    open("reports/normalized_n.tsv", "a").write("\n".join(log[1:]) + "\n")
print(len(log) - 1, "files normalised")
