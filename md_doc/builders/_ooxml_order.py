"""Put WordprocessingML property elements into schema order before saving.

The builders add properties piecemeal (``pPr.append(framePr)``,
``rPr.append(spacing)`` …), so the children of ``w:pPr``, ``w:rPr``,
``w:tblPr`` and friends end up in whatever order they were written.
LibreOffice reads that, but Word validates each property container against
the ``xsd:sequence`` in ECMA-376 and refuses the file ("Word found unreadable
content") when one is out of order or repeated — the cover page, built almost
entirely from hand-made properties, was the first casualty.

:func:`normalize_document` re-sorts every such container by its schema
sequence (stably, so equal-ranked and unknown extension elements keep their
relative order) and drops duplicated singletons, keeping the *last* one —
the later write is the one the builder meant.
"""

from __future__ import annotations

from typing import Any

from docx.oxml.ns import qn


def _seq(names: str) -> dict[str, int]:
    return {qn(f"w:{name}"): i for i, name in enumerate(names.split())}


# ECMA-376 Part 1, wml.xsd — CT_PPr (CT_PPrBase + rPr/sectPr/pPrChange).
_PPR = _seq(
    "pStyle keepNext keepLines pageBreakBefore framePr widowControl numPr "
    "suppressLineNumbers pBdr shd tabs suppressAutoHyphens kinsoku wordWrap "
    "overflowPunct topLinePunct autoSpaceDE autoSpaceDN bidi adjustRightInd "
    "snapToGrid spacing ind contextualSpacing mirrorIndents suppressOverlap jc "
    "textDirection textAlignment textboxTightWrap outlineLvl divId cnfStyle "
    "rPr sectPr pPrChange"
)

# CT_RPr / CT_ParaRPr (EG_RPrBase; the paragraph-mark variant leads with the
# revision markers).
_RPR = _seq(
    "ins del moveFrom moveTo rStyle rFonts b bCs i iCs caps smallCaps strike "
    "dstrike outline shadow emboss imprint noProof snapToGrid vanish webHidden "
    "color spacing w kern position sz szCs highlight u effect bdr shd fitText "
    "vertAlign rtl cs em lang eastAsianLayout specVanish oMath rPrChange"
)

_TBLPR = _seq(
    "tblStyle tblpPr tblOverlap bidiVisual tblStyleRowBandSize "
    "tblStyleColBandSize tblW jc tblCellSpacing tblInd tblBorders shd "
    "tblLayout tblCellMar tblLook tblCaption tblDescription tblPrChange"
)

_TCPR = _seq(
    "cnfStyle tcW gridSpan hMerge vMerge tcBorders shd noWrap tcMar "
    "textDirection tcFitText vAlign hideMark headers cellIns cellDel "
    "cellMerge tcPrChange"
)

# Header/footer references are a repeatable choice at the head of sectPr.
_SECTPR = {
    qn("w:headerReference"): 0,
    qn("w:footerReference"): 0,
    **{
        tag: i + 1
        for tag, i in _seq(
            "footnotePr endnotePr type pgSz pgMar paperSrc pgBorders lnNumType "
            "pgNumType cols formProt vAlign noEndnote titlePg textDirection bidi "
            "rtlGutter docGrid printerSettings sectPrChange"
        ).items()
    },
}

# CT_Settings (word/settings.xml). m:mathPr / sl:schemaLibrary are other
# namespaces and simply stay after the element they follow.
_SETTINGS = _seq(
    "writeProtection view zoom removePersonalInformation removeDateAndTime "
    "doNotDisplayPageBoundaries displayBackgroundShape printPostScriptOverText "
    "printFractionalCharacterWidth printFormsData embedTrueTypeFonts embedSystemFonts "
    "saveSubsetFonts saveFormsData mirrorMargins alignBordersAndEdges "
    "bordersDoNotSurroundHeader bordersDoNotSurroundFooter gutterAtTop "
    "hideSpellingErrors hideGrammaticalErrors activeWritingStyle proofState "
    "formsDesign attachedTemplate linkStyles stylePaneFormatFilter "
    "stylePaneSortMethod documentType mailMerge revisionView trackRevisions "
    "doNotTrackMoves doNotTrackFormatting documentProtection autoFormatOverride "
    "styleLockTheme styleLockQFSet defaultTabStop autoHyphenation "
    "consecutiveHyphenLimit hyphenationZone doNotHyphenateCaps showEnvelope "
    "summaryLength clickAndTypeStyle defaultTableStyle evenAndOddHeaders "
    "bookFoldRevPrinting bookFoldPrinting bookFoldPrintingSheets "
    "drawingGridHorizontalSpacing drawingGridVerticalSpacing "
    "displayHorizontalDrawingGridEvery displayVerticalDrawingGridEvery "
    "doNotUseMarginsForDrawingGridOrigin drawingGridHorizontalOrigin "
    "drawingGridVerticalOrigin doNotShadeFormData noPunctuationKerning "
    "characterSpacingControl printTwoOnOne strictFirstAndLastChars "
    "noLineBreaksAfter noLineBreaksBefore savePreviewPicture "
    "doNotValidateAgainstSchema saveInvalidXml ignoreMixedContent "
    "alwaysShowPlaceholderText doNotDemarcateInvalidXml saveXmlDataOnly "
    "useXSLTWhenSaving saveThroughXslt showXMLTags alwaysMergeEmptyNamespace "
    "updateFields hdrShapeDefaults footnotePr endnotePr compat docVars rsids "
    "attachedSchema themeFontLang clrSchemeMapping doNotIncludeSubdocsInStats "
    "doNotAutoCompressPictures forceUpgrade captions readModeInkLockDown "
    "smartTagType shapeDefaults doNotEmbedSmartTags decimalSymbol listSeparator"
)

_PBDR = _seq("top left start bottom right end between bar")
_TBL_BORDERS = _seq("top left start bottom right end insideH insideV")
_TC_BORDERS = _seq("top left start bottom right end insideH insideV tl2br tr2bl")
_CELL_MAR = _seq("top left start bottom right end")

_ORDERS: dict[str, dict[str, int]] = {
    qn("w:pPr"): _PPR,
    qn("w:rPr"): _RPR,
    qn("w:tblPr"): _TBLPR,
    qn("w:tcPr"): _TCPR,
    qn("w:sectPr"): _SECTPR,
    qn("w:pBdr"): _PBDR,
    qn("w:tblBorders"): _TBL_BORDERS,
    qn("w:tcBorders"): _TC_BORDERS,
    qn("w:tblCellMar"): _CELL_MAR,
    qn("w:tcMar"): _CELL_MAR,
    qn("w:settings"): _SETTINGS,
}

_REPEATABLE = {
    qn("w:headerReference"),
    qn("w:footerReference"),
    qn("w:activeWritingStyle"),
    qn("w:attachedSchema"),
    qn("w:smartTagType"),
}


def normalize_element(root: Any) -> None:
    """Schema-order (and de-duplicate) every property container under *root*."""
    for container in list(root.iter(*_ORDERS)):
        order = _ORDERS[container.tag]
        children = list(container)
        if len(children) < 2:
            continue
        # Keep the last of any repeated singleton.
        seen: set[str] = set()
        keep = []
        for child in reversed(children):
            tag = child.tag
            if tag in order and tag not in _REPEATABLE:
                if tag in seen:
                    container.remove(child)
                    continue
                seen.add(tag)
            keep.append(child)
        keep.reverse()
        # Unknown (extension) elements stay after the element they followed.
        ranked = []
        last = -1
        for idx, child in enumerate(keep):
            rank = order.get(child.tag)
            if rank is None:
                rank = last
            else:
                last = rank
            ranked.append((rank, idx, child))
        ranked.sort(key=lambda item: (item[0], item[1]))
        if [c for _, _, c in ranked] != keep:
            for _, _, child in ranked:
                container.append(child)  # append moves the element


_WML_PARTS = (
    "/word/document.xml",
    "/word/header",
    "/word/footer",
    "/word/footnotes",
    "/word/endnotes",
    "/word/comments",
)


def normalize_document(doc: Any) -> None:
    """Normalise the body, headers, footers, notes, comments and settings of *doc*."""
    for part in doc.part.package.iter_parts():
        name = str(part.partname)
        if name.startswith(_WML_PARTS) and hasattr(part, "_element"):
            normalize_element(part._element)
    settings = doc.settings.element
    normalize_element(settings)
    # python-docx's template ships <w:zoom/> without the required w:percent.
    zoom = settings.find(qn("w:zoom"))
    if zoom is not None and zoom.get(qn("w:percent")) is None:
        zoom.set(qn("w:percent"), "100")
