"""Convert CTS `refsDecl/cRefPattern` declarations to Dapytains `citeStructure`.

Idempotent and header-only: the text is spliced, never reserialised, so the rest of every file stays
byte-identical to upstream (keeps merges with PerseusDL/canonical-latinLit cheap).

    python scripts/refs_to_citestructure.py data            # convert in place
    python scripts/refs_to_citestructure.py data --check    # report only, exit 1 if something is left
    python scripts/refs_to_citestructure.py data/phi0959    # a subtree / a single file also works
"""
import argparse
import re
import sys
from pathlib import Path

REFSDECL_CTS = re.compile(r'[ \t]*<refsDecl\b[^>]*\bn="CTS"[^>]*>.*?</refsDecl>[ \t]*\n?', re.S)
REFSDECL_STATE = re.compile(r'[ \t]*<refsDecl\b(?![^>]*\bn=)[^>]*>(?:(?!</refsDecl>).)*?<refState\b.*?</refsDecl>[ \t]*\n?', re.S)
CREF = re.compile(r'<cRefPattern\b([^>]*?)/?>', re.S)
ATTR = re.compile(r'([\w:]+)="([^"]*)"')
N_PRED = re.compile(r"\[@n='\$(\d+)'\]")
N_IN_PRED = re.compile(r"(?:\s+and\s+)?@n='\$(\d+)'(?:\s+and\s+)?")
UPSTREAM = re.compile(r'([ \t]*)<refsDecl\b([^>]*\bxml:id="CTS"[^>]*)>\s*(<citeStructure\b[^>]*\buse="@xml:base"[^>]*>)(.*)</citeStructure>\s*</refsDecl>', re.S)
CS_OPEN = re.compile(r"<citeStructure\b([^>]*?)(/?)>")


def attrs(blob):
    return dict(ATTR.findall(blob))


COMMENT = re.compile(r"<!--.*?-->", re.S)


def mask_comments(text):
    """Blank out comments (same length) so commented-out refsDecl never match."""
    return COMMENT.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)


def top_spans(inner):
    spans, depth, start = [], 0, None
    for t in re.finditer(r"<citeStructure\b[^>]*?(/?)>|</citeStructure>", inner):
        if t.group(0).startswith("</"):
            depth -= 1
            if depth == 0:
                spans.append((start, t.end()))
        else:
            if depth == 0:
                start = t.start()
                if t.group(1):
                    spans.append((start, t.end()))
            if not t.group(1):
                depth += 1
    return spans


def paren_unions(block):
    """`a | b` -> `(a | b)`: Dapytains appends [@n=..] to the whole match, not to the last branch."""
    return re.sub(r'(\bmatch=")([^"(][^"]*? \| [^"]*)(")', r'\1(\2)\3', block)


def normalise_top(block, base):
    """Absolute match, no leading delim, and a unit (milestone[@unit='x'] -> x)."""
    tag = CS_OPEN.search(block).group(0)
    am = attrs(tag)
    new = tag
    match = am.get("match", "")
    if not match.startswith("/"):
        joined = base + match[1:] if match.startswith(".") else f"{base}/{match}"
        new = new.replace(f'match="{match}"', f'match="{joined}"', 1)
    new = re.sub(r'\sdelim="[^"]*"', "", new, count=1)
    if "unit" not in am:
        mu = re.search(r"milestone\[@unit='([^']+)'\]", match)
        if mu:
            new = new.replace("<citeStructure", f'<citeStructure unit="{re.sub(r"\\W+", "_", mu.group(1))}"', 1)
        elif re.search(r"(^|/)pb(\[|$)", match):
            new = new.replace("<citeStructure", '<citeStructure unit="page"', 1)
    return paren_unions(block.replace(tag, new, 1)), attrs(new).get("unit")


def unwrap_upstream(text):
    """Perseus wraps the real tree(s) in <citeStructure match="/TEI/text/body" use="@xml:base">, which
    Dapytains rejects. Hoist the children: absolute match, no leading delim, refsDecl default=true.
    Sibling trees (e.g. line + page/card) become one default tree plus named secondary
    <refsDecl n="unit"> trees, the way Dapytains declares several citation systems."""
    masked = mask_comments(text)
    m = UPSTREAM.search(masked)
    if not m:
        return None
    indent, rattrs, root_open, inner = m.groups()
    base = attrs(root_open).get("match", "").rstrip("/")
    spans = top_spans(inner)
    blocks = [normalise_top(inner[a:b], base) for a, b in spans]
    if not blocks:
        return "error: empty root citeStructure"
    cref_units = {n for n, _, _ in parse_patterns(masked)[1]}
    primary = next((i for i, (_, u) in enumerate(blocks) if u in cref_units), None)
    if primary is None:
        primary = next((i for i, (blk, _) in enumerate(blocks) if "milestone" not in blk.split("\n")[0]), 0)

    def fmt(blk):
        return "\n".join(l.rstrip() for l in blk.strip("\n").splitlines() if l.strip())
    out = f'{indent}<refsDecl{rattrs} default="true">\n{fmt(blocks[primary][0])}\n{indent}</refsDecl>'
    for i, (blk, unit) in enumerate(blocks):
        if i != primary:
            out += f'\n{indent}<refsDecl n="{unit or "secondary%d" % i}">\n{fmt(blk)}\n{indent}</refsDecl>'
    return text[:m.start()] + out + text[m.end():]


def parse_patterns(text):
    """-> list of (n, matchPattern, xpath) for the CTS refsDecl, deepest last."""
    m = REFSDECL_CTS.search(mask_comments(text))
    if not m:
        return None, []
    out = []
    for c in CREF.finditer(m.group(0)):
        a = attrs(c.group(1))
        rp = a.get("replacementPattern", "")
        xp = re.sub(r"^#xpath\((.*)\)$", r"\1", rp.strip(), flags=re.S).replace("tei:", "")
        out.append((a.get("n", ""), a.get("matchPattern", ""), xp))
    out.sort(key=lambda t: len(set(re.findall(r"\$(\d+)", t[2]))))
    return m, out


def split_levels(xpath, depth):
    """Cut the deepest xpath into `depth` (match, extra) steps, one per $k group."""
    levels, pos = [], 0
    for k in range(1, depth + 1):
        m = re.compile(r"(\[@n='\$%d'\])|(\[[^\]]*@n='\$%d'[^\]]*\])" % (k, k)).search(xpath, pos)
        if not m:
            raise ValueError(f"group ${k} not found in {xpath}")
        head = xpath[pos:m.start()]
        pred = m.group(0)
        if m.group(2):  # extra conditions share the predicate
            extra = N_IN_PRED.sub("", pred[1:-1]).strip()
            head += f"[{extra}]" if extra else ""
        levels.append(head)
        pos = m.end()
    if xpath[pos:].strip():
        raise ValueError(f"trailing xpath after last group: {xpath[pos:]}")
    return levels


def delim_between(match_pattern, k):
    """Literal separator before group k in e.g. `(\\w+).(\\w+)`; default '.'"""
    parts = re.split(r"\([^)]*\)", match_pattern)
    if k - 1 < len(parts):
        d = re.sub(r"\\(.)", r"\1", parts[k - 1])
        return d or "."
    return "."


def build(patterns, units_from_state):
    deepest = patterns[-1]
    depth = len(set(re.findall(r"\$(\d+)", deepest[2])))
    levels = split_levels(deepest[2], depth)
    names = {len(set(re.findall(r"\$(\d+)", p[2]))): p[0] for p in patterns}
    lines = []
    for k, head in enumerate(levels, 1):
        unit = names.get(k) or (units_from_state[k - 1] if k - 1 < len(units_from_state) else f"level{k}")
        if k > 1:
            head = "." + head if head.startswith(("/", "[")) else "./" + head
        d = f' delim="{delim_between(deepest[1], k)}"' if k > 1 else ""
        lines.append((f'<citeStructure match="{head}" use="@n" unit="{unit}"{d}', k))
    indent = "      "
    out, closing = [], []
    for (open_tag, k) in lines:
        out.append(f"{indent}{'  ' * (k - 1)}{open_tag}{'>' if k < len(lines) else ' />'}")
    for k in range(len(lines) - 1, 0, -1):
        out.append(f"{indent}{'  ' * (k - 1)}</citeStructure>")
    return "\n".join(out)


DEFAULT_DECL = re.compile(r'([ \t]*)(<refsDecl\b[^>]*\bdefault="true"[^>]*>)(.*?)(</refsDecl>)', re.S)


def apply_cref(text):
    """The cRefPattern is the precise declaration: (re)derive the default tree from it.
    Upstream's own citeStructure is frequently incomplete (e.g. Aeneid: no refs at all), so it is
    only kept where no cRefPattern exists, and for secondary trees (card/page milestones)."""
    masked = mask_comments(text)
    m, patterns = parse_patterns(text)
    d = DEFAULT_DECL.search(masked)
    if not m or not patterns or not d:
        return text, "no_cref" if (not patterns) else "no_default"
    states = [attrs(x)["unit"] for x in re.findall(r"<refState\b([^>]*)/?>", text) if "unit" in attrs(x)]
    try:
        body = build(patterns, states)
    except ValueError as e:
        return text, f"error: {e}"
    indent = d.group(1)
    body = "\n".join(indent + "  " + l.strip().replace("  ", "  ") if False else indent + "  " + l[6:] for l in body.splitlines())
    new = f"{indent}{d.group(2)}\n{body}\n{indent}{d.group(4)}"
    if text[d.start():d.end()] == new:
        return text, "already"
    return text[:d.start()] + new + text[d.end():], "from_cref"


def name_default(text):
    """The default tree is named explicitly: <refsDecl n="default" default="true"> (Dapytains' tree name)."""
    d = DEFAULT_DECL.search(mask_comments(text))
    if not d or re.search(r'\bn="', d.group(2)):
        return text, False
    tag = d.group(2).replace("<refsDecl", '<refsDecl n="default"', 1)
    return text[:d.start(2)] + tag + text[d.end(2):], True


XML_BASE = re.compile(r'(<(?:body|div|l)\b[^<>]*?)\s+xml:base="[^"]*"')
ANY_REFSDECL = re.compile(r'[ \t]*<refsDecl\b[^>]*?(?:/>|>.*?</refsDecl>)[ \t]*\n?', re.S)
TRANSLATION = re.compile(r"-(?!lat|grc)[a-z]{3}\d")


def strip_noise(text):
    """Once the default tree is derived: drop what only adds noise.
       * xml:base on body/div/l (Perseus passage URNs repeated on ~100k elements; nothing reads them)
       * refsDecl without citeStructure (cRefPattern, refState, TEI.2): the info now lives in citeStructure
       * xml:id="CTS" on the default refsDecl"""
    changed = False
    new = XML_BASE.sub(r"\1", text)
    changed |= new != text
    text = new
    masked = mask_comments(text)
    spans = [m.span() for m in ANY_REFSDECL.finditer(masked) if "<citeStructure" not in m.group(0)]
    for a, b in reversed(spans):
        text = text[:a] + text[b:]
        changed = True
    new = re.sub(r'(<refsDecl\b[^>]*?)\s+xml:id="CTS"', r"\1", text)
    changed |= new != text
    return new, changed


def convert(text):
    out, status = convert_shape(text)
    if status.startswith("error"):
        return out, status
    changed = status == "converted"
    out, st2 = apply_cref(out)
    changed = changed or st2 == "from_cref"
    out, named = name_default(out)
    if "<citeStructure" in out:  # never strip the old declarations of a file we could not convert
        out, stripped = strip_noise(out)
    else:
        stripped = False
    return out, ("converted" if changed or named or stripped else status)


def convert_shape(text):
    if re.search(r'<refsDecl\b[^>]*default="true"', text):
        return text, "already"
    if UPSTREAM.search(mask_comments(text)):
        out = unwrap_upstream(text)
        return (text, out) if out.startswith("error") else (out, "converted")
    m, patterns = parse_patterns(text)
    if not m or not patterns:
        return text, "no_cref"
    if re.search(r"<citeStructure\b", text):
        return text, "error: citeStructure present in an unknown shape"
    states = [attrs(s)["unit"] for s in re.findall(r"<refState\b([^>]*)/?>", text) if "unit" in attrs(s)]
    try:
        body = build(patterns, states)
    except ValueError as e:
        return text, f"error: {e}"
    new = f"      <refsDecl default=\"true\">\n{body}\n      </refsDecl>\n"
    text = text[:m.start()] + new + text[m.end():]
    text = REFSDECL_STATE.sub("", text, count=1)
    return text, "converted"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    files = []
    for p in map(Path, args.paths):
        files += [p] if p.is_file() else [f for f in sorted(p.rglob("*.xml")) if f.name not in ("__cts__.xml", "metadata.xml")]
    files = [f for f in files if not TRANSLATION.search(f.name)]  # translations are out of scope
    stats, bad = {}, []
    for f in files:
        text = f.read_text(encoding="utf-8")
        new, status = convert(text)
        key = status.split(":")[0]
        stats[key] = stats.get(key, 0) + 1
        if status not in ("converted", "already"):
            bad.append(f"{f}\t{status}")
        elif status == "converted" and not args.check:
            f.write_text(new, encoding="utf-8")
    print(stats)
    if bad:
        Path("reports").mkdir(exist_ok=True)
        Path("reports/no_refsdecl.tsv").write_text("\n".join(bad) + "\n", encoding="utf-8")
        print(f"{len(bad)} files need manual work -> reports/no_refsdecl.tsv")
    if args.check and (stats.get("converted") or bad):
        sys.exit(1)


if __name__ == "__main__":
    main()
