"""Vega-Lite / Vega charts from fenced ``chart`` blocks.

A fenced block whose language is ``chart``, ``vega-lite`` or ``vega`` holds a
Vega-Lite (or Vega) specification written as YAML or JSON.  It is rendered with
``vl-convert`` -- the same Vega engine the presentation framework runs in the
browser -- so one spec gives the same chart in both places.

The spec carries data and encodings only.  Colours, fonts and axis styling come
from the document theme (the same tokens Mermaid diagrams use), merged under any
``config`` the spec sets itself.  Needs the ``charts`` extra
(``uv sync --extra charts``); without it the block stays a code block.
"""

from __future__ import annotations

import csv
import copy
import json
import logging
import re
import struct
import tempfile
from pathlib import Path
from typing import Any

import yaml

logger = logging.getLogger(__name__)

_CHART_BLOCK_RE = re.compile(
    r'<pre><code\s+class="language-(?:chart|vega-lite|vega)">(.*?)</code></pre>',
    re.DOTALL,
)

# The Vega-Lite release the presentation framework's ``vega-lite`` package matches,
# pinned so a spec renders the same in documents and on slides.
VEGALITE_VERSION = "6.4"
COMPOUND_KEYS = ("repeat", "facet", "concat", "hconcat", "vconcat")
DEFAULT_WIDTH = 560
DEFAULT_HEIGHT = 320
_RASTER_SCALE = 2.0
_warned_missing = False


class ChartError(ValueError):
    """The chart spec could not be parsed or rendered."""


def available() -> bool:
    try:
        import vl_convert  # noqa: F401
    except Exception:
        return False
    return True


def _unescape(source: str) -> str:
    return (
        source.replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", '"')
        .replace("&#39;", "'")
    )


def parse_spec(source: str) -> dict[str, Any]:
    """Parse the block body (YAML, of which JSON is a subset) into a spec dict."""
    try:
        spec = yaml.safe_load(source)
    except yaml.YAMLError as exc:
        raise ChartError(f"invalid chart spec: {exc}") from exc
    if not isinstance(spec, dict):
        raise ChartError("a chart spec must be a mapping (Vega-Lite or Vega)")
    return spec


_MARK_NAMES = {
    "bar": "Bar chart",
    "line": "Line chart",
    "area": "Area chart",
    "point": "Scatter plot",
    "circle": "Scatter plot",
    "square": "Scatter plot",
    "arc": "Pie chart",
    "rect": "Heat map",
    "tick": "Strip plot",
    "boxplot": "Box plot",
    "geoshape": "Map",
}


def _title_text(title: Any) -> str:
    if isinstance(title, dict):
        title = title.get("text")
    if isinstance(title, list):
        title = " ".join(str(t) for t in title)
    return " ".join(str(title or "").split())


def _mark_name(spec: dict[str, Any]) -> str:
    mark = spec.get("mark")
    if isinstance(mark, dict):
        mark = mark.get("type")
    if isinstance(mark, str):
        return _MARK_NAMES.get(mark, "Chart")
    for key in ("layer", "concat", "hconcat", "vconcat"):
        parts = spec.get(key)
        if isinstance(parts, list) and parts and isinstance(parts[0], dict):
            return _mark_name(parts[0])
    return "Chart"


def describe(source: str) -> tuple[str, str | None]:
    """``(alt, long_desc)`` for a chart block: its kind and title, plus its
    ``description`` (the spec's own accessibility text) as the long description."""
    try:
        spec = parse_spec(_unescape(source))
    except ChartError:
        return "Chart", None
    name = "Chart" if is_vega(spec) else _mark_name(spec)
    title = _title_text(spec.get("title"))
    description = " ".join(str(spec.get("description") or "").split()) or None
    return (f"{name}: {title}" if title else name), description


def is_vega(spec: dict[str, Any]) -> bool:
    """True for a full Vega spec, False for Vega-Lite (the default)."""
    schema = str(spec.get("$schema", ""))
    if schema:
        return "/vega/" in schema
    return "marks" in spec and "mark" not in spec


def vega_config(theme: dict[str, str] | None = None) -> dict[str, Any]:
    """Vega ``config`` from the diagram theme tokens (brand colours, font, ink)."""
    from .diagram_theme import _CATEGORICAL, _CATEGORICAL_DARK, _palette, _series_palette, _tokens

    t = _tokens(theme)
    given = theme or {}
    palette = _palette(t)
    if given.get("brand") == "1" and not given.get("palette"):
        # Lead with the brand primary only; a quiet accent (charcoal, grey) makes a poor second series.
        fallback = _CATEGORICAL_DARK if t.get("mode") == "dark" else _CATEGORICAL
        palette = _series_palette([t["primary"]], fallback)
    font = t["font"]
    ink, ink2, grid, baseline = t["ink"], t["ink2"], t["grid"], t["baseline"]
    return {
        "background": None,
        "font": font,
        "view": {"stroke": None},
        "range": {"category": palette, "ordinal": palette},
        "title": {"font": font, "color": ink, "fontSize": 14, "fontWeight": 600, "anchor": "start"},
        "axis": {
            "labelFont": font,
            "titleFont": font,
            "labelColor": ink2,
            "titleColor": ink2,
            "labelFontSize": 11,
            "titleFontSize": 11,
            "titleFontWeight": 500,
            "domainColor": baseline,
            "tickColor": baseline,
            "gridColor": grid,
            "tickSize": 5,
            "labelPadding": 2,
            "labelAngle": 0,
            "labelOverlap": True,
            "labelSeparation": 6,
        },
        "legend": {
            "labelFont": font,
            "titleFont": font,
            "labelColor": ink2,
            "titleColor": ink2,
            "labelFontSize": 11,
            "titleFontSize": 11,
            "symbolSize": 100,
        },
        "text": {"font": font, "color": ink, "fontSize": 11},
        "mark": {"color": palette[0]},
        "line": {"strokeWidth": 2},
        "point": {"size": 30},
        "circle": {"size": 30},
        "square": {"size": 30},
    }


def _deep_merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in over.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


DATASET_SCHEME = "vega-datasets:"
_DATA_DIR = Path(__file__).parent / "data"


def _builtin_dataset(name: str) -> Any:
    """A basemap shipped with md-doc (``vega-datasets:world-110m``), read from the package."""
    path = _DATA_DIR / f"{name}.json"
    if not re.fullmatch(r"[\w.-]+", name) or not path.is_file():
        known = ", ".join(sorted(p.stem for p in _DATA_DIR.glob("*.json")))
        raise ChartError(f"unknown built-in dataset {name!r} (available: {known})")
    return json.loads(path.read_text(encoding="utf-8"))


def _bundled_name(url: str, base_dir: Path | None) -> str | None:
    """The bundled basemap a url names: ``vega-datasets:us-10m``, or upstream's own ``data/us-10m.json``
    (unless the document has a file of that name, which wins)."""
    if url.startswith(DATASET_SCHEME):
        return url[len(DATASET_SCHEME) :]
    match = re.fullmatch(r"data/([\w.-]+)\.json", url)
    if match and (_DATA_DIR / f"{match.group(1)}.json").is_file():
        if base_dir is not None and (base_dir / url).is_file():
            return None
        return match.group(1)
    return None


def _url_datasets(spec: Any):
    """Every ``data`` mapping with a string ``url`` in *spec*, top level and nested.

    Callers may replace the yielded mapping's ``url`` with ``values``: inline rows
    are data, not spec, and are never searched.
    """
    if isinstance(spec, list):
        for item in spec:
            yield from _url_datasets(item)
        return
    if not isinstance(spec, dict):
        return
    data = spec.get("data")
    for entry in data if isinstance(data, list) else [data]:
        if isinstance(entry, dict) and isinstance(entry.get("url"), str):
            yield entry
    for key, value in spec.items():
        if key != "values" and isinstance(value, (dict, list)):
            yield from _url_datasets(value)


def _is_local_url(url: str) -> bool:
    return not re.match(r"^[a-z][a-z0-9+.-]*://", url, re.IGNORECASE)


def local_data_urls(spec: Any, base_dir: Path | None = None) -> list[str]:
    """The ``data.url`` values in *spec* that name local files (not bundled maps, not remote URLs)."""
    return [
        entry["url"]
        for entry in _url_datasets(spec)
        if _is_local_url(entry["url"]) and not _bundled_name(entry["url"], base_dir)
    ]


def resolve_data_path(url: str, base_dir: Path | None, root: Path | None = None) -> Path:
    """Resolve a local chart data *url*, confined to the project.

    Relative paths are read relative to *base_dir* (the document's folder).  The
    result is resolved (symlinks followed) and must lie inside *root*, the
    project root (auto-detected from *base_dir* the same way the config cascade
    finds it) -- the rule the web editor applies to every file it serves.  An
    absolute path is accepted only when it resolves inside the root.  Raises
    :class:`ChartError` otherwise.
    """
    from .config import _find_repo_root

    base = (base_dir if base_dir is not None else Path.cwd()).resolve()
    root = (root if root is not None else _find_repo_root(base)).resolve()
    path = Path(url)
    try:
        resolved = (path if path.is_absolute() else base / path).resolve()
    except (OSError, RuntimeError) as exc:  # symlink loop
        raise ChartError(f"could not resolve chart data file {url}: {exc}") from exc
    if not resolved.is_relative_to(root):
        raise ChartError(f"chart data file is outside the project ({root}): {url}")
    return resolved


def _inline_data(spec: Any, base_dir: Path | None) -> None:
    """Replace local ``data: {url: file.csv|json}`` with inline ``values``.

    The renderer is not given file access; reading the file here keeps builds
    offline and lets the path resolve relative to the document.  Local paths
    must stay inside the project (:func:`resolve_data_path`).
    """
    for data in _url_datasets(spec):
        url = data["url"]
        bundled = _bundled_name(url, base_dir)
        if bundled:
            data["values"] = _builtin_dataset(bundled)
            del data["url"]
        elif _is_local_url(url):
            path = resolve_data_path(url, base_dir)
            if not path.is_file():
                raise ChartError(f"chart data file not found: {url}")
            suffix = path.suffix.lower()
            try:
                text = path.read_text(encoding="utf-8-sig")
                if suffix == ".json":
                    values = json.loads(text)
                elif suffix in (".csv", ".tsv"):
                    delim = "\t" if suffix == ".tsv" else ","
                    values = [
                        {k: _coerce(v) for k, v in row.items()}
                        for row in csv.DictReader(text.splitlines(), delimiter=delim)
                    ]
                else:
                    raise ChartError(f"unsupported chart data file type: {url}")
            except (OSError, UnicodeError, ValueError, csv.Error) as exc:
                raise ChartError(f"could not read chart data file {url}: {exc}") from exc
            data["values"] = values
            del data["url"]


def _coerce(value: str | None) -> Any:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except ValueError:
        pass
    try:
        return float(value)
    except ValueError:
        return value


def prepare_spec(
    source: str,
    theme: dict[str, str] | None = None,
    base_dir: Path | None = None,
    background: str | None = None,
) -> dict[str, Any]:
    """Parse *source* and apply theme config, default size and local data."""
    spec = parse_spec(source)
    column = int(float((theme or {}).get("column_px", DEFAULT_WIDTH)))
    width = min(column, 720) if column else DEFAULT_WIDTH
    # Repeats, facets and concatenations size their inner views; a top-level width would be invalid.
    if not any(key in spec for key in COMPOUND_KEYS):
        spec.setdefault("width", width)
        if spec.get("width") == "container":
            spec["width"] = width
        # width/height size the whole chart (axes and legend included), not just the plot
        spec.setdefault("autosize", {"type": "fit", "contains": "padding"})
        spec.setdefault("height", DEFAULT_HEIGHT)
        if spec.get("height") == "container":
            spec["height"] = DEFAULT_HEIGHT
    config = vega_config(theme)
    if background:
        config["background"] = background
    spec["config"] = _deep_merge(config, spec.get("config") or {})
    register_fonts(str(spec["config"].get("font") or ""))
    _inline_data(spec, base_dir)
    return spec


_VL_FONTS: set[tuple[str, Path]] = set()


def register_fonts(stack: str) -> None:
    """Give vl-convert the ``fonts``-key files for the families in *stack*.

    vl-convert measures and draws chart text with its own font database, not
    the PDF's ``@font-face`` rules, so a family supplied only by the ``fonts``
    key would fall back to a machine font. Each file the diagram fonts hold for
    a family named in *stack* (``diagram_theme.register_fonts``) is registered as a
    copy renamed to that family, spelled as the stack spells it.
    """
    from .diagram_theme import _REGISTERED_FONTS

    wanted = [
        (name, file)
        for name in (part.strip().strip("'\"") for part in stack.split(","))
        for file in (_REGISTERED_FONTS.get(name.lower()) or {}).values()
        if name and (name, file) not in _VL_FONTS
    ]
    if not wanted:
        return
    try:
        import vl_convert as vlc
        from fontTools.ttLib import TTFont
    except Exception:  # charts or fontTools unavailable: nothing to register
        return
    directory = Path(tempfile.mkdtemp(prefix="md-doc-chart-fonts-"))
    for index, (family, file) in enumerate(wanted):
        _VL_FONTS.add((family, file))
        try:
            font = TTFont(str(file))
            font.flavor = None  # plain sfnt: vl-convert reads ttf/otf only
            names = font["name"]
            style = names.getDebugName(2) or "Regular"
            for name_id in (1, 4, 6, 16, 17):
                names.removeNames(nameID=name_id)
            names.setName(family, 1, 3, 1, 0x409)
            names.setName(style, 2, 3, 1, 0x409)
            names.setName(f"{family} {style}", 4, 3, 1, 0x409)
            names.setName(re.sub(r"[^A-Za-z0-9-]", "", f"{family}-{style}"), 6, 3, 1, 0x409)
            font.save(str(directory / f"{index}.{'otf' if 'CFF ' in font else 'ttf'}"))
        except Exception as exc:  # noqa: BLE001 - fonts are best effort, as for diagrams
            logger.debug("chart font %s not registered: %s", file, exc)
    try:
        vlc.register_font_directory(str(directory))
    except Exception as exc:  # pragma: no cover - vl-convert refused the directory
        logger.debug("chart fonts not registered: %s", exc)


# Vega transforms that measure text or draw density grids on a canvas. vl-convert's Vega runtime has none: it logs the
# error and returns a chart with the layer missing (a blank word cloud), and the next render then fails once.
_CANVAS_TRANSFORMS = {"wordcloud": "its word layout", "kde2d": "its density grid"}


def _needs_canvas(node: Any) -> str | None:
    """The first canvas-only transform used anywhere in the spec, if any."""
    if isinstance(node, list):
        for item in node:
            found = _needs_canvas(item)
            if found:
                return found
    elif isinstance(node, dict):
        kind = node.get("type")
        if isinstance(kind, str) and kind in _CANVAS_TRANSFORMS:
            return kind
        for key, value in node.items():
            if key != "values":
                found = _needs_canvas(value)
                if found:
                    return found
    return None


def _check_renderable(spec: dict[str, Any]) -> None:
    kind = _needs_canvas(spec)
    if kind:
        raise ChartError(
            f"{_CANVAS_TRANSFORMS.get(kind, kind)} (Vega's {kind} transform) needs a canvas that the PDF/Word "
            "renderer does not have; this chart draws in the browser and on slides"
        )


def _recover(vlc: Any) -> None:
    """After a failed render the next one can fail once; a trivial render absorbs that."""
    for _ in range(2):
        try:
            vlc.vegalite_to_svg(
                {"data": {"values": [{"a": 1}]}, "mark": "point"}, vl_version=VEGALITE_VERSION
            )
            return
        except Exception:
            continue


def align_nice_to_ticks(node: Any) -> None:
    """Round each continuous scale's domain to the ticks its axis draws.

    Vega-Lite compiles a quantitative scale to ``nice: true`` -- rounded for d3's
    default of ten ticks -- but its axis to ``tickCount: ceil(height/40)``.  When
    the plot is short enough for the axis to draw fewer ticks (as it is once
    ``autosize: fit`` takes the axes out of the height), the domain ends between
    ticks: values up to 55 give a 0-55 axis labelled every 10, so the top of the
    axis carries no label and the tallest bar runs into the chart's top edge.
    Giving ``nice`` the axis's own tick count ends the domain on a labelled tick.
    """
    if isinstance(node, list):
        for item in node:
            align_nice_to_ticks(item)
        return
    if not isinstance(node, dict):
        return
    counts: dict[str, Any] = {}
    for axis in node.get("axes") or []:
        if isinstance(axis, dict) and "tickCount" in axis and "values" not in axis:
            counts.setdefault(str(axis.get("scale")), axis["tickCount"])
    for scale in node.get("scales") or []:
        if (
            isinstance(scale, dict)
            and scale.get("nice") is True
            and scale.get("type", "linear") == "linear"
            and scale.get("name") in counts
        ):
            scale["nice"] = counts[scale["name"]]
    for mark in node.get("marks") or []:
        align_nice_to_ticks(mark)


def _to_vega(vlc: Any, spec: dict[str, Any]) -> dict[str, Any]:
    """The Vega spec to render: a Vega spec as written, Vega-Lite compiled and tick-aligned."""
    if is_vega(spec):
        return spec
    vega = vlc.vegalite_to_vega(spec, vl_version=VEGALITE_VERSION)
    align_nice_to_ticks(vega)
    return vega


def render_svg(
    source: str,
    theme: dict[str, str] | None = None,
    base_dir: Path | None = None,
) -> str:
    spec = prepare_spec(source, theme, base_dir)
    _check_renderable(spec)
    try:
        import vl_convert as vlc
    except Exception as exc:
        raise ChartError("charts need the 'charts' extra (uv sync --extra charts)") from exc
    try:
        return vlc.vega_to_svg(_to_vega(vlc, spec))
    except Exception as exc:
        _recover(vlc)
        raise ChartError(str(exc).splitlines()[0] if str(exc) else "render failed") from exc


def render_png(
    source: str,
    theme: dict[str, str] | None = None,
    base_dir: Path | None = None,
) -> tuple[bytes, int, int]:
    """PNG bytes plus the natural size in px, for Word and PowerPoint."""
    surface = (theme or {}).get("surface") or "#ffffff"
    spec = prepare_spec(source, theme, base_dir, background=surface)
    _check_renderable(spec)
    try:
        import vl_convert as vlc
    except Exception as exc:
        raise ChartError("charts need the 'charts' extra (uv sync --extra charts)") from exc
    try:
        png = vlc.vega_to_png(_to_vega(vlc, spec), scale=_RASTER_SCALE)
    except Exception as exc:
        _recover(vlc)
        raise ChartError(str(exc).splitlines()[0] if str(exc) else "render failed") from exc
    w, h = struct.unpack(">II", png[16:24])
    return png, int(w / _RASTER_SCALE), int(h / _RASTER_SCALE)


def _warn_missing_once() -> None:
    global _warned_missing
    if not _warned_missing:
        _warned_missing = True
        logger.warning("chart blocks need the 'charts' extra (uv sync --extra charts)")


def _wrap(svg: str) -> str:
    m = re.search(r'\bwidth="([\d.]+)"', svg)
    size = f"width:{float(m.group(1)):.0f}px;max-width:100%;" if m else ""
    return f'<div class="chart-figure" style="{size}margin:10pt auto 14pt auto;">{svg}</div>'


def process_html(
    html: str,
    theme: dict[str, str] | None = None,
    base_dir: Path | None = None,
) -> str:
    """Replace chart code blocks in HTML with rendered SVG (PDF builder)."""
    if not _CHART_BLOCK_RE.search(html):
        return html
    if not available():
        _warn_missing_once()
        return html

    def _replace(m: re.Match) -> str:
        try:
            return _wrap(render_svg(_unescape(m.group(1)), theme, base_dir))
        except ChartError as exc:
            logger.warning("Chart: %s; leaving the source as a code block", exc)
            return m.group(0)

    return _CHART_BLOCK_RE.sub(_replace, html)


def render_to_images(
    html: str,
    theme: dict[str, str] | None,
    images: list[tuple[bytes, int, int]],
    base_dir: Path | None = None,
) -> str:
    """Swap chart blocks for ``<img src="mermaid://N">`` references.

    Appends PNGs to *images* (the list Mermaid rasterisation already filled), so
    the docx and pptx builders embed them through the same picture path.
    """
    if not _CHART_BLOCK_RE.search(html):
        return html
    if not available():
        _warn_missing_once()
        return html

    def _replace(m: re.Match) -> str:
        try:
            png = render_png(_unescape(m.group(1)), theme, base_dir)
        except ChartError as exc:
            logger.warning("Chart: %s; leaving the source as a code block", exc)
            return m.group(0)
        images.append(png)
        return f'<p><img src="mermaid://{len(images) - 1}" width="{png[1]}"></p>'

    return _CHART_BLOCK_RE.sub(_replace, html)
