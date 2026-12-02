"""Apply cllg.xsl to the editions of data/ (in place, or into --out DIR for a dry run), then validate with RELAX NG.
Usage: python -I scripts/to_cllg.py [--out DIR] [--rng cllg-tei.rng] [files...]"""
import glob, os, shutil, subprocess, sys
from saxonche import PySaxonProcessor

args = sys.argv[1:]
out = rng = None
files = []
while args:
    a = args.pop(0)
    if a == "--out":
        out = args.pop(0)
    elif a == "--rng":
        rng = args.pop(0)
    else:
        files.append(a)
files = files or sorted(glob.glob("data/*/*/*lat[0-9].xml"))
with PySaxonProcessor(license=False) as proc:
    xslt = proc.new_xslt30_processor().compile_stylesheet(stylesheet_file="cllg.xsl")
    done = []
    for f in files:
        dest = os.path.join(out, f) if out else f + ".tmp"
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        xslt.transform_to_file(source_file=f, output_file=dest)
        if not out:
            os.replace(dest, f)
            dest = f
        done.append(dest)
print(len(done), "files transformed", "into " + out if out else "in place")
cmd = [sys.executable, "-I", "scripts/validate_rng.py"] + ([rng] if rng else ["/home/tclerice/Downloads/cllg-tei.rng"]) + done
subprocess.call(cmd)
