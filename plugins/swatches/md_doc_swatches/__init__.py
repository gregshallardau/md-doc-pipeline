"""md-doc plugin: colour swatch strips from fenced ``swatches`` blocks.

The example plugin for the md-doc plugin API. It uses every phase-1 hook:

- a **fence renderer** for ``swatches`` blocks (every output format);
- two **config keys**: ``swatch_size`` (replaced down the cascade) and
  ``swatch_brand`` (appended down the cascade);
- a **lint rule** that reports colours it cannot read.

This module only builds the :class:`~md_doc.api.Plugin`; the renderer is
imported on first use. It imports nothing from ``md_doc`` but ``md_doc.api``.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from md_doc.api import (
    API_VERSION,
    ConfigKey,
    Figure,
    LintContext,
    LintMessage,
    Plugin,
    RenderContext,
)

__version__ = "0.4.0"


def _render(source: str, ctx: RenderContext) -> Sequence[Figure] | None:
    from .render import render

    return render(source, ctx)


def _lint(ctx: LintContext) -> Iterable[LintMessage]:
    from .render import lint

    return lint(ctx)


plugin = Plugin(
    name="swatches",
    api=API_VERSION,
    version=__version__,
    description="Colour swatch strips from ```swatches blocks",
    fences={"swatches": _render},
    config_keys=(
        ConfigKey(
            "swatch_size",
            type="int",
            range=(16, 96),
            doc="Side of each swatch in px (default 40)",
        ),
        ConfigKey(
            "swatch_brand",
            type="list",
            merge="append",
            doc="Swatch lines shown first in every block; each folder level adds its own",
        ),
    ),
    lint=(_lint,),
)
