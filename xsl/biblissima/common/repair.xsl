<?xml version="1.0" encoding="UTF-8"?>
<!--
  Second pass of normalize.xsl: makes the result fit the content models of the schema.
  It runs on the already normalised tree, uses the generated list of allowed parent>child pairs
  ($allowed-children, see allowed-elements.xsl) and never drops text:
    - a note where notes are not allowed (quote, hi, name...) moves right after the enclosing element;
    - a paragraph holding blocks (ab, l, lg, ...) is split around them;
    - an inline element in a place that does not accept it is unwrapped;
    - an inline element holding a block is unwrapped;
    - divisions directly under text are put in a body.
  Passes are repeated until the tree no longer changes (at most 8).
-->
<xsl:stylesheet version="3.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform" xmlns:xs="http://www.w3.org/2001/XMLSchema"
  xmlns:map="http://www.w3.org/2005/xpath-functions/map" xmlns:tei="http://www.tei-c.org/ns/1.0" xmlns:bib="https://biblissima.fr/ns/profile"
  xmlns="http://www.tei-c.org/ns/1.0" exclude-result-prefixes="xs map bib tei">

  <xsl:mode name="repair" on-no-match="shallow-copy"/>

  <xsl:variable name="ac-map" as="map(xs:string, xs:boolean)" select="map:merge(for $t in $allowed-children return map{$t: true()})"/>
  <xsl:function name="bib:may" as="xs:boolean">
    <xsl:param name="parent" as="xs:string"/><xsl:param name="child" as="xs:string"/>
    <!-- div inside div is a recursive rule the generated list does not show -->
    <xsl:sequence select="map:contains($ac-map, concat($parent, '>', $child)) or ($child = 'div' and $parent = ('div', 'body'))"/>
  </xsl:function>
  <xsl:variable name="block-names" select="tokenize('div ab p lg l sp stage castList trailer head')"/>
  <xsl:variable name="inline-hosts" select="tokenize('p l ab head trailer stage')"/>

  <xsl:template name="repair">
    <xsl:param name="tree" as="node()"/>
    <xsl:param name="pass" as="xs:integer" select="1"/>
    <xsl:variable name="next"><xsl:apply-templates select="$tree" mode="repair"/></xsl:variable>
    <xsl:choose>
      <xsl:when test="$pass lt 8 and not(deep-equal($tree, $next))">
        <xsl:call-template name="repair"><xsl:with-param name="tree" select="$next"/><xsl:with-param name="pass" select="$pass + 1"/></xsl:call-template>
      </xsl:when>
      <xsl:otherwise><xsl:sequence select="$next"/></xsl:otherwise>
    </xsl:choose>
  </xsl:template>

  <!-- notes and empty milestones (lb, pb, cb, milestone): leave a place that refuses them, reappear right after the
       nearest ancestor whose parent accepts them -->
  <xsl:variable name="movable" select="tokenize('note lb pb cb milestone')"/>
  <xsl:function name="bib:refused" as="xs:boolean">
    <xsl:param name="m" as="element()"/>
    <xsl:sequence select="exists($m/parent::*) and local-name($m) = $movable and not(bib:may(local-name($m/parent::*), local-name($m)))"/>
  </xsl:function>
  <xsl:function name="bib:anchor" as="element()?">
    <xsl:param name="m" as="element()"/>
    <xsl:sequence select="($m/ancestor::*[bib:may(local-name(parent::*), local-name($m))])[last()]"/>
  </xsl:function>
  <xsl:function name="bib:moved" as="element()*">
    <xsl:param name="a" as="element()"/>
    <xsl:sequence select="$a//tei:*[bib:refused(.)][bib:anchor(.) is $a]"/>
  </xsl:function>
  <xsl:template match="tei:*[bib:refused(.)]" mode="repair"/>
  <xsl:template match="tei:*[exists(bib:moved(.))]" mode="repair" priority="5">
    <xsl:next-match/>
    <xsl:apply-templates select="bib:moved(.)" mode="hoist"/>
  </xsl:template>
  <xsl:mode name="hoist" on-no-match="shallow-copy"/>

  <!-- an inline element that holds a block (ab in hi...) is unwrapped -->
  <xsl:template match="tei:*[not(local-name() = ($block-names, 'body', 'text', 'TEI', 'note', 'quote'))][tei:*[local-name() = $block-names]]" mode="repair" priority="4">
    <xsl:apply-templates select="node()" mode="repair"/>
  </xsl:template>
  <xsl:template match="tei:quote[tei:*[local-name() = $block-names][not(bib:may('quote', local-name()))]]" mode="repair" priority="4">
    <xsl:apply-templates select="node()" mode="repair"/>
  </xsl:template>
  <!-- an inline element where the schema does not accept it -->
  <xsl:template match="tei:*[parent::tei:*[local-name() = ($inline-hosts, 'hi', 'foreign', 'name', 'ref', 'title', 'num', 'quote', 'seg', 'add', 'del', 'supplied', 'unclear', 'date', 'bibl', 'note')]]
      [not(local-name() = ($block-names, 'note', 'milestone', 'pb', 'cb', 'lb'))][not(bib:may(local-name(..), local-name()))]" mode="repair" priority="3">
    <xsl:apply-templates select="node()" mode="repair"/>
  </xsl:template>

  <!-- sp: the speaker comes first (a line break before it moves behind it); an sp without any speech gets an empty paragraph -->
  <xsl:template match="tei:sp[tei:speaker][tei:speaker/preceding-sibling::*][not(tei:speaker/preceding-sibling::*[not(local-name() = $movable)])]" mode="repair" priority="4">
    <sp>
      <xsl:apply-templates select="@*" mode="repair"/>
      <xsl:apply-templates select="tei:speaker[1]" mode="repair"/>
      <xsl:apply-templates select="node()[not(. is current()/tei:speaker[1])]" mode="repair"/>
    </sp>
  </xsl:template>
  <xsl:template match="tei:sp[not(tei:*[not(local-name() = ('speaker', 'milestone', 'pb', 'cb', 'lb', 'note'))])]" mode="repair" priority="3">
    <xsl:copy><xsl:apply-templates select="@* | node()" mode="repair"/><p/></xsl:copy>
  </xsl:template>
  <!-- lg: a head comes first (page breaks before it move behind it) -->
  <xsl:template match="tei:lg[tei:head[1]/preceding-sibling::*][not(tei:head[1]/preceding-sibling::*[not(local-name() = $movable)])]" mode="repair" priority="4">
    <lg>
      <xsl:apply-templates select="@*" mode="repair"/>
      <xsl:apply-templates select="tei:head[1]" mode="repair"/>
      <xsl:apply-templates select="node()[not(. is current()/tei:head[1])]" mode="repair"/>
    </lg>
  </xsl:template>
  <xsl:template match="tei:head[parent::tei:lg][preceding-sibling::*[not(local-name() = $movable)]]" mode="repair" priority="4">
    <note type="editorial"><xsl:apply-templates select="node()" mode="repair"/></note>
  </xsl:template>
  <xsl:template match="tei:stage[parent::tei:lg]" mode="repair" priority="4">
    <note type="editorial"><xsl:apply-templates select="node()" mode="repair"/></note>
  </xsl:template>

  <!-- a head that is not at the start of its division becomes a title paragraph -->
  <xsl:template match="tei:head[parent::tei:div or parent::tei:body][preceding-sibling::*[not(local-name() = ('head', 'milestone', 'note', 'pb', 'cb', 'lb'))]]" mode="repair" priority="4">
    <ab type="title"><xsl:apply-templates select="@xml:lang | node()" mode="repair"/></ab>
  </xsl:template>
  <!-- a block inside a line or a heading (stage in l...) is unwrapped -->
  <xsl:template match="tei:*[local-name() = $block-names][parent::tei:*[local-name() = ('l', 'head', 'trailer', 'stage', 'note')]][not(bib:may(local-name(..), local-name()))]" mode="repair" priority="3">
    <xsl:apply-templates select="node()" mode="repair"/>
  </xsl:template>

  <!-- a paragraph holding blocks is split around them -->
  <xsl:template match="tei:*[local-name() = ('p', 'ab')][tei:*[local-name() = $block-names][not(bib:may(local-name(current()), local-name()))]]" mode="repair" priority="4">
    <xsl:variable name="p" select="."/>
    <xsl:variable name="name" select="local-name()"/>
    <xsl:for-each-group select="node()" group-adjacent="exists(self::tei:*[local-name() = $block-names][not(bib:may($name, local-name()))])">
      <xsl:choose>
        <xsl:when test="current-grouping-key()"><xsl:apply-templates select="current-group()" mode="repair"/></xsl:when>
        <xsl:when test="current-group()[self::text()[normalize-space()] or self::tei:*[not(local-name() = ('pb','cb','lb','milestone'))]]">
          <xsl:element name="{$name}" namespace="http://www.tei-c.org/ns/1.0"><xsl:if test="position() = 1"><xsl:copy-of select="$p/@*"/></xsl:if><xsl:apply-templates select="current-group()" mode="repair"/></xsl:element>
        </xsl:when>
        <xsl:otherwise><xsl:apply-templates select="current-group()" mode="repair"/></xsl:otherwise>
      </xsl:choose>
    </xsl:for-each-group>
  </xsl:template>

  <!-- loose text or inline elements directly in a division are wrapped in ab (trailer once divisions have started) -->
  <xsl:function name="bib:loose" as="xs:boolean">
    <xsl:param name="n" as="node()"/>
    <xsl:sequence select="boolean($n[self::text()[normalize-space()] or self::tei:*[not(local-name() = ('pb','cb','lb','milestone','div','note','head','quote') or bib:may(local-name($n/parent::*), local-name()))]])"/>
  </xsl:function>
  <xsl:template match="tei:div[node()[bib:loose(.)]]" mode="repair" priority="4">
    <div>
      <xsl:apply-templates select="@*" mode="repair"/>
      <xsl:for-each-group select="node()" group-adjacent="exists(self::text()[normalize-space()] or self::tei:*[not(local-name() = ('pb','cb','lb','milestone','div','note','head','quote') or bib:may('div', local-name()))])
          or (not(self::tei:*) and (preceding-sibling::node()[1][self::tei:*][bib:loose(.)] or following-sibling::node()[1][self::tei:*][bib:loose(.)]))">
        <xsl:choose>
          <xsl:when test="current-grouping-key()">
            <xsl:element name="{if (current-group()[1]/preceding-sibling::tei:div) then 'trailer' else 'ab'}" namespace="http://www.tei-c.org/ns/1.0">
              <xsl:apply-templates select="current-group()" mode="repair"/>
            </xsl:element>
          </xsl:when>
          <xsl:otherwise><xsl:apply-templates select="current-group()" mode="repair"/></xsl:otherwise>
        </xsl:choose>
      </xsl:for-each-group>
    </div>
  </xsl:template>

  <!-- TEI: nothing but milestones, notes and a final trailer may follow a div. Other blocks after (or between) divisions
       move to the end of the preceding division, which keeps the text order and the number of divisions. -->
  <xsl:function name="bib:stray" as="xs:boolean">
    <xsl:param name="n" as="node()"/>
    <xsl:sequence select="boolean($n[self::tei:*][exists(preceding-sibling::tei:div)][not(local-name() = ('div', 'milestone', 'note', 'pb', 'cb', 'lb'))]
        [not(self::tei:trailer and empty(following-sibling::tei:div))])"/>
  </xsl:function>
  <xsl:template match="tei:*[local-name() = ('div', 'body')][tei:*[bib:stray(.)]]" mode="repair" priority="5">
    <xsl:copy>
      <xsl:apply-templates select="@*" mode="repair"/>
      <xsl:for-each-group select="node()" group-starting-with="tei:div">
        <xsl:choose>
          <xsl:when test="self::tei:div">
            <div>
              <xsl:apply-templates select="@*" mode="repair"/>
              <xsl:apply-templates select="node()" mode="repair"/>
              <xsl:apply-templates select="current-group()[position() gt 1][self::tei:*][bib:stray(.)]" mode="repair"/>
            </div>
            <xsl:apply-templates select="current-group()[position() gt 1][not(self::tei:*[bib:stray(.)])]" mode="repair"/>
          </xsl:when>
          <xsl:otherwise><xsl:apply-templates select="current-group()" mode="repair"/></xsl:otherwise>
        </xsl:choose>
      </xsl:for-each-group>
    </xsl:copy>
  </xsl:template>

  <!-- divisions beside the body (before or after it) are moved into it -->
  <xsl:template match="tei:text[tei:div]" mode="repair" priority="4">
    <text>
      <xsl:apply-templates select="@*" mode="repair"/>
      <xsl:apply-templates select="* except (tei:body, tei:div)" mode="repair"/>
      <body>
        <xsl:apply-templates select="tei:body/@*" mode="repair"/>
        <xsl:apply-templates select="tei:div[not(preceding-sibling::tei:body)], tei:body/node(), tei:div[preceding-sibling::tei:body]" mode="repair"/>
      </body>
    </text>
  </xsl:template>
</xsl:stylesheet>
