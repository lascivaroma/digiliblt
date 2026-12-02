"""Build `authors.tsv`, the author registry that drives collections (merged ids, French names, Biblissima).

Sources (harvested, then cached in scripts/cache/):
  * PerseusDL/catalog_data  -> which phi*/stoa* ids are the same author (alt_ids), VIAF, LCCN,
                               French name variants, "Pseudo-Author" marker, related authors
  * Wikidata (SPARQL, VIAF P214 / LCCN P244 / name search) -> QID, French label, Biblissima id (P11493),
                               IdRef (P269), BnF (P268)

    git clone --depth 1 https://github.com/PerseusDL/catalog_data /some/dir
    python scripts/build_authors.py --catalog-data /some/dir [--offline] [--only-new]

Existing rows are never overwritten: hand-edited cells in authors.tsv win (re-run adds new groups only).
Rows with method != viaf|lccn, or a missing fr_name/merge_key, carry review=yes.
"""
import argparse
import csv
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "scripts" / "cache" / "authors_wikidata.json"
OUT = ROOT / "authors.tsv"
SPARQL = "https://query.wikidata.org/sparql"
UA = "latinlit-registry/0.1 (canonical-latinLit fork; research tool)"
MADS = "{http://www.loc.gov/mads/v2}"
COLUMNS = ["dirs", "groupname", "kind", "pseudo_of", "qid", "biblissima", "viaf", "lccn", "fr_name", "la_name",
           "merge_key", "merged_id", "method", "review", "perseus_urn", "works"]
# Collections that are neither an author nor a pseudo-author: fr names by hand, never merged.
import corpus

COLLECTIVE = corpus.load()["collective"]


# ---------------------------------------------------------------- Perseus catalog_data
def load_perseus(catalog):
    """Index every MADS author record by the phi/stoa ids it declares (and by authority name)."""
    by_id, by_name = {}, {}
    for f in sorted((catalog / "mads").rglob("*.mads.xml")):
        m = parse_mads(f)
        for k in m["ids"]:
            by_id[k] = m
        by_name[m["name"]] = m
    return by_id, by_name


def parse_mads(path):
    t = etree.parse(str(path), etree.XMLParser(recover=True)).getroot()
    out = {"file": path.name, "viaf": "", "lccn": "", "fre": [], "pseudo": False, "related": [], "ids": [],
           "wiki": "", "name": "", "authority": "", "urn": ""}
    for n in t.iter(f"{MADS}authority"):
        parts = [p for p in n.iter(f"{MADS}namePart") if p.get("type") is None and p.text]
        date = next((p.text for p in n.iter(f"{MADS}namePart") if p.get("type") == "date" and p.text), "")
        if parts:
            out["name"] = parts[0].text.strip()
            out["authority"] = (out["name"] + " " + date).strip()
        for nm in n.iter(f"{MADS}name"):
            m = re.search(r"viaf/(\d+)", nm.get("valueURI", ""))
            if m:
                out["viaf"] = m.group(1)
    for u in t.iter(f"{MADS}url"):
        txt = (u.text or "").strip()
        m = re.search(r"viaf\.org/viaf/(\d+)", txt)
        if m and not out["viaf"]:
            out["viaf"] = m.group(1)
        m = re.search(r"lccn-([a-z]+)(\d*)-(\d+)$", txt)
        if m and not out["lccn"]:
            out["lccn"] = m.group(1) + (m.group(2) or "") + m.group(3).zfill(6 if len(m.group(1)) == 1 else 6)
        if "wikipedia.org/wiki/" in txt and "en.wikipedia" in txt and not out["wiki"]:
            out["wiki"] = urllib.parse.unquote(txt.split("/wiki/", 1)[1].split("#")[0]).replace("_", " ")
    for i in t.iter(f"{MADS}identifier"):
        v = (i.text or "").strip()
        ty = i.get("type")
        if ty == "lccn":
            out["lccn"] = re.sub(r"\s+", "", v)
        elif ty == "citeurn":
            out["urn"] = v
        elif ty in ("phi", "tlg") and re.fullmatch(r"\d+", v):
            out["ids"].append(f"{ty}{int(v):04d}")
        elif ty in ("stoa author", "stoa") and re.fullmatch(r"stoa\d{4}", v):
            out["ids"].append(v)
    for v in t.iter(f"{MADS}variant"):
        if v.get("lang") == "fre":
            parts = [p.text.strip().strip("\u200f") for p in v.iter(f"{MADS}namePart") if p.text]
            if parts:
                out["fre"].append(" ".join(parts))
    out["pseudo"] = any((f.text or "").strip() == "Pseudo-Author" for f in t.iter(f"{MADS}fieldOfActivity"))
    for r in t.iter(f"{MADS}related"):
        p = next((x.text for x in r.iter(f"{MADS}namePart") if x.get("type") is None and x.text), None)
        if p:
            out["related"].append(p.strip())
    return out


# ---------------------------------------------------------------- Wikidata
def http_json(url, params):
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params),
                                 headers={"Accept": "application/json", "User-Agent": UA})
    for attempt in range(8):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                data = json.load(r)
            time.sleep(1.0)  # be polite to the Wikimedia APIs
            return data
        except urllib.error.HTTPError as e:
            wait = int(e.headers.get("Retry-After", 0) or 0) if e.code in (429, 503) else 0
            time.sleep(max(wait + 1, 2 ** attempt))
        except Exception:
            time.sleep(2 ** attempt)
    raise RuntimeError(f"wikidata unreachable: {params}")


def load_cache():
    return json.load(open(CACHE, encoding="utf-8")) if CACHE.exists() else {}


def save_cache(c):
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    json.dump(c, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)


def sparql_by(prop, values, cache, tag):
    todo = [v for v in values if f"{tag}:{v}" not in cache]
    for i in range(0, len(todo), 80):
        chunk = todo[i:i + 80]
        q = f"""SELECT ?v ?i (SAMPLE(?fr) AS ?fr) (SAMPLE(?en) AS ?en) (SAMPLE(?b) AS ?b) (SAMPLE(?idref) AS ?idref) (SAMPLE(?bnf) AS ?bnf) (SAMPLE(?viaf) AS ?viaf) (SAMPLE(?h) AS ?h) WHERE {{
          VALUES ?v {{ {' '.join(json.dumps(x) for x in chunk)} }} ?i wdt:{prop} ?v .
          OPTIONAL {{ ?i rdfs:label ?fr FILTER(LANG(?fr)="fr") }} OPTIONAL {{ ?i rdfs:label ?en FILTER(LANG(?en)="en") }}
          OPTIONAL {{ ?i wdt:P11493 ?b }} OPTIONAL {{ ?i wdt:P269 ?idref }} OPTIONAL {{ ?i wdt:P268 ?bnf }} OPTIONAL {{ ?i wdt:P214 ?viaf }} OPTIONAL {{ ?i wdt:P31 wd:Q5 . BIND("1" AS ?h) }}
        }} GROUP BY ?v ?i"""
        res = http_json(SPARQL, {"query": q})["results"]["bindings"]
        found = {}
        for b in res:
            g = lambda k: b[k]["value"] if k in b else ""
            found.setdefault(g("v"), []).append({"qid": g("i").rsplit("/", 1)[-1], "fr": g("fr"), "en": g("en"),
                                                  "biblissima": g("b"), "idref": g("idref"), "bnf": g("bnf"), "viaf": g("viaf"), "human": bool(g("h"))})
        for v in chunk:
            cache[f"{tag}:{v}"] = found.get(v, [])
        save_cache(cache)


def wikipedia_qids(titles, cache):
    todo = [t for t in titles if f"wiki:{t}" not in cache]
    for i in range(0, len(todo), 40):
        chunk = todo[i:i + 40]
        res = http_json("https://www.wikidata.org/w/api.php", {"action": "wbgetentities", "sites": "enwiki", "titles": "|".join(chunk),
                                                               "props": "sitelinks", "sitefilter": "enwiki", "format": "json"})
        norm = {n["from"]: n["to"] for n in res.get("normalized", [])}
        # wbgetentities with `titles` returns entities in request order; map by position when titles are not echoed
        ents = [e for e in res.get("entities", {}).values()]
        for t in chunk:
            tt = norm.get(t, t)
            hit = next((e["id"] for e in ents if e.get("id", "").startswith("Q") and e.get("sitelinks", {}).get("enwiki", {}).get("title") == tt), "")
            cache[f"wiki:{t}"] = hit
        save_cache(cache)


def search_name(name, cache):
    key = f"name:{name}"
    if key in cache:
        return cache[key]
    res = http_json("https://www.wikidata.org/w/api.php", {"action": "wbsearchentities", "search": name, "language": "en",
                                                           "type": "item", "limit": 5, "format": "json"})
    cands = [{"qid": e["id"], "label": e.get("label", ""), "description": e.get("description", "")} for e in res.get("search", [])]
    cache[key] = cands
    save_cache(cache)
    return cands


def entity_details(qids, cache):
    todo = [q for q in qids if f"q:{q}" not in cache]
    for i in range(0, len(todo), 80):
        chunk = todo[i:i + 80]
        q = f"""SELECT ?i (SAMPLE(?fr) AS ?fr) (SAMPLE(?en) AS ?en) (SAMPLE(?b) AS ?b) (SAMPLE(?idref) AS ?idref) (SAMPLE(?bnf) AS ?bnf) (SAMPLE(?viaf) AS ?viaf) (SAMPLE(?h) AS ?h) WHERE {{
          VALUES ?i {{ {' '.join('wd:' + x for x in chunk)} }}
          OPTIONAL {{ ?i rdfs:label ?fr FILTER(LANG(?fr)="fr") }} OPTIONAL {{ ?i rdfs:label ?en FILTER(LANG(?en)="en") }}
          OPTIONAL {{ ?i wdt:P11493 ?b }} OPTIONAL {{ ?i wdt:P269 ?idref }} OPTIONAL {{ ?i wdt:P268 ?bnf }} OPTIONAL {{ ?i wdt:P214 ?viaf }} OPTIONAL {{ ?i wdt:P31 wd:Q5 . BIND("1" AS ?h) }}
        }} GROUP BY ?i"""
        for b in http_json(SPARQL, {"query": q})["results"]["bindings"]:
            g = lambda k: b[k]["value"] if k in b else ""
            cache["q:" + g("i").rsplit("/", 1)[-1]] = {"qid": g("i").rsplit("/", 1)[-1], "fr": g("fr"), "en": g("en"),
                                                         "biblissima": g("b"), "idref": g("idref"), "bnf": g("bnf"), "viaf": g("viaf"), "human": bool(g("h"))}
        save_cache(cache)


# ---------------------------------------------------------------- our groups
def our_groups():
    out = {}
    for d in sorted((ROOT / "data").iterdir()):
        cts = d / "__cts__.xml"
        if not cts.exists():
            continue
        names = etree.parse(str(cts)).getroot().xpath("//*[local-name()='groupname']")
        lat = [n for n in names if n.get("{http://www.w3.org/XML/1998/namespace}lang") == "eng"]
        out[d.name] = ((lat or names)[0].text or "").strip()
    return out


def slug(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def pick_entity(mads, name, cache, offline, forced=None):
    """Candidates from the Wikipedia sitelink, VIAF and LCCN. Keep humans that are not 'Pseudo-…';
    when sources disagree prefer the one with a Biblissima id, then VIAF/LCCN over the sitelink."""
    if forced:
        entity_details([forced], cache)
        return cache[f"q:{forced}"], "override"
    cands = []
    wq = cache.get(f"wiki:{mads.get('wiki')}") if mads.get("wiki") else ""
    if wq and f"q:{wq}" in cache:
        cands.append(("wikipedia", cache[f"q:{wq}"]))
    for tag in ("viaf", "lccn"):
        val = mads.get(tag)
        got = cache.get(f"{tag}:{val}") if val else None
        for g in got or []:
            cands.append((tag, g))
    ok = [(m, e) for m, e in cands if e.get("human") and not (e.get("fr") or e.get("en") or "").lower().startswith("pseudo")]
    if ok:
        qids = {e["qid"] for _, e in ok}
        pool = ok
        if len(qids) > 1:
            with_bib = [(m, e) for m, e in ok if e.get("biblissima")]
            pool = with_bib or ok
            pool = sorted(pool, key=lambda t: 0 if t[0] != "wikipedia" else 1)
        method = "+".join(sorted({m for m, e in ok if e["qid"] == pool[0][1]["qid"]}))
        if len({e["qid"] for _, e in pool}) > 1 or len(qids) > 1:
            method += "-conflict"
        return pool[0][1], method
    if not offline:
        for cand in search_name(re.sub(r",.*", "", name), cache)[:1]:
            entity_details([cand["qid"]], cache)
            return cache[f"q:{cand['qid']}"], "name-search"
    return None, ""


def load_overrides():
    path = ROOT / "authors_overrides.tsv"
    if not path.exists():
        return {}
    return {r["dir"]: r for r in csv.DictReader(open(path, encoding="utf-8"), delimiter="\t")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--catalog-data", required=True, type=Path)
    ap.add_argument("--offline", action="store_true", help="use cached Wikidata answers only")
    args = ap.parse_args()

    by_id, by_name = load_perseus(args.catalog_data)
    cache = load_cache()
    override = load_overrides()
    groups = our_groups()

    existing = {}
    if OUT.exists():
        for r in csv.DictReader(open(OUT, encoding="utf-8"), delimiter="\t"):
            for d in r["dirs"].split(","):
                existing[d] = r

    # cluster our dirs by Perseus author row (phi1017 + stoa0255 -> same row)
    clusters = {}
    for d, name in groups.items():
        row = by_id.get(d)
        key = row["file"] if row else f"local:{d}"
        clusters.setdefault(key, {"row": row, "dirs": [], "names": []})
        clusters[key]["dirs"].append(d)
        clusters[key]["names"].append(name)

    viafs = sorted({c["row"]["viaf"] for c in clusters.values() if c["row"] and c["row"].get("viaf")})
    lccns = sorted({c["row"]["lccn"] for c in clusters.values() if c["row"] and c["row"].get("lccn")})
    wikis = sorted({c["row"]["wiki"] for c in clusters.values() if c["row"] and c["row"].get("wiki")})
    if not args.offline:
        wikipedia_qids(wikis, cache)
        entity_details([q for q in (cache.get(f"wiki:{w}") for w in wikis) if q], cache)
        sparql_by("P214", viafs, cache, "viaf")
        sparql_by("P244", lccns, cache, "lccn")

    rows = []
    for key, c in clusters.items():
        if any(d in existing for d in c["dirs"]):
            continue
        row, name = c["row"], c["names"][0]
        mads = row or {}
        pseudo = bool(mads.get("pseudo")) or name.startswith("Pseudo")
        kind = "collective" if name in COLLECTIVE else ("pseudo" if pseudo else "author")
        hit, method = None, ""
        if kind == "author":
            hit, method = pick_entity(mads, name, cache, args.offline, override.get(c["dirs"][0], {}).get("qid"))
        ov = override.get(c["dirs"][0], {})
        fr = (hit or {}).get("fr", "") or ""
        if not fr and mads.get("fre"):
            fr = mads["fre"][0]
        if kind == "collective":
            fr = COLLECTIVE[name]
        fr = ov.get("fr_name") or fr
        la_name = (row or {}).get("name") or name
        pseudo_of = ov.get("pseudo_of", "")
        if kind == "pseudo" and not pseudo_of:
            rel = next((r for r in mads.get("related", []) if r in by_name and not by_name[r].get("pseudo")), "")
            parent = next((i for i in by_name[rel]["ids"] if i in groups), "") if rel else ""
            if parent:
                pseudo_of = parent
            elif name.lower().startswith("pseudo-"):
                pseudo_of = "?" + name[7:]
        biblissima = (hit or {}).get("biblissima", "")
        viaf = mads.get("viaf") or (hit or {}).get("viaf", "")
        merge_key = f"biblissima:{biblissima}" if biblissima else (f"viaf:{viaf}" if viaf else f"perseus:{key}")
        review = "yes" if (kind == "author" and (method in ("", "name-search") or "conflict" in method)) or not fr else ""
        rows.append({"dirs": ",".join(c["dirs"]), "groupname": " | ".join(dict.fromkeys(c["names"])), "kind": kind,
                     "pseudo_of": pseudo_of, "qid": (hit or {}).get("qid", ""), "biblissima": biblissima, "viaf": viaf,
                     "lccn": mads.get("lccn", ""), "fr_name": fr, "la_name": la_name, "merge_key": merge_key,
                     "merged_id": "", "method": method, "review": review, "perseus_urn": (row or {}).get("urn", "")})

    old = list(csv.DictReader(open(OUT, encoding="utf-8"), delimiter="\t")) if OUT.exists() else []
    have = {r["merged_id"] for r in old + rows}
    extra_path = ROOT / "authors_extra.tsv"
    if extra_path.exists():  # authors/pseudo-authors that live *inside* another group's directory: claimed per work
        for x in csv.DictReader(open(extra_path, encoding="utf-8"), delimiter="\t"):
            if x["merged_id"] in have:
                continue
            hit = None
            if x["qid"] and not args.offline:
                entity_details([x["qid"]], cache)
                hit = cache[f"q:{x['qid']}"]
            elif x["qid"]:
                hit = cache.get(f"q:{x['qid']}")
            rows.append({"dirs": x.get("dirs", ""), "groupname": x["groupname"], "kind": x["kind"], "pseudo_of": x["pseudo_of"],
                         "qid": x["qid"], "biblissima": (hit or {}).get("biblissima", ""), "viaf": x["viaf"] or (hit or {}).get("viaf", ""),
                         "lccn": "", "fr_name": x["fr_name"] or (hit or {}).get("fr", ""), "la_name": x["la_name"],
                         "merge_key": f"extra:{x['merged_id']}", "merged_id": x["merged_id"], "method": "extra", "review": "",
                         "perseus_urn": "", "works": x["works"]})
    allrows = old + rows
    # merged ids: same merge_key across several rows/dirs -> one id; else keep the single dir id
    mk = {}
    for r in allrows:
        mk.setdefault(r["merge_key"], []).append(r)
    for r in allrows:
        if r["merged_id"]:
            continue
        grp = mk[r["merge_key"]]
        dirs = sorted({d for g in grp for d in g["dirs"].split(",")})
        if r["kind"] == "pseudo":
            r["merged_id"] = "pseudo-" + slug(re.sub(r"^Pseudo-?\s*", "", r["la_name"] or r["groupname"]))
        elif len(dirs) > 1:
            r["merged_id"] = slug(re.sub(r",.*", "", r["la_name"] or r["groupname"]))
        else:
            r["merged_id"] = dirs[0]
    with open(OUT, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, COLUMNS, delimiter="\t", extrasaction="ignore")
        w.writeheader()
        w.writerows(allrows)
    print(f"{len(rows)} new rows, {len(allrows)} total, {sum(1 for r in allrows if r['review'])} to review -> {OUT}")


if __name__ == "__main__":
    main()
