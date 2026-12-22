"""md-doc plugin: Mermaid diagrams, drawn in pure Python.

Registers a fence renderer for ```` ```mermaid ```` blocks (every output format). The
parser and SVG renderer live in :mod:`md_doc_mermaid.render`; it is about 13,000
lines, so this module only builds the :class:`~md_doc.api.Plugin` and the renderer is
imported on the first diagram. It imports nothing from ``md_doc`` but ``md_doc.api``.
"""

from __future__ import annotations

from collections.abc import Sequence

from md_doc.api import API_VERSION, Figure, Plugin, RenderContext

__version__ = "0.4.0"


def _render(source: str, ctx: RenderContext) -> Sequence[Figure] | None:
    from .fence import render_fence

    return render_fence(source, ctx)


plugin = Plugin(
    name="mermaid",
    api=API_VERSION,
    version=__version__,
    description="Mermaid diagrams, drawn in pure Python",
    fences={"mermaid": _render},
)
