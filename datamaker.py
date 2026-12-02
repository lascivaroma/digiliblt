from csv import reader
import os
import re
from saxonche import PySaxonProcessor
import shutil
from lxml import etree
import sys
from tempfile import mkstemp
from shutil import move
from os import fdopen, remove

def replace(file_path, pattern, subst):
    #Create temp file
    fh, abs_path = mkstemp()
    with fdopen(fh,'w') as new_file:
        with open(file_path) as old_file:
            for line in old_file:
                new_file.write(line.replace(pattern, subst))
    #Remove original file
    remove(file_path)
    #Move new file
    move(abs_path, file_path)

textgroups = []
works = []

_proc = PySaxonProcessor(license=False)
_xslt = _proc.new_xslt30_processor()
_stylesheet = _xslt.compile_stylesheet(stylesheet_file="general.xsl")

FORCE = "--force" in sys.argv
NS = {"tei": "http://www.tei-c.org/ns/1.0"}
xpaths_dict = {}
no_refs = []


review = []


def is_chain(xpaths):
    for i, xp in enumerate(xpaths, 1):
        if "$%d" % i not in xp:
            return False
        if i > 1 and not xp.startswith(re.sub(r"\[@n='\$\d+'\]$", "", xpaths[i - 2])):
            return False
    return True


def build_refsdecl(path, xpaths):
    """cRefPattern block deepest level first; None if the xpaths match nothing in the source."""
    tree = etree.parse(path)
    if not is_chain(xpaths):
        # unrelated structures: keep the single-level xpath matching most nodes, flag for review
        single = [x for x in xpaths if "$2" not in x]
        counts = [len(tree.xpath("/" + re.sub(r"\[@n='\$\d+'\]", "[@n]", x), namespaces=NS)) for x in single]
        review.append(path)
        xpaths = [single[counts.index(max(counts))]] if single and max(counts) else []
    levels = []
    for i, xp in enumerate(xpaths, 1):
        probe = "/" + xp.replace("'$%d'" % i, "'$%d'" % i)
        probe = re.sub(r"\[@n='\$\d+'\]", "[@n]", probe)
        if not tree.xpath(probe, namespaces=NS):
            return None
        levels.append(xp)
    out = []
    for i in range(len(levels), 0, -1):
        out.append('          <cRefPattern n="unknown" matchPattern="{}" replacementPattern="#xpath(/{})"><p>This pointer pattern extracts level {}</p></cRefPattern>'.format(
            ".".join(["(\\w+)"] * i), levels[i - 1], i))
    return "\n".join(out)


with open("xpaths.csv") as f:
    xp = reader(f, delimiter="\t")
    next(xp)
    for line in xp:
        if line:
            xpaths_dict[line[0]] = [x for x in line[1:] if x]

_count = {}
with open("urns.csv") as f:
    for _l in reader(f, delimiter="\t"):
        if len(_l) > 5 and _l[0] and _l[1] and _l[0] != "URN Author":
            _count[(_l[0], _l[1])] = _count.get((_l[0], _l[1]), 0) + 1
DUPLICATES = {k for k, v in _count.items() if v > 1}
_seen_ed = {}

with open("urns.csv") as f:
    csv = reader(f, delimiter="\t")
    for line in csv:
        if len(line) == 0:
            continue
        try:
            textgroup, work, _, _, _, path, tgname, workname, *_ = tuple(line)
        except ValueError:
            print(line)
        if textgroup == "URN Author":
            continue
        if not textgroup or not work:
            print("No URN yet for", path)
            continue
        _seen_ed[(textgroup, work)] = _seen_ed.get((textgroup, work), 0) + 1
        ednum = _seen_ed[(textgroup, work)]
        edid = "digilibLT-lat%d" % ednum
        # If the author is anonymous, the textgroup == the work

        if tgname.lower().startswith("anony"):
            tgname = workname
        # Create textgroup
        if textgroup not in textgroups:
            textgroups.append(textgroup)
            if not os.path.exists("data/{}".format(textgroup)):
                os.makedirs("data/{}".format(textgroup))
                with open("data/{}/__cts__.xml".format(textgroup), "w") as tg:
                    tg.write("""<textgroup xmlns="http://chs.harvard.edu/xmlns/cts" urn="urn:cts:latinLit:{}">
    <groupname xml:lang="lat">{}</groupname>
</textgroup>""".format(textgroup, tgname))
        if (textgroup, work) not in works:
            works.append((textgroup, work))
            if ednum == 1 and (textgroup, work) in DUPLICATES and os.path.exists("data/{}/{}/__cts__.xml".format(textgroup, work)):
                os.remove("data/{}/{}/__cts__.xml".format(textgroup, work))
            if not os.path.exists("data/{}/{}/__cts__.xml".format(textgroup, work)):
                os.makedirs("data/{}/{}".format(textgroup, work), exist_ok=True)
                with open("data/{}/{}/__cts__.xml".format(textgroup, work), "w") as wk:
                    wk.write("""<work xmlns="http://chs.harvard.edu/xmlns/cts"
  groupUrn="urn:cts:latinLit:{tg}"
  urn="urn:cts:latinLit:{tg}.{wk}"
  xml:lang="lat"
>
    <title xml:lang="eng">{workname}</title>
    <edition 
      workUrn="urn:cts:latinLit:{tg}.{wk}" 
      urn="urn:cts:latinLit:{tg}.{wk}.digilibLT-lat1">
        <label xml:lang="lat">{workname}</label>
        <description xml:lang="lat">Edition from DigilibLT {digilibLT}</description>
    </edition>
</work>""".format(tg=textgroup, wk=work, workname=workname, digilibLT=path.split("/")[1]))
        elif ednum > 1:
            ed_xml = """    <edition
      workUrn="urn:cts:latinLit:{tg}.{wk}"
      urn="urn:cts:latinLit:{tg}.{wk}.{ed}">
        <label xml:lang="lat">{workname}</label>
        <description xml:lang="lat">Edition from DigilibLT {dl}</description>
    </edition>
""".format(tg=textgroup, wk=work, ed=edid, workname=workname, dl=path.split("/")[1])
            cts = "data/{}/{}/__cts__.xml".format(textgroup, work)
            txt = open(cts).read()
            if "." + edid + '"' not in txt:
                open(cts, "w").write(txt.replace("</work>", ed_xml + "</work>"))

        # Copy the file (existing outputs are kept unless --force: they were built with another toolchain)
        newfile = "data/{tg}/{wk}/{tg}.{wk}.{ed}.xml".format(tg=textgroup, wk=work, ed=edid)
        if os.path.exists(newfile) and not FORCE and (textgroup, work) not in DUPLICATES:
            continue
        _stylesheet.set_parameter("urn", _proc.make_string_value("urn:cts:latinLit:{tg}.{wk}.{ed}".format(tg=textgroup, wk=work, ed=edid)))
        _stylesheet.transform_to_file(source_file=path, output_file=newfile)
        block = build_refsdecl(path, xpaths_dict[path])
        if block is None:
            no_refs.append(path)
            block = ""
        replace(newfile, '<refsDecl n="CTS"/>', '<refsDecl n="CTS">\n{}\n         </refsDecl>'.format(block) if block else '')

os.makedirs("reports", exist_ok=True)
with open("reports/review_structure.tsv", "w") as fh:
    fh.write("\n".join(["file (non-nested n structures, one level kept)"] + review) + "\n")
with open("reports/no_citation_scheme.tsv", "w") as fh:
    fh.write("\n".join(["file"] + no_refs) + "\n")
