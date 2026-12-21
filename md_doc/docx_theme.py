"""
CSS theme parser and applier for Word (docx/dotx) output.

Parses ``_docx-theme.css`` (Word-specific overrides) or falls back to
``_pdf-theme.css`` and applies extracted typography and colour properties
to a python-docx ``Document``.

Theme resolution order (``resolve_docx_theme``):
  1. Walk from the document directory up to ``repo_root``.
  2. At each level: look for ``_docx-theme.css`` first, then ``_pdf-theme.css``.
  3. Return the parsed theme from the first file found, or ``None`` if neither
     exists anywhere in the hierarchy.

Public API
----------
    parse_css_for_word(css_path)                    → dict[str, Any]
    apply_theme_to_doc(doc, theme)                  → None
    set_cell_shading(cell, hex_color)               → None
    resolve_docx_theme(doc_path, repo_root, config) → dict[str, Any] | None
"""

from __future__ import annotations

import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

_log = logging.getLogger(__name__)

# Maximum @import recursion depth to prevent infinite loops
_MAX_IMPORT_DEPTH = 5


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _hex_to_rgb(hex_str: str) -> tuple[int, int, int]:
    """Convert a hex colour string to an (r, g, b) tuple.

    Accepts ``#rrggbb`` or ``#rgb`` (shorthand). Returns (0, 0, 0) on failure.
    """
    h = hex_str.strip().lstrip("#")
    if len(h) == 3:
        h = h[0] * 2 + h[1] * 2 + h[2] * 2
    if len(h) != 6:
        return (0, 0, 0)
    try:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except ValueError:
        return (0, 0, 0)


def _parse_box_model(theme: dict[str, Any], prefix: str, props: dict[str, str]) -> None:
    """Margins and padding (pt) of a block rule, as ``<prefix>_margin_top`` etc."""
    for kind in ("margin", "padding"):
        sides: dict[str, float | None] = {}
        if kind in props:
            sides = dict(_parse_margin(props[kind]))
        for side in ("top", "right", "bottom", "left"):
            value = props.get(f"{kind}-{side}")
            if value is not None:
                sides[side] = 0.0 if value.strip() == "0" else _parse_pt(value)
        for side, pt in sides.items():
            key = f"{prefix}_{kind}_{side}"
            if pt is not None and key not in theme:
                theme[key] = pt


def _parse_pt(value: str) -> float | None:
    """Convert an absolute CSS length to points (pt, px, mm, cm or inches)."""
    m = re.search(r"(-?[\d.]+)\s*(pt|px|mm|cm|in)\b", value, re.IGNORECASE)
    if not m:
        return None
    try:
        number = float(m.group(1))
    except ValueError:
        return None
    return (
        number
        * {"pt": 1, "px": 0.75, "mm": 72 / 25.4, "cm": 720 / 25.4, "in": 72}[m.group(2).lower()]
    )


def _parse_margin(value: str) -> dict[str, float | None]:
    """Parse a CSS margin shorthand into a dict with top/right/bottom/left pt values.

    Returns a dict with keys ``top``, ``right``, ``bottom``, ``left``.
    Values are floats (pt) or ``None`` if a side is not a parseable pt value.
    Non-pt zero values (plain ``0``) map to 0.0.
    """
    parts = value.split()
    pts: list[float | None] = []
    for part in parts:
        if part == "0":
            pts.append(0.0)
        else:
            pts.append(_parse_pt(part))

    if len(pts) == 1:
        v = pts[0]
        return {"top": v, "right": v, "bottom": v, "left": v}
    if len(pts) == 2:
        tb, lr = pts[0], pts[1]
        return {"top": tb, "right": lr, "bottom": tb, "left": lr}
    if len(pts) == 3:
        return {"top": pts[0], "right": pts[1], "bottom": pts[2], "left": pts[1]}
    if len(pts) >= 4:
        return {"top": pts[0], "right": pts[1], "bottom": pts[2], "left": pts[3]}
    return {}


def _parse_padding(value: str) -> tuple[float | None, float | None]:
    """Parse a CSS padding shorthand, returning (top_bottom_pt, left_right_pt).

    Handles 1-value (all sides), 2-value (top/bottom left/right), and
    4-value (top right bottom left) shorthands. Returns (None, None) if
    the values are not pt units or cannot be parsed.
    """
    parts = value.split()
    pts: list[float] = []
    for part in parts:
        pt = _parse_pt(part)
        if pt is not None:
            pts.append(pt)
        else:
            return (None, None)
    if len(pts) == 1:
        return (pts[0], pts[0])
    if len(pts) == 2:
        return (pts[0], pts[1])
    if len(pts) == 4:
        return (pts[0], pts[1])  # top, right (use right for lr)
    return (None, None)


def _strip_comments(css: str) -> str:
    """Remove /* ... */ comments from a CSS string."""
    return re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)


def _parse_blocks(css: str) -> dict[str, dict[str, str]]:
    """Parse selector { property: value; } blocks from CSS.

    Returns a dict mapping selector → {property: value}.
    Later rules override earlier ones for the same selector+property.
    """
    result: dict[str, dict[str, str]] = {}
    # Match selector { declarations }
    for m in re.finditer(r"([^{]+)\{([^}]*)\}", css):
        selectors_raw = m.group(1).strip()
        declarations = m.group(2)
        # Split on comma for grouped selectors (e.g. "h1, h2")
        for selector in selectors_raw.split(","):
            selector = selector.strip()
            if not selector or selector.startswith("@"):
                continue
            if selector not in result:
                result[selector] = {}
            for decl in declarations.split(";"):
                decl = decl.strip()
                if ":" not in decl:
                    continue
                prop, _, val = decl.partition(":")
                prop = prop.strip().lower()
                val = val.strip()
                if prop and val:
                    # Strip !important
                    val = re.sub(r"\s*!important\s*$", "", val).strip()
                    result[selector][prop] = val
    return result


def _load_css_with_imports(css_path: Path, depth: int = 0) -> str:
    """Load CSS file, resolving @import statements recursively.

    Child properties (the file doing the importing) override parent properties
    because we prepend the imported content before the child's own rules.

    Depth-limited to ``_MAX_IMPORT_DEPTH`` to prevent infinite loops.
    """
    if depth > _MAX_IMPORT_DEPTH:
        _log.warning("CSS @import depth limit reached at %s — stopping recursion.", css_path)
        return ""

    try:
        css = css_path.read_text(encoding="utf-8")
    except OSError as exc:
        _log.warning("Could not read CSS file %s: %s", css_path, exc)
        return ""

    # Find @import directives and resolve them
    import_pattern = re.compile(r'@import\s+["\']([^"\']+)["\']\s*;')
    imported_parts: list[str] = []

    def replace_import(m: re.Match[str]) -> str:
        import_file = css_path.parent / m.group(1)
        imported = _load_css_with_imports(import_file.resolve(), depth + 1)
        imported_parts.append(imported)
        return ""  # remove the @import line from the child CSS

    child_css = import_pattern.sub(replace_import, css)
    # Prepend all imported CSS so child rules (child_css) override them
    return "\n".join(imported_parts) + "\n" + child_css


# ---------------------------------------------------------------------------
# Public: parse_css_for_word
# ---------------------------------------------------------------------------


def parse_css_for_word(css_path: Path) -> dict[str, Any]:
    """Parse a CSS theme file and extract properties relevant to Word styling.

    Handles ``@import`` by reading the imported file relative to ``css_path.parent``
    and merging (child properties override parent). This supports the override-theme
    pattern where a sub-folder theme uses ``@import`` to inherit a parent theme.

    Returns a dict with zero or more of these keys:

    - ``font_body``              — body font name (str)
    - ``font_size_body``         — body font size in pt (float)
    - ``font_code``              — monospace font name (str)
    - ``font_table``             — table cell font name (str), from td or table
    - ``color_h1``               — H1 colour hex (str, ``#rrggbb``)
    - ``font_size_h1``           — H1 font size in pt (float)
    - ``color_h2``               — H2 colour hex
    - ``font_size_h2``           — H2 font size in pt
    - ``color_h3``               — H3 colour hex
    - ``font_size_h3``           — H3 font size in pt
    - ``color_h4``               — H4 colour hex
    - ``font_size_h4``           — H4 font size in pt
    - ``color_table_header_bg``  — table header background hex
    - ``color_table_header_text``— table header text colour hex

    If the file cannot be parsed, returns an empty dict rather than crashing.
    """
    try:
        return _do_parse(css_path)
    except Exception as exc:
        _log.warning("Failed to parse CSS theme %s: %s — Word styling skipped.", css_path, exc)
        return {}


_TEXT_INPUT_SELECTORS = (
    'input[type="text"]',
    'input[type="email"]',
    'input[type="date"]',
    "textarea",
    "select",
)


def _parse_form_css(
    theme: dict[str, Any], blocks: dict[str, dict[str, str]], first_color: Any
) -> None:
    """Form-related theme rules: input boxes, field labels and ``display: flex`` rows.

    * ``form_input``: padding / border / fill of a text input (so the Word field
      boxes are as tall and as coloured as the PDF's).
    * ``form_label``: size, colour, weight, case, tracking of ``label`` text.
    * ``flex_rows``: single-class selectors with ``display: flex``, as
      ``{class: {"gap": pt, "wrap": bool}}`` (rendered as table rows / wrapped runs).
    """
    props: dict[str, str] = {}
    for selector in _TEXT_INPUT_SELECTORS:
        if selector in blocks:
            props = blocks[selector]
            break
    if props:
        box: dict[str, float | str] = {}
        if "padding" in props:
            pad = _parse_margin(props["padding"])
            if pad.get("top") is not None:
                box["pad_y"] = float(pad["top"] or 0.0)
            if pad.get("left") is not None:
                box["pad_x"] = float(pad["left"] or 0.0)
        border = props.get("border", "")
        border_pt = _parse_pt(border) if border else None
        if border_pt is not None:
            box["border_pt"] = border_pt
            color = first_color(border)
            if color:
                box["border_color"] = color
        if "background" in props:
            fill = first_color(props["background"])
            if fill:
                box["fill"] = fill
        # WeasyPrint sizes a form control with border-box sizing to its intrinsic
        # height (padding is absorbed), so such a box is much shorter.
        if props.get("box-sizing", "").strip() == "border-box":
            box["border_box"] = True
        font = _parse_pt(props.get("font-size", ""))
        if font is not None:
            box["font_pt"] = font
        margin = _parse_margin(props["margin"]) if "margin" in props else {}
        if margin.get("top") is not None:
            box["margin_top"] = float(margin["top"] or 0.0)
        if margin.get("bottom") is not None:
            box["margin_bottom"] = float(margin["bottom"] or 0.0)
        minimum = _parse_pt(blocks.get("textarea", {}).get("min-height", ""))
        if minimum is not None:
            box["textarea_min"] = minimum
        if box:
            theme["form_input"] = box

    label_props: dict[str, str] = {}
    for selector, rule in blocks.items():
        if selector == "label" or selector.endswith(" label"):
            label_props = {**label_props, **rule}
    if label_props:
        label: dict[str, float | str | bool] = {}
        size = _parse_pt(label_props.get("font-size", ""))
        if size is not None:
            label["size"] = size
        color = first_color(label_props["color"]) if "color" in label_props else None
        if color:
            label["color"] = color
        weight = label_props.get("font-weight", "").strip()
        if weight in ("bold", "bolder") or (weight.isdigit() and int(weight) >= 600):
            label["bold"] = True
        if label_props.get("text-transform", "").strip() == "uppercase":
            label["upper"] = True
        tracking = _parse_pt(label_props.get("letter-spacing", ""))
        if tracking is not None:
            label["tracking"] = tracking
        gap = _parse_pt(label_props.get("margin-bottom", ""))
        if gap is not None:
            label["gap"] = gap
        if label:
            theme["form_label"] = label

    flex: dict[str, dict[str, float | bool]] = {}
    for selector, rule in blocks.items():
        match = re.fullmatch(r"\.([\w-]+)", selector.strip())
        if not match or rule.get("display", "").strip() not in ("flex", "inline-flex"):
            continue
        gap_pt = _parse_pt(rule.get("gap", "")) or 0.0
        flex[match.group(1)] = {
            "gap": gap_pt,
            "wrap": rule.get("flex-wrap", "").strip() == "wrap",
        }
    if flex:
        theme["flex_rows"] = flex


# A paragraph class rule Word can turn into a paragraph style: ``p.name``,
# optionally under the PDF's ``.report-body`` wrapper.
_PARA_CLASS_SELECTOR = re.compile(r"(?:\.report-body\s+)?p\.([A-Za-z][\w-]*)")
# The body-paragraph indent rule: ``p + p``, optionally under ``.report-body``.
_PARA_INDENT_SELECTOR = re.compile(r"(?:\.report-body\s+)?p\s*\+\s*p")


def _parse_paragraph_rules(
    theme: dict[str, Any], blocks: dict[str, dict[str, str]], first_font: Any, first_color: Any
) -> None:
    """Paragraph classes and the book-style first-line indent.

    * ``para_classes``: ``{class: {...}}`` for each ``p.class`` rule
      with text properties. The Word builder gives ``<p class="…">`` a paragraph
      style of the same name built from it (font, size, weight, style, colour,
      margins, indent, line height, alignment).
    * ``para_indent_pt``: first-line indent from ``p + p { text-indent }``,
      applied to a body paragraph that directly follows another one.
    """
    classes: dict[str, dict[str, Any]] = {}
    for selector, props in blocks.items():
        selector = " ".join(selector.split())
        if _PARA_INDENT_SELECTOR.fullmatch(selector):
            indent = _parse_pt(props.get("text-indent", ""))
            if indent is not None:
                theme["para_indent_pt"] = indent
            continue
        match = _PARA_CLASS_SELECTOR.fullmatch(selector)
        if not match:
            continue
        rule: dict[str, Any] = classes.get(match.group(1), {})
        if "font-family" in props:
            rule["font"] = first_font(props["font-family"])
            rule["font_stack"] = props["font-family"]
        size = _parse_pt(props.get("font-size", ""))
        if size is not None:
            rule["size"] = size
        weight = props.get("font-weight", "").strip().lower()
        if weight:
            rule["bold"] = weight == "bold" or (weight.isdigit() and int(weight) >= 600)
        if props.get("font-style", "").strip().lower() in ("italic", "oblique"):
            rule["italic"] = True
        transform = props.get("text-transform", "").strip().lower()
        if transform:
            rule["caps"] = transform == "uppercase"
        if "color" in props:
            color = first_color(props["color"])
            if color:
                rule["color"] = color
        margins = _parse_margin(props["margin"]) if "margin" in props else {}
        for side, css_prop in (("top", "margin-top"), ("bottom", "margin-bottom")):
            value = _parse_pt(props[css_prop]) if css_prop in props else margins.get(side)
            if value is not None:
                rule[f"space_{side}"] = value
        if "text-indent" in props:
            indent = 0.0 if props["text-indent"].strip() == "0" else _parse_pt(props["text-indent"])
            if indent is not None:
                rule["indent"] = indent
        line_height = props.get("line-height", "").strip()
        if re.fullmatch(r"[\d.]+", line_height):
            rule["line_height"] = float(line_height)
        align = props.get("text-align", "").strip().lower()
        if align:
            rule["align"] = align
        if rule:
            classes[match.group(1)] = rule
    if classes:
        theme["para_classes"] = classes


def _do_parse(css_path: Path) -> dict[str, Any]:
    raw_css = _load_css_with_imports(css_path)
    clean = _strip_comments(raw_css)
    blocks = _parse_blocks(clean)

    theme: dict[str, Any] = {}

    def _first_font(value: str) -> str:
        """Return the first font name from a font-family value."""
        first = value.split(",")[0].strip()
        # Strip surrounding quotes
        first = first.strip("'\"")
        return first if first else value

    def _first_color(value: str) -> str | None:
        """Extract a simple hex colour from a value string."""
        m = re.search(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", value)
        if m:
            return m.group(0).lower()
        return None

    # body / html
    for sel in ("body", "html", "html, body", "html,body"):
        props = blocks.get(sel, {})
        if "font-family" in props and "font_body" not in theme:
            theme["font_body"] = _first_font(props["font-family"])
            theme["font_stack_body"] = props["font-family"]
        if "font-size" in props and "font_size_body" not in theme:
            pt = _parse_pt(props["font-size"])
            if pt is not None:
                theme["font_size_body"] = pt
        if "color" in props and "color_body" not in theme:
            col = _first_color(props["color"])
            if col:
                theme["color_body"] = col
        if "line-height" in props and "line_height_body" not in theme:
            try:
                theme["line_height_body"] = float(props["line-height"].strip())
            except ValueError:
                pass
        if "text-align" in props and "text_align_body" not in theme:
            theme["text_align_body"] = props["text-align"].strip().lower()

    # p — paragraph spacing and alignment
    for sel in ("p", "body p"):
        props = blocks.get(sel, {})
        # Handle both shorthand `margin` and explicit `margin-top`/`margin-bottom`
        if "margin" in props and (
            "para_space_after" not in theme or "para_space_before" not in theme
        ):
            m = _parse_margin(props["margin"])
            if m.get("bottom") is not None and "para_space_after" not in theme:
                theme["para_space_after"] = m["bottom"]
            if m.get("top") is not None and "para_space_before" not in theme:
                theme["para_space_before"] = m["top"]
        for css_prop, theme_key in (
            ("margin-bottom", "para_space_after"),
            ("margin-top", "para_space_before"),
        ):
            if css_prop in props and theme_key not in theme:
                pt = _parse_pt(props[css_prop])
                if pt is not None:
                    theme[theme_key] = pt
        if "text-align" in props and "text_align_body" not in theme:
            theme["text_align_body"] = props["text-align"].strip().lower()

    # li — list-item spacing and line height (mirrors what the PDF gets from
    # the same rules; applied to Word's List Bullet/Number styles)
    for sel in ("li", "ul li", "ol li"):
        props = blocks.get(sel, {})
        if "margin" in props and ("li_space_after" not in theme or "li_space_before" not in theme):
            m = _parse_margin(props["margin"])
            if m.get("bottom") is not None and "li_space_after" not in theme:
                theme["li_space_after"] = m["bottom"]
            if m.get("top") is not None and "li_space_before" not in theme:
                theme["li_space_before"] = m["top"]
        for css_prop, theme_key in (
            ("margin-bottom", "li_space_after"),
            ("margin-top", "li_space_before"),
        ):
            if css_prop in props and theme_key not in theme:
                pt = _parse_pt(props[css_prop])
                if pt is not None:
                    theme[theme_key] = pt
        if "line-height" in props and "li_line_height" not in theme:
            try:
                theme["li_line_height"] = float(props["line-height"].strip())
            except ValueError:
                pass

    # headings
    for level in range(1, 5):
        tag = f"h{level}"
        props = blocks.get(tag, {})
        if "font-family" in props:
            theme[f"font_{tag}"] = _first_font(props["font-family"])
            theme[f"font_stack_{tag}"] = props["font-family"]
        if "color" in props:
            col = _first_color(props["color"])
            if col:
                theme[f"color_{tag}"] = col
        if "font-size" in props:
            pt = _parse_pt(props["font-size"])
            if pt is not None:
                theme[f"font_size_{tag}"] = pt
        if "font-weight" in props:
            fw = props["font-weight"].strip().lower()
            try:
                theme[f"bold_{tag}"] = fw == "bold" or int(fw) >= 600
            except ValueError:
                theme[f"bold_{tag}"] = fw in ("bold", "bolder")
        # Heading spacing
        if "margin-top" in props:
            pt = _parse_pt(props["margin-top"])
            if pt is not None:
                theme[f"space_before_{tag}"] = pt
        if "margin-bottom" in props:
            pt = _parse_pt(props["margin-bottom"])
            if pt is not None:
                theme[f"space_after_{tag}"] = pt

    # code — inline monospace font, size, colour
    code_props = blocks.get("code", {})
    if "font-family" in code_props:
        theme["font_code"] = _first_font(code_props["font-family"])
        theme["font_stack_code"] = code_props["font-family"]
    if "font-size" in code_props:
        pt = _parse_pt(code_props["font-size"])
        if pt is not None:
            theme["font_size_code"] = pt
    if "color" in code_props:
        col = _first_color(code_props["color"])
        if col:
            theme["color_code"] = col

    # pre — code block font size and left-border accent
    pre_props = blocks.get("pre", {})
    if "font-size" in pre_props:
        pt = _parse_pt(pre_props["font-size"])
        if pt is not None:
            theme["font_size_pre"] = pt
    if "border-left" in pre_props:
        val = pre_props["border-left"]
        col = _first_color(val)
        if col:
            theme["pre_border_color"] = col
        pt = _parse_pt(val)
        if pt is not None:
            theme["pre_border_pt"] = pt
    if "background" in pre_props:
        col = _first_color(pre_props["background"])
        if col:
            theme["pre_background_color"] = col

    # pre / blockquote box model (vertical rhythm + padding the PDF applies)
    _parse_box_model(theme, "pre", pre_props)
    _parse_box_model(theme, "blockquote", blocks.get("blockquote", {}))
    # Paragraphs inside a blockquote carry their own (usually smaller) margins.
    _parse_box_model(theme, "blockquote_p", blocks.get("blockquote p", {}))
    if "line-height" in pre_props:
        try:
            theme["pre_line_height"] = float(pre_props["line-height"].strip())
        except ValueError:
            pass

    # blockquote — left border, text colour, italic
    bq_props = blocks.get("blockquote", {})
    if "background" in bq_props:
        col = _first_color(bq_props["background"])
        if col:
            theme["blockquote_background_color"] = col
    if "border-left" in bq_props:
        val = bq_props["border-left"]
        col = _first_color(val)
        if col:
            theme["blockquote_border_color"] = col
        pt = _parse_pt(val)
        if pt is not None:
            theme["blockquote_border_pt"] = pt
    if "color" in bq_props:
        col = _first_color(bq_props["color"])
        if col:
            theme["color_blockquote"] = col

    # hr — border-top color and size
    hr_props = blocks.get("hr", {})
    for css_prop in ("border-top", "border"):
        if css_prop in hr_props:
            val = hr_props[css_prop]
            col = _first_color(val)
            if col and "color_hr" not in theme:
                theme["color_hr"] = col
            pt = _parse_pt(val)
            if pt is not None and "size_hr" not in theme:
                theme["size_hr"] = pt
    # hr margins collapse with the neighbouring paragraphs' margins in CSS.
    if "margin" in hr_props:
        margin = _parse_margin(hr_props["margin"])
        if margin.get("top") is not None and "hr_space_before" not in theme:
            theme["hr_space_before"] = margin["top"]
        if margin.get("bottom") is not None and "hr_space_after" not in theme:
            theme["hr_space_after"] = margin["bottom"]
    for css_prop, theme_key in (
        ("margin-top", "hr_space_before"),
        ("margin-bottom", "hr_space_after"),
    ):
        if css_prop in hr_props and theme_key not in theme:
            pt = _parse_pt(hr_props[css_prop])
            if pt is not None:
                theme[theme_key] = pt

    _parse_form_css(theme, blocks, _first_color)
    _parse_paragraph_rules(theme, blocks, _first_font, _first_color)

    # Cover rules the Word cover reads (raw declarations; the cover builder
    # falls back to the PDF default theme's values for anything unset).
    cover_css = {
        sel: dict(blocks[sel])
        for sel in (
            ".cover-meta",
            ".cover-meta strong",
            ".cover-footer",
            # Read for display / visibility only:
            ".cover-label",
            ".cover-subtitle",
            ".cover-divider",
            ".cover-version",
            ".cover-logo",
            ".cover-bar-logo",
        )
        if sel in blocks
    }
    if cover_css:
        theme["cover_css"] = cover_css

    # Page footnotes — .md-footnote sets the Word footnote text style.
    note_props = blocks.get(".md-footnote", {})
    if "font-family" in note_props:
        theme["font_footnote"] = _first_font(note_props["font-family"])
        theme["font_stack_footnote"] = note_props["font-family"]
    note_size = _parse_pt(note_props.get("font-size", ""))
    if note_size is not None:
        theme["font_size_footnote"] = note_size

    # a — hyperlink colour
    a_props = blocks.get("a", {})
    if "color" in a_props:
        col = _first_color(a_props["color"])
        if col:
            theme["color_link"] = col

    # table — font family (td wins over table, as td inherits from table)
    table_props = blocks.get("table", {})
    table_family = blocks.get("td", {}).get("font-family") or table_props.get("font-family")
    if table_family:
        theme["font_table"] = _first_font(table_family)
        theme["font_stack_table"] = table_family

    # table — font size
    if "font-size" in table_props:
        pt = _parse_pt(table_props["font-size"])
        if pt is not None:
            theme["font_size_table"] = pt

    margins = _parse_margin(table_props.get("margin", ""))
    bottom = table_props.get("margin-bottom")
    after = _parse_pt(bottom) if bottom else margins.get("bottom")
    if after is not None:
        theme["table_space_after"] = after

    # table header (th) — background, colour, font size, transform, letter-spacing, padding
    th_props = blocks.get("th", {})
    if "background" in th_props:
        val = th_props["background"]
        col = _first_color(val)
        if col:
            theme["color_table_header_bg"] = col
    if "color" in th_props:
        col = _first_color(th_props["color"])
        if col:
            theme["color_table_header_text"] = col
    if "font-size" in th_props:
        pt = _parse_pt(th_props["font-size"])
        if pt is not None:
            theme["font_size_th"] = pt
    if th_props.get("text-transform", "").strip().lower() == "uppercase":
        theme["uppercase_th"] = True
    if "letter-spacing" in th_props:
        pt = _parse_pt(th_props["letter-spacing"])
        if pt is not None:
            theme["letter_spacing_th_pt"] = pt
    if "padding" in th_props:
        tb, lr = _parse_padding(th_props["padding"])
        if tb is not None:
            theme.setdefault("padding_cell_tb_pt", tb)
        if lr is not None:
            theme.setdefault("padding_cell_lr_pt", lr)

    # table body cells (td) — bottom border colour, size, and padding
    td_props = blocks.get("td", {})
    if "font-size" in td_props:
        pt = _parse_pt(td_props["font-size"])
        if pt is not None:
            theme["font_size_table"] = pt
    if "border-bottom" in td_props:
        val = td_props["border-bottom"]
        col = _first_color(val)
        if col:
            theme["color_table_cell_border"] = col
        pt = _parse_pt(val)
        if pt is not None:
            theme["size_table_cell_border"] = pt
    if "padding" in td_props:
        tb, lr = _parse_padding(td_props["padding"])
        if tb is not None:
            theme.setdefault("padding_cell_tb_pt", tb)
        if lr is not None:
            theme.setdefault("padding_cell_lr_pt", lr)

    # alternating row background — tr:nth-child(even) td
    even_row_props = blocks.get("tr:nth-child(even) td", {})
    if "background" in even_row_props:
        col = _first_color(even_row_props["background"])
        if col:
            theme["color_table_row_alt_bg"] = col

    # last row border — tr:last-child td
    last_row_props = blocks.get("tr:last-child td", {})
    if "border-bottom" in last_row_props:
        val = last_row_props["border-bottom"]
        col = _first_color(val)
        if col:
            theme["color_table_last_row_border"] = col
        pt = _parse_pt(val)
        if pt is not None:
            theme["size_table_last_row_border"] = pt

    # strong — colour for bold text
    strong_props = blocks.get("strong", {})
    if "color" in strong_props:
        col = _first_color(strong_props["color"])
        if col:
            theme["color_strong"] = col

    # em — colour for italic text
    em_props = blocks.get("em", {})
    if "color" in em_props:
        col = _first_color(em_props["color"])
        if col:
            theme["color_em"] = col

    # Forced page breaks before headings — mirrors the PDF theme's
    # `.report-body h1 { page-break-before: always; }` so Word starts the same
    # sections on a fresh page.
    for level in range(1, 5):
        tag = f"h{level}"
        for sel in (tag, f".report-body {tag}", f"body {tag}"):
            props = blocks.get(sel, {})
            pb = (props.get("page-break-before") or props.get("break-before") or "").lower()
            if pb.strip() in ("always", "page"):
                theme[f"page_break_before_{tag}"] = True

    # Class-qualified overrides, e.g. `.report-body h2.frontmatter { break-before:
    # auto }` (sections that run on) or `h3.chapter { break-before: page }`:
    # theme["page_break_before_classes"]["h2"]["frontmatter"] = False.
    class_breaks: dict[str, dict[str, bool]] = {}
    for sel, props in blocks.items():
        hm = re.fullmatch(r"(?:(?:\.report-body|body)\s+)?(h[1-4])\.([\w-]+)", sel.strip())
        pb = (props.get("page-break-before") or props.get("break-before") or "").strip().lower()
        if hm and pb:
            if pb in ("always", "page"):
                class_breaks.setdefault(hm.group(1), {})[hm.group(2)] = True
            elif pb in ("auto", "avoid"):
                class_breaks.setdefault(hm.group(1), {})[hm.group(2)] = False
    if class_breaks:
        theme["page_break_before_classes"] = class_breaks

    # h1 border-bottom
    h1_props = blocks.get("h1", {})
    if "border-bottom" in h1_props:
        val = h1_props["border-bottom"]
        col = _first_color(val)
        if col:
            theme["h1_border_color"] = col
        pt = _parse_pt(val)
        if pt is not None:
            theme["h1_border_pt"] = pt

    return theme


# ---------------------------------------------------------------------------
# Public: apply_theme_to_doc
# ---------------------------------------------------------------------------


def _apply_font_name(font: Any, name: str) -> None:
    """Set a font name and strip any inherited Word theme-font attributes.

    python-docx's ``font.name`` setter writes ``w:ascii`` / ``w:hAnsi`` but
    does NOT remove ``w:asciiTheme`` / ``w:hAnsiTheme``.  Word treats theme
    attributes as higher-priority than explicit names, so Calibri Light keeps
    appearing even after the setter runs.  We strip the theme attributes here
    so the explicit name wins.
    """
    font.name = name
    rFonts = font._element.rPr.get_or_add_rFonts() if hasattr(font._element, "rPr") else None
    # Access rFonts via the lower-level XML when available
    try:
        rPr = font._element.rPr
        if rPr is None:
            return
        rFonts = rPr.find(qn("w:rFonts"))
        if rFonts is None:
            return
        for attr in (
            qn("w:asciiTheme"),
            qn("w:hAnsiTheme"),
            qn("w:eastAsiaTheme"),
            qn("w:cstheme"),
        ):
            if rFonts.get(attr) is not None:
                del rFonts.attrib[attr]
    except Exception:
        pass


def apply_theme_to_doc(doc: Any, theme: dict[str, Any]) -> None:
    """Apply a parsed CSS theme dict to Word document styles.

    Sets font name and size on Normal, headings, and List Paragraph styles.
    Silently skips styles that don't exist in the document.

    Parameters
    ----------
    doc:
        The python-docx Document to modify (in-place).
    theme:
        Dict returned by ``parse_css_for_word()``. May be empty — in that case
        this function is a no-op.
    """
    if not theme:
        return

    font_body = theme.get("font_body")
    font_size_body = theme.get("font_size_body")

    _ALIGN_MAP = {
        "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
        "left": WD_ALIGN_PARAGRAPH.LEFT,
        "right": WD_ALIGN_PARAGRAPH.RIGHT,
        "center": WD_ALIGN_PARAGRAPH.CENTER,
        "centre": WD_ALIGN_PARAGRAPH.CENTER,
    }

    # Normal style
    try:
        normal = doc.styles["Normal"]
        if font_body:
            _apply_font_name(normal.font, font_body)
        if font_size_body is not None:
            normal.font.size = Pt(font_size_body)
        if "color_body" in theme:
            r, g, b = _hex_to_rgb(theme["color_body"])
            normal.font.color.rgb = RGBColor(r, g, b)
        if "text_align_body" in theme:
            align = _ALIGN_MAP.get(theme["text_align_body"])
            if align is not None:
                normal.paragraph_format.alignment = align
        if "para_space_after" in theme:
            normal.paragraph_format.space_after = Pt(theme["para_space_after"])
        if "para_space_before" in theme:
            normal.paragraph_format.space_before = Pt(theme["para_space_before"])
        if "line_height_body" in theme:
            normal.paragraph_format.line_spacing = Pt(
                (font_size_body or 11) * theme["line_height_body"]
            )
            normal.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    except KeyError:
        pass

    # List styles — match Normal font and color; li { margin / line-height }
    # from the CSS controls the list-item spacing (same rules as the PDF).
    for list_style in ("List Paragraph", "List Bullet", "List Number"):
        try:
            lp = doc.styles[list_style]
        except KeyError:
            continue
        if font_body:
            _apply_font_name(lp.font, font_body)
        if font_size_body is not None:
            lp.font.size = Pt(font_size_body)
        if "color_body" in theme:
            r, g, b = _hex_to_rgb(theme["color_body"])
            lp.font.color.rgb = RGBColor(r, g, b)
        if "li_space_after" in theme or "li_space_before" in theme:
            # Word's list styles suppress spacing between items of the same
            # style (contextualSpacing); CSS li margins always apply.
            pPr = lp.element.get_or_add_pPr()
            for contextual in pPr.findall(qn("w:contextualSpacing")):
                pPr.remove(contextual)
        if "li_space_after" in theme:
            lp.paragraph_format.space_after = Pt(theme["li_space_after"])
        if "li_space_before" in theme:
            lp.paragraph_format.space_before = Pt(theme["li_space_before"])
        if "li_line_height" in theme:
            lp.paragraph_format.line_spacing = Pt((font_size_body or 11) * theme["li_line_height"])
            lp.paragraph_format.line_spacing_rule = WD_LINE_SPACING.AT_LEAST

    # Hyperlink style — apply link colour
    try:
        hl = doc.styles["Hyperlink"]
        if "color_link" in theme:
            r, g, b = _hex_to_rgb(theme["color_link"])
            hl.font.color.rgb = RGBColor(r, g, b)
    except KeyError:
        pass

    # Title and Subtitle styles — override with theme font so cover page matches
    for style_name in ("Title", "Subtitle"):
        try:
            s = doc.styles[style_name]
            if font_body:
                _apply_font_name(s.font, font_body)
        except KeyError:
            pass

    # Paragraph class styles — one Word paragraph style per ``p.class`` rule,
    # named after the class (``caption`` reuses Word's built-in Caption).
    for name, rule in (theme.get("para_classes") or {}).items():
        _apply_para_class_style(doc, name, rule, font_size_body, _ALIGN_MAP)

    # Heading styles H1–H4
    for level in range(1, 5):
        style_name = f"Heading {level}"
        tag = f"h{level}"
        color_key = f"color_{tag}"
        size_key = f"font_size_{tag}"

        try:
            heading_style = doc.styles[style_name]
        except KeyError:
            continue

        # Font name — only set if explicitly declared for this heading level
        heading_font = theme.get(f"font_{tag}")
        if heading_font:
            _apply_font_name(heading_style.font, heading_font)
        elif font_body:
            # Fall back to body font if no heading-specific font
            _apply_font_name(heading_style.font, font_body)

        # Font size
        if size_key in theme:
            heading_style.font.size = Pt(theme[size_key])

        # Headings must not inherit the fixed body line box: larger glyphs
        # would be clipped. CSS unitless line-height scales with font size.
        size = theme.get(size_key) or (
            heading_style.font.size.pt if heading_style.font.size else font_size_body or 11
        )
        heading_style.paragraph_format.line_spacing = Pt(size * theme.get("line_height_body", 1.2))

        # Font colour
        if color_key in theme:
            r, g, b = _hex_to_rgb(theme[color_key])
            heading_style.font.color.rgb = RGBColor(r, g, b)

        # Bold
        bold_key = f"bold_{tag}"
        if bold_key in theme:
            heading_style.font.bold = theme[bold_key]

        # Spacing
        if f"space_before_{tag}" in theme:
            heading_style.paragraph_format.space_before = Pt(theme[f"space_before_{tag}"])
        if f"space_after_{tag}" in theme:
            heading_style.paragraph_format.space_after = Pt(theme[f"space_after_{tag}"])


# ---------------------------------------------------------------------------
# Public: set_cell_shading
# ---------------------------------------------------------------------------


def _apply_para_class_style(
    doc: Any,
    name: str,
    rule: dict[str, Any],
    font_size_body: float | None,
    align_map: dict[str, Any],
) -> None:
    """Create or update the paragraph style *name* from a parsed class rule."""
    from docx.enum.style import WD_STYLE_TYPE

    try:
        style = doc.styles[name]
    except KeyError:
        style = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = doc.styles["Normal"]
    style.quick_style = True
    font = style.font
    if rule.get("font"):
        _apply_font_name(font, rule["font"])
    size = rule.get("size") or font_size_body
    if rule.get("size"):
        font.size = Pt(rule["size"])
    if "bold" in rule:
        font.bold = rule["bold"]
    # Built-in styles such as Caption are italic by default; follow the CSS.
    font.italic = bool(rule.get("italic"))
    if "caps" in rule:
        font.all_caps = rule["caps"]
    if rule.get("color"):
        r, g, b = _hex_to_rgb(rule["color"])
        font.color.rgb = RGBColor(r, g, b)
    fmt = style.paragraph_format
    if "space_top" in rule:
        fmt.space_before = Pt(rule["space_top"])
    if "space_bottom" in rule:
        fmt.space_after = Pt(rule["space_bottom"])
    if "indent" in rule:
        fmt.first_line_indent = Pt(rule["indent"])
    if "line_height" in rule:
        fmt.line_spacing = Pt((size or 11) * rule["line_height"])
        fmt.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    align = align_map.get(rule.get("align", ""))
    if align is not None:
        fmt.alignment = align


def find_docx_theme_css(
    doc_path: Path,
    repo_root: Path,
    config: "dict[str, Any] | None" = None,
) -> "Path | None":
    """Find the nearest Word CSS theme file for *doc_path*.

    When *config* carries a ``pdf_theme`` override (the ``--theme`` CLI flag or
    the ``pdf_theme`` key), that file wins outright — the same precedence the
    PDF builder's ``_resolve_css`` applies — so a single theme override drives
    every output format consistently.

    Otherwise walks from ``doc_path.parent`` up to (and including)
    ``repo_root``.  At each directory level it looks for:

    1. ``_docx-theme.css`` — Word-specific overrides (takes priority)
    2. ``_theme.css``      — shared base theme
    3. ``_pdf-theme.css``  — fallback shared theme

    Returns the path of the first theme file found, or ``None`` if no theme
    file exists anywhere in the hierarchy.

    Parameters
    ----------
    doc_path:
        Path to the source ``.md`` file being built.
    repo_root:
        Top of the search hierarchy (typically the workspace or repo root).
    config:
        Resolved document config; only ``pdf_theme`` is consulted.
    """
    theme_val = (config or {}).get("pdf_theme")
    if theme_val:
        p = Path(theme_val)
        # Mirror pdf._resolve_css security constraints on user-provided paths.
        if ".." in p.parts:
            _log.warning("Ignoring pdf_theme path %r — '..' components are not allowed.", theme_val)
        elif p.is_absolute() and p.exists():
            return p
        elif repo_root and (repo_root / p).exists():
            resolved = (repo_root / p).resolve()
            if resolved.is_relative_to(repo_root.resolve()):
                return resolved

    try:
        start = doc_path.resolve().parent
        stop = repo_root.resolve()
    except Exception:
        return None

    # Build the list of directories to check, from deepest to shallowest
    dirs: list[Path] = []
    current = start
    while True:
        dirs.append(current)
        if current == stop:
            break
        parent = current.parent
        if parent == current:
            # filesystem root — stop
            break
        current = parent

    for d in dirs:
        for filename in ("_docx-theme.css", "_theme.css", "_pdf-theme.css"):
            candidate = d / filename
            if candidate.is_file():
                _log.debug("docx theme: using %s for %s", candidate, doc_path)
                return candidate

    return None


@lru_cache(maxsize=64)
def _resolve_font_stack(stack: str) -> str | None:
    """Use the PDF renderer's font matcher for CSS fallback lists.

    OOXML has no CSS family stack. Resolve it on the build host so Word and
    PDF select the same installed family. Word-only hosts without Pango keep
    the requested primary font rather than failing an otherwise valid build.
    """
    if "," not in stack:
        return None
    return _match_installed(stack)


_GENERIC_FAMILIES = {"serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui", "math"}


def _supplied_font_stack(stack: str, supplied: dict[str, str]) -> str | None:
    """The family Word gets for *stack* when the ``fonts`` key supplies some of it.

    A supplied family is available on every machine, as it is to the PDF (which
    loads it with ``@font-face``). The first family in the stack that is
    supplied wins, unless an installed family listed before it matches first.
    ``None`` when the stack names no supplied family.
    """
    names = [p.strip().strip("\"'") for p in stack.split(",") if p.strip()]
    for i, name in enumerate(names):
        family = supplied.get(name.lower())
        if family is None:
            continue
        earlier = names[:i]
        if earlier:
            matched = _match_installed(",".join(earlier))
            if any(n.lower() in _GENERIC_FAMILIES for n in earlier):
                return matched or family
            if matched and matched.lower() in {n.lower() for n in earlier}:
                return matched
        return family
    return None


@lru_cache(maxsize=64)
def _match_installed(stack: str) -> str | None:
    """The installed family Pango (the PDF renderer) picks for *stack*."""
    try:
        from weasyprint.text.ffi import ffi, pango, gobject
        from weasyprint.text.fonts import FontConfiguration

        fonts = FontConfiguration()
        context = ffi.gc(
            pango.pango_font_map_create_context(fonts.font_map), gobject.g_object_unref
        )
        description = ffi.gc(pango.pango_font_description_new(), pango.pango_font_description_free)
        families = ",".join(p.strip().strip("\"'") for p in stack.split(","))
        pango.pango_font_description_set_family(description, families.encode())
        pango.pango_font_description_set_absolute_size(description, 12 * 1024)
        font = pango.pango_font_map_load_font(fonts.font_map, context, description)
        if font == ffi.NULL:
            return None
        font = ffi.gc(font, gobject.g_object_unref)
        matched = ffi.gc(pango.pango_font_describe(font), pango.pango_font_description_free)
        return ffi.string(pango.pango_font_description_get_family(matched)).decode()
    except Exception:
        _log.debug("PDF font matching unavailable; retaining requested Word font", exc_info=True)
        return None


def resolve_docx_theme(
    doc_path: Path,
    repo_root: Path,
    config: "dict[str, Any] | None" = None,
) -> "dict[str, Any] | None":
    """Find and parse the nearest Word CSS theme for *doc_path*.

    Thin wrapper over :func:`find_docx_theme_css` + :func:`parse_css_for_word`;
    see the former for the resolution order.
    """
    path = find_docx_theme_css(doc_path, repo_root, config)
    if not path:
        return None
    theme = parse_css_for_word(path)
    faces = _config_font_faces(config, doc_path, repo_root)
    supplied = {family.lower(): family for family, _path, _weight, _style in faces}
    if faces:
        from .pdf_features import _font_face

        # @font-face rules for measuring with the same files the PDF embeds
        theme["font_face_css"] = "\n".join(_font_face(*face) for face in faces)

    def resolve(stack: str) -> str | None:
        return _supplied_font_stack(stack, supplied) or _resolve_font_stack(stack)

    for key, stack in list(theme.items()):
        if key.startswith("font_stack_"):
            family = resolve(stack)
            if family:
                theme[key.replace("font_stack_", "font_", 1)] = family
    for rule in (theme.get("para_classes") or {}).values():
        if rule.get("font_stack"):
            family = resolve(rule["font_stack"])
            if family:
                rule["font"] = family
    return theme


def _config_font_faces(
    config: "dict[str, Any] | None", doc_path: Path, repo_root: Path
) -> "list[tuple[str, Path, str, str]]":
    """The ``fonts`` key's faces, resolved like the PDF builder resolves them."""
    if not config or not config.get("fonts"):
        return []
    try:
        from .builders.pdf import _resolve_logo
        from .pdf_features import font_faces

        return font_faces(config, lambda value: _resolve_logo(value, repo_root, doc_path))
    except Exception:  # noqa: BLE001 - fonts are best effort, as in the PDF
        _log.debug("fonts key not resolved for Word", exc_info=True)
        return []


def set_para_shading(paragraph: Any, hex_color: str) -> None:
    """Set a paragraph's background shading colour using w:shd on the pPr.

    Parameters
    ----------
    paragraph:
        A python-docx ``Paragraph`` object.
    hex_color:
        Hex colour string (``#rrggbb`` or ``#rgb``). Leading ``#`` is stripped.
    """
    fill = hex_color.lstrip("#").upper()
    pPr = paragraph._p.get_or_add_pPr()
    for existing in pPr.findall(qn("w:shd")):
        pPr.remove(existing)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    pPr.append(shd)


def patch_docx_theme_fonts(path: "Path", font_body: str, font_heading: str | None = None) -> None:
    """Patch ``word/theme/theme1.xml`` in a saved .docx to set the major/minor fonts.

    This ensures that any element referencing the document theme font
    (via ``w:asciiTheme``) renders in *font_body* rather than the default
    Calibri/Cambria, and that renderers that do font substitution (e.g.
    LibreOffice on Linux) use the correct font family.

    Parameters
    ----------
    path:
        Path to the saved .docx or .dotx file (patched in-place).
    font_body:
        Font name to use as the minor (body) theme font.
    font_heading:
        Font name to use as the major (heading) theme font.
        Defaults to *font_body* if not provided.
    """
    import re
    import shutil
    import zipfile

    heading_font = font_heading or font_body
    tmp = path.with_suffix(".tmptheme")
    shutil.move(str(path), str(tmp))
    try:
        with zipfile.ZipFile(tmp, "r") as zin:
            with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zout:
                for item in zin.infolist():
                    data = zin.read(item.filename)
                    if item.filename == "word/theme/theme1.xml":
                        xml = data.decode("utf-8")
                        # Patch <a:majorFont><a:latin typeface="..."/>
                        xml = re.sub(
                            r'(<a:majorFont>\s*<a:latin typeface=")[^"]*(")',
                            rf"\g<1>{heading_font}\g<2>",
                            xml,
                            flags=re.DOTALL,
                        )
                        # Patch <a:minorFont><a:latin typeface="..."/>
                        xml = re.sub(
                            r'(<a:minorFont>\s*<a:latin typeface=")[^"]*(")',
                            rf"\g<1>{font_body}\g<2>",
                            xml,
                            flags=re.DOTALL,
                        )
                        data = xml.encode("utf-8")
                    zout.writestr(item, data)
    except Exception:
        shutil.move(str(tmp), str(path))
        raise
    finally:
        if tmp.exists():
            tmp.unlink()


def set_cell_shading(cell: Any, hex_color: str) -> None:
    """Set a table cell's background colour using OxmlElement (w:shd).

    Parameters
    ----------
    cell:
        A python-docx ``_Cell`` object.
    hex_color:
        Hex colour string (``#rrggbb`` or ``#rgb``). The leading ``#`` is
        stripped automatically.
    """
    fill = hex_color.lstrip("#").upper()
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    # Remove any existing w:shd
    for existing in tcPr.findall(qn("w:shd")):
        tcPr.remove(existing)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)
