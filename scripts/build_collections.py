"""Write the Dapytains catalog `canonical-latinLit.xml` (one root file, nothing is moved).

Reads
  * authors.tsv               author registry (merged ids, French names, Biblissima/Wikidata/VIAF, pseudo-authors)
  * data/*/*/__cts__.xml      upstream CTS work metadata (kept untouched so merges with PerseusDL stay clean)
and writes
  * canonical-latinLit.xml    root collection -> author collections -> work collections -> <resource filepath=...>

Rules
  * several data/ directories of one author (Seneca = phi1017 + stoa0255) share one collection,
  * a registry row can claim single works (column `works`, e.g. phi1017.phi010 -> Pseudo-Seneca),
  * pseudo-authors are top-level collections (not nested under the real author) tagged isSpuriaOf,
  * translations are left out: only <edition> elements with an existing TEI file become resources.

    python scripts/build_collections.py            # write
    python scripts/build_collections.py --check    # exit 1 if the file would change
"""
import argparse
import csv
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
import corpus

CFG = corpus.load()
OUT = ROOT / CFG["catalog"]
DC = "http://purl.org/dc/terms/"
BIBLISSIMA_NS = "https://textes.biblissima.fr"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
BASE = f"urn:cts:{CFG['namespace']}"


def local(el):
    return etree.QName(el).localname if isinstance(el.tag, str) else ""


def text(el):
    return " ".join("".join(el.itertext()).split()) if el is not None else ""


def child(parent, tag, txt=None, ns=None, **attrs):
    el = etree.SubElement(parent, f"{{{ns}}}{tag}" if ns else tag)
    for k, v in attrs.items():
        el.set(XML_LANG if k == "lang" else k, v)
    if txt is not None:
        el.text = txt
    return el


def sortkey(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


TEI_NS = {"t": "http://www.tei-c.org/ns/1.0"}
TRANSLATION = re.compile(r"-(?!lat|grc)[a-z]{3}\d")
LANG = re.compile(r"-([a-z]{3})\d")


def header_info(path):
    """Fallback metadata for editions Perseus never declared in a __cts__.xml."""
    root = etree.parse(str(path)).getroot()
    g = lambda xp: next((" ".join("".join(n.itertext()).split()) for n in root.xpath(xp, namespaces=TEI_NS)), "")
    title = g("//t:titleStmt/t:title[1]")
    editor = g("//t:titleStmt/t:editor[1]")
    author = g("//t:titleStmt/t:author[1]")
    desc = ". ".join(x for x in (author, title, f"{editor}, editor" if editor else "") if x)
    return title, desc


def read_works(dirname):
    """-> {work_urn: {"title", "editions": [(urn, label, description, lang, path)]}} for one data/ directory."""
    works = {}
    for wdir in sorted(p for p in (DATA / dirname).iterdir() if p.is_dir()):
        cts = wdir / "__cts__.xml"
        urn = f"{BASE}:{wdir.name and dirname + '.' + wdir.name}"
        titles, title, listed, editions = [], None, set(), []
        if cts.exists():
            root = etree.parse(str(cts)).getroot()
            if local(root) == "work":
                urn = root.get("urn")
                titles = [(t.get(XML_LANG), text(t)) for t in root if local(t) == "title"]
                title = next((t for lang, t in titles if lang == "eng"), None) or (titles[0][1] if titles else None)
                for ed in root:
                    if local(ed) in ("edition", "translation"):
                        listed.add(ed.get("urn"))
                    if local(ed) != "edition":  # translations are ignored on purpose
                        continue
                    path = wdir / f"{ed.get('urn').split(':')[-1]}.xml"
                    if not path.exists():
                        print(f"warning: no file for {ed.get('urn')}", file=sys.stderr)
                        continue
                    label = next((text(x) for x in ed if local(x) == "label"), "")
                    desc = next((text(x) for x in ed if local(x) == "description"), "")
                    editions.append((ed.get("urn"), label or title or urn, desc, ed.get(XML_LANG) or root.get(XML_LANG) or "", path))
        for path in sorted(wdir.glob("*.xml")):
            eurn = f"{BASE}:{path.stem}"
            if path.name == "__cts__.xml" or eurn in listed or TRANSLATION.search(path.name) or "tracking" in path.name:
                continue
            wurn = eurn.rsplit(".", 1)[0]
            h_title, h_desc = header_info(path)
            lang = (LANG.search(path.name) or [None, ""])[1]
            title = title or h_title
            editions.append((eurn, h_title or title, h_desc, lang, path))
            print(f"note: {eurn} not declared upstream, metadata from TEI header", file=sys.stderr)
            urn = wurn
        if editions:
            works[urn] = {"title": title or urn, "titles": titles, "editions": editions}
    return works


def author_id(row):
    """Author collections are identified by their Biblissima QID; no QID -> the CTS-style urn."""
    return row["biblissima"] or f"{BASE}:{row['merged_id']}"


def author_identifiers(row):
    ids = []
    ids.append(f"{BASE}:{row['merged_id']}")
    if row["qid"]:
        ids.append(f"wikidata:{row['qid']}")
    if row["viaf"] and len(row["viaf"]) < 12:
        ids.append(f"viaf:{row['viaf']}")
    if row["lccn"]:
        ids.append(f"lccn:{row['lccn']}")
    for d in filter(None, row["dirs"].split(",")):
        if f"{BASE}:{d}" not in ids:
            ids.append(f"{BASE}:{d}")
    return ids


def build():
    rows = list(csv.DictReader(open(ROOT / "authors.tsv", encoding="utf-8"), delimiter="\t"))
    rows_by_id = {r["merged_id"]: r for r in rows}
    claimed = {}  # work urn suffix -> merged_id
    for r in rows:
        for w in filter(None, r["works"].split(",")):
            claimed[w] = r["merged_id"]

    members = defaultdict(dict)  # merged_id -> {work_urn: work}
    for r in rows:
        for d in filter(None, r["dirs"].split(",")):
            for urn, w in read_works(d).items():
                suffix = urn.split(":")[-1]
                owner = claimed.get(suffix, r["merged_id"])
                members[owner][urn] = w

    root = etree.Element("collection", identifier=BASE, nsmap={"dcterms": DC, "biblissima": BIBLISSIMA_NS})
    child(root, "title", CFG["catalog_title"])
    top = child(root, "members")
    seen = set()
    for r in sorted(rows, key=lambda r: sortkey(r["fr_name"] or r["groupname"])):
        works = members.get(r["merged_id"])
        if not works:
            continue
        aid = author_id(r)
        col = child(top, "collection", identifier=aid)
        child(col, "title", r["fr_name"] or r["groupname"])
        dc = child(col, "dublinCore")
        if r["la_name"]:
            child(dc, "alternative", r["la_name"], ns=DC, lang="la")
        for g in dict.fromkeys(r["groupname"].split(" | ")):
            if g != r["la_name"]:
                child(dc, "alternative", g, ns=DC, lang="en")
        for i in author_identifiers(r):
            if i != aid:
                child(dc, "identifier", i, ns=DC)
        if r["kind"] == "pseudo":
            parent = rows_by_id.get(r["pseudo_of"]) or next((x for x in rows if r["pseudo_of"] in x["dirs"].split(",")), None)
            if parent:
                child(dc, "relation", author_id(parent), ns=DC)
                ext = child(col, "extensions")
                child(ext, "isSpuriaOf", author_id(parent), ns=BIBLISSIMA_NS)
        mem = child(col, "members")
        for urn, w in sorted(works.items()):
            wc = child(mem, "collection", identifier=urn)
            child(wc, "title", w["title"])
            wdc = child(wc, "dublinCore")
            child(wdc, "creator", r["fr_name"] or r["groupname"], ns=DC)
            for lang, t in w["titles"]:
                if t != w["title"]:
                    child(wdc, "alternative", t, ns=DC, lang=lang or None) if lang else child(wdc, "alternative", t, ns=DC)
            wm = child(wc, "members")
            for eurn, label, desc, lang, path in w["editions"]:
                assert eurn not in seen, f"duplicate resource {eurn}"
                seen.add(eurn)
                res = child(wm, "resource", identifier=eurn, filepath=path.relative_to(ROOT).as_posix())
                child(res, "title", label)
                if desc:
                    child(res, "description", desc)
                rdc = child(res, "dublinCore")
                if lang:
                    child(rdc, "language", lang, ns=DC)
                child(res, "parent", urn)
    etree.indent(root, space="  ")
    return etree.tostring(root, encoding="UTF-8", xml_declaration=True, pretty_print=True).decode(), len(seen)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    xml, n = build()
    if ap.parse_args().check:
        sys.exit(0 if OUT.exists() and OUT.read_text(encoding="utf-8") == xml else 1)
    OUT.write_text(xml, encoding="utf-8")
    print(f"{n} resources -> {OUT}")


if __name__ == "__main__":
    main()
