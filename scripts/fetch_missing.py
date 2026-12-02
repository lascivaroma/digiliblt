"""Fetch DigilibLT TEI documents missing from sources/.

Usage: python -I scripts/fetch_missing.py [--dry-run]
Idempotent. Placeholder documents ("Testo in allestimento") are not written
to sources/ but logged in reports/placeholders.tsv.
"""
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://digiliblt.uniupo.it/teidocs"
UA = {"User-Agent": "digiliblt-corpus-sync"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read().decode("utf-8")


def is_placeholder(xml):
    body = xml[xml.find("<body"):]
    return "Testo in allestimento" in body or len(re.sub(r"<[^>]+>", "", body).strip()) < 300


def main(dry=False):
    ids = sorted({m.lower() for m in re.findall(r"teidocs/idno/(DLT\d{6})\"", get(BASE + "/list?l=1000&o=0"))})
    have = {p.stem for p in (ROOT / "sources").glob("dlt*.xml")}
    placeholders = []
    for i in ids:
        if i in have:
            continue
        xml = get("%s/idno/%s/format/xml" % (BASE, i.upper()))
        time.sleep(0.3)
        if is_placeholder(xml):
            placeholders.append(i)
            continue
        if not dry:
            (ROOT / "sources" / (i + ".xml")).write_text(xml, encoding="utf-8")
        for g in re.findall(r'<graphic[^>]*url="(?:[^"]*/)?([^"/]+)"', xml):
            name = g if "." in g else g + ".png"
            dest = ROOT / "sources" / "img" / name.lower()
            if not dry and not dest.exists():
                dest.parent.mkdir(exist_ok=True)
                req = urllib.request.Request("%s/idno/%s/img/%s" % (BASE, i.upper(), name.lower()), headers=UA)
                try:
                    dest.write_bytes(urllib.request.urlopen(req, timeout=60).read())
                except Exception as e:
                    print("image failed", i, name, e)
                time.sleep(0.2)
        print("fetched", i)
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "placeholders.tsv").write_text("\n".join(["id"] + placeholders) + "\n")
    print(len(placeholders), "placeholders; site total", len(ids))


if __name__ == "__main__":
    main("--dry-run" in sys.argv)
