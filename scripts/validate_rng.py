"""Validate data/ editions against a RELAX NG schema (default: Biblissima CLLG TEI). Summarises error classes.
Usage: python -I scripts/validate_rng.py [schema.rng] [files...]   (default files: data/*/*/*lat[0-9].xml)"""
import collections, glob, re, sys
from lxml import etree

rng = sys.argv[1] if len(sys.argv) > 1 else "/home/tclerice/Downloads/cllg-tei.rng"
files = sys.argv[2:] or sorted(glob.glob("data/*/*/*lat[0-9].xml"))
schema = etree.RelaxNG(etree.parse(rng))
classes, per_file, ok = collections.Counter(), {}, 0
ex = {}
for f in files:
    d = etree.parse(f)
    if schema.validate(d):
        ok += 1
        continue
    msgs = set()
    for e in schema.error_log:
        m = re.sub(r"\s+", " ", e.message)
        m = re.sub(r"line \d+", "", m)
        classes[m] += 1
        ex.setdefault(m, (f, e.line))
        msgs.add(m)
    per_file[f] = len(schema.error_log)
print("valid: %d / %d" % (ok, len(files)))
for m, n in classes.most_common(40):
    print("%6d  %s   e.g. %s:%s" % (n, m[:170], ex[m][0].split("/")[-1], ex[m][1]))
