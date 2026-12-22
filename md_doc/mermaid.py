"""Deprecated: the Mermaid renderer is now the ``mermaid`` plugin (``plugins/mermaid``).

``from md_doc.mermaid import ...`` keeps working for one minor release, with a
:class:`DeprecationWarning`:

- the shared theme and text-measurement names (``diagram_theme``,
  ``extract_theme_from_css``, ``register_fonts``, ``_text_w`` ...) come from core and
  work with no plugin installed; use :mod:`md_doc.api` instead;
- everything else (``render_to_svg``, ``render_to_svgs``, ``process_html`` ...) comes
  from :mod:`md_doc_mermaid.render`; without the plugin it raises :class:`ImportError`
  naming the install command.

Core never imports the plugin statically (``lint-imports``); this shim looks it up by
name on first use, and goes away in the next minor release.
"""

from __future__ import annotations

import importlib
import warnings
from types import ModuleType
from typing import Any

from . import diagram_theme as _diagram_theme

#: Where the renderer lives now.
PLUGIN_MODULE = "md_doc_mermaid.render"
INSTALL = "uv sync --group mermaid"

warnings.warn(
    "md_doc.mermaid is deprecated and will be removed in the next minor release: "
    "use md_doc.api for the diagram theme and text measurement, and the mermaid plugin "
    f"({PLUGIN_MODULE}) for the renderer",
    DeprecationWarning,
    stacklevel=2,
)


def _plugin(name: str) -> ModuleType:
    try:
        return importlib.import_module(PLUGIN_MODULE)
    except ImportError as exc:
        raise ImportError(
            f"md_doc.mermaid.{name} moved to the mermaid plugin, which is not installed "
            f"({INSTALL})"
        ) from exc


def __getattr__(name: str) -> Any:
    if name.startswith("__"):
        raise AttributeError(name)
    if hasattr(_diagram_theme, name):
        return getattr(_diagram_theme, name)
    return getattr(_plugin(name), name)
