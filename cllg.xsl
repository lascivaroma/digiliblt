<?xml version="1.0" encoding="UTF-8"?>
<!--
  cllg.xsl - make the DigilibLT editions fit the Biblissima/CLLG TEI schema (cllg-tei.rng).
  Run after general.xsl (see scripts/to_cllg.py, which also validates). Idempotent.

  The schema is a strict TEI subset, so:
    header : notesStmt, creation, charDecl and an empty classDecl are dropped; projectDesc/editorialDecl
             paragraphs become <p> of encodingDesc; <author> is flattened to text (+ @from/@to).
    text   : q -> quote, said -> quote[@type=said], add -> seg[@type=add], graphic -> figure/p/ref[@type=image]
    scholia: the lemma of every scholion (div[@type=schol]/p[1]) is wrapped in <seg type="lemma">.
-->
<xsl:stylesheet version="3.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:local="urn:digiliblt:local"
    xmlns="http://www.tei-c.org/ns/1.0"
    xpath-default-namespace="http://www.tei-c.org/ns/1.0"
    exclude-result-prefixes="xs local">

  <xsl:output method="xml" indent="no" encoding="UTF-8"/>
  <xsl:mode on-no-match="shallow-copy"/>
  <xsl:strip-space elements="TEI teiHeader fileDesc titleStmt publicationStmt encodingDesc profileDesc"/>

  <!-- ===================== header ===================== -->
  <xsl:template match="notesStmt | profileDesc/creation | charDecl | classDecl[not(.//category)]"/>

  <xsl:template match="encodingDesc">
    <encodingDesc>
      <xsl:apply-templates select="@*"/>
      <xsl:apply-templates select="refsDecl | classDecl[.//category]"/>
      <xsl:apply-templates select="p | projectDesc/p | editorialDecl/p"/>
    </encodingDesc>
  </xsl:template>

  <xsl:template match="profileDesc[not(langUsage | particDesc)]"/>

  <xsl:template match="titleStmt/author[persName]">
    <xsl:variable name="usual" select="normalize-space(string-join(persName[@type = 'usualname'], ' '))"/>
    <xsl:variable name="full" select="normalize-space(string-join(persName[@type = 'fullname'], ' '))"/>
    <author>
      <xsl:copy-of select="@xml:id"/>
      <xsl:copy-of select="date[1]/(@from, @to)[matches(., '^[0-9]{4}$')]"/>
      <xsl:value-of select="$usual"/>
      <xsl:if test="$full != '' and $full != $usual"> (<xsl:value-of select="$full"/>)</xsl:if>
    </author>
  </xsl:template>

  <!-- ===================== text ===================== -->
  <xsl:template match="text//q">
    <quote><xsl:apply-templates select="@* | node()"/></quote>
  </xsl:template>
  <xsl:template match="text//said">
    <quote type="said"><xsl:apply-templates select="@* | node()"/></quote>
  </xsl:template>
  <xsl:template match="text//add">
    <seg type="add"><xsl:apply-templates select="@* | node()"/></seg>
  </xsl:template>
  <!-- stage directions / speakers outside a <sp> are not allowed in paragraphs -->
  <xsl:template match="text//stage[not(parent::sp)] | text//speaker[not(parent::sp)]">
    <seg type="{local-name()}"><xsl:apply-templates select="@* | node()"/></seg>
  </xsl:template>

  <!-- loose text directly inside a <div> that also holds blocks: wrap each run in <p> -->
  <xsl:variable name="blocks" select="('head','p','div','lg','l','sp','ab','list','figure','argument','opener','closer','salute','trailer','bibl','listPerson')"/>
  <xsl:template match="text//div[node()[self::text()[normalize-space()]] and *[local-name() = $blocks]]" priority="2">
    <div>
      <xsl:call-template name="top-div-type"/>
      <xsl:apply-templates select="@*"/>
      <xsl:for-each-group select="node()" group-adjacent="boolean(self::*[local-name() = $blocks])">
        <xsl:choose>
          <xsl:when test="current-grouping-key()"><xsl:apply-templates select="current-group()"/></xsl:when>
          <xsl:when test="current-group()[self::text()[normalize-space()] or self::*[not(local-name() = ('milestone','lb','pb','cb','gap','space','note'))]]">
            <p><xsl:apply-templates select="current-group()"/></p>
          </xsl:when>
          <xsl:otherwise><xsl:apply-templates select="current-group()"/></xsl:otherwise>
        </xsl:choose>
      </xsl:for-each-group>
    </div>
  </xsl:template>

  <!-- a top-level div of the body needs @type: one anonymous wrapper = the edition, several = text parts -->
  <xsl:template name="top-div-type">
    <xsl:if test="parent::body and not(@type)">
      <xsl:attribute name="type" select="if (count(../div) = 1 and not(@n)) then 'edition' else 'textpart'"/>
    </xsl:if>
  </xsl:template>
  <xsl:template match="text/body/div[not(@type)]" priority="1">
    <div>
      <xsl:call-template name="top-div-type"/>
      <xsl:apply-templates select="@* | node()"/>
    </div>
  </xsl:template>

  <!-- @subtype is only allowed with @type: the subtype becomes the type -->
  <xsl:template match="@subtype[not(../@type)]"><xsl:attribute name="type" select="."/></xsl:template>

  <xsl:template match="figure/graphic">
    <p><ref type="image" target="{@url}"/></p>
  </xsl:template>

  <!-- ===================== scholia: <seg type="lemma"> ===================== -->
  <!-- 1. the scholion starts with a highlighted word:   <hi>Lemma</hi> comment
       2. the first text node holds "lemma] comment"
       3. the first text node starts with upper-case words:   LEMMA WORDS comment -->
  <xsl:template match="div[@type = 'schol']/p[1]">
    <xsl:variable name="first" select="node()[not(self::text()[not(normalize-space())])][1]"/>
    <p>
      <xsl:apply-templates select="@*"/>
      <xsl:choose>
        <xsl:when test="$first/self::hi[@rend = ('italic', 'bold', 'expanded')]
                        or $first/self::*[self::supplied or self::unclear or self::hi][matches(., '^[\p{Lu}.,’''()·/\- ]*\p{Lu}[\p{Lu}.,’''()·/\- ]*$')]">
          <xsl:for-each select="node()">
            <xsl:choose>
              <xsl:when test=". is $first">
                <seg type="lemma"><xsl:apply-templates select="."/></seg>
              </xsl:when>
              <xsl:otherwise><xsl:apply-templates select="."/></xsl:otherwise>
            </xsl:choose>
          </xsl:for-each>
        </xsl:when>
        <xsl:when test="$first/self::text() and matches($first, '^\s*[^\]\[]{1,80}\]')">
          <xsl:for-each select="node()">
            <xsl:choose>
              <xsl:when test=". is $first"><xsl:copy-of select="local:split-bracket(.)"/></xsl:when>
              <xsl:otherwise><xsl:apply-templates select="."/></xsl:otherwise>
            </xsl:choose>
          </xsl:for-each>
        </xsl:when>
        <xsl:when test="$first/self::text() and matches($first, '^\s*[(\p{Lu}][\p{Lu}.,’''()·/\- ]*[\p{Lu}.,)’'']')">
          <xsl:for-each select="node()">
            <xsl:choose>
              <xsl:when test=". is $first"><xsl:copy-of select="local:split-upper(.)"/></xsl:when>
              <xsl:otherwise><xsl:apply-templates select="."/></xsl:otherwise>
            </xsl:choose>
          </xsl:for-each>
        </xsl:when>
        <xsl:otherwise><xsl:apply-templates select="node()"/></xsl:otherwise>
      </xsl:choose>
    </p>
  </xsl:template>

  <xsl:function name="local:split-bracket" as="node()*">
    <xsl:param name="t" as="text()"/>
    <xsl:analyze-string select="string($t)" regex="^(\s*)([^\]\[]{{1,80}}?)(\s*)(\].*)$" flags="s">
      <xsl:matching-substring>
        <xsl:value-of select="regex-group(1)"/>
        <seg type="lemma"><xsl:value-of select="regex-group(2)"/></seg>
        <xsl:value-of select="regex-group(3), regex-group(4)" separator=""/>
      </xsl:matching-substring>
      <xsl:non-matching-substring><xsl:value-of select="."/></xsl:non-matching-substring>
    </xsl:analyze-string>
  </xsl:function>

  <xsl:function name="local:split-upper" as="node()*">
    <xsl:param name="t" as="text()"/>
    <xsl:analyze-string select="string($t)" regex="^(\s*)([(\p{{Lu}}][\p{{Lu}}.,’'()·/\- ]*[\p{{Lu}}.,)’'])(.*)$" flags="s">
      <xsl:matching-substring>
        <xsl:value-of select="regex-group(1)"/>
        <seg type="lemma"><xsl:value-of select="regex-group(2)"/></seg>
        <xsl:value-of select="regex-group(3)"/>
      </xsl:matching-substring>
      <xsl:non-matching-substring><xsl:value-of select="."/></xsl:non-matching-substring>
    </xsl:analyze-string>
  </xsl:function>
</xsl:stylesheet>
