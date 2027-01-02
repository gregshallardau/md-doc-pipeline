"""Accessibility helpers shared by the builders and the linter.

* **Text alternatives for figures** -- :func:`label_svg` gives an SVG
  ``role="img"``, a ``<title>`` and a ``<desc>``; :func:`alt_text` joins the
  short and long text into the one string Word, PowerPoint and a tagged PDF's
  ``/Alt`` hold. :data:`ALT_COMMENT_RE` reads the ``<!-- alt: … -->`` comment an
  author puts before a fence.
* **Word pictures** -- :func:`set_picture_alt` and :func:`mark_decorative` write
  a drawing's ``wp:docPr`` (``descr``, or Office's *decorative* flag).
* **Colour contrast** -- :func:`contrast_ratio` (WCAG 2.x relative luminance).

See docs/handbook.md#accessibility.
"""

from __future__ import annotations

import html
import re
from collections.abc import Mapping
from typing import Any

#: ``<!-- alt: text -->`` -- the author's text alternative for the next figure.
ALT_COMMENT_RE = re.compile(r"<!--\s*alt\s*:\s*(.*?)\s*-->", re.DOTALL | re.IGNORECASE)

_SVG_OPEN_RE = re.compile(r"<svg\b[^>]*>", re.IGNORECASE)
_ATTR_RE = r'\s{name}\s*=\s*(?:"[^"]*"|\'[^\']*\')'

#: Text alternative of a brand logo (cover, cover bar, page header) in every format.
LOGO_ALT = "Logo"

#: Office's extension URI and namespace for "Mark as decorative".
DECORATIVE_EXT_URI = "{C183D7F6-B498-43B3-948B-1728B52AA6E4}"
DECORATIVE_NS = "http://schemas.microsoft.com/office/drawing/2017/decorative"
_A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"


def alt_text(alt: str | None, long_desc: str | None = None) -> str:
    """The one-string text alternative: *alt*, then *long_desc* as a sentence."""
    short = " ".join((alt or "").split())
    long = " ".join((long_desc or "").split())
    if short and long:
        return f"{short.rstrip('.')}. {long}"
    return short or long


def _set_attr(tag: str, name: str, value: str) -> str:
    """*tag* (an opening tag) with attribute *name* set to *value*."""
    escaped = html.escape(value, quote=True)
    pattern = re.compile(_ATTR_RE.format(name=re.escape(name)), re.IGNORECASE)
    if pattern.search(tag):
        return pattern.sub(lambda _m: f' {name}="{escaped}"', tag, count=1)
    end = -2 if tag.endswith("/>") else -1
    return f'{tag[:end]} {name}="{escaped}"{tag[end:]}'


def label_svg(svg: str, alt: str, long_desc: str | None = None) -> str:
    """Give the first ``<svg>`` in *svg* (an SVG or HTML holding one) its text.

    Adds ``role="img"``, ``aria-label`` and ``alt`` (WeasyPrint's tagged PDF reads
    ``alt`` for a figure's ``/Alt``) and puts ``<title>`` / ``<desc>`` first
    inside the element, replacing any it already starts with. An empty *alt*
    marks the SVG decorative instead: ``aria-hidden="true"``.
    """
    match = _SVG_OPEN_RE.search(svg)
    if match is None:
        return svg
    tag = match.group(0)
    if tag.endswith("/>"):
        return svg
    if not alt:
        tag = _set_attr(tag, "aria-hidden", "true")
        return svg[: match.start()] + tag + svg[match.end() :]
    tag = _set_attr(tag, "role", "img")
    tag = _set_attr(tag, "aria-label", alt_text(alt, long_desc))
    tag = _set_attr(tag, "alt", alt_text(alt, long_desc))
    rest = svg[match.end() :]
    rest = re.sub(r"^\s*<title\b[^>]*>.*?</title>", "", rest, count=1, flags=re.DOTALL)
    rest = re.sub(r"^\s*<desc\b[^>]*>.*?</desc>", "", rest, count=1, flags=re.DOTALL)
    text = f"<title>{html.escape(alt, quote=False)}</title>"
    if long_desc:
        text += f"<desc>{html.escape(long_desc, quote=False)}</desc>"
    return svg[: match.start()] + tag + text + rest


def default_alt(language: str) -> str:
    """The text a figure gets when neither its source nor its renderer names it."""
    name = {"vega-lite": "Chart", "vega": "Chart", "chart": "Chart"}.get(language)
    if name:
        return name
    return f"{language[:1].upper()}{language[1:]} diagram"


# ---------------------------------------------------------------------------
# Word and PowerPoint pictures
# ---------------------------------------------------------------------------


def _doc_pr(shape: Any) -> Any:
    """The non-visual properties element of a picture.

    ``wp:docPr`` for a python-docx InlineShape (or a raw drawing), ``p:cNvPr``
    for a python-pptx Picture.
    """
    element = getattr(shape, "_inline", None)
    if element is None:
        element = getattr(shape, "_element", shape)
    for child in element.iter():
        if isinstance(child.tag, str) and child.tag.endswith(("}docPr", "}cNvPr")):
            return child
    return None


def set_picture_alt(shape: Any, alt: str | None) -> None:
    """Set a Word/PowerPoint picture's alt text, or mark it decorative when *alt* is empty."""
    doc_pr = _doc_pr(shape)
    if doc_pr is None:
        return
    text = " ".join((alt or "").split())
    if text:
        doc_pr.set("descr", text)
    else:
        mark_decorative(shape)


def mark_decorative(shape: Any) -> None:
    """Flag a Word/PowerPoint picture as decorative (Office: *Mark as decorative*)."""
    from lxml import etree

    doc_pr = _doc_pr(shape)
    if doc_pr is None:
        return
    doc_pr.attrib.pop("descr", None)
    ext_lst = doc_pr.find(f"{{{_A_NS}}}extLst")
    if ext_lst is None:
        ext_lst = etree.SubElement(doc_pr, f"{{{_A_NS}}}extLst")
    for ext in ext_lst.findall(f"{{{_A_NS}}}ext"):
        if ext.get("uri") == DECORATIVE_EXT_URI:
            return
    ext = etree.SubElement(ext_lst, f"{{{_A_NS}}}ext")
    ext.set("uri", DECORATIVE_EXT_URI)
    flag = etree.SubElement(ext, f"{{{DECORATIVE_NS}}}decorative", nsmap={"adec": DECORATIVE_NS})
    flag.set("val", "1")


def is_decorative(doc_pr: Any) -> bool:
    """True when a ``wp:docPr``/``p:cNvPr`` carries the decorative flag."""
    return any(
        isinstance(el.tag, str) and el.tag == f"{{{DECORATIVE_NS}}}decorative"
        for el in doc_pr.iter()
    )


# ---------------------------------------------------------------------------
# Colour contrast (WCAG 2.x)
# ---------------------------------------------------------------------------


def _channel(value: float) -> float:
    value /= 255
    return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4


def relative_luminance(rgb: tuple[int, int, int]) -> float:
    r, g, b = (_channel(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    """WCAG contrast ratio of two sRGB colours, from 1 to 21."""
    la, lb = relative_luminance(a), relative_luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


# ---------------------------------------------------------------------------
# Lint: what ``md-doc lint`` reports (warnings; errors with ``accessibility: strict``)
# ---------------------------------------------------------------------------

#: ``accessibility`` key values: report as warnings, as errors, or not at all.
ACCESSIBILITY_MODES = ("warn", "strict", "off")


def accessibility_mode(value: Any) -> str:
    """The ``accessibility`` key as ``warn`` / ``strict`` / ``off``.

    YAML reads a bare ``off`` as ``false`` (and ``on`` as ``true``), so booleans
    map to ``off`` and ``warn``; anything unknown is ``warn``.
    """
    if isinstance(value, bool):
        return "warn" if value else "off"
    text = str(value or "warn").strip().lower()
    return text if text in ACCESSIBILITY_MODES else "warn"


#: Link text that says nothing about where the link goes (compared lower-case,
#: without surrounding punctuation).
VAGUE_LINK_TEXT = frozenset(
    {"click here", "click", "here", "this", "this link", "link", "more", "read more", "go"}
)

#: WCAG 2.x AA minimum contrast for normal text and for large text (headings, bars).
MIN_CONTRAST_TEXT = 4.5
MIN_CONTRAST_LARGE = 3.0

_FENCE_LINE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
_HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})[ \t]+(.*?)[ \t#]*$")
_MD_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(\s*<?([^)\s>]+)")
_HTML_IMG_RE = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
_MD_LINK_RE = re.compile(r"(?<![!\[])\[([^\[\]]*)\]\(\s*<?([^)\s>]*)")
_INLINE_CODE_RE = re.compile(r"(`+)(?:(?!\1).)+\1")
_TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)


def _prose_lines(body: str, first_line: int) -> list[tuple[int, str]]:
    """``(line number, text)`` for each line outside fenced code, with comments
    blanked and inline code replaced by ``x`` (so ``[`code`](url)`` keeps its text)."""
    body = _COMMENT_RE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), body)
    out: list[tuple[int, str]] = []
    fence: str | None = None
    for offset, line in enumerate(body.split("\n")):
        m = _FENCE_LINE_RE.match(line)
        if fence is not None:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
            continue
        if m:
            fence = m.group(1)
            continue
        out.append(
            (first_line + offset, _INLINE_CODE_RE.sub(lambda m: "x" * len(m.group(0)), line))
        )
    return out


def _table_cells(row: str) -> list[str]:
    row = row.strip()
    if row.startswith("|"):
        row = row[1:]
    if row.endswith("|"):
        row = row[:-1]
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", row)]


def markdown_problems(body: str, first_line: int = 1) -> list[tuple[int, str]]:
    """``(line, message)`` for the accessibility problems visible in Markdown *body*.

    Images without alt text, skipped heading levels, empty or vague link text and
    tables whose header row is empty. *first_line* is the line number of *body*'s
    first line in the file.
    """
    problems: list[tuple[int, str]] = []
    lines = _prose_lines(body, first_line)
    previous_level = 0
    for index, (number, line) in enumerate(lines):
        heading = _HEADING_RE.match(line)
        if heading:
            level = len(heading.group(1))
            if previous_level and level > previous_level + 1:
                problems.append(
                    (
                        number,
                        f"heading level skipped (h{previous_level} to h{level}); "
                        "screen-reader users navigate by heading level",
                    )
                )
            previous_level = level

        for m in _MD_IMAGE_RE.finditer(line):
            if not m.group(1).strip():
                problems.append(
                    (
                        number,
                        f"image '{m.group(2)}' has no alt text, so it is treated as "
                        "decorative; describe it in ![…] if it carries information "
                        '(a purely decorative image can be written <img src="…" alt="">)',
                    )
                )
        for tag in _HTML_IMG_RE.findall(line):
            if not re.search(r"\balt\s*=", tag, re.IGNORECASE):
                src = re.search(r'\bsrc\s*=\s*["\']?([^"\'\s>]+)', tag, re.IGNORECASE)
                name = src.group(1) if src else "<img>"
                problems.append(
                    (number, f"image '{name}' has no alt attribute (use alt=\"\" if decorative)")
                )

        for m in _MD_LINK_RE.finditer(line):
            text = re.sub(r"[*_`]", "", m.group(1)).strip()
            if not text:
                # ``[](#heading)`` is a cross-reference: the build fills in the text.
                if not m.group(2).startswith("#"):
                    problems.append((number, f"link to '{m.group(2)}' has no text"))
            elif text.lower().strip(" .,:;!?") in VAGUE_LINK_TEXT:
                problems.append(
                    (
                        number,
                        f"link text '{text}' does not say where the link goes; "
                        "name the destination instead",
                    )
                )

        if (
            line.lstrip().startswith("|")
            and index + 1 < len(lines)
            and lines[index + 1][0] == number + 1
            and _TABLE_SEP_RE.match(lines[index + 1][1])
            and "-" in lines[index + 1][1]
            and (index == 0 or not lines[index - 1][1].lstrip().startswith("|"))
            and not any(_table_cells(line))
        ):
            problems.append(
                (
                    number,
                    "table has no header row (every header cell is empty); screen readers "
                    "cannot name its columns. Fine for a layout table such as a signature block",
                )
            )
    return problems


def lang_problem(config: Mapping[str, Any]) -> str | None:
    """Why the document language is not set, or ``None`` when it is."""
    raw = str(config.get("lang") or "").strip()
    if not raw:
        return (
            "no `lang` is set at any level; set the document language (e.g. `lang: en-GB` "
            "in the workspace _meta.yml) so screen readers pronounce it correctly"
        )
    if not re.match(r"^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$", raw):
        return f"`lang: {raw}` is not a language tag such as en, en-GB or fr-CA"
    return None


# ---------------------------------------------------------------------------
# Lint: theme colour contrast
# ---------------------------------------------------------------------------

_RULE_RE = re.compile(r"([^{}]+)\{([^{}]*)\}")


def _declarations(css_text: str, selector: str) -> dict[str, str]:
    """Declarations of every top-level rule whose selector list names *selector*,
    bare or inside the document body (``.report-body h2``); a later declaration
    wins (an approximation of the cascade that ignores specificity)."""
    clean = re.sub(r"/\*.*?\*/", "", css_text, flags=re.DOTALL)
    clean = re.sub(
        r"@(?:media|page|font-face|supports)[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", clean
    )
    found: dict[str, str] = {}
    for m in _RULE_RE.finditer(clean):
        selectors = {" ".join(s.split()) for s in m.group(1).split(",")}
        wanted = {selector, f".report-body {selector}"}
        if selector == "body":
            wanted |= {"html", ".report-body"}
        if not selectors & wanted:
            continue
        for decl in m.group(2).split(";"):
            if ":" in decl:
                name, value = decl.split(":", 1)
                found[name.strip().lower()] = value.strip()
    return found


def _hex_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def theme_contrast_problems(css_text: str, config: Mapping[str, Any]) -> list[str]:
    """Colour pairs in the theme (and config) below the WCAG AA contrast minimum.

    Checks body text and h1-h4 on the page background, the page header bar's
    text on its bar and the section bar's text on its bar (when those are on).
    """
    from .diagram_theme import _css_variables, css_color_to_hex

    variables = _css_variables(css_text)

    def colour(value: Any) -> str | None:
        return css_color_to_hex(str(value), variables) if value not in (None, "") else None

    def prop(selector: str, *names: str) -> str | None:
        decls = _declarations(css_text, selector)
        for name in names:
            if name in decls:
                found = colour(decls[name])
                if found:
                    return found
        return None

    background = prop("body", "background-color", "background") or "#ffffff"
    body = prop("body", "color") or "#000000"
    pairs: list[tuple[str, str, str, float]] = [("Body text", body, background, MIN_CONTRAST_TEXT)]
    for level in range(1, 5):
        heading = prop(f"h{level}", "color")
        if heading:
            pairs.append((f"h{level} headings", heading, background, MIN_CONTRAST_LARGE))

    from .builders._assets import theme_config_defaults

    merged = {**theme_config_defaults(css_text), **dict(config)}

    def flag(key: str) -> bool:
        return str(merged.get(key, "")).strip().lower() in ("true", "1", "yes", "on")

    if flag("page_header_bar"):
        bar = colour(merged.get("page_header_bar_color") or "#2563eb")
        text = colour(merged.get("page_header_bar_text_color") or "#ffffff")
        if bar and text:
            pairs.append(("Page header bar text", text, bar, MIN_CONTRAST_TEXT))
    if flag("section_bar") and str(merged.get("section_bar_text_on_bar", True)).lower() not in (
        "false",
        "0",
        "no",
        "off",
    ):
        bar = colour(merged.get("section_bar_color") or "#2563eb")
        text = colour(merged.get("section_bar_text_color") or "#ffffff")
        if bar and text:
            pairs.append(("Section bar text", text, bar, MIN_CONTRAST_LARGE))

    problems = []
    for label, fg, bg, minimum in pairs:
        ratio = contrast_ratio(_hex_rgb(fg), _hex_rgb(bg))
        if ratio < minimum:
            problems.append(
                f"{label} ({fg} on {bg}) has a contrast of {ratio:.2f}:1, below the WCAG AA "
                f"minimum of {minimum:g}:1"
            )
    return problems


def find_theme_css(config: Mapping[str, Any], doc_path: Any, repo_root: Any) -> Any:
    """The PDF theme file a build would use, without creating the default one."""
    from pathlib import Path

    theme_val = config.get("pdf_theme")
    if theme_val:
        p = Path(str(theme_val))
        if ".." not in p.parts:
            if p.is_absolute() and p.is_file():
                return p
            if repo_root is not None and (Path(repo_root) / p).is_file():
                return Path(repo_root) / p
    doc_dir = Path(doc_path).parent
    root = Path(repo_root) if repo_root is not None else doc_dir
    directory = doc_dir
    while True:
        for name in ("_pdf-theme.css", "_theme.css"):
            if (directory / name).is_file():
                return directory / name
        if directory == root or directory.parent == directory:
            return None
        directory = directory.parent
