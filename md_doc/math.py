"""Shared LaTeX math parsing and static PDF / native Word rendering."""

from __future__ import annotations

import base64
from html import escape, unescape
import re
from typing import Any

import markdown

from .linebreaks import backslash_line_breaks

# Arithmatex runs inside Markdown, so code and escaped delimiters stay literal.
_EXTENSION = "pymdownx.arithmatex"
# A numbered list straight after a bullet list (or the reverse) starts a new list.
_LISTS = "md_doc.lists"
_MATH_RE = re.compile(r'<(?P<tag>span|div) class="arithmatex">(?P<body>.*?)</(?P=tag)>', re.DOTALL)


def markdown_html(
    body: str,
    extensions: list[str],
    line_breaks: bool = False,
    toc_options: dict[str, Any] | None = None,
) -> str:
    """Convert Markdown to HTML; ``line_breaks`` keeps single newlines (``<br>``).

    A backslash at the end of a line is a hard line break, as in CommonMark, and a
    change of list marker type (``-`` / ``1.``) starts a new list.
    """
    body = backslash_line_breaks(body)
    configs: dict[str, Any] = {_EXTENSION: {"generic": True}}
    if toc_options:
        configs["toc"] = toc_options
    return markdown.Markdown(
        extensions=[*extensions, *(["nl2br"] if line_breaks else []), _EXTENSION, _LISTS],
        extension_configs=configs,
    ).convert(body)


# mathml2omml closes an over/under group's properties with the wrong tag
# (``<m:groupChrPr>…</m:groupChr>``), which is invalid XML. It hits \bar,
# \vec, \overbrace and other stretchy accents. The properties hold only
# empty elements, so the first close tag after them is the one to fix.
_BROKEN_GROUP_CHR_PR = re.compile(r"(<m:groupChrPr>(?:<m:[A-Za-z]+\b[^>]*/>)*)</m:groupChr>")


def _repair_omml(omml: str) -> str:
    """Fix the malformed ``m:groupChrPr`` close tag mathml2omml produces."""
    return _BROKEN_GROUP_CHR_PR.sub(r"\1</m:groupChrPr>", omml)


def _complete_radicals(equation: Any) -> None:
    """Give every ``<m:rad>`` the ``<m:deg>`` the Office Math schema requires.

    ``mathml2omml`` writes a plain square root as ``<m:rad><m:e>…</m:e></m:rad>``.
    Without a degree element LibreOffice reads the radicand as the root's index
    and draws an empty radicand; Word is stricter still. A square root gets an
    empty, hidden degree.
    """
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    for rad in equation.iter(qn("m:rad")):
        if rad.find(qn("m:deg")) is not None:
            continue
        deg = OxmlElement("m:deg")
        props = rad.find(qn("m:radPr"))
        if props is None:
            props = OxmlElement("m:radPr")
            rad.insert(0, props)
        if props.find(qn("m:degHide")) is None:
            hide = OxmlElement("m:degHide")
            hide.set(qn("m:val"), "1")
            props.append(hide)
        props.addnext(deg)


def render_math(html: str, *, word: bool = False) -> tuple[str, list[Any]]:
    """Replace parsed equations with SVG images or references to OMML elements.

    Fail explicitly on conversion errors rather than silently dropping math.
    Word callers insert each returned OMML element at its math://N marker.
    """
    equations: list[Any] = []

    def replace(match: re.Match[str]) -> str:
        display = match.group("tag") == "div"
        # Generic arithmatex wraps its escaped source in \\(…\\) or \\[…\\].
        source = unescape(match.group("body"))[2:-2].strip()
        try:
            if word:
                from latex2mathml.converter import convert
                import mathml2omml
                from docx.oxml import parse_xml, OxmlElement
                from docx.oxml.ns import nsdecls

                omml = _repair_omml(
                    mathml2omml.convert(convert(source, display="block" if display else "inline"))
                )
                equation = parse_xml(f'<root {nsdecls("m", "w")}>{omml}</root>')[0]
                _complete_radicals(equation)
                if display:
                    block = OxmlElement("m:oMathPara")
                    block.append(equation)
                    equation = block
                equations.append(equation)
                image = (
                    f'<img src="math://{len(equations) - 1}" alt="{escape(source, quote=True)}" />'
                )
            else:
                import ziamath

                svg = ziamath.Latex(source, size=16, inline=not display).svg()
                encoded = base64.b64encode(svg.encode()).decode("ascii")
                image = (
                    '<img class="md-doc-math" style="display: inline-block; margin: 0; vertical-align: middle" '
                    f'src="data:image/svg+xml;base64,{encoded}" alt="{escape(source, quote=True)}" />'
                )
        except Exception as exc:
            raise ValueError(f"Could not render LaTeX equation {source!r}: {exc}") from exc
        if display:
            return f'<div class="md-doc-math-display" style="text-align: center">{image}</div>'
        return image

    return _MATH_RE.sub(replace, html), equations
