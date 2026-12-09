<?xml version="1.0" encoding="UTF-8"?>
<!--
  Module: header lists of people and places -> notes next to the names.

  For corpora whose header has listPerson / listPlace (particDesc, settingDesc, standOff) and whose text points to the
  entries with <persName ref="#id"> / <placeName ref="#id">. The profile has no such lists: a person or place is
  described by a note placed next to the mention (choice names.note).

  What it does
  - every persName / placeName / orgName becomes <name type="person|place|org"> (as in normalize.xsl);
  - a local pointer ref="#id" is dropped (the profile only accepts external authority URIs in @ref); an external URI
    found on the entry (idno, @sameAs, @ref starting with http) is used instead;
  - at the FIRST mention of an entry (outside a note) the name gets an xml:id and a <note type="person|place" target="#xml:id">
    is added right after the block child that contains it, with the entry's name, dates and notes as plain text;
  - later mentions stay plain names.

  Use it in an adapter, AFTER importing normalize.xsl (later imports win):
      <xsl:import href="../common/normalize.xsl"/>
      <xsl:import href="../modules/lists-to-notes.xsl"/>
  - speakers: a list of speakers (listPerson type="speakers", or entries only pointed to by sp/@who) has no mention to
    carry a note: an sp that has no <speaker> gets one with the entry's name, and the dangling @who is dropped.
  - listPerson / listPlace / listOrg that describe the edition itself (editors in sourceDesc) are not text: the header
    is rebuilt by normalize.xsl, so they simply disappear.
-->
<xsl:stylesheet version="3.0"
  xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
  xmlns:xs="http://www.w3.org/2001/XMLSchema"
  xmlns:lton="https://biblissima.fr/ns/lists-to-notes"
  xmlns:tei="http://www.tei-c.org/ns/1.0"
  xmlns="http://www.tei-c.org/ns/1.0"
  exclude-result-prefixes="xs lton tei">

  <!-- entries of the header lists, by xml:id -->
  <xsl:key name="entry" match="tei:person[@xml:id] | tei:place[@xml:id] | tei:org[@xml:id]" use="@xml:id"/>
  <!-- mentions of an entry in the running text (a mention inside a note never carries the note) -->
  <xsl:key name="mention"
    match="tei:body//*[self::tei:persName or self::tei:placeName or self::tei:orgName][starts-with(@ref, '#')][not(ancestor::tei:note)]"
    use="substring(@ref, 2)"/>

  <!-- blocks that may hold a note -->
  <xsl:variable name="note-hosts" select="('p', 'l', 'head', 'ab', 'trailer', 'stage')"/>

  <xsl:function name="lton:is-first" as="xs:boolean">
    <xsl:param name="n" as="element()"/>
    <xsl:sequence select="exists($n[starts-with(@ref, '#')][not(ancestor::tei:note)]) and
                          (key('mention', substring($n/@ref, 2), root($n))[1] is $n) and
                          exists(key('entry', substring($n/@ref, 2), root($n)))"/>
  </xsl:function>

  <xsl:function name="lton:anchor" as="element()?">
    <xsl:param name="n" as="element()"/>
    <xsl:sequence select="($n/ancestor-or-self::*[parent::*[local-name() = $note-hosts]])[last()]"/>
  </xsl:function>

  <xsl:function name="lton:id" as="xs:string">
    <xsl:param name="n" as="element()"/>
    <xsl:sequence select="string(($n/@xml:id, substring($n/@ref, 2))[1])"/>
  </xsl:function>

  <xsl:function name="lton:txt" as="xs:string">
    <xsl:param name="n" as="item()*"/>
    <xsl:sequence select="normalize-space(string-join($n, ' '))"/>
  </xsl:function>

  <xsl:function name="lton:date" as="xs:string">
    <xsl:param name="e" as="element()?"/>
    <xsl:sequence select="if (empty($e)) then '' else replace(lton:txt(($e/@when, $e/@notBefore, $e/string(.))[1]), '^0+(\d)', '$1')"/>
  </xsl:function>

  <!-- the note text: name, (dates), notes of the entry -->
  <xsl:function name="lton:note-text" as="xs:string">
    <xsl:param name="entry" as="element()"/>
    <xsl:variable name="name" select="lton:txt(($entry/tei:persName | $entry/tei:placeName | $entry/tei:orgName | $entry/tei:name)[1])"/>
    <xsl:variable name="b" select="lton:date($entry/tei:birth[1])"/>
    <xsl:variable name="d" select="lton:date($entry/tei:death[1])"/>
    <xsl:variable name="f" select="lton:date($entry/tei:floruit[1])"/>
    <xsl:variable name="dates" select="if ($b or $d) then concat('(', if ($b) then $b else '?', ' – ', if ($d) then $d else '?', ')')
                                       else if ($f) then concat('(fl. ', $f, ')') else ''"/>
    <xsl:variable name="notes" select="for $x in $entry/tei:note return lton:txt($x)"/>
    <xsl:sequence select="lton:txt(($name, $dates, string-join($notes[. != ''], ' ')))"/>
  </xsl:function>

  <!-- 1. any element holding (as nearest block child) a first mention: copy it as usual, then add the notes -->
  <xsl:template match="tei:body//*[parent::*[local-name() = $note-hosts]]
                       [descendant-or-self::*[lton:is-first(.)][lton:anchor(.) is current()]]" priority="20">
    <xsl:next-match/>
    <xsl:for-each select="descendant-or-self::*[lton:is-first(.)][lton:anchor(.) is current()]">
      <xsl:variable name="entry" select="key('entry', substring(@ref, 2))[1]"/>
      <note type="{if (self::tei:placeName) then 'place' else if (self::tei:orgName) then 'org' else 'person'}" target="#{lton:id(.)}">
        <xsl:value-of select="lton:note-text($entry)"/>
      </note>
    </xsl:for-each>
  </xsl:template>

  <!-- speakers -->
  <xsl:template match="tei:sp[@who][not(tei:speaker)]" priority="10">
    <xsl:variable name="entry" select="key('entry', substring(@who, 2))[1]"/>
    <sp>
      <xsl:apply-templates select="@xml:lang"/>
      <xsl:if test="$entry"><speaker><xsl:value-of select="lton:note-text($entry)"/></speaker></xsl:if>
      <xsl:apply-templates select="node()"/>
    </sp>
  </xsl:template>
  <xsl:template match="tei:sp[@who][tei:speaker]/@who" priority="10"/>

  <!-- 2. the names themselves -->
  <xsl:template match="tei:persName | tei:placeName | tei:orgName" priority="10">
    <xsl:variable name="entry" select="if (starts-with(@ref, '#')) then key('entry', substring(@ref, 2))[1] else ()"/>
    <xsl:variable name="uri" select="(if (starts-with(@ref, 'http')) then string(@ref) else (),
                                      $entry/@sameAs[starts-with(., 'http')], $entry/@ref[starts-with(., 'http')],
                                      $entry/tei:idno[starts-with(., 'http')])[1]"/>
    <name type="{if (self::tei:persName) then 'person' else if (self::tei:placeName) then 'place' else 'org'}">
      <xsl:if test="lton:is-first(.)"><xsl:attribute name="xml:id" select="lton:id(.)"/></xsl:if>
      <xsl:if test="not(lton:is-first(.)) and @xml:id"><xsl:copy-of select="@xml:id"/></xsl:if>
      <xsl:if test="$uri"><xsl:attribute name="ref" select="normalize-space($uri)"/></xsl:if>
      <xsl:apply-templates select="node()"/>
    </name>
  </xsl:template>
</xsl:stylesheet>
