from glob import glob
from lxml.etree import parse
from MyCapytain.common.constants import XPATH_NAMESPACES


files = sorted(glob("sources/dlt*.xml"))

data = ["\t".join(["File", "Author", "Title", "AuthorId", "Dates"])]
for file in files:
    try:
        with open(file) as f:
            xml = parse(f)
    except Exception as E:
        print(file+" is failing")
        raise E

    title = xml.xpath("//tei:titleStmt/tei:title", namespaces=XPATH_NAMESPACES)
    author = xml.xpath("//tei:titleStmt/tei:author", namespaces=XPATH_NAMESPACES)
    description = xml.xpath("//tei:sourceDesc", namespaces=XPATH_NAMESPACES)

    if len(title) == 0:
        raise Exception("There is not title for %s" % file)
    title = " ".join("".join(title[0].itertext()).split())

    author_id, dates = "", ""
    if len(author) == 0:
        name = "Anonyme"
    else:
        a = author[0]
        author_id = a.get("{http://www.w3.org/XML/1998/namespace}id", "")
        usual = a.xpath("tei:persName[@type='usualname']", namespaces=XPATH_NAMESPACES)
        full = a.xpath("tei:persName[@type='fullname']", namespaces=XPATH_NAMESPACES)
        usual = "".join(usual[0].itertext()).strip() if usual else ""
        full = "".join(full[0].itertext()).strip() if full else ""
        if usual:  # new site schema
            name = usual + (" (%s)" % full if full and full != usual else "")
            d = a.xpath("tei:date", namespaces=XPATH_NAMESPACES)
            if d:
                dates = "%s/%s" % (d[0].get("from", ""), d[0].get("to", ""))
        else:  # old schema: plain text
            name = (a.text or "").strip() or "Anonyme"
    data.append("\t".join([file, " ".join(name.split()), title, author_id, dates]))

with open("sources.csv", "w") as f:
    f.write("\n".join(data))
