# Biblissima profile adapter

`adapters/digiliblt-to-biblissima.xsl` turns the TEI files of this repository into files that are valid against the Biblissima profile
(RNG and Schematron) and give the same citable units under HookTest. Duets keep one reading and its tag; header lists of
people, places and organisations become notes next to the names.

    java -jar saxon.jar -xsl:xsl/biblissima/adapters/digiliblt-to-biblissima.xsl -s:data/.../file.xml -o:adapted.xml

The profile, the schema and the full tooling live in https://github.com/Biblissima-Textes-Global-Corpora/schema ; `common/` and
`modules/` are copies of its `xsl/common` and `xsl/modules` (XSLT 3.0).
