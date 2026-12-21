"""Diagram theme, design tokens and text measurement shared across md-doc.

Brand colours and the font come from the document's theme CSS
(:func:`extract_theme_from_css`, :func:`diagram_theme`); :func:`_tokens` derives
the full colour and type token set from them. Text widths are measured from the
real font file (:func:`_text_w`), with fonts from the ``fonts`` config key made
available through :func:`register_fonts`.

Every figure renderer (Mermaid, charts, plugins), the table layout and the
Word/PowerPoint builders use this module, so it is core. Plugins reach it only
through :mod:`md_doc.api`.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import logging
import re
import shutil
import subprocess
from collections.abc import Iterable
from contextvars import ContextVar
from pathlib import Path

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Default theme (matches _pdf-theme.css palette)
# ---------------------------------------------------------------------------

DEFAULT_THEME: dict[str, str] = {
    "primary": "#1b4f72",
    "accent": "#2e86c1",
    "body": "#1f2328",
    "muted": "#5d6d7e",
    "font": "Segoe UI, Helvetica Neue, Arial, sans-serif",
}

# ---------------------------------------------------------------------------
# Design tokens
# ---------------------------------------------------------------------------
# One type scale, one ink ramp and one validated categorical palette shared by
# every renderer, so all diagrams read as one family and sit at body-text size
# (1 SVG px renders as 0.75pt, so 12px labels sit beside ~10pt body text).

_FS = 12.0  # primary labels: node text, slice names, categories
_FS_SM = 10.5  # secondary text: edge labels, ticks, legend values
_FS_TITLE = 13.5  # diagram titles
_CHAR_W = 0.56  # average glyph advance as a fraction of font size (layout estimate)

_INK = "#1f2328"
_INK_2 = "#57606a"
_MUTED = "#8c959f"
_GRID = "#e8e7e2"
_BASELINE = "#c3c2b7"
_EDGE = "#8a939d"

# Categorical slots for data charts, assigned in this fixed order (never cycled):
# the order is what keeps adjacent slots distinguishable with colour-vision
# deficiencies (adjacent-pair CVD delta-E >= 9 on a light surface).
_CATEGORICAL = [
    "#2a78d6",
    "#eb6834",
    "#1baf7a",
    "#eda100",
    "#e87ba4",
    "#008300",
    "#6250d6",
    "#e34948",
]
_OTHER = "#b9b8b0"  # folded tail ("Other") once the eight slots are used
_CRITICAL = "#d03b3b"  # status colour, reserved for `crit` gantt tasks


# Validated dark-surface steps of the same eight hues (same order)
_CATEGORICAL_DARK = [
    "#3987e5",
    "#d95926",
    "#199e70",
    "#c98500",
    "#d55181",
    "#008300",
    "#9085e9",
    "#e66767",
]
_OTHER_DARK = "#6e7681"
_DARK_SURFACE = "#0d1117"


# ---------------------------------------------------------------------------
# Text measurement
# ---------------------------------------------------------------------------
# Layout needs real text widths: an estimate is fine for Inter but too narrow
# for wide faces such as DejaVu Sans, which overflows its boxes. Widths come
# from the actual font file (resolved the way the renderers resolve it), with
# the estimate as a fallback when no file can be found.

_ACTIVE_FONT: ContextVar[str] = ContextVar("mermaid_font", default="")
_ACTIVE_SURFACE: ContextVar[str] = ContextVar("mermaid_surface", default="")
_ACTIVE_CONFIG: ContextVar[dict] = ContextVar("mermaid_config", default={})  # noqa: B039
_REGISTERED_FONTS: dict[str, dict[int, Path]] = {}  # family (lower) -> weight -> file
_FONT_FILE_CACHE: dict[tuple[str, int], Path | None] = {}
_METRICS_CACHE: dict[Path, "_FontMetrics | None"] = {}
_FC_ADDED: set[Path] = set()
_FONT_GENERATION = [0]  # bumped whenever a new font file is registered


def font_generation() -> int:
    """Changes whenever :func:`register_fonts` adds a font (rasterisers drop caches then)."""
    return _FONT_GENERATION[0]


class _FontMetrics:
    """Advance widths from one font file (no shaping or kerning: close enough for layout)."""

    def __init__(self, path: Path) -> None:
        from fontTools.ttLib import TTFont

        font = TTFont(str(path), lazy=True, fontNumber=0)
        self.cmap = font.getBestCmap() or {}
        self.hmtx = font["hmtx"].metrics
        self.upm = float(font["head"].unitsPerEm)
        fallback = self.cmap.get(ord("n"))
        self.default = self.hmtx[fallback][0] if fallback in self.hmtx else self.upm * 0.55

    def width(self, text: str, size: float) -> float:
        total = 0.0
        for ch in text:
            glyph = self.cmap.get(ord(ch))
            total += self.hmtx[glyph][0] if glyph in self.hmtx else self.default
        return total / self.upm * size


def _weight_num(weight: object) -> int:
    text = str(weight).strip().lower()
    if text.isdigit():
        return int(text)
    return 700 if text == "bold" else 400


def register_fonts(faces: Iterable[tuple[str, str | Path, object]]) -> None:
    """Make ``(family, file, weight)`` fonts available to diagrams.

    Used for the ``fonts`` config key: layout measures text with these files, and
    they are added to fontconfig so Word/PowerPoint rasters draw them too.
    """
    for family, path, weight in faces:
        file = Path(path)
        if not file.is_file():
            continue
        _REGISTERED_FONTS.setdefault(family.strip().lower(), {})[_weight_num(weight)] = file
        if file not in _FC_ADDED:
            _FC_ADDED.add(file)
            _FONT_GENERATION[0] += 1
            try:
                lib = ctypes.util.find_library("fontconfig")
                if lib:
                    fc = ctypes.CDLL(lib)
                    fc.FcConfigAppFontAddFile(None, str(file).encode())
            except Exception as exc:  # pragma: no cover - platform dependent
                logger.debug("fontconfig registration failed for %s: %s", file, exc)
    _FONT_FILE_CACHE.clear()


def _font_file(stack: str, weight: int) -> Path | None:
    """The file that will draw ``stack`` at ``weight``: registered fonts, then fontconfig."""
    key = (stack, 700 if weight >= 600 else 500 if weight >= 500 else 400)
    if key in _FONT_FILE_CACHE:
        return _FONT_FILE_CACHE[key]
    families = [f.strip().strip("'\"") for f in stack.split(",") if f.strip()]
    found: Path | None = None
    for fam in families:
        faces = _REGISTERED_FONTS.get(fam.lower())
        if faces:
            found = faces[min(faces, key=lambda w: abs(w - key[1]))]
            break
    if found is None and shutil.which("fc-match"):
        fc_weight = {400: 80, 500: 100, 700: 200}[key[1]]
        pattern = ",".join(families or ["sans-serif"]) + f":weight={fc_weight}"
        try:
            out = subprocess.run(
                ["fc-match", "-f", "%{file}", pattern],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            ).stdout.strip()
            found = Path(out) if out and Path(out).is_file() else None
        except Exception:  # pragma: no cover - fontconfig missing/misconfigured
            found = None
    _FONT_FILE_CACHE[key] = found
    return found


def _metrics(weight: int) -> "_FontMetrics | None":
    stack = _ACTIVE_FONT.get() or DEFAULT_THEME["font"]
    path = _font_file(stack, weight)
    if path is None:
        return None
    if path not in _METRICS_CACHE:
        try:
            _METRICS_CACHE[path] = _FontMetrics(path)
        except Exception as exc:
            logger.debug("font metrics unavailable for %s: %s", path, exc)
            _METRICS_CACHE[path] = None
    return _METRICS_CACHE[path]


def _text_w(text: str, size: float = _FS, weight: int = 400) -> float:
    """Rendered width of ``text`` at ``size`` px in the active diagram font."""
    m = _metrics(weight)
    if m is None:
        return len(text) * size * _CHAR_W * (1.06 if weight >= 600 else 1.0)
    return m.width(text, size) * 1.03  # a hair of slack for kerning/hinting differences


# ---------------------------------------------------------------------------
# Colour helpers and token sets
# ---------------------------------------------------------------------------


def _rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _mix(color: str, toward: str, factor: float) -> str:
    """Blend ``color`` toward ``toward`` by ``factor`` (0 = color, 1 = toward)."""
    (r1, g1, b1), (r2, g2, b2) = _rgb(color), _rgb(toward)
    return "#{:02x}{:02x}{:02x}".format(
        *(int(round(a + (b - a) * factor)) for a, b in ((r1, r2), (g1, g2), (b1, b2)))
    )


def _luminance(color: str) -> float:
    def lin(c: float) -> float:
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = _rgb(color)
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def _tint(color: str, factor: float, t: dict[str, str]) -> str:
    """A tint of ``color`` toward the diagram surface (white, or the dark surface)."""
    return _mix(color, t["surface"], factor)


def _palette(t: dict[str, str]) -> list[str]:
    series = t.get("series")
    if series:
        return series.split(",")
    return _CATEGORICAL_DARK if t.get("mode") == "dark" else _CATEGORICAL


def _distance(a: str, b: str) -> float:
    ra, rb = _rgb(a), _rgb(b)
    return sum((x - y) ** 2 for x, y in zip(ra, rb)) ** 0.5


def _series_palette(
    lead: list[str], fallback: list[str], size: int = 8, keep_lead: bool = False
) -> list[str]:
    """Eight series colours: the ``lead`` colours first (all of them when ``keep_lead``,
    else only those clearly different from each other), then the validated categorical
    colours that stay clearly different from every colour chosen so far."""
    chosen: list[str] = list(lead[:size]) if keep_lead else []
    for colour in [] if keep_lead else lead:
        if len(chosen) < size and all(_distance(colour, c) >= 90 for c in chosen):
            chosen.append(colour)
    for colour in fallback:
        if len(chosen) == size:
            break
        if all(_distance(colour, c) >= 90 for c in chosen):
            chosen.append(colour)
    for colour in fallback:  # never run short, even if every candidate was close
        if len(chosen) == size:
            break
        if colour not in chosen:
            chosen.append(colour)
    return chosen


def _tokens(theme: dict[str, str] | None = None) -> dict[str, str]:
    """Resolve the full colour/typography token set for one render.

    Brand colours come from the theme (``primary``/``accent``/``body``/``font``);
    every tint is derived from them so diagrams follow the document's brand.
    ``mode: dark`` switches to the dark token set. Explicit keys in ``theme``
    (e.g. ``node_fill``) still win.
    """
    given = theme or {}
    t = {**DEFAULT_THEME, **given}
    dark = t.get("mode") == "dark"
    surface = t.get("surface") or (_DARK_SURFACE if dark else "#ffffff")
    t["surface"] = surface
    primary, accent = t["primary"], t["accent"]
    if dark:
        # Brand colours are usually dark; lift them until they read on the surface
        while _luminance(primary) < 0.12:
            primary = _mix(primary, "#ffffff", 0.18)
        while _luminance(accent) < 0.16:
            accent = _mix(accent, "#ffffff", 0.18)
        body = t.get("body", "")
        derived = {
            "ink": body if body and _luminance(body) > 0.5 else "#e6edf3",
            "ink2": "#b1bac4",
            "chrome": "#8b949e",
            "grid": "#262c33",
            "baseline": "#3d444d",
            "edge": "#7d8590",
            "hairline": "#262c33",
            "card": _mix(surface, "#ffffff", 0.05),
            "shadow": "0",
            "msg": "#b1bac4",
            "lifeline": "#3d444d",
            "frame": "#3d444d",
            "tag_fill": _mix(surface, "#ffffff", 0.08),
            "node_fill": _mix(primary, surface, 0.78),
            "node_stroke": _mix(primary, surface, 0.25),
            "term_fill": primary,
            "diamond_fill": _mix(accent, surface, 0.8),
            "diamond_stroke": _mix(accent, surface, 0.2),
            "subgraph_fill": _mix(primary, surface, 0.93),
            "subgraph_stroke": _mix(primary, surface, 0.7),
            "subgraph_label": "#b1bac4",
            "note_fill": "#2d2610",
            "note_stroke": "#5c4a1a",
            "other": _OTHER_DARK,
        }
    else:
        derived = {
            "ink": t.get("body", _INK),
            "ink2": _INK_2,
            "chrome": _MUTED,
            "grid": _GRID,
            "baseline": _BASELINE,
            "edge": _EDGE,
            "hairline": "#eef0f2",
            "card": "#ffffff",
            "shadow": "0.07",
            "msg": "#57606a",
            "lifeline": "#d0d7de",
            "frame": "#c9ced4",
            "tag_fill": "#f3f4f6",
            "node_fill": _mix(primary, surface, 0.94),
            "node_stroke": _mix(primary, surface, 0.55),
            "term_fill": primary,
            "diamond_fill": _mix(accent, surface, 0.9),
            "diamond_stroke": _mix(accent, surface, 0.35),
            "subgraph_fill": _mix(primary, surface, 0.975),
            "subgraph_stroke": _mix(primary, surface, 0.82),
            "subgraph_label": _INK_2,
            "note_fill": "#fff8e6",
            "note_stroke": "#ecd9a6",
            "other": _OTHER,
        }
    t["primary"], t["accent"] = primary, accent
    fallback = _CATEGORICAL_DARK if dark else _CATEGORICAL
    if "series" not in given:
        if given.get("palette"):
            t["series"] = ",".join(
                _series_palette(given["palette"].split(","), fallback, keep_lead=True)
            )
        elif given.get("brand") == "1":
            t["series"] = ",".join(_series_palette([primary, accent], fallback))
    for key, value in derived.items():
        if key not in given:
            t[key] = value
    if "term_text" not in given:
        t["term_text"] = "#ffffff" if _luminance(t["term_fill"]) < 0.4 else "#1f2328"
    _ACTIVE_FONT.set(t["font"])
    _ACTIVE_SURFACE.set(surface if dark else "")
    return t


def svg_natural_width(svg: str) -> float | None:
    """The diagram's natural width in px (its viewBox width), if known."""
    m = re.search(r'viewBox="[\d.\-]+ [\d.\-]+ ([\d.]+) ([\d.]+)"', svg)
    return float(m.group(1)) if m else None


# ---------------------------------------------------------------------------
# CSS theme extraction
# ---------------------------------------------------------------------------


_VAR_RE = re.compile(r"var\(\s*(--[\w-]+)\s*(?:,\s*([^()]*(?:\([^()]*\)[^()]*)*))?\)")
_DECL_VAR_RE = re.compile(r"(--[\w-]+)\s*:\s*([^;{}]+)")


def _css_variables(css_text: str) -> dict[str, str]:
    """Custom properties declared anywhere in the CSS; a later declaration wins."""
    clean = re.sub(r"/\*.*?\*/", "", css_text, flags=re.DOTALL)
    return {name: value.strip() for name, value in _DECL_VAR_RE.findall(clean)}


def _resolve_vars(value: str, variables: dict[str, str], depth: int = 0) -> str:
    """Replace ``var(--name, fallback)`` with its value (nested, depth-limited)."""
    if depth > 8 or "var(" not in value:
        return value

    def sub(m: re.Match[str]) -> str:
        found = variables.get(m.group(1))
        return found if found is not None else (m.group(2) or "")

    return _resolve_vars(_VAR_RE.sub(sub, value), variables, depth + 1)


def css_color_to_hex(value: str, variables: dict[str, str] | None = None) -> str | None:
    """A CSS colour (hex, ``rgb()``, ``hsl()``, a name, ``var(--x)``) as ``#rrggbb``."""
    value = _resolve_vars(value.strip().rstrip(";"), variables or {}).strip()
    value = re.sub(r"\s*!important$", "", value, flags=re.IGNORECASE)
    if not value or value.lower() in ("transparent", "inherit", "initial", "currentcolor", "none"):
        return None
    # Modern space-separated syntax: rgb(10 20 30 / 50%) -> rgb(10,20,30)
    m = re.fullmatch(r"(rgba?|hsla?)\(([^)]*)\)", value, flags=re.IGNORECASE)
    if m:
        parts = re.split(r"\s*[,/\s]\s*", m.group(2).strip())
        value = f"{m.group(1).lower()[:3]}({','.join(parts[:3])})"
        value = value.replace("deg", "")
    try:
        from PIL import ImageColor

        r, g, b = ImageColor.getrgb(value)[:3]
    except Exception:
        return None
    return f"#{r:02x}{g:02x}{b:02x}"


def extract_theme_from_css(css_text: str) -> dict[str, str]:
    """Extract diagram theme colours from a theme CSS file (after ``@import``s are merged).

    Explicit ``--mddoc-diagram-*`` custom properties win; otherwise colours are
    read from the headings, links, body and cover rules. Colours may be hex,
    ``rgb()``, ``hsl()``, names or ``var(--x)``. Where a theme is layered
    (a client theme importing the brand theme), the declaration that comes last
    in the merged CSS wins, as in the cascade.
    """
    theme: dict[str, str] = {}
    variables = _css_variables(css_text)
    clean = re.sub(r"/\*.*?\*/", "", css_text, flags=re.DOTALL)
    value = r"([^;{}]+)"

    def _latest(patterns: list[str], colour: bool = True) -> str | None:
        """The match that appears last in the CSS across all alternatives."""
        best: tuple[int, str] | None = None
        for pattern in patterns:
            for m in re.finditer(pattern + value, clean, re.IGNORECASE):
                got = (
                    css_color_to_hex(m.group(1), variables)
                    if colour
                    else _resolve_vars(m.group(1), variables).strip()
                )
                if got and (best is None or m.start() >= best[0]):
                    best = (m.start(), got)
        return best[1] if best else None

    def _prop(rule: str, prop: str) -> str:
        return rf"{rule}[^{{}}]*\{{[^}}]*{prop}\s*:\s*"

    primary = _latest(
        [
            _prop(r"\.cover-title\b", "color"),
            _prop(r"\bh1\b", "color"),
            _prop(r"\bth\b", r"background(?:-color)?"),
        ]
    )
    accent = _latest(
        [
            _prop(r"\bh2\b", "color"),
            _prop(r"\ba\b", "color"),
            _prop(r"\.cover-label\b", "color"),
        ]
    )
    body = _latest([_prop(r"\bbody\b", "color")])
    muted = _latest([_prop(r"\bh3\b", "color"), _prop(r"\bem\b", "color")])
    font = _latest([_prop(r"\bbody\b", "font-family")], colour=False)
    background = _latest(
        [_prop(r"\bbody\b", r"background(?:-color)?"), _prop(r"@page", r"background(?:-color)?")]
    )

    # Explicit diagram properties always win over what is inferred.
    def _explicit(name: str) -> str | None:
        raw = variables.get(f"--mddoc-diagram-{name}")
        return css_color_to_hex(raw, variables) if raw else None

    primary = _explicit("primary") or primary
    accent = _explicit("accent") or accent
    body = _explicit("text") or body
    muted = _explicit("muted") or muted
    background = _explicit("surface") or background
    raw_font = variables.get("--mddoc-diagram-font")
    if raw_font:
        font = _resolve_vars(raw_font, variables).strip()

    if primary:
        theme["primary"] = primary
        theme["brand"] = "1"  # chart series start from the brand colours
    if accent:
        theme["accent"] = accent
    if body:
        theme["body"] = body
    if muted:
        theme["muted"] = muted
    if font:
        theme["font"] = font

    palette = variables.get("--mddoc-diagram-palette", "").strip()
    if palette.lower() in ("default", "validated", "none"):
        theme["brand"] = "0"  # keep the built-in validated palette
    elif palette:
        colours = [
            hexed
            for part in re.split(r",(?![^()]*\))", _resolve_vars(palette, variables))
            if (hexed := css_color_to_hex(part, variables))
        ]
        if colours:
            theme["palette"] = ",".join(colours)

    mode = variables.get("--mddoc-diagram-mode", "").strip().lower()
    if mode == "dark" or (mode != "light" and background and _luminance(background) < 0.2):
        theme["mode"] = "dark"
        if background:
            theme["surface"] = background
    elif _explicit("surface"):
        theme["surface"] = background or ""  # a tinted light surface, e.g. cream paper
    return theme


def _lighten(hex_color: str, factor: float) -> str:
    """Lighten a hex colour toward white by factor (0=original, 1=white)."""
    hex_color = hex_color.lstrip("#")
    if len(hex_color) == 3:
        hex_color = "".join(c * 2 for c in hex_color)
    r, g, b = int(hex_color[:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
    r = int(r + (255 - r) * factor)
    g = int(g + (255 - g) * factor)
    b = int(b + (255 - b) * factor)
    return f"#{r:02x}{g:02x}{b:02x}"


def diagram_theme(
    css_text: str | None,
    config: dict | None = None,
    resolve: object = None,
    column_px: float | None = None,
) -> dict[str, str]:
    """Everything a builder passes to the renderers for one document.

    Brand colours and font from the theme CSS, the text-column width from its
    ``@page`` (so wide diagrams can be fitted), and the ``fonts`` config key
    registered for measurement and rasterising.
    """
    theme: dict[str, str] = {}
    if css_text:
        try:
            theme = extract_theme_from_css(css_text)
        except Exception:  # pragma: no cover - malformed CSS falls back to defaults
            theme = {}
    if column_px is None:
        try:
            from .builders._assets import _page_geometry

            geom = _page_geometry(css_text)
            column_px = (geom["w"] - geom["left"] - geom["right"]) / 25.4 * 96
            # the text area's height, to flag diagrams too tall for one page
            theme["page_px"] = f"{(geom['h'] - geom['top'] - geom['bottom']) / 25.4 * 96:.0f}"
        except Exception:
            column_px = None
    if column_px:
        theme["column_px"] = f"{column_px:.0f}"
    if config and callable(resolve):
        try:
            from .pdf_features import font_faces

            register_fonts(
                (family, path, weight)
                for family, path, weight, style in font_faces(config, resolve)  # type: ignore[arg-type]
                if style == "normal"
            )
        except Exception as exc:  # pragma: no cover - fonts are best effort
            logger.debug("diagram fonts not registered: %s", exc)
    return theme
