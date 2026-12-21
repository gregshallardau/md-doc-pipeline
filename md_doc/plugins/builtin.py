"""Mermaid and charts, registered through the plugin registry.

Both renderers still live in the core package (``md_doc/mermaid.py`` and
``md_doc/charts.py``) until they move to ``plugins/``. Registering them here sends
their fences through the same dispatcher a plugin's fences use, with the
behaviour they had before: the same markup, the same fallbacks, the same
warnings. The renderers are imported on first use.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence

from . import Figure, Plugin, RenderContext

logger = logging.getLogger("md_doc.mermaid")
_chart_logger = logging.getLogger("md_doc.charts")

# Width / height of the body frame a pptx picture is fitted into.
_SLIDE_FRAME_ASPECT = 2.0


def _mermaid(source: str, ctx: RenderContext) -> Sequence[Figure] | None:
    from .. import mermaid

    if ctx.fmt == "pdf":
        try:
            svgs = mermaid.render_to_svgs(source, ctx.theme)
        except mermaid.UnsupportedDiagramError as exc:
            logger.warning("Mermaid: %s; leaving the source as a code block", exc)
            return None
        return [Figure(html=mermaid._wrap_diagram(svg)) for svg in svgs]
    try:
        # A diagram too tall for a page comes back in parts, one picture each
        if ctx.fmt == "pptx":
            # A slide is about twice as wide as tall: a top-down flowchart that
            # would be tiny there is also tried left-to-right, and the larger wins.
            from ..builders._assets import _render_best_orientation

            svgs = _render_best_orientation(source, ctx.theme, _SLIDE_FRAME_ASPECT)
        else:
            svgs = mermaid.render_to_svgs(source, ctx.theme)
    except Exception as exc:
        logger.warning("Mermaid render failed: %s", exc)
        return None
    return [Figure(svg=svg) for svg in svgs]


def _chart(source: str, ctx: RenderContext) -> Sequence[Figure] | None:
    from .. import charts

    if not charts.available():
        charts._warn_missing_once()
        return None
    try:
        if ctx.fmt == "pdf":
            return [Figure(html=charts._wrap(charts.render_svg(source, ctx.theme, ctx.base_dir)))]
        return [Figure(png=charts.render_png(source, ctx.theme, ctx.base_dir))]
    except charts.ChartError as exc:
        _chart_logger.warning("Chart: %s; leaving the source as a code block", exc)
        return None


def builtin_plugins() -> list[Plugin]:
    """The renderers that ship inside the core package today."""
    return [
        Plugin(
            name="mermaid",
            description="Mermaid diagrams, drawn in pure Python",
            fences={"mermaid": _mermaid},
        ),
        Plugin(
            name="charts",
            description="Vega-Lite and Vega charts (needs the charts extra)",
            fences={"chart": _chart, "vega-lite": _chart, "vega": _chart},
        ),
    ]
