"""Resolve duplicated @n among sibling divs/paragraphs with a-z suffixes (first occurrence keeps its value:
15, 15a, 15b ...). Uses the finder of the CLLG Sublime package (dups_core). Usage: suffix_dups.py <edition id>..."""
import glob, sys
sys.path.insert(0, "/home/tclerice/dev/sublime-digilibt")
import dups_core as d
log = []
for i in sys.argv[1:]:
    f = glob.glob("data/*/*/%s.digilibLT-lat1.xml" % i)[0]
    text = open(f, encoding="utf-8").read()
    for _ in range(5):                                   # a suffixed value may itself clash: repeat
        groups = [g for g in d.find_duplicates(text) if g.kind != "page"]
        if not groups:
            break
        edits = [e for g in groups for e in d.suffix_edits(g, True)]
        for g in groups:
            log.append("%s\t%s\t%d" % (i, g.value, len(g.items)))
        text = d.apply_edits(text, edits)
    open(f, "w", encoding="utf-8").write(text)
open("reports/suffix_dups.tsv", "a").write("\n".join(log) + "\n")
print(len(log), "duplicated values suffixed")
