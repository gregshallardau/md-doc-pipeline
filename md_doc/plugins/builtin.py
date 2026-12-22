"""Charts, registered through the plugin registry.

The Vega-Lite renderer still lives in the core package (``md_doc/charts.py``) until it
moves to ``plugins/``. Registering it here sends its fences through the same dispatcher
a plugin's fences use, with the behaviour it had before: the same markup, the same
fallbacks, the same warnings. The renderer is imported on first use.

Mermaid used to be registered here too; it is now the ``plugins/mermaid`` plugin
(``md_doc_mermaid``), found through its entry point like any other.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence

from . import Figure, Plugin, RenderContext

_chart_logger = logging.getLogger("md_doc.charts")


def _chart(source: str, ctx: RenderContext) -> Sequence[Figure] | None:
    from .. import charts

    if not charts.available():
        charts._warn_missing_once()
        return None
    alt, long_desc = charts.describe(source)
    try:
        if ctx.fmt == "pdf":
            svg = charts.render_svg(source, ctx.theme, ctx.base_dir)
            return [Figure(html=charts._wrap(svg), alt=alt, long_desc=long_desc)]
        png = charts.render_png(source, ctx.theme, ctx.base_dir)
        return [Figure(png=png, alt=alt, long_desc=long_desc)]
    except charts.ChartError as exc:
        _chart_logger.warning("Chart: %s; leaving the source as a code block", exc)
        return None


def builtin_plugins() -> list[Plugin]:
    """The renderers that ship inside the core package today."""
    return [
        Plugin(
            name="charts",
            description="Vega-Lite and Vega charts (needs the charts extra)",
            fences={"chart": _chart, "vega-lite": _chart, "vega": _chart},
        ),
    ]
