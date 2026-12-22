"""The plugin registry: what plugins can contribute and how they are found.

A plugin is a :class:`Plugin` object, published through the Python entry-point
group ``md_doc.plugins``::

    # plugins/swatches/pyproject.toml
    [project.entry-points."md_doc.plugins"]
    swatches = "md_doc_swatches:plugin"

The entry point names either a :class:`Plugin` or a zero-argument callable that
returns one. Discovery is lazy: nothing is imported until a fence, config key or
lint rule is first looked up, and a plugin's top module should only build its
``Plugin`` (heavy engines are imported inside the renderers).

Phase 1 hook points:

- **fences** -- a renderer per fenced-code language (``mermaid``, ``chart``);
- **config keys** -- :class:`ConfigKey`, with a ``replace`` or ``append`` merge
  strategy for the ``_meta.yml`` cascade;
- **lint rules** -- run by ``md-doc lint`` on every document.

Plugins import only :mod:`md_doc.api`, which re-exports everything here. A
plugin that fails to load, or targets another :data:`API_VERSION`, is skipped
with one warning and listed by ``md-doc doctor``; the build carries on.

Charts are still part of the core package, so they are registered here as a
*built-in* plugin: the same code path a plugin uses, with no change in behaviour.
Mermaid is the ``plugins/mermaid`` plugin, in the default install.
"""

from __future__ import annotations

import logging
import os
import threading
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

logger = logging.getLogger(__name__)

#: Version of the plugin contract (:mod:`md_doc.api` plus the types below). A
#: plugin declares the version it was written for; any other version is refused.
API_VERSION = 1

#: Entry-point group plugins register under.
ENTRY_POINT_GROUP = "md_doc.plugins"

#: Comma-separated plugin names to skip (built-in ones included), e.g. ``mermaid``.
DISABLE_ENV = "MD_DOC_PLUGINS_DISABLE"

#: Fence languages that belong to a known plugin, so a document using one
#: without the plugin installed gets a lint warning naming it.
KNOWN_FENCES: dict[str, str] = {
    "mermaid": "mermaid",
    "chart": "charts",
    "vega-lite": "charts",
    "vega": "charts",
    "swatches": "swatches",
}

#: How to install each first-party plugin from a repository checkout.
INSTALL_HINTS: dict[str, str] = {
    "mermaid": "uv sync --group mermaid",
    "charts": "uv sync --extra charts",
    "swatches": "uv sync --group swatches",
}

MergeStrategy = Literal["replace", "append"]
KeyType = Literal["any", "bool", "int", "float", "enum", "str", "list", "map"]


# ---------------------------------------------------------------------------
# Contract types
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Figure:
    """One rendered picture from a fence. Give ``svg``, ``png`` or ``html``.

    - ``svg``: drawn inline in the PDF and rasterised for Word and PowerPoint.
    - ``png``: ``(bytes, width_px, height_px)``, embedded as a picture in Word and
      PowerPoint (used in the PDF only when there is no ``svg``/``html``).
    - ``html``: exact markup for the PDF, wrapper included. Word and PowerPoint
      ignore it, so give ``svg`` or ``png`` too for those formats.
    - ``alt``: a short text alternative (the accessible name), e.g. ``"Pie chart:
      Sales by region, 4 slices"``. Core puts it in the SVG's ``<title>``, the
      tagged PDF's ``/Alt`` and the Word/PowerPoint picture's alt text. A
      ``<!-- alt: … -->`` comment before the fence wins over it; without either,
      core uses ``"<Language> diagram"``.
    - ``long_desc``: an optional longer description (the SVG's ``<desc>``),
      appended to the alt text in formats that have one text field.
    """

    svg: str | None = None
    png: tuple[bytes, int, int] | None = None
    html: str | None = None
    alt: str | None = None
    long_desc: str | None = None


@dataclass(frozen=True)
class RenderContext:
    """What a fence renderer knows about the document being built."""

    fmt: str  # "pdf", "docx", "dotx" or "pptx"
    theme: dict[str, str] | None  # diagram theme (see md_doc.api.diagram_theme)
    config: Mapping[str, Any] = field(default_factory=dict)
    doc_path: Path | None = None
    repo_root: Path | None = None

    @property
    def base_dir(self) -> Path | None:
        """The document's folder (relative paths in a fence resolve against it)."""
        if self.doc_path is None:
            return None
        return self.doc_path.parent if self.doc_path.is_file() else self.doc_path

    def resolve_asset(self, name: str) -> Path | None:
        """Find an asset the way images are found: doc dir, ancestors, repo root."""
        from ..builders._assets import _resolve_asset

        return _resolve_asset(name, self.doc_path, self.repo_root)


#: ``render(source, ctx)``: the figures for one fence, or ``None`` to leave it as code.
FenceRenderer = Callable[[str, RenderContext], "Sequence[Figure] | None"]


@dataclass(frozen=True)
class ConfigKey:
    """A config key a plugin adds to ``_meta.yml`` and frontmatter.

    ``merge`` decides how the cascade combines levels: ``replace`` (the deepest
    value wins, like every core key) or ``append`` (lists are concatenated,
    strings joined with a blank line, mappings merged, root first; ``null`` at a
    level drops what came from above).
    """

    name: str
    type: KeyType = "any"
    merge: MergeStrategy = "replace"
    choices: frozenset[str] | None = None  # for type "enum"
    range: tuple[float, float] | None = None  # for "int" and "float"
    doc: str = ""  # one line, shown by tooling


@dataclass(frozen=True)
class LintMessage:
    """One finding from a lint rule. ``line`` is 1-based in the file, if known."""

    severity: Literal["error", "warning"]
    message: str
    line: int | None = None


@dataclass(frozen=True)
class LintContext:
    """What a lint rule sees: one document, its body and its resolved config."""

    doc_path: Path
    repo_root: Path
    body: str  # Markdown after the frontmatter, Jinja not rendered
    body_start_line: int  # file line number of the body's first line
    config: Mapping[str, Any]
    frontmatter: Mapping[str, Any]


#: ``rule(ctx)``: zero or more findings for one document.
LintRule = Callable[[LintContext], Iterable[LintMessage]]


@dataclass(frozen=True)
class Plugin:
    """Everything one plugin contributes."""

    name: str
    api: int = API_VERSION
    version: str = ""
    description: str = ""
    fences: Mapping[str, FenceRenderer] = field(default_factory=dict)
    config_keys: Sequence[ConfigKey] = ()
    lint: Sequence[LintRule] = ()


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------


@dataclass
class Registry:
    """The plugins in effect for this process and what they registered."""

    plugins: dict[str, Plugin] = field(default_factory=dict)
    builtin: set[str] = field(default_factory=set)
    failed: dict[str, str] = field(default_factory=dict)  # name -> reason
    disabled: set[str] = field(default_factory=set)
    fences: dict[str, tuple[str, FenceRenderer]] = field(default_factory=dict)
    config_keys: dict[str, tuple[str, ConfigKey]] = field(default_factory=dict)
    lint_rules: list[tuple[str, LintRule]] = field(default_factory=list)

    def add(self, plugin: Plugin, *, builtin: bool = False) -> None:
        """Register *plugin*; a later registration of a fence language wins."""
        if plugin.name in self.disabled:
            return
        if plugin.api != API_VERSION:
            self.failed[plugin.name] = (
                f"written for md-doc plugin API {plugin.api}; this md-doc has {API_VERSION}"
            )
            logger.warning("Plugin %r not loaded: %s", plugin.name, self.failed[plugin.name])
            return
        from ..config_schema import KNOWN_KEYS

        self.plugins[plugin.name] = plugin
        if builtin:
            self.builtin.add(plugin.name)
        for language, render in plugin.fences.items():
            previous = self.fences.get(language)
            if previous and previous[0] != plugin.name:
                logger.info(
                    "Plugin %r replaces the %r renderer for ```%s blocks",
                    plugin.name,
                    previous[0],
                    language,
                )
            self.fences[language] = (plugin.name, render)
        for key in plugin.config_keys:
            if key.name in KNOWN_KEYS:
                logger.warning(
                    "Plugin %r cannot redefine the core config key %r", plugin.name, key.name
                )
                continue
            self.config_keys[key.name] = (plugin.name, key)
        self.lint_rules.extend((plugin.name, rule) for rule in plugin.lint)

    def fence(self, language: str) -> tuple[str, FenceRenderer] | None:
        """``(plugin name, renderer)`` for a fence language, or ``None``."""
        return self.fences.get(language)

    def config_key(self, name: str) -> ConfigKey | None:
        found = self.config_keys.get(name)
        return found[1] if found else None

    def is_builtin(self, name: str) -> bool:
        return name in self.builtin


def _disabled_names() -> set[str]:
    raw = os.environ.get(DISABLE_ENV, "")
    return {part.strip() for part in raw.split(",") if part.strip()}


def _load_entry_points(reg: Registry) -> None:
    from importlib.metadata import entry_points

    for ep in sorted(entry_points(group=ENTRY_POINT_GROUP), key=lambda e: e.name):
        if ep.name in reg.disabled:
            continue
        try:
            obj = ep.load()
            plugin = obj() if callable(obj) and not isinstance(obj, Plugin) else obj
            if not isinstance(plugin, Plugin):
                raise TypeError(f"{ep.value} is not an md_doc.api.Plugin")
        except Exception as exc:  # a broken plugin must not stop the build
            reg.failed[ep.name] = f"{type(exc).__name__}: {exc}"
            logger.warning("Plugin %r failed to load: %s", ep.name, reg.failed[ep.name])
            continue
        reg.add(plugin)


_LOCK = threading.Lock()
_REGISTRY: Registry | None = None


def registry() -> Registry:
    """The process-wide registry, built on first use (built-ins, then entry points)."""
    global _REGISTRY
    if _REGISTRY is None:
        with _LOCK:
            if _REGISTRY is None:
                from .builtin import builtin_plugins

                reg = Registry(disabled=_disabled_names())
                for plugin in builtin_plugins():
                    reg.add(plugin, builtin=True)
                _load_entry_points(reg)
                _REGISTRY = reg
    return _REGISTRY


def reset() -> None:
    """Forget the registry so the next lookup discovers plugins again (tests, editor)."""
    global _REGISTRY
    with _LOCK:
        _REGISTRY = None


def install_hint(language: str) -> str:
    """``"the <name> plugin (<command>)"`` for a known fence language, else ``""``."""
    name = KNOWN_FENCES.get(language)
    if not name:
        return ""
    hint = INSTALL_HINTS.get(name)
    return f"the {name} plugin ({hint})" if hint else f"the {name} plugin"


__all__ = [
    "API_VERSION",
    "ConfigKey",
    "DISABLE_ENV",
    "ENTRY_POINT_GROUP",
    "FenceRenderer",
    "Figure",
    "INSTALL_HINTS",
    "KNOWN_FENCES",
    "LintContext",
    "LintMessage",
    "LintRule",
    "Plugin",
    "Registry",
    "RenderContext",
    "install_hint",
    "registry",
    "reset",
]
