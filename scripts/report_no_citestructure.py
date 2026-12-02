"""reports/no_citestructure.tsv: editions with no citation scheme, with a skip/review decision (short < 1500 words)."""
import re
import glob
for_ = sorted(f for f in glob.glob("data/*/*/*lat[0-9].xml") if "<citeStructure" not in open(f).read())
rows = []
for f in for_:
    t = open(f).read()
    b = t[t.find("<body"):]
    rows.append((len(re.sub(r"<[^>]+>", " ", b).split()), f, len(re.findall(r"<p\b", b)), len(re.findall(r"<p\b[^>]*\bn=", b))))
rows.sort(reverse=True)
with open("reports/no_citestructure.tsv", "w") as o:
    o.write("words\tfile\tp\tp_with_n\tdecision\n")
    for n, f, p, pn in rows:
        o.write("%d\t%s\t%d\t%d\t%s\n" % (n, f, p, pn, "skip (short)" if n < 1500 else "REVIEW (long, no scheme)"))
print(sum(1 for r in rows if r[0] >= 1500), "long without scheme,", sum(1 for r in rows if r[0] < 1500), "short skipped")
