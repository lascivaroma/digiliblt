"""Run HookTest on data/ editions (no catalog) and print one compact line per failing file: file, test, count, first refs."""
import re, subprocess, sys, glob, os
import re as _re
entry = open(os.path.join(os.path.dirname(sys.executable), "hooktest")).read()
_m = _re.search(r"from (\S+) import (\w+)", entry)
exe = [sys.executable, "-c", "from %s import %s; import sys; sys.argv[0]='hooktest'; sys.exit(%s())" % (_m.group(1), _m.group(2), _m.group(2))]
files = sys.argv[1:] or sorted(glob.glob("data/*/*/*lat[0-9].xml"))
out = subprocess.run(exe + ["--no-catalog", "-f", "-v", "details"] + files, capture_output=True, text=True).stdout
rows, cur = [], None
for l in out.splitlines():
    if l.startswith("| data/"):
        cur = [l.split("|")[1].strip(), []]; rows.append(cur); l = "|".join(l.split("|")[3:])
        cur[1].append(l.strip().rstrip("|").strip())
    elif l.startswith("|") and cur:
        cur[1].append(l.split("|")[3].strip())
for f, m in rows:
    t = re.sub(r"\s+", " ", " ".join(m))
    refs = re.findall(r"Reference `([^`]+)` \(×(\d+)", t)
    print("%-34s %-30s %3d refs  %s" % (os.path.basename(f)[:34], re.match(r"\w+(\[[^\]]*\])?", t).group(0)[:30], len(refs), " ".join("%s×%s" % r for r in refs[:4]) if refs else t[:100]))
print(len(rows), "failing of", len(files))
