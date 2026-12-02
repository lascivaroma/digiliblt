"""Load an edition in Dapytains and count refs per tree (also tries get_passage on the first leaf)."""
import sys
sys.path.insert(0, "/home/tclerice/dev/MyDapytains")
from dapytains.tei.document import Document
from lxml import etree
d = Document(sys.argv[1])
def flat(ms):
    for m in ms:
        yield m
        yield from flat(m.children)
res = []
trees = [None] + [t for t in etree.parse(sys.argv[1]).xpath("//*[local-name()='refsDecl']/@n") if t != "default"]
for tr in trees:
    r = d.get_reffs(tree=tr) if tr else d.get_reffs()
    ms = list(flat(r.members if hasattr(r, "members") else r))
    leaf = next((m for m in ms if not m.children), None)
    if leaf is not None:
        d.get_passage(ref_or_start=leaf.ref, tree=tr) if tr else d.get_passage(ref_or_start=leaf.ref)
    res.append("%s=%d" % (tr or "default", len(ms)))
print(sys.argv[1].split("/")[-1], " ".join(res))
