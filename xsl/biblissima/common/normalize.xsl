<?xml version="1.0" encoding="UTF-8"?>
<!--
  Normalise any corpus TEI to the Biblissima profile (default preset).
  Per-corpus adapters in ../adapters import this file and override templates or parameters.

  Principles
  - Anything the profile does not allow is unwrapped (its text is kept) and reported with xsl:message.
  - Apparatus is reduced to the main reading (lem); see choice editorial.app (deferred).
  - Vocabularies are mapped through the tables below; what cannot be mapped is dropped, not guessed.
  - Nothing is invented for required header fields: a missing licence stays missing and fails validation.
  - Repositories without citeStructure are *assumed* to have one: a default is added (param cite-default).
-->
<xsl:stylesheet version="3.0"
  xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
  xmlns:xs="http://www.w3.org/2001/XMLSchema"
  xmlns:map="http://www.w3.org/2005/xpath-functions/map"
  xmlns:bib="https://biblissima.fr/ns/profile"
  xmlns:tei="http://www.tei-c.org/ns/1.0"
  xmlns="http://www.tei-c.org/ns/1.0"
  exclude-result-prefixes="xs map bib tei">

  <xsl:include href="allowed-elements.xsl"/>
  <xsl:include href="repair.xsl"/>
  <xsl:output method="xml" indent="no" encoding="UTF-8"/>
  <xsl:mode on-no-match="shallow-copy"/>

  <xsl:param name="cite-default" as="xs:boolean" select="true()"/>
  <xsl:param name="quiet" as="xs:boolean" select="true()"/>
  <!-- Set by an adapter ONLY when the repository states it (README / LICENSE). Never defaulted. -->
  <xsl:param name="licence-target" as="xs:string" select="''"/>
  <xsl:param name="licence-label" as="xs:string" select="''"/>
  <!-- Language of the whole repository when files declare none (adapter-level fact, not a guess per file). -->
  <xsl:param name="default-lang" as="xs:string" select="''"/>
  <xsl:param name="publisher-default" as="xs:string" select="''"/>

  <!-- ================================================================ vocabularies -->
  <xsl:variable name="lang-map" as="map(xs:string, xs:string)" select="map{
    'lat':'la','lt':'la','lalt':'la','eng':'en','fra':'fr','fre':'fr','deu':'de','ger':'de',
    'greek':'grc','grk':'grc','gre':'grc','xgrc':'grc','heb':'he','gre-x':'grc','la-Grek':'grc','grc-Latn':'grc',
    'spa':'es','ita':'it','cat':'ca','por':'pt'}"/>
  <xsl:variable name="rend-map" as="map(xs:string, xs:string)" select="map{
    'italic':'italic','italics':'italic','ital':'italic','i':'italic',
    'bold':'bold','gras':'bold','b':'bold',
    'superscript':'superscript','sup':'superscript','super':'superscript','exp':'superscript',
    'subscript':'subscript','sub':'subscript','underline':'underline','souligne':'underline',
    'smallcaps':'smallcaps','sc':'smallcaps','pmaj':'smallcaps','uppercase':'uppercase',
    'overline':'overline','spaced':'spaced','espacement':'spaced','letter-spacing':'spaced','expanded':'spaced',
    'rubricated':'rubricated','rubrique':'rubricated','c-red':'rubricated','color-red':'rubricated',
    'initial':'initial','initiale':'initial','lettrine':'initial','decorated-initial':'initial',
    'large':'large','very-large':'large','small':'small','line-through':'strikethrough','strikethrough':'strikethrough'}"/>
  <xsl:variable name="unit-map" as="map(xs:string, xs:string)" select="map{
    'para':'paragraph','paragraph':'paragraph','section':'section','subsection':'subsection','chapter':'chapter',
    'page':'page','ed1page':'page','ed2page':'page','altpage1':'page','pageseg':'page','column':'column','folio':'folio',
    'line':'line','teubner-line':'line','bekker-line':'line','verse':'verse','letter':'letter','quire':'quire',
    'kephalaion':'kephalaion','segmentation':'segmentation'}"/>
  <xsl:variable name="note-map" as="map(xs:string, xs:string)" select="map{
    'footnote':'footnote','foodnote':'footnote','footnote1':'footnote','marginal':'marginal','margin':'marginal','margial':'marginal',
    'editorial':'editorial','witness':'witness','witnesses':'witness','reference':'reference','philologique':'philological',
    'philological':'philological','person':'person','place':'place','org':'org'}"/>
  <xsl:variable name="reasons" select="tokenize('omitted lost illegible lacuna undefined')"/>
  <xsl:variable name="places" select="tokenize('above below margin inline overstrike')"/>
  <xsl:variable name="seg-types" select="tokenize('lemma enumerator speaker number paragraph head other')"/>

  <xsl:function name="bib:lang" as="xs:string">
    <xsl:param name="l" as="xs:string?"/>
    <xsl:sequence select="(map:get($lang-map, normalize-space($l)), normalize-space($l))[1]"/>
  </xsl:function>
  <!-- a language tag: 2-3 letters, then optional subtags (the schema checks the same) -->
  <xsl:function name="bib:valid-lang" as="xs:boolean">
    <xsl:param name="l" as="xs:string?"/>
    <xsl:sequence select="matches($l, '^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$')"/>
  </xsl:function>
  <!-- milestone/@unit: the recommended values are normalised (para -> paragraph); any other word is kept as it is -->
  <xsl:function name="bib:unit" as="xs:string">
    <xsl:param name="u" as="xs:string?"/>
    <xsl:variable name="v" select="normalize-space($u)"/>
    <xsl:sequence select="(map:get($unit-map, lower-case($v)), $v[matches(., '^[\w.:-]+$')], 'other')[1]"/>
  </xsl:function>
  <xsl:function name="bib:tokens" as="xs:string*">
    <xsl:param name="s" as="xs:string?"/>
    <xsl:sequence select="tokenize(lower-case(normalize-space($s)), '[\s;,]+')[. != '']"/>
  </xsl:function>
  <xsl:function name="bib:norm" as="xs:string">
    <xsl:param name="n" as="node()*"/>
    <xsl:sequence select="normalize-space(string-join($n, ' '))"/>
  </xsl:function>
  <xsl:template name="warn">
    <xsl:param name="m"/>
    <xsl:if test="not($quiet)"><xsl:message select="concat('[normalize] ', $m)"/></xsl:if>
  </xsl:template>

  <!-- two passes: the generic rules below, then repair.xsl (content models) -->
  <xsl:template match="/">
    <xsl:variable name="first"><xsl:apply-templates/></xsl:variable>
    <xsl:call-template name="repair"><xsl:with-param name="tree" select="$first"/></xsl:call-template>
  </xsl:template>

  <!-- ================================================================ attributes -->
  <xsl:template match="@*[namespace-uri() != '' and namespace-uri() != 'http://www.w3.org/XML/1998/namespace']"/>
  <!-- closed attribute lists: anything the profile does not declare on this element is dropped (generated list) -->
  <xsl:template match="@*[not(concat(local-name(..), '@', name()) = $allowed-attributes)]" priority="10"/>
  <xsl:template match="@xml:base | @id | @style | @default | @TEIform | @doctype | @full | @sample | @org | @part | @resp | @ana | @rendition | @facs[. = '']"/>
  <xsl:template match="@xml:lang | @ident[parent::tei:language]">
    <xsl:if test="bib:valid-lang(bib:lang(.))"><xsl:attribute name="{name()}" select="bib:lang(.)"/></xsl:if>
  </xsl:template>
  <xsl:template match="@n[starts-with(., 'urn:cts:')]"/>

  <!-- ================================================================ unknown elements -->
  <xsl:template match="*[not(namespace-uri() = 'http://www.tei-c.org/ns/1.0' and local-name() = $allowed-elements)]" priority="-0.5">
    <xsl:call-template name="warn"><xsl:with-param name="m" select="concat('unwrapped &lt;', name(), '&gt;')"/></xsl:call-template>
    <xsl:apply-templates select="node()"/>
  </xsl:template>
  <xsl:template match="tei:pc | tei:w | tei:g | tei:am | tei:caesura | tei:origDate"><xsl:apply-templates select="node()"/></xsl:template>
  <!-- ex = letters supplied by an expansion. Alone it becomes expan; inside abbr/expan it is just text. -->
  <xsl:template match="tei:ex[not(ancestor::tei:expan or ancestor::tei:abbr)]"><expan><xsl:apply-templates select="node()"/></expan></xsl:template>
  <xsl:template match="tei:ex"><xsl:apply-templates select="node()"/></xsl:template>
  <xsl:template match="processing-instruction() | comment()"/>
  <xsl:template match="tei:said"><quote type="direct"><xsl:apply-templates select="@xml:lang | node()"/></quote></xsl:template>

  <!-- ================================================================ apparatus: main reading only -->
  <xsl:template match="tei:app"><xsl:apply-templates select="tei:lem/node()"/></xsl:template>
  <xsl:template match="tei:rdg | tei:rdgGrp | tei:witDetail"/>

  <!-- ================================================================ choice -->
  <xsl:template match="tei:choice">
    <!-- context rules (generated): inside choice, a forbidden reading is dropped when its "when" reading is present -->
    <xsl:variable name="kids" select="*"/>
    <xsl:variable name="names" select="for $k in $kids return (if (local-name($k) = 'norm') then 'reg' else local-name($k))"/>
    <xsl:variable name="kept" select="$kids[not(some $x in $context-exclusions satisfies
        (tokenize($x, '\|')[1] = 'choice' and tokenize($x, '\|')[3] = (if (local-name(.) = 'norm') then 'reg' else local-name(.))
         and tokenize($x, '\|')[2] = $names))]"/>
    <xsl:choose>
      <xsl:when test="count($kept) ge 2">
        <choice><xsl:apply-templates select="@xml:lang"/><xsl:apply-templates select="$kept"/></choice>
      </xsl:when>
      <xsl:when test="count($kept) = 1">
        <xsl:apply-templates select="$kept"/>
      </xsl:when>
    </xsl:choose>
  </xsl:template>
  <xsl:template match="tei:sic[not(parent::tei:choice)]"><xsl:apply-templates select="node()"/></xsl:template>
  <xsl:template match="tei:expan[not(parent::tei:choice)]/@*[not(name() = 'xml:lang')]"/>
  <!-- norm is the normalised reading: reg in the profile -->
  <xsl:template match="tei:norm"><reg><xsl:apply-templates select="@xml:lang | node()"/></reg></xsl:template>
  <xsl:template match="tei:orig | tei:reg | tei:abbr | tei:expan | tei:sic | tei:corr">
    <xsl:copy><xsl:apply-templates select="@xml:lang | node()"/></xsl:copy>
  </xsl:template>

  <!-- ================================================================ closed vocabularies -->
  <xsl:template match="tei:hi">
    <xsl:variable name="r" select="distinct-values(for $t in bib:tokens(@rend) return map:get($rend-map, $t))"/>
    <xsl:choose>
      <xsl:when test="exists($r)"><hi rend="{string-join($r, ' ')}"><xsl:apply-templates select="@xml:lang | node()"/></hi></xsl:when>
      <xsl:otherwise><xsl:apply-templates select="node()"/></xsl:otherwise>
    </xsl:choose>
  </xsl:template>
  <xsl:template match="tei:milestone">
    <milestone unit="{bib:unit(@unit)}">
      <xsl:apply-templates select="@n | @ed"/>
    </milestone>
  </xsl:template>
  <xsl:template match="tei:note">
    <xsl:variable name="t" select="map:get($note-map, lower-case(normalize-space(@type)))"/>
    <note type="{($t, 'editorial')[1]}">
      <xsl:variable name="p" select="lower-case(normalize-space(@place))"/>
      <xsl:if test="$p = ('inline','margin','foot','end','above','below')"><xsl:attribute name="place" select="$p"/></xsl:if>
      <xsl:apply-templates select="@n | @xml:lang | @target | node()"/>
    </note>
  </xsl:template>
  <xsl:template match="tei:gap | tei:supplied">
    <xsl:variable name="r" select="lower-case(normalize-space(@reason))"/>
    <xsl:element name="{local-name()}" namespace="http://www.tei-c.org/ns/1.0">
      <xsl:attribute name="reason" select="if ($r = $reasons) then $r else 'undefined'"/>
      <xsl:if test="self::tei:gap and @unit = ('chars','lines','words')"><xsl:copy-of select="@unit, @quantity"/></xsl:if>
      <xsl:apply-templates select="@xml:lang | @n"/>
      <xsl:if test="not(self::tei:gap)"><xsl:apply-templates select="node()"/></xsl:if>
    </xsl:element>
    <!-- a gap is empty: what it contained (a description) stays as text right after it -->
    <xsl:if test="self::tei:gap"><xsl:apply-templates select="node()"/></xsl:if>
  </xsl:template>
  <!-- date/@when: W3C dates; short years are padded (-44 -> -0044), anything else is dropped (the text stays) -->
  <xsl:template match="tei:date">
    <xsl:variable name="w" select="normalize-space(@when)"/>
    <date>
      <xsl:choose>
        <xsl:when test="matches($w, '^-?\d+(-\d\d(-\d\d)?)?$')">
          <!-- the year has exactly four digits unless it needs more (-44 -> -0044, -00357 -> -0357) -->
          <xsl:attribute name="when" select="concat(if (starts-with($w, '-')) then '-' else '', format-number(xs:integer(replace(tokenize(replace($w, '^-', ''), '-')[1], '^0+(\d)', '$1')), '0000'), substring-after(replace($w, '^-', ''), tokenize(replace($w, '^-', ''), '-')[1]))"/>
        </xsl:when>
      </xsl:choose>
      <xsl:apply-templates select="@xml:lang | @n | node()"/>
    </date>
  </xsl:template>
  <xsl:template match="tei:unclear">
    <unclear>
      <xsl:if test="normalize-space(@reason) = ('damage','illegible','ink','other')"><xsl:copy-of select="@reason"/></xsl:if>
      <xsl:apply-templates select="node()"/>
    </unclear>
  </xsl:template>
  <xsl:template match="tei:add">
    <add>
      <xsl:if test="normalize-space(@place) = $places"><xsl:attribute name="place" select="normalize-space(@place)"/></xsl:if>
      <xsl:apply-templates select="node()"/>
    </add>
  </xsl:template>
  <xsl:template match="tei:seg">
    <xsl:choose>
      <xsl:when test="@type = $seg-types"><seg type="{@type}"><xsl:apply-templates select="@xml:lang | @n | node()"/></seg></xsl:when>
      <xsl:when test="@n and exists(ancestor::tei:TEI/tei:teiHeader//(tei:cRefPattern/@replacementPattern | tei:citeStructure/@match)[contains(., 'seg')])">
        <!-- the citation scheme counts these segs: they stay (type other) so the references do not change -->
        <seg type="other"><xsl:apply-templates select="@xml:lang | @n | node()"/></seg>
      </xsl:when>
      <xsl:when test="bib:valid-lang(bib:lang(@xml:lang))"><foreign xml:lang="{bib:lang(@xml:lang)}"><xsl:apply-templates select="node()"/></foreign></xsl:when>
      <xsl:otherwise><xsl:apply-templates select="node()"/></xsl:otherwise>
    </xsl:choose>
  </xsl:template>
  <xsl:template match="tei:foreign">
    <xsl:variable name="l" select="bib:lang((@xml:lang, 'und')[1])"/>
    <xsl:choose>
      <xsl:when test="bib:valid-lang($l)"><foreign xml:lang="{$l}"><xsl:apply-templates select="node()"/></foreign></xsl:when>
      <xsl:otherwise><xsl:apply-templates select="node()"/></xsl:otherwise>
    </xsl:choose>
  </xsl:template>
  <xsl:template match="tei:quote">
    <quote>
      <xsl:if test="normalize-space(@type) = ('direct','lemma','poetry','prose','blockquote')"><xsl:copy-of select="@type"/></xsl:if>
      <xsl:apply-templates select="@xml:lang | node()"/>
    </quote>
  </xsl:template>
  <xsl:template match="tei:lg">
    <lg>
      <xsl:if test="normalize-space(@type) = ('stanza','couplet','tercet','quatrain','sonnet','strophe','refrain','other')"><xsl:copy-of select="@type"/></xsl:if>
      <xsl:apply-templates select="@n | @xml:lang | node()"/>
    </lg>
  </xsl:template>
  <xsl:template match="tei:ref">
    <ref>
      <xsl:copy-of select="@target"/>
      <xsl:if test="normalize-space(@type) = ('locator','bibliographic','link')"><xsl:copy-of select="@type"/></xsl:if>
      <xsl:apply-templates select="@xml:lang | node()"/>
    </ref>
  </xsl:template>
  <xsl:template match="tei:ab">
    <ab>
      <xsl:if test="normalize-space(@type) = ('rubric','lacuna','incipit','explicit','title','other')"><xsl:copy-of select="@type"/></xsl:if>
      <xsl:apply-templates select="@n | @xml:lang | node()"/>
    </ab>
  </xsl:template>
  <xsl:template match="tei:pb | tei:cb | tei:lb">
    <xsl:copy>
      <xsl:variable name="e" select="local-name()"/>
      <xsl:copy-of select="(@n | @ed | @facs | @xml:id)[concat($e, '@', name()) = $allowed-attributes]"/>
      <xsl:if test="@break = 'no' and concat($e, '@break') = $allowed-attributes"><xsl:copy-of select="@break"/></xsl:if>
    </xsl:copy>
  </xsl:template>
  <xsl:template match="tei:lb[@type = ('paragraph','para')]"/>
  <!-- the profile has no lists: a list is one ab (it keeps counting as one unit in citation schemes), items follow each other -->
  <xsl:template match="tei:list"><ab><xsl:apply-templates select="@n | @xml:lang | node()"/></ab></xsl:template>
  <xsl:template match="tei:item"><xsl:apply-templates select="node()"/><xsl:text> </xsl:text></xsl:template>
  <xsl:template match="tei:space"/>
  <!-- no figures in the profile: what they say (figDesc, caption) stays as an editorial note, which citation schemes do not count -->
  <xsl:template match="tei:figure"><note type="editorial"><xsl:apply-templates select="tei:figDesc/node() | tei:head/node() | text()"/></note></xsl:template>
  <xsl:template match="tei:sp"><sp><xsl:copy-of select="@who[substring-after(., '#') = ancestor::tei:text//@xml:id]"/><xsl:apply-templates select="@xml:lang | node()"/></sp></xsl:template>
  <xsl:template match="tei:name">
    <name>
      <xsl:copy-of select="@ref"/>
      <xsl:attribute name="type" select="(@type[normalize-space(.) = ('person','place','org','other')], 'other')[1]"/>
      <xsl:apply-templates select="node()"/>
    </name>
  </xsl:template>
  <!-- persName, placeName, orgName do not exist in the profile: they become name with a type -->
  <xsl:template match="tei:persName | tei:placeName | tei:orgName">
    <name type="{if (self::tei:persName) then 'person' else if (self::tei:placeName) then 'place' else 'org'}"><xsl:copy-of select="@ref | @xml:id"/><xsl:apply-templates select="node()"/></name>
  </xsl:template>

  <!-- ================================================================ divisions -->
  <xsl:template match="tei:div">
    <!-- @type and @subtype are free text; only spaces are tidied (case is kept: citeStructure paths may test these values) -->
    <xsl:variable name="t" select="replace(normalize-space(@type), '\s+', '-')"/>
    <xsl:variable name="st" select="replace(normalize-space(@subtype), '\s+', '-')"/>
    <div>
      <xsl:attribute name="type" select="if ($t != '') then $t else 'textpart'"/>
      <xsl:if test="$st != ''"><xsl:attribute name="subtype" select="$st"/></xsl:if>
      <xsl:apply-templates select="@n[not(starts-with(., 'urn:'))] | @xml:lang"/>
      <xsl:call-template name="wrap-loose"><xsl:with-param name="nodes" select="node()"/></xsl:call-template>
    </div>
  </xsl:template>

  <!-- A div cannot hold bare text: runs of text and inline elements are wrapped in ab. -->
  <xsl:variable name="blocks" select="tokenize('div head p ab lg l sp stage note castList list table trailer')"/>
  <xsl:template name="wrap-loose">
    <xsl:param name="nodes" as="node()*"/>
    <xsl:for-each-group select="$nodes" group-adjacent="not(self::tei:*[local-name() = $blocks])">
      <xsl:choose>
        <xsl:when test="current-grouping-key() and (current-group()[self::text()[normalize-space()] or self::tei:*[not(local-name() = ('pb','cb','lb','milestone'))]])">
          <xsl:element name="{if (current-group()[1]/preceding-sibling::tei:div) then 'trailer' else 'ab'}" namespace="http://www.tei-c.org/ns/1.0">
            <xsl:apply-templates select="current-group()"/>
          </xsl:element>
        </xsl:when>
        <xsl:otherwise><xsl:apply-templates select="current-group()"/></xsl:otherwise>
      </xsl:choose>
    </xsl:for-each-group>
  </xsl:template>

  <!-- body: its divisions are kept as they are -->
  <xsl:template match="tei:body">
    <body><xsl:call-template name="wrap-loose"><xsl:with-param name="nodes" select="node()"/></xsl:call-template></body>
  </xsl:template>

  <!-- ================================================================ header -->
  <xsl:function name="bib:resp-key" as="xs:string">
    <xsl:param name="t" as="xs:string"/>
    <xsl:variable name="s" select="lower-case($t)"/>
    <xsl:sequence select="
      if (matches($s, 'fund|financ|sponsor')) then 'funding'
      else if (matches($s, 'encod|codage|balis|markup|tei')) then 'encoding'
      else if (matches($s, 'transcr|saisie|keying')) then 'transcription'
      else if (matches($s, 'correct|relecture|proofread|revis')) then 'correction'
      else if (matches($s, 'convert|conversion')) then 'conversion'
      else if (matches($s, 'supervis|direct|princip|coordin')) then 'supervision'
      else if (matches($s, 'transl|traduc')) then 'translation'
      else 'edition'"/>
  </xsl:function>

  <xsl:template match="tei:teiHeader">
    <xsl:variable name="fd" select="tei:fileDesc"/>
    <teiHeader>
      <fileDesc>
        <titleStmt>
          <title><xsl:value-of select="bib:norm(($fd/tei:titleStmt/tei:title)[1])"/></title>
          <author><xsl:value-of select="bib:norm(($fd/tei:titleStmt/tei:author[1]/tei:persName, $fd/tei:titleStmt/tei:author[1]/tei:name, $fd/tei:titleStmt/tei:author[1])[1])"/></author>
          <xsl:for-each select="$fd/tei:titleStmt/tei:editor[normalize-space()][position() le 3]">
            <editor><xsl:value-of select="bib:norm(.)"/></editor>
          </xsl:for-each>
          <xsl:for-each select="$fd/tei:titleStmt/tei:respStmt[tei:resp and (tei:persName or tei:name or tei:orgName)]">
            <respStmt>
              <resp key="{bib:resp-key(string((tei:resp)[1]))}"><xsl:value-of select="bib:norm((tei:resp)[1])"/></resp>
              <xsl:choose>
                <xsl:when test="tei:orgName"><name type="org"><xsl:value-of select="bib:norm((tei:orgName)[1])"/></name></xsl:when>
                <xsl:otherwise><name type="person"><xsl:value-of select="bib:norm((tei:persName | tei:name)[1])"/></name></xsl:otherwise>
              </xsl:choose>
            </respStmt>
          </xsl:for-each>
          <xsl:if test="not($fd/tei:titleStmt/tei:respStmt[tei:resp and (tei:persName or tei:name or tei:orgName)]) and $fd/tei:titleStmt/tei:editor[normalize-space()]">
            <!-- no usable respStmt: the editor is credited as responsible for the edition -->
            <respStmt><resp key="edition">Edited by</resp><name type="person"><xsl:value-of select="bib:norm(($fd/tei:titleStmt/tei:editor)[1])"/></name></respStmt>
          </xsl:if>
          <xsl:if test="not($fd/tei:titleStmt/tei:respStmt[tei:resp and (tei:persName or tei:name or tei:orgName)]) and not($fd/tei:titleStmt/tei:editor[normalize-space()])">
            <!-- authors after the first (translators, contributors...) are credited with the role they carry -->
            <xsl:for-each select="$fd/tei:titleStmt/tei:author[position() gt 1][tei:persName or tei:name or tei:orgName][position() le 5]">
              <respStmt><resp key="{bib:resp-key(string((tei:roleName)[1]))}"><xsl:value-of select="(bib:norm(tei:roleName[1])[. != ''], 'Contributor')[1]"/></resp>
                <name type="{if (tei:orgName and not(tei:persName | tei:name)) then 'org' else 'person'}"><xsl:value-of select="bib:norm((tei:persName, tei:name, tei:orgName)[1])"/></name></respStmt>
            </xsl:for-each>
          </xsl:if>
        </titleStmt>
        <publicationStmt>
          <publisher><xsl:value-of select="bib:norm(($fd/tei:publicationStmt/tei:publisher, $fd/tei:publicationStmt/tei:authority, $publisher-default[. != ''])[1])"/></publisher>
          <xsl:for-each select="$fd/tei:publicationStmt/tei:idno[not(starts-with(normalize-space(.), 'urn:cts')) and normalize-space()][1]">
            <idno type="{if (@type = ('shelfmark','urn','isbn','doi','filename')) then @type else 'other'}"><xsl:value-of select="normalize-space(.)"/></idno>
          </xsl:for-each>
          <xsl:variable name="lic" select="($fd/tei:publicationStmt//tei:licence[@target or .//@target])[1]"/>
          <xsl:variable name="ref" select="($fd/tei:publicationStmt/tei:availability//tei:ref[@target])[1]"/>
          <xsl:choose>
            <xsl:when test="$lic">
              <availability><licence target="{($lic/@target, $lic//@target)[1]}"><xsl:value-of select="bib:norm($lic/text()[normalize-space()])"/></licence></availability>
            </xsl:when>
            <xsl:when test="$ref">
              <availability><licence target="{$ref/@target}"><xsl:value-of select="bib:norm(($ref/text()[normalize-space()], $ref/@target)[1])"/></licence></availability>
            </xsl:when>
            <xsl:when test="$licence-target != ''">
              <availability><licence target="{$licence-target}"><xsl:value-of select="$licence-label"/></licence></availability>
            </xsl:when>
          </xsl:choose>
        </publicationStmt>
        <sourceDesc><xsl:call-template name="source-desc"><xsl:with-param name="sd" select="$fd/tei:sourceDesc"/></xsl:call-template></sourceDesc>
      </fileDesc>
      <encodingDesc>
        <xsl:variable name="cs" select="tei:encodingDesc/tei:refsDecl[tei:citeStructure]"/>
        <xsl:choose>
          <xsl:when test="$cs">
            <!-- every citation tree is kept (HookTest names them by @n); the default one comes first -->
            <xsl:for-each select="$cs">
              <xsl:sort select="if (@default = 'true') then 0 else 1" data-type="number"/>
              <xsl:variable name="rd" select="."/>
              <xsl:variable name="top" select="tei:citeStructure[1]"/>
              <!-- a root level identified by xml:base (the work URN) is not part of the profile: each of its children becomes a tree -->
              <xsl:variable name="promoted" select="contains($top/@use, 'xml:base') and exists($top/tei:citeStructure)"/>
              <xsl:for-each select="if ($promoted) then $top/tei:citeStructure else $top">
                <refsDecl>
                  <xsl:choose>
                    <xsl:when test="$promoted and count($top/tei:citeStructure) gt 1"><xsl:attribute name="n" select="(@unit, @n, concat('tree', position()))[1]"/></xsl:when>
                    <xsl:otherwise><xsl:copy-of select="$rd/@n"/></xsl:otherwise>
                  </xsl:choose>
                  <xsl:choose>
                    <xsl:when test="$promoted">
                      <citeStructure unit="{replace((@unit, 'textpart')[1], '[^\p{L}\p{N}_]', '_')}" match="{bib:cite-path(if (starts-with(@match, '/')) then @match else concat($top/@match, if (starts-with(@match, './')) then substring(@match, 2) else concat('/', @match)))}" use="{bib:cite-path((@use, '@n')[1])}">
                        <xsl:apply-templates select="tei:citeStructure" mode="cite"/>
                      </citeStructure>
                    </xsl:when>
                    <xsl:otherwise><xsl:apply-templates select="." mode="cite"/></xsl:otherwise>
                  </xsl:choose>
                </refsDecl>
              </xsl:for-each>
            </xsl:for-each>
          </xsl:when>
          <xsl:when test="exists(bib:cref-take(.., bib:cref-levels(tei:encodingDesc/tei:refsDecl[tei:cRefPattern])))">
            <!-- only cRefPattern: same references, written as citeStructure -->
            <refsDecl><xsl:call-template name="cref-cite"><xsl:with-param name="levels" select="bib:cref-take(.., bib:cref-levels(tei:encodingDesc/tei:refsDecl[tei:cRefPattern]))"/></xsl:call-template></refsDecl>
          </xsl:when>
          <xsl:when test="$cite-default">
            <!-- repository without citeStructure: assumed to have one (see header comment) -->
            <refsDecl><xsl:call-template name="cref-cite"><xsl:with-param name="levels" select="bib:struct-levels(../tei:text/tei:body)"/></xsl:call-template></refsDecl>
          </xsl:when>
        </xsl:choose>
      </encodingDesc>
      <profileDesc>
        <langUsage>
          <!-- languages declared in the header, else those of the edition div(s) -->
          <xsl:for-each select="distinct-values(for $l in (tei:profileDesc/tei:langUsage/tei:language/@ident, ../tei:text/tei:body/tei:div/@xml:lang, $default-lang[. != '']) return bib:lang($l))">
            <language ident="{.}"><xsl:value-of select="."/></language>
          </xsl:for-each>
        </langUsage>
      </profileDesc>
      <revisionDesc>
        <xsl:for-each select="(tei:revisionDesc/tei:change)[position() le 3]">
          <change when="{(@when, @date, substring(string(current-date()), 1, 10))[1]}" who="{(@who, '#unknown')[1]}"><xsl:value-of select="bib:norm(.)"/></change>
        </xsl:for-each>
        <xsl:if test="not(tei:revisionDesc/tei:change)">
          <change when="{substring(string(current-date()), 1, 10)}" who="#unknown">Normalised to the Biblissima profile.</change>
        </xsl:if>
      </revisionDesc>
    </teiHeader>
  </xsl:template>

  <!--
    cRefPattern -> citeStructure. The pattern with the most $n groups gives the levels; each level is one
    path step carrying [@x='$n'] (use = @x, match = the steps since the previous level, predicate removed).
    A level is a map(match, use, unit, delim).
  -->
  <!-- path -> steps; an empty token after another one marks // : the next step is then a descendant step ("/p") -->
  <xsl:function name="bib:steps" as="xs:string*">
    <xsl:param name="path" as="xs:string"/>
    <xsl:variable name="tok" select="tokenize($path, '/')"/>
    <xsl:sequence select="for $i in 1 to count($tok) return if ($tok[$i] = '') then () else concat(if ($i gt 2 and $tok[$i - 1] = '') then '/' else '', $tok[$i])"/>
  </xsl:function>
  <xsl:function name="bib:cref-levels" as="map(*)*">
    <xsl:param name="decls" as="element()*"/>
    <xsl:variable name="pats" select="$decls/tei:cRefPattern[starts-with(@replacementPattern, '#xpath(')]"/>
    <xsl:variable name="best" select="sort($pats, (), function($p) { - count(tokenize($p/@replacementPattern, '\$\d+')) })[1]"/>
    <xsl:variable name="path" select="replace(replace(string($best/@replacementPattern), '^#xpath\((.*)\)$', '$1'), 'tei:', '')"/>
    <xsl:variable name="steps" select="bib:steps($path)"/>
    <xsl:if test="$best and exists($steps[matches(., '\$\d')])">
      <xsl:variable name="delims" select="($decls/tei:refState/@delim, '.')[1]"/>
      <xsl:for-each select="$steps[matches(., '\$\d')]">
        <xsl:variable name="i" select="position()"/>
        <xsl:variable name="pos" select="index-of($steps, .)[1]"/>
        <xsl:variable name="prev" select="if ($i = 1) then 0 else index-of($steps, ($steps[matches(., '\$\d')])[$i - 1])[1]"/>
        <xsl:variable name="mine" select="$steps[position() gt $prev and position() le $pos]"/>
        <xsl:variable name="use" select="replace(., '^.*\[(@[\w:]+)\s*=\s*[''&quot;]\$\d+[''&quot;]\].*$', '$1')"/>
        <xsl:variable name="clean" select="replace(., '\[@[\w:]+\s*=\s*[''&quot;]\$\d+[''&quot;]\]', '')"/>
        <xsl:variable name="m" select="string-join((($mine[position() lt last()]), $clean), '/')"/>
        <xsl:sequence select="map{'match': (if ($i = 1) then concat('/', $m) else $m), 'use': (if (starts-with($use, '@')) then $use else '@n'),
          'unit': string(($pats[count(tokenize(@replacementPattern, '\$\d+')) - 1 = $i]/@n[. != 'unknown'], 'textpart')[1]), 'delim': $delims}"/>
      </xsl:for-each>
    </xsl:if>
  </xsl:function>
  <!-- does the converted pattern select anything in this document? (plain child steps only, as cRefPattern use them) -->
  <!-- the deepest levels of the pattern that really select something in this document (a pattern may be deeper than the text) -->
  <xsl:function name="bib:cref-take" as="map(*)*">
    <xsl:param name="tei" as="element()"/>
    <xsl:param name="levels" as="map(*)*"/>
    <xsl:variable name="k" select="(reverse(1 to count($levels))[bib:cref-hits($tei, subsequence($levels, 1, .))])[1]"/>
    <xsl:sequence select="if (exists($k)) then subsequence($levels, 1, $k) else ()"/>
  </xsl:function>
  <xsl:function name="bib:cref-hits" as="xs:boolean">
    <xsl:param name="tei" as="element()"/>
    <xsl:param name="levels" as="map(*)*"/>
    <xsl:variable name="steps" select="for $l in $levels return bib:steps($l?match)"/>
    <xsl:variable name="last" select="$levels[last()]?use"/>
    <xsl:sequence select="exists(bib:walk($tei, subsequence($steps, 2))[not(starts-with($last, '@')) or @*[name() = substring($last, 2)]])"/>
  </xsl:function>
  <xsl:function name="bib:walk" as="element()*">
    <xsl:param name="from" as="element()*"/>
    <xsl:param name="steps" as="xs:string*"/>
    <xsl:sequence select="if (empty($steps)) then $from else bib:walk((if (starts-with($steps[1], '/')) then $from//* else $from/*)[local-name() = replace($steps[1], '^/|\[.*$', '')]
      [every $m in analyze-string($steps[1], '\[@([\w:]+)\s*=\s*.([^\]]*).\]')/*:match satisfies
         (@*[local-name() = string($m/*:group[@nr = 1])] = string($m/*:group[@nr = 2]))], $steps[position() gt 1])"/>
  </xsl:function>

  <!-- no usable citation scheme: levels follow the divisions that carry @n (position() when they do not) -->
  <xsl:function name="bib:struct-levels" as="map(*)*">
    <xsl:param name="body" as="element()?"/>
    <xsl:choose>
      <xsl:when test="exists($body/tei:div)"><xsl:sequence select="bib:struct-levels($body, 1, '/TEI/text/body/div')"/></xsl:when>
      <xsl:when test="exists($body/*[self::tei:ab or self::tei:p or self::tei:lg or self::tei:l or self::tei:sp])">
        <xsl:sequence select="map{'match': '/TEI/text/body/*[self::ab or self::p or self::lg or self::l or self::sp]', 'unit': 'textpart', 'delim': '.', 'use': 'position()'}"/>
      </xsl:when>
    </xsl:choose>
  </xsl:function>
  <xsl:function name="bib:struct-levels" as="map(*)*">
    <xsl:param name="parents" as="element()*"/>
    <xsl:param name="depth" as="xs:integer"/>
    <xsl:param name="match" as="xs:string"/>
    <xsl:variable name="divs" select="$parents/tei:div"/>
    <xsl:if test="exists($divs) and $depth le 8">
      <xsl:variable name="n-ok" select="every $d in $divs satisfies normalize-space($d/@n) != '' and not(starts-with($d/@n, 'urn:'))"/>
      <!-- one root division (the edition) whose @n was a URN is only a container: the levels start below it -->
      <xsl:variable name="container" select="count($divs) = 1 and not($n-ok) and exists($divs/tei:div)"/>
      <xsl:choose>
        <xsl:when test="$container"><xsl:sequence select="bib:struct-levels($divs, $depth + 1, concat($match, '/div'))"/></xsl:when>
        <xsl:otherwise>
          <xsl:sequence select="map{'match': if (starts-with($match, '/')) then $match else 'div', 'unit': 'textpart', 'delim': '.',
            'use': if ($n-ok) then '@n' else 'position()'}"/>
          <xsl:sequence select="bib:struct-levels($divs, $depth + 1, 'div')"/>
        </xsl:otherwise>
      </xsl:choose>
    </xsl:if>
  </xsl:function>
  <xsl:template name="cref-cite">
    <xsl:param name="levels" as="map(*)*"/>
    <xsl:param name="nested" as="xs:boolean" select="false()"/>
    <citeStructure unit="{replace($levels[1]?unit, '[^\p{L}\p{N}_]', '_')}" match="{$levels[1]?match}" use="{$levels[1]?use}">
      <xsl:if test="$nested"><xsl:attribute name="delim" select="$levels[1]?delim"/></xsl:if>
      <xsl:if test="count($levels) gt 1"><xsl:call-template name="cref-cite"><xsl:with-param name="levels" select="subsequence($levels, 2)"/><xsl:with-param name="nested" select="true()"/></xsl:call-template></xsl:if>
    </citeStructure>
  </xsl:template>

  <!-- the citation paths must keep selecting the same nodes after milestone/@unit values were normalised -->
  <xsl:function name="bib:cite-path" as="xs:string">
    <xsl:param name="m0" as="xs:string"/>
    <!-- dap:self-closing(x) is an extension HookTest no longer needs (it detects milestones itself) and its prefix is not declared -->
    <xsl:variable name="m" select="replace(replace($m0, '\|\s*(child::)?list(\s*[|)]|\s*$)', '$2'), 'dap:self-closing\(((?:[^()]|\((?:[^()]|\([^()]*\))*\))*)\)', '$1')"/>
    <xsl:sequence select="fold-left(map:keys($unit-map), replace($m, '^/(text|teiHeader)/', '/TEI/$1/'), function($acc, $k) {
      replace($acc, concat('@unit\s*=\s*.', $k, '.'), concat('@unit=''', map:get($unit-map, $k), ''''))})"/>
  </xsl:function>
  <xsl:template match="tei:citeStructure" mode="cite">
    <citeStructure unit="{replace((@unit, 'textpart')[1], '[^\p{L}\p{N}_]', '_')}" match="{bib:cite-path(@match)}" use="{bib:cite-path((@use, '@n')[1])}">
      <xsl:copy-of select="@delim"/>
      <xsl:apply-templates select="tei:citeStructure" mode="cite"/>
    </citeStructure>
  </xsl:template>

  <xsl:template name="source-desc">
    <xsl:param name="sd"/>
    <xsl:choose>
      <xsl:when test="$sd/tei:msDesc/tei:msIdentifier">
        <xsl:variable name="m" select="$sd/tei:msDesc[1]"/>
        <msDesc>
          <msIdentifier>
            <xsl:for-each select="$m/tei:msIdentifier/tei:settlement[1]"><settlement><xsl:value-of select="bib:norm(.)"/></settlement></xsl:for-each>
            <xsl:for-each select="$m/tei:msIdentifier/tei:repository[1]"><repository><xsl:value-of select="bib:norm(.)"/></repository></xsl:for-each>
            <xsl:for-each select="$m/tei:msIdentifier/tei:idno[1]"><idno type="{if (@type = ('shelfmark','urn','isbn','doi','filename')) then @type else 'shelfmark'}"><xsl:value-of select="bib:norm(.)"/></idno></xsl:for-each>
          </msIdentifier>
        </msDesc>
      </xsl:when>
      <xsl:when test="$sd/tei:biblStruct">
        <xsl:variable name="b" select="$sd/tei:biblStruct[1]//tei:monogr"/>
        <bibl>
          <xsl:for-each select="$b/tei:author[1]"><author><xsl:value-of select="bib:norm(.)"/></author></xsl:for-each>
          <title><xsl:value-of select="bib:norm(($b/tei:title)[1])"/></title>
          <xsl:for-each select="$b/tei:editor[1]"><editor><xsl:value-of select="bib:norm(.)"/></editor></xsl:for-each>
          <xsl:for-each select="$b//tei:date[1]"><date><xsl:value-of select="bib:norm(.)"/></date></xsl:for-each>
        </bibl>
      </xsl:when>
      <xsl:when test="$sd/tei:bibl">
        <xsl:apply-templates select="$sd/tei:bibl[1]" mode="bibl"/>
      </xsl:when>
      <xsl:otherwise><bibl><title><xsl:value-of select="bib:norm($sd)"/></title></bibl></xsl:otherwise>
    </xsl:choose>
  </xsl:template>
  <xsl:template match="tei:bibl" mode="bibl">
    <bibl>
      <xsl:for-each select="tei:author[1]"><author><xsl:value-of select="bib:norm(.)"/></author></xsl:for-each>
      <xsl:choose>
        <xsl:when test="tei:title"><title><xsl:value-of select="bib:norm((tei:title)[1])"/></title></xsl:when>
        <xsl:otherwise><title><xsl:value-of select="bib:norm(text())"/></title></xsl:otherwise>
      </xsl:choose>
      <xsl:for-each select="tei:editor[1]"><editor><xsl:value-of select="bib:norm(.)"/></editor></xsl:for-each>
      <xsl:for-each select="tei:date[1]"><date><xsl:value-of select="bib:norm(.)"/></date></xsl:for-each>
      <xsl:for-each select="tei:biblScope[@unit = ('volume','page','column','chapter','book','line','folio')]">
        <biblScope unit="{@unit}"><xsl:value-of select="bib:norm(.)"/></biblScope>
      </xsl:for-each>
    </bibl>
  </xsl:template>
</xsl:stylesheet>
