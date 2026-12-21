"""Parse, draw and lint ``swatches`` blocks (only ``md_doc.api`` is used)."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from md_doc import api

DEFAULT_SIZE = 40
_GAP = 14.0
_LOOKS_LIKE_COLOUR = re.compile(r"^(#|rgba?\(|hsla?\()", re.IGNORECASE)
_THEME_WORDS = ("primary", "accent", "ink")


@dataclass(frozen=True)
class Swatch:
    colour: str  # #rrggbb
    label: str


def _escape(text: str) -> str:
    return (
        text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    )


def _lines(source: str, config: Mapping[str, Any]) -> list[str]:
    brand = config.get("swatch_brand") or []
    if isinstance(brand, str):
        brand = [brand]
    out = [str(item) for item in brand]
    for raw in source.splitlines():
        line = raw.strip()
        if line and not line.startswith("%%"):
            out.append(line)
    return out


def _split(line: str) -> tuple[str, str]:
    """``(colour token, label)``; the token is ``""`` when the line has no colour."""
    m = re.match(r"((?:rgba?|hsla?)\([^)]*\)|\S+)\s*(.*)$", line)
    if not m:
        return "", line
    return m.group(1), m.group(2).strip()


def parse(source: str, tokens: Mapping[str, str], config: Mapping[str, Any]) -> list[Swatch]:
    """Swatches for a block: ``[colour] label`` per line, brand lines first.

    A line without a readable leading colour takes the next document series colour;
    ``primary``, ``accent`` and ``ink`` name the theme's own colours.
    """
    series = api.series_colours(dict(tokens))
    swatches: list[Swatch] = []
    next_series = 0
    for line in _lines(source, config):
        token, label = _split(line)
        word = token.lower() in _THEME_WORDS
        colour = tokens.get(token.lower()) if word else api.css_color_to_hex(token)
        if word and not label:
            label = token
        if colour is None:
            label = line
            colour = series[next_series % len(series)]
            next_series += 1
        swatches.append(Swatch(colour=colour, label=label or colour))
    return swatches


def _size(config: Mapping[str, Any]) -> int:
    try:
        value = int(config.get("swatch_size") or DEFAULT_SIZE)
    except (TypeError, ValueError):
        return DEFAULT_SIZE
    return max(16, min(96, value))


def draw(swatches: list[Swatch], tokens: Mapping[str, str], size: int, column_px: float) -> str:
    """One SVG: a row of cards (colour square, label, hex), wrapped to *column_px*."""
    font = tokens["font"]
    label_size, hex_size = api.FONT_SIZE, api.FONT_SIZE_SMALL
    cards: list[tuple[Swatch, float]] = []
    for sw in swatches:
        text_w = max(
            api.text_width(sw.label, label_size, 600, font=font),
            api.text_width(sw.colour, hex_size, 400, font=font),
        )
        cards.append((sw, max(float(size), text_w)))
    card_h = size + 8 + label_size + 4 + hex_size
    parts: list[str] = []
    x = y = 0.0
    width = 0.0
    for sw, w in cards:
        if x and x + w > column_px:
            x, y = 0.0, y + card_h + _GAP
        cx = x + w / 2
        stroke = api.mix(sw.colour, "#000000", 0.25) if api.luminance(sw.colour) > 0.85 else "none"
        parts.append(
            f'<rect x="{cx - size / 2:g}" y="{y:g}" width="{size}" height="{size}" rx="6" '
            f'fill="{sw.colour}" stroke="{stroke}"/>'
        )
        ty = y + size + 8 + label_size * 0.8
        parts.append(
            f'<text x="{cx:g}" y="{ty:g}" text-anchor="middle" font-size="{label_size:g}" '
            f'font-weight="600" fill="{tokens["ink"]}">{_escape(sw.label)}</text>'
        )
        parts.append(
            f'<text x="{cx:g}" y="{ty + 4 + hex_size:g}" text-anchor="middle" '
            f'font-size="{hex_size:g}" fill="{tokens["chrome"]}">{sw.colour}</text>'
        )
        width = max(width, x + w)
        x += w + _GAP
    height = y + card_h + 2
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" '
        f'viewBox="0 0 {width:g} {height:g}" font-family="{_escape(font)}">'
        + "".join(parts)
        + "</svg>"
    )


def render(source: str, ctx: api.RenderContext) -> list[api.Figure] | None:
    tokens = api.theme_tokens(dict(ctx.theme or {}))
    swatches = parse(source, tokens, ctx.config)
    if not swatches:
        return None
    column = float((ctx.theme or {}).get("column_px") or 640)
    return [api.Figure(svg=draw(swatches, tokens, _size(ctx.config), column))]


def lint(ctx: api.LintContext) -> Iterable[api.LintMessage]:
    """Colours that cannot be read, and empty blocks."""
    for language, source, line in api.iter_fences(ctx.body, ctx.body_start_line):
        if language != "swatches":
            continue
        if not _lines(source, ctx.config):
            yield api.LintMessage("warning", "swatches block is empty", line)
        for offset, raw in enumerate(source.splitlines(), start=1):
            token, _label = _split(raw.strip())
            if _LOOKS_LIKE_COLOUR.match(token) and api.css_color_to_hex(token) is None:
                yield api.LintMessage(
                    "warning", f"swatches: {token!r} is not a colour", line + offset
                )
