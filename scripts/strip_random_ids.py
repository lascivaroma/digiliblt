"""Remove the machine-generated random xml:id values (e.g. SIDTBBIQ86MTNOYUEL, MID..., RES..., BIB...) from data/.
Short registry ids (AUT000152, CAT000020, char1 ...) are kept. Checks that no removed id is referenced via #id.
general.xsl drops the same ids for newly generated files. Idempotent."""
import glob, re
RANDOM = re.compile(r'\sxml:id="([A-Z]{3}(?=[0-9]*[A-Z])[A-Z0-9]{8,})"')
n = files = 0
for f in sorted(glob.glob("data/*/*/*lat[0-9].xml")):
    t = open(f, encoding="utf-8").read()
    ids = set(RANDOM.findall(t))
    if not ids:
        continue
    referenced = {i for i in ids if '#%s"' % i in t or "#%s " % i in t}
    if referenced:
        print("SKIP referenced in", f, sorted(referenced)[:3])
    t2 = RANDOM.sub(lambda m: m.group(0) if m.group(1) in referenced else "", t)
    open(f, "w", encoding="utf-8").write(t2)
    files += 1
    n += len(ids) - len(referenced)
print(n, "ids removed in", files, "files")
