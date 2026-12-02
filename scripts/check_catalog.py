"""Checks run by CI and by the upstream sync. Exit 1 if anything fails.

  1. authors.tsv       every row has a French name, ids are unique, every data/ directory is claimed
  2. citeStructure     refs_to_citestructure would not change any Latin edition (everything is converted)
  3. catalog           canonical-latinLit.xml is what build_collections.py writes from the current data
  4. dapytains         the catalog parses, and every resource loads with at least one citable ref
                       (one subprocess per file: Saxon is not safe across hundreds of documents in one process)

    python scripts/check_catalog.py [--skip-load] [--workers 4]
"""
import argparse
import csv
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))


def check_registry():
    errors = []
    rows = list(csv.DictReader(open(ROOT / "authors.tsv", encoding="utf-8"), delimiter="\t"))
    seen, bib = set(), {}
    claimed_dirs = set()
    for r in rows:
        mid = r["merged_id"]
        if mid in seen:
            errors.append(f"authors.tsv: duplicate merged_id {mid}")
        seen.add(mid)
        if not r["fr_name"]:
            errors.append(f"authors.tsv: {mid} has no fr_name")
        if r["biblissima"]:
            if r["biblissima"] in bib:
                errors.append(f"authors.tsv: Biblissima {r['biblissima']} used by {bib[r['biblissima']]} and {mid}")
            bib[r["biblissima"]] = mid
        if r["review"]:
            errors.append(f"authors.tsv: {mid} still flagged for review ({r['method']})")
        claimed_dirs.update(filter(None, r["dirs"].split(",")))
    for d in sorted(p.name for p in (ROOT / "data").iterdir() if p.is_dir()):
        if d not in claimed_dirs:
            errors.append(f"authors.tsv: data/{d} belongs to no author row (run scripts/build_authors.py)")
    return errors


def check_citestructure(files):
    import refs_to_citestructure as R
    errors = []
    for f in files:
        _, status = R.convert(Path(f).read_text(encoding="utf-8"))
        if status != "already":
            errors.append(f"{f}: citeStructure {status} (run scripts/refs_to_citestructure.py data)")
    return errors


def check_catalog_file():
    import build_collections as B
    xml, _ = B.build()
    if not B.OUT.exists() or B.OUT.read_text(encoding="utf-8") != xml:
        return [f"{B.OUT.name} is out of date (run scripts/build_collections.py)"]
    return []


def load_one(path):
    from dapytains.tei.document import Document
    r = Document(path).get_reffs()
    members = r.members if hasattr(r, "members") else r
    if not members:
        raise RuntimeError("no citable reference")


def check_dapytains(workers):
    from dapytains.metadata.xml_parser import parse
    import build_collections as B
    catalog, _ = parse(str(B.OUT))
    files = sorted(o.filepath for o in catalog.objects.values() if o.resource)
    errors = [f"{o.identifier}: file missing" for o in catalog.objects.values() if o.resource and not Path(o.filepath).exists()]

    def run(f):
        p = subprocess.run([sys.executable, __file__, "--load", f], capture_output=True, text=True, timeout=600)
        return None if p.returncode == 0 else f"{Path(f).relative_to(ROOT)}: " + (p.stderr.strip().splitlines() or ["crashed"])[-1][:200]

    with ThreadPoolExecutor(workers) as ex:
        errors += [e for e in ex.map(run, files) if e]
    return errors, files


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--load", help="internal: load one file and exit")
    ap.add_argument("--skip-load", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    if args.load:
        load_one(args.load)
        return
    errors = check_registry()
    errors += check_catalog_file()
    import re
    import build_collections as B
    cat = B.OUT.read_text(encoding="utf-8")
    files = re.findall(r'filepath="([^"]+)"', cat)
    errors += check_citestructure([ROOT / f for f in files])
    if not args.skip_load:
        errs, _ = check_dapytains(args.workers)
        errors += errs
    for e in errors:
        print("FAIL", e)
    print(f"{len(errors)} problem(s), {len(files)} resources")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
