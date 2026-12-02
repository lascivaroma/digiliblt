<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns="http://www.tei-c.org/ns/1.0"
    exclude-result-prefixes="xs"
    xpath-default-namespace="http://www.tei-c.org/ns/1.0"
    version="2.0">
    <xsl:output
        method="xml"
        indent="yes"
        version="1.0"
        encoding="UTF-8"
        standalone="yes"
    />
    <xsl:param name="urn" />

    <xsl:template match="encodingDesc">
        <encodingDesc>
            <refsDecl n="CTS" />
            <xsl:apply-templates />
        </encodingDesc>
    </xsl:template>

    <xsl:template match="teiHeader[not(encodingDesc)]">
        <teiHeader>
            <xsl:apply-templates select="node()|@*|comment()"/>
            <encodingDesc>
                <refsDecl n="CTS" />
            </encodingDesc>
        </teiHeader>
    </xsl:template>

    <!-- Citation values: whitespace is stripped from every @n of the text (empty values are dropped) -->
    <xsl:template match="text//@n">
        <xsl:if test="normalize-space(.) != ''">
            <xsl:attribute name="n" select="replace(., '[\s\p{Z}]+', '')"/>
        </xsl:if>
    </xsl:template>

    <!-- Machine-generated random identifiers (SID..., MID..., RES..., BIB...) are dropped -->
    <xsl:template match="@xml:id[matches(., '^[A-Z]{3}[A-Z0-9]{8,}$') and not(matches(., '^[A-Z]{3}[0-9]+$'))]"/>

    <!-- Several <div n="ptext"> under one parent: type="part", numbered after the highest numeric sibling n -->
    <xsl:template match="text//div[@n = 'ptext'][../div[@n = 'ptext'][2]]">
        <xsl:variable name="nums" select="../div/@n[matches(., '^[0-9]+$')]/xs:integer(.)"/>
        <div type="part" n="{(max($nums), 0)[1] + count(preceding-sibling::div[@n = 'ptext']) + 1}">
            <xsl:apply-templates select="@* except (@type, @n)"/>
            <xsl:apply-templates select="node()"/>
        </div>
    </xsl:template>

    <xsl:template match="body">
        <body xml:lang="lat">
            <xsl:attribute name="n" select="$urn" />
            <xsl:apply-templates select="node()|@*|comment()"/>  
        </body>
    </xsl:template>
    
    <xsl:template match="node()|@*|comment()">
        <!-- Copy the current node -->
        <xsl:copy>
            <!-- Including any child nodes it has and any attributes -->
            <xsl:apply-templates select="node()|@*|comment()"/>
        </xsl:copy>
    </xsl:template>
</xsl:stylesheet>