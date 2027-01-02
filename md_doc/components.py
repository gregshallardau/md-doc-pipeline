"""Authoring components expanded from ``::: name`` fenced blocks.

A block looks like::

    ::: callout
    A neutral callout; declare other kinds with the ``callouts`` config key.
    :::

    ::: rings
    title: Framework
    caption: Figure 1 The framework
    rings:
      - {label: Context, fill: "#e5e7eb", text: "#1f2937"}
      - {label: Management, fill: "#1f4e79", text: "#ffffff"}
    centre: {label: People}
    :::

Both builders call :func:`expand_components` on the Markdown body before the
Markdown is converted to HTML. Callouts become ``<blockquote>`` elements (which
the Word builder already shades and rules from inline colours); figures become
an inline SVG in PDF and a ``mddocsvg:`` image reference that the Word builder
rasterises.
"""

from __future__ import annotations

import base64
import html
import logging
import re
from dataclasses import dataclass
from typing import Any

import yaml

from .literal import transform_outside_code

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Callouts
# ---------------------------------------------------------------------------

#: Callout kinds are not built in: ``::: callout`` is a neutral box, and the
#: ``callouts`` config key declares any others (``note``, ``warning``, ``must``
#: …) with their own label and colours.
DEFAULT_CALLOUT = "callout"
DEFAULT_CALLOUT_COLOR = "#2563eb"

_HEX_RE = re.compile(r"#(?:[0-9a-fA-F]{3}){1,2}")
_KIND_RE = re.compile(r"[A-Za-z][\w-]*")


@dataclass(frozen=True)
class Callout:
    """How one callout kind looks: label text (may be empty) and its colours."""

    label: str
    background: str
    rule: str
    label_color: str


def _hex(value: Any) -> str | None:
    """``#rrggbb`` (lower case) for a ``#rgb`` / ``#rrggbb`` string, else None."""
    text = str(value or "").strip()
    if not _HEX_RE.fullmatch(text):
        return None
    if len(text) == 4:
        text = "#" + "".join(c * 2 for c in text[1:])
    return text.lower()


def _rgb(color: str) -> tuple[int, int, int]:
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def _contrast(a: str, b: str) -> float:
    """WCAG contrast ratio of two ``#rrggbb`` colours."""

    def lum(color: str) -> float:
        def ch(v: int) -> float:
            c = v / 255
            return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

        r, g, b_ = _rgb(color)
        return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b_)

    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _readable(color: str, background: str) -> str:
    """*color*, darkened just enough to meet WCAG AA (4.5:1) on *background*."""
    r, g, b = _rgb(color)
    for step in range(21):
        f = 1 - step / 20
        shade = f"#{round(r * f):02x}{round(g * f):02x}{round(b * f):02x}"
        if _contrast(shade, background) >= 4.5:
            return shade
    return "#000000"


def _callout(name: str, spec: dict[str, Any]) -> Callout:
    rule = _hex(spec.get("color")) or DEFAULT_CALLOUT_COLOR
    if spec.get("color") is not None and _hex(spec.get("color")) is None:
        logger.warning("callouts.%s: color %r is not a hex colour", name, spec.get("color"))
    from .theme import _tint

    background = _hex(spec.get("background")) or _tint(rule, 0.1)
    label_color = _hex(spec.get("label_color")) or _readable(rule, background)
    return Callout(str(spec.get("label") or ""), background, rule, label_color)


def resolve_callouts(value: Any = None) -> dict[str, Callout]:
    """Callout kinds from the ``callouts`` config value, plus ``::: callout``.

    *value* maps a kind name to ``{label, color, background, label_color}``
    (all optional; ``background`` defaults to a tint of ``color`` and
    ``label_color`` to ``color`` darkened to meet WCAG AA on it).
    """
    specs: dict[str, dict[str, Any]] = {DEFAULT_CALLOUT: {}}
    if value is not None and not isinstance(value, dict):
        logger.warning("callouts must be a mapping of kind → options; ignoring it")
        value = None
    reserved = {"list-of", *FIGURES}
    for raw, spec in (value or {}).items():
        name = str(raw).strip().lower()
        if not _KIND_RE.fullmatch(name) or name in reserved:
            logger.warning("callouts: %r is not a usable callout name; ignoring it", raw)
            continue
        if spec is not None and not isinstance(spec, dict):
            logger.warning("callouts.%s must be a mapping (label, color, …); ignoring it", name)
            continue
        specs[name] = spec or {}
    return {name: _callout(name, spec) for name, spec in specs.items()}


_FENCE_OPEN_RE = re.compile(r"^:::[ \t]+([A-Za-z][\w-]*)[ \t]*$")
_FENCE_CLOSE_RE = re.compile(r"^:::[ \t]*$")

#: Default CSS for components. Emitted before the theme stylesheet so a theme
#: can restyle anything here.
COMPONENT_CSS = """\
.callout { page-break-inside: avoid; break-inside: avoid; }
/* Callouts are set upright in body-text colour (as in Word), not as a quote. */
.report-body blockquote.callout { font-style: normal; color: inherit; }
.callout p.callout-label { font-size: 7.5pt; font-weight: 700; letter-spacing: 1pt; margin: 0 0 2pt 0; }
blockquote.callout p { margin: 0 0 4pt 0; }
.callout-rule { border-left-width: 1.5pt; border-left-style: solid; padding: 0 0 0 8pt; margin: 6pt 0 8pt 0; }
figure.mddoc-figure { margin: 10pt 0 14pt 0; text-align: center; page-break-inside: avoid; break-inside: avoid; }
figure.mddoc-figure svg { width: 100%; max-width: 135mm; height: auto; }
p.figure-caption { font-size: 8.5pt; font-style: italic; text-align: center; margin: 2pt 0 12pt 0; }
p.table-caption { font-size: 8.5pt; font-style: italic; margin: 10pt 0 3pt 0; page-break-after: avoid; break-after: avoid; }
.list-of ul { list-style: none; padding-left: 0; margin: 0 0 8pt 0; }
.list-of li { margin: 0 0 3pt 0; }
.list-of a { text-decoration: none; display: block; color: inherit; }
.list-of a[href^="#"]::after { content: leader('.') target-counter(attr(href url), page); }
"""


#: ``callout_style`` values: ``box`` (tinted box with the kind's label, if it
#: has one — default), ``rule`` (a coloured left rule, no fill or label) and
#: ``plain`` (text as written, no box).
CALLOUT_STYLES = ("box", "rule", "plain")


#: Closes a boxed callout. Python-Markdown appends a ``> quote`` to the block
#: before it when that block is a ``<blockquote>``, so a quote written straight
#: after a callout would land inside its box; a comment in between keeps them
#: apart, and both builders ignore it.
_CALLOUT_END = "\n\n<!-- /callout -->"


def _callout_html(kind: str, body: str, style: str, spec: Callout) -> str:
    bg, rule = spec.background, spec.rule
    if style == "rule":
        return (
            f'<blockquote class="callout callout-{kind} callout-rule" '
            f'style="background:none;border-left-color:{rule};color:inherit" markdown="1">\n'
            f"{body.strip()}\n\n"
            f"</blockquote>{_CALLOUT_END}"
        )
    if style == "plain":
        # plain: the block keeps its kind's class but looks like body text.
        return (
            f'<div class="callout callout-{kind} callout-plain" markdown="1">\n\n'
            f"{body.strip()}\n\n"
            "</div>"
        )
    label = (
        f'<p class="callout-label" style="color:{spec.label_color}">'
        f"<strong>{html.escape(spec.label)}</strong></p>\n\n"
        if spec.label
        else ""
    )
    return (
        f'<blockquote class="callout callout-{kind}" '
        f'style="background:{bg};border-left-color:{rule}" markdown="1">\n'
        f"{label}{body.strip()}\n\n"
        f"</blockquote>{_CALLOUT_END}"
    )


# ---------------------------------------------------------------------------
# Concentric rings figure
# ---------------------------------------------------------------------------

_RINGS_DEFAULTS: dict[str, Any] = {
    "title": "",
    "caption": "",
    # Outer to inner. Each ring: label, fill, text colour.
    "rings": [
        {"label": "Outer", "fill": "#e5e7eb", "text": "#1f2937"},
        {"label": "Middle", "fill": "#1f4e79", "text": "#ffffff"},
        {"label": "Inner", "fill": "#9dbbd8", "text": "#1f2937"},
        {"label": "Core", "fill": "#dbe7f3", "text": "#1f2937"},
    ],
    "interior": "#f3f6fa",
    "centre": {"label": "Centre", "fill": "#1f2937", "text": "#ffffff"},
    "satellites": [],
    "satellite_text": "#1f2937",
    "font": "Arial, Helvetica, sans-serif",
}


FIGURES: dict[str, Any] = {}  # filled below, after the generators are defined


def _wrap(text: str, width: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in text.split():
        trial = f"{current} {word}".strip()
        if current and len(trial) > width:
            lines.append(current)
            current = word
        else:
            current = trial
    if current:
        lines.append(current)
    return lines


def _svg_text(x: float, y: float, lines: list[str], size: float, fill: str, weight: int) -> str:
    leading = size * 1.2
    top = y - (len(lines) - 1) * leading / 2
    spans = "".join(
        f'<tspan x="{x:.1f}" y="{top + i * leading:.1f}">{html.escape(line)}</tspan>'
        for i, line in enumerate(lines)
    )
    return (
        f'<text text-anchor="middle" dominant-baseline="central" font-size="{size}" '
        f'font-weight="{weight}" fill="{fill}">{spans}</text>'
    )


def framework_rings_svg(options: dict[str, Any] | None = None) -> str:
    """Concentric-ring diagram as a standalone SVG string.

    Rings are listed outer to inner; the interior disc, centre circle and up to
    three satellite labels are drawn inside the last ring.
    """
    opts: dict[str, Any] = {**_RINGS_DEFAULTS, **(options or {})}
    rings: list[dict[str, str]] = opts["rings"]
    centre: dict[str, str] = {**_RINGS_DEFAULTS["centre"], **(opts.get("centre") or {})}
    satellites: list[str] = list(opts.get("satellites") or [])
    font = html.escape(str(opts["font"]), quote=True)

    size = 480
    cx = size / 2
    title_h = 34
    cy = title_h + 240
    outer = 238.0
    # Bands: slimmer outer ring, equal thereafter, interior disc inside the last.
    widths = [28.0] + [36.0] * (len(rings) - 1)
    radii: list[tuple[float, float]] = []
    r = outer
    for w in widths:
        radii.append((r, r - w))
        r -= w
    interior_r = r

    parts: list[str] = []
    for ring, (r_out, _r_in) in zip(rings, radii):
        parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r_out}" fill="{ring["fill"]}"/>')
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="{interior_r}" fill="{opts["interior"]}"/>')

    for ring, (r_out, r_in) in zip(rings, radii):
        y = cy - (r_out + r_in) / 2
        parts.append(_svg_text(cx, y, [ring["label"]], 11.5, ring["text"], 700))

    centre_r = interior_r * 0.44
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="{centre_r:.1f}" fill="{centre["fill"]}"/>')
    parts.append(_svg_text(cx, cy, _wrap(centre["label"], 12), 11.5, centre["text"], 700))

    if satellites:
        import math

        # Spread satellites over the lower arc, clear of the centre circle.
        angles = {1: [90], 2: [145, 35], 3: [150, 30, 90]}.get(len(satellites), [])
        sat_r = interior_r * 0.76
        for label, angle in zip(satellites, angles):
            x = cx + sat_r * math.cos(math.radians(angle)) * (1.12 if angle != 90 else 1)
            y = cy + sat_r * math.sin(math.radians(angle))
            parts.append(_svg_text(x, y, _wrap(label, 14), 9.5, opts["satellite_text"], 600))

    title = str(opts.get("title") or "")
    title_svg = _svg_text(cx, 14, [title], 13, "#254440", 700) if title else ""
    height = cy + outer + 6
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {height:.0f}" '
        f'role="img" aria-label="{html.escape(title or "Ring diagram", quote=True)}" '
        f'font-family="{font}">{title_svg}{"".join(parts)}</svg>'
    )


#: A caption number: ``3``, ``1.1``, ``10.2.3``, ``Q.1``, ``A2``.
CAPTION_NUMBER = r"[A-Za-z]?\.?\d+(?:\.\d+)*"
#: ``Figure 1.1: Title`` / ``Table 5.1. Title``. The number must be complete and
#: followed by ``:`` or ``.`` and a space, so body text such as "Table 5.1 shows
#: …" or "Figure 1.1 in the guide." is not a caption. Shared with ``toc.py``.
CAPTION_RE = re.compile(rf"^(Figure|Table)\s+({CAPTION_NUMBER})\s*[:.]\s+(.+?)\s*$")


def caption_id(kind: str, label: str) -> str:
    return f"cap-{kind.lower()}-" + re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")


def _caption_p(caption: str, kind_class: str) -> str:
    match = CAPTION_RE.match(caption)
    anchor = f' id="{caption_id(match.group(1), match.group(2))}"' if match else ""
    return f'<p class="{kind_class}"{anchor} style="text-align:center">{html.escape(caption)}</p>'


def _figure_html(svg: str, caption: str, fmt: str, alt: Any = None) -> str:
    """The figure markup; *alt* (the ``alt`` option) is its text alternative.

    Without ``alt`` the diagram's own label (its title or kind) is used; an
    empty ``alt: ""`` marks it decorative.
    """
    from .accessibility import label_svg

    cap = _caption_p(caption, "figure-caption") if caption else ""
    if alt is None:
        own = re.search(r'<svg\b[^>]*\baria-label="([^"]*)"', svg)
        text = html.unescape(own.group(1)) if own else (caption or "Diagram")
    else:
        text = " ".join(str(alt).split())
    svg = label_svg(svg, text)
    if fmt == "docx":
        token = base64.urlsafe_b64encode(svg.encode("utf-8")).decode("ascii")
        alt_attr = html.escape(text, quote=True)
        return (
            f'<p style="text-align:center"><img src="mddocsvg:{token}" alt="{alt_attr}" '
            f'width="100%"></p>\n{cap}'
        )
    return f'<figure class="mddoc-figure">{svg}</figure>\n{cap}'


def decode_svg_ref(src: str) -> str | None:
    """Return the SVG source for a ``mddocsvg:`` image reference, else None."""
    if not src.startswith("mddocsvg:"):
        return None
    return base64.urlsafe_b64decode(src[len("mddocsvg:") :].encode("ascii")).decode("utf-8")


def _parse_options(body: str) -> dict[str, Any]:
    if not body.strip():
        return {}
    try:
        data = yaml.safe_load(body)
    except yaml.YAMLError as exc:
        logger.warning("Component options are not valid YAML: %s", exc)
        return {}
    return data if isinstance(data, dict) else {}


from .diagrams import cards_svg, flow_svg, matrix_svg, process_svg, tiers_svg  # noqa: E402

FIGURES.update(
    {
        "rings": framework_rings_svg,
        "tiers": tiers_svg,
        "cards": cards_svg,
        "matrix": matrix_svg,
        "process": process_svg,
        "flow": flow_svg,
    }
)

# ---------------------------------------------------------------------------
# Expansion
# ---------------------------------------------------------------------------


LIST_OF = {"figures": "Figure", "tables": "Table"}
WORD_LIST_MARKER = "@@MDDOC_LIST_{}@@"


def _collect_captions(text: str) -> dict[str, list[tuple[str, str, str]]]:
    """Captions in document order: kind -> [(id, label, caption text)]."""
    found: dict[str, list[tuple[str, str, str]]] = {"Figure": [], "Table": []}
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        opened = _FENCE_OPEN_RE.match(lines[i])
        if opened and opened.group(1).lower() in FIGURES:
            end = next(
                (j for j in range(i + 1, len(lines)) if _FENCE_CLOSE_RE.match(lines[j])), len(lines)
            )
            caption = str(_parse_options("\n".join(lines[i + 1 : end])).get("caption", ""))
            m = CAPTION_RE.match(caption)
            if m:
                found["Figure"].append((caption_id("Figure", m.group(2)), m.group(2), caption))
            i = end + 1
            continue
        m = CAPTION_RE.match(lines[i].strip())
        if m and m.group(1) == "Table" and not lines[i].startswith(("|", "    ")):
            found["Table"].append((caption_id("Table", m.group(2)), m.group(2), lines[i].strip()))
        i += 1
    return found


def _list_of_html(kind: str, captions: dict[str, list[tuple[str, str, str]]], fmt: str) -> str:
    if fmt == "docx":
        return f"<p>{WORD_LIST_MARKER.format(kind.upper())}</p>"
    items = "".join(
        f'<li><a href="#{cid}">{html.escape(text)}</a></li>' for cid, _label, text in captions[kind]
    )
    return f'<div class="list-of"><ul>{items}</ul></div>' if items else ""


def _expand(text: str, fmt: str, callout_style: str, callouts: dict[str, Callout]) -> str:
    captions = _collect_captions(text)
    lines = text.split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        opened = _FENCE_OPEN_RE.match(lines[i])
        if not opened:
            m = CAPTION_RE.match(lines[i].strip())
            if m and m.group(1) == "Table" and not lines[i].startswith(("|", "    ")):
                out.append("")
                out.append(
                    _caption_p(lines[i].strip(), "table-caption").replace(
                        ' style="text-align:center"', ""
                    )
                )
                out.append("")
            else:
                out.append(lines[i])
            i += 1
            continue
        name = opened.group(1).lower()
        end = next((j for j in range(i + 1, len(lines)) if _FENCE_CLOSE_RE.match(lines[j])), None)
        if end is None:
            logger.warning(
                "Unclosed '::: %s' block; treating the rest of the file as its body", name
            )
            end = len(lines)
        body = "\n".join(lines[i + 1 : end])
        consumed = end - i + 1
        if name in callouts:
            block = _callout_html(name, body, callout_style, callouts[name])
        elif name == "list-of":
            kind = LIST_OF.get(body.strip().lower())
            if kind is None:
                logger.warning("'::: list-of' needs 'figures' or 'tables'; got %r", body.strip())
                out.extend(lines[i : min(end + 1, len(lines))])
                i = end + 1
                continue
            block = _list_of_html(kind, captions, fmt)
        elif name in FIGURES:
            opts = _parse_options(body)
            block = _figure_html(
                FIGURES[name](opts), str(opts.get("caption", "")), fmt, opts.get("alt")
            )
        else:
            logger.warning("Unknown component '::: %s'; leaving it as written", name)
            out.extend(lines[i : min(end + 1, len(lines))])
            i = end + 1
            continue
        # Keep line numbers stable for diagnostics.
        out.append("")
        out.append(block)
        out.append("")
        out.extend([""] * (consumed - 1))
        i = end + 1
    return "\n".join(out)


def expand_components(
    markdown: str,
    fmt: str = "pdf",
    callout_style: str | None = None,
    callouts: Any = None,
) -> str:
    """Expand ``::: name`` blocks outside code fences. *fmt* is ``pdf`` or ``docx``.

    *callout_style* is the ``callout_style`` config value (``box`` when unset or
    unknown); *callouts* is the ``callouts`` config value (see
    :func:`resolve_callouts`).
    """
    if ":::" not in markdown:
        return markdown
    style = str(callout_style or "box").strip().lower()
    if style not in CALLOUT_STYLES:
        logger.warning("Unknown callout_style %r; using 'box'", callout_style)
        style = "box"
    kinds = resolve_callouts(callouts)
    return transform_outside_code(markdown, lambda body: _expand(body, fmt, style, kinds))


# ---------------------------------------------------------------------------
# Option schema (for ``md-doc lint``)
# ---------------------------------------------------------------------------

#: Allowed keys per figure component: ``keys`` at this level, ``items`` for the
#: mappings inside a list option, ``maps`` for a mapping option, and ``values``
#: for an open mapping whose every value is a mapping (``levels`` in matrix).
_Schema = dict[str, Any]


def _component_schemas() -> dict[str, _Schema]:
    from .diagrams import (
        CARDS_DEFAULTS,
        FLOW_DEFAULTS,
        MATRIX_DEFAULTS,
        PROCESS_DEFAULTS,
        TIERS_DEFAULTS,
    )

    colours = {"keys": {"fill", "border", "accent"}}
    return {
        "rings": {
            "keys": {*_RINGS_DEFAULTS, "caption", "alt"},
            "items": {"rings": {"keys": {"label", "fill", "text"}}},
            "maps": {"centre": {"keys": {"label", "fill", "text"}}},
        },
        "tiers": {
            "keys": {*TIERS_DEFAULTS, "caption", "alt"},
            "items": {
                "tiers": {"keys": {"title", "subtitle", "description", "fill", "badge", "accent"}}
            },
        },
        "cards": {
            "keys": {*CARDS_DEFAULTS, "caption", "alt"},
            "items": {
                "cards": {
                    "keys": {"title", "subtitle", "items", "colors"},
                    "maps": {"colors": colours},
                },
                "card_colors": colours,
            },
            "maps": {"banner": {"keys": {"title", "subtitle", "fill", "text"}}},
        },
        "matrix": {
            "keys": {*MATRIX_DEFAULTS, "caption", "alt"},
            "values": {"levels": {"keys": {"fill", "text"}}},
        },
        "process": {"keys": {*PROCESS_DEFAULTS, "caption", "alt"}},
        "flow": {
            "keys": {*FLOW_DEFAULTS, "caption", "alt", "groups"},
            "items": {
                "nodes": {
                    "keys": {"id", "label", "at", "shape", "span", "fill", "text", "stroke"}
                    | {"width", "bold"}
                },
                "edges": {"keys": {"from", "to", "label", "exit", "enter", "via"}},
                "groups": {"keys": {"label", "nodes", "fill", "stroke", "text"}},
            },
        },
    }


def _unknown_keys(data: dict[str, Any], schema: _Schema, where: str) -> list[tuple[str, str, Any]]:
    """(key, location, value) for every key the schema does not allow."""
    found: list[tuple[str, str, Any]] = []
    for key, value in data.items():
        name = str(key)
        if name not in schema.get("keys", set()):
            found.append((name, where, value))
            continue
        sub = schema.get("maps", {}).get(name)
        if sub and isinstance(value, dict):
            found += _unknown_keys(value, sub, f"{where}.{name}")
        sub = schema.get("items", {}).get(name)
        if sub and isinstance(value, list):
            for i, item in enumerate(value):
                if isinstance(item, dict):
                    found += _unknown_keys(item, sub, f"{where}.{name}[{i}]")
        sub = schema.get("values", {}).get(name)
        if sub and isinstance(value, dict):
            for vkey, vval in value.items():
                if isinstance(vval, dict):
                    found += _unknown_keys(vval, sub, f"{where}.{name}.{vkey}")
    return found


def component_problems(markdown: str, first_line: int = 1) -> list[tuple[int, str]]:
    """``(line, message)`` for unreadable or unknown options in ``::: figure`` blocks.

    Catches the classic YAML slip of a comma inside an unquoted flow-mapping
    value -- ``{title: X, subtitle: Context, sources and guardrails}`` -- which
    silently turns "sources and guardrails" into a key and truncates the text.
    Blocks inside code fences are skipped. ``first_line`` is the file line of
    the first line of ``markdown``.
    """
    schemas = _component_schemas()
    lines = markdown.split("\n")
    problems: list[tuple[int, str]] = []
    fence = ""
    i = 0
    while i < len(lines):
        stripped = lines[i].lstrip()
        marker = re.match(r"^(`{3,}|~{3,})", stripped)
        if marker:
            if not fence:
                fence = marker.group(1)[0] * 3
            elif stripped.startswith(fence):
                fence = ""
            i += 1
            continue
        opened = None if fence else _FENCE_OPEN_RE.match(lines[i])
        name = opened.group(1).lower() if opened else ""
        if name not in schemas:
            i += 1
            continue
        end = next(
            (j for j in range(i + 1, len(lines)) if _FENCE_CLOSE_RE.match(lines[j])), len(lines)
        )
        body_lines = lines[i + 1 : end]
        here = first_line + i

        def line_of(key: str, body_lines: list[str] = body_lines, here: int = here) -> int:
            pattern = re.compile(rf"(^|[\s{{,]){re.escape(key)}\s*(:|,|\}}|$)")
            return next(
                (here + 1 + k for k, text in enumerate(body_lines) if pattern.search(text)), here
            )

        try:
            data = yaml.safe_load("\n".join(body_lines)) if "".join(body_lines).strip() else {}
        except yaml.YAMLError as exc:
            mark = getattr(exc, "problem_mark", None)
            at = here + 1 + mark.line if mark is not None else here
            problems.append((at, f"'::: {name}' options are not valid YAML: {exc}"))
            i = end + 1
            continue
        if data is not None and not isinstance(data, dict):
            problems.append((here, f"'::: {name}' options must be 'key: value' lines"))
            data = {}
        for key, where, value in _unknown_keys(data or {}, schemas[name], name):
            hint = ""
            if value is None:  # ``{a: x, y z}`` leaves "y z" as a key with no value
                hint = (
                    " (a comma inside an unquoted value in {...} starts a new key; "
                    'quote the value, e.g. subtitle: "a, b and c")'
                )
            problems.append(
                (line_of(key), f"'::: {name}': unknown option '{key}' in {where}{hint}")
            )
        i = end + 1
    return problems
