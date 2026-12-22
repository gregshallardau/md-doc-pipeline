"""The ``mermaid`` fence renderer: one fenced block in, figures out.

Called by core's fence dispatcher (``md_doc.fences``) through the plugin registry.
PDF gets the exact markup the PDF builder has always printed; Word, Word templates and
PowerPoint get SVGs that core rasterises into pictures.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Sequence

from md_doc.api import Figure, RenderContext

from . import render as mermaid

logger = logging.getLogger("md_doc.mermaid")

# Width / height of the body frame a pptx picture is fitted into.
SLIDE_FRAME_ASPECT = 2.0

_TOP_DOWN_RE = re.compile(r"^(\s*(?:flowchart|graph)\s+)(?:TD|TB)\b", re.MULTILINE)


def render_best_orientation(source: str, theme: dict[str, str] | None, aspect: float) -> list[str]:
    """Render ``source``; a top-down flowchart that would be tiny in a frame ``aspect``
    times wider than tall is also tried left-to-right, and the larger result wins."""
    svgs = mermaid.render_to_svgs(source, theme)
    if len(svgs) != 1 or not _TOP_DOWN_RE.search(source):
        return svgs
    side = mermaid.render_to_svgs(_TOP_DOWN_RE.sub(r"\1LR", source, count=1), theme)
    if len(side) != 1:
        return svgs

    def fit(svg: str) -> float:
        m = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg)
        if not m:
            return 0.0
        w, h = float(m.group(1)), float(m.group(2))
        return min(aspect / max(w, 1.0), 1.0 / max(h, 1.0))

    return side if fit(side[0]) > fit(svgs[0]) * 1.15 else svgs


def render_fence(source: str, ctx: RenderContext) -> Sequence[Figure] | None:
    """Figures for one ```` ```mermaid ```` block, or ``None`` to leave it as code.

    Each figure carries its text alternative (``accTitle`` / ``accDescr``, or a
    generated description; see :mod:`md_doc_mermaid.a11y`).
    """
    figures = _render_figures(source, ctx)
    if not figures:
        return figures
    from .a11y import describe

    alt, long_desc = describe(source)
    return [
        Figure(svg=f.svg, png=f.png, html=f.html, alt=alt, long_desc=long_desc) for f in figures
    ]


def _render_figures(source: str, ctx: RenderContext) -> Sequence[Figure] | None:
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
            svgs = render_best_orientation(source, ctx.theme, SLIDE_FRAME_ASPECT)
        else:
            svgs = mermaid.render_to_svgs(source, ctx.theme)
    except Exception as exc:
        logger.warning("Mermaid render failed: %s", exc)
        return None
    return [Figure(svg=svg) for svg in svgs]
