"""The public, versioned API for md-doc plugins.

Plugins import from this module and nothing else in ``md_doc``. Everything here
is a promise: a change that breaks a caller bumps :data:`API_VERSION`. Every
other module in ``md_doc`` is private and may change in any release.

Groups:

- **Plugin contract** -- :class:`Plugin`, :class:`Figure`, :class:`RenderContext`,
  :class:`ConfigKey`, :class:`LintContext`, :class:`LintMessage` and the
  ``FenceRenderer`` / ``LintRule`` callable types.
- **Extension points** -- :class:`BuildOption`, :class:`DocumentContext`,
  :class:`Directive`, :class:`DirectiveCall`, :class:`DirectiveError`,
  :class:`DoctorReport`, :class:`EditorExtension`, :class:`EditorContext`,
  :func:`find_directives` and the ``JinjaFunction`` / ``DirectiveExpander`` /
  ``DoctorHook`` / ``RenderMode`` types.
- **Rendering** -- :func:`render_document` (Jinja), :func:`render_html` (the HTML
  the PDF builder prints), :func:`build_document` (one document's outputs) and
  :func:`extract_markdown` (Word, PDF, PowerPoint … to Markdown).
- **Theme and diagram colours** -- :func:`resolve_theme_css`,
  :func:`diagram_theme`, :func:`extract_theme_from_css`, :func:`theme_tokens`,
  :func:`dark_surface`, :func:`series_colours`, :func:`css_color_to_hex`,
  :func:`mix`, :func:`luminance`, :func:`lighten` and the palette constants.
- **Text measurement** -- :func:`text_width`, :func:`register_fonts`,
  :func:`font_generation`, :func:`svg_natural_width` and the type scale.
- **Assets** -- :func:`resolve_asset`, :func:`svg_to_png`.
- **Config** -- :func:`load_config`, :func:`find_repo_root`, :func:`coerce_bool`,
  :func:`load_merge_fields`.
- **Lint** -- :class:`LintIssue`, :func:`lint_file`, :func:`lint_directory`,
  :func:`iter_fences`.
- **Build stages** -- :data:`STAGES`, :class:`StageEvent` and
  :func:`subscribe_stages` (watch the build's event stream).
- **Build hooks** -- :class:`BuildHook`, :class:`HookContext`, :class:`HookError`,
  the ``HookFunction`` type and :data:`HOOK_EVENTS` (``Plugin.build_hooks``).
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

from . import diagram_theme as _dt
from .linter import LintIssue
from .stages import STAGES, StageEvent, subscribe as subscribe_stages
from .hooks import EVENTS as HOOK_EVENTS
from .plugins import (
    API_VERSION,
    BuildHook,
    BuildOption,
    ConfigKey,
    Directive,
    DirectiveCall,
    DirectiveExpander,
    DocumentContext,
    DoctorHook,
    DoctorReport,
    EditorContext,
    EditorExtension,
    FenceRenderer,
    Figure,
    HookContext,
    HookError,
    HookFunction,
    JinjaFunction,
    LintContext,
    LintMessage,
    LintRule,
    Plugin,
    RenderContext,
    RenderMode,
)
from .plugins.source import DirectiveError, find_directives

# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


def render_document(
    doc_path: Path,
    repo_root: Path | None = None,
    *,
    mode: RenderMode = "preview",
    options: dict[str, Any] | None = None,
    plugin_state: dict[str, dict[str, Any]] | None = None,
) -> str:
    """The document's Markdown after Jinja (variables, includes), frontmatter kept.

    Plugin Jinja functions and directives run in *mode*: ``preview`` (the default,
    cached results only), ``lint`` or ``build`` (network calls and side effects
    allowed). *options* are build option values (``{"ai_refresh": True}``);
    *plugin_state*, when given, receives each used plugin's ``DocumentContext.state``.
    """
    from .renderer import render

    return render(
        Path(doc_path),
        repo_root=repo_root,
        mode=mode,
        options=options,
        plugin_state=plugin_state,
    )


def build_document(
    doc_path: Path,
    repo_root: Path | None = None,
    *,
    fmt: str = "all",
    options: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build one document as ``md-doc build --force`` does, next to its source.

    *fmt* is ``"all"`` (the document's ``outputs``) or one of ``pdf``, ``docx``, ``dotx``,
    ``pptx``. Plugins render in ``build`` mode; *options* are build option values. Returns
    ``{"errored": bool, "events": [(level, text), ...]}``, level being ``wrote``, ``skip``,
    ``warn`` or ``error``. Nothing is printed.
    """
    from .cli import _build_document
    from .config import _find_repo_root

    doc = Path(doc_path).resolve()
    root = Path(repo_root) if repo_root is not None else _find_repo_root(doc.parent)
    result = _build_document(
        doc,
        root=doc.parent,
        cascade_root=root,
        output=None,
        theme=None,
        fmt=fmt,
        strict=False,
        force=True,
        verbose=False,
        plugin_options=options,
    )
    return {"errored": bool(result["errored"]), "events": list(result["events"])}


def extract_markdown(path: Path) -> str:
    """The Markdown ``md-doc extract`` makes from a ``.docx``, ``.pdf``, ``.pptx``, ``.html`` …"""
    from .extractors import extract_file

    return extract_file(str(path))


def render_html(
    markdown: str,
    config: dict[str, Any],
    *,
    doc_path: Path | None = None,
    repo_root: Path | None = None,
) -> str:
    """The complete HTML page the PDF builder would print for *markdown*.

    *markdown* is rendered Markdown (see :func:`render_document`); *config* the
    document's config (see :func:`load_config`). Fences are rendered, the theme
    CSS is inlined; nothing is written.
    """
    from .builders.pdf import build

    captured: list[str] = []
    root = Path(repo_root) if repo_root is not None else None
    doc = Path(doc_path) if doc_path is not None else None
    out = (doc.parent if doc is not None else Path.cwd()) / ".md-doc-render-html.pdf"
    build(markdown, dict(config), out, repo_root=root, doc_path=doc, html_sink=captured.append)
    return captured[0]


# ---------------------------------------------------------------------------
# Theme and diagram colours
# ---------------------------------------------------------------------------

#: Brand defaults used when the theme CSS sets no colours or font.
DEFAULT_THEME: dict[str, str] = dict(_dt.DEFAULT_THEME)
#: The validated eight-colour categorical palette (light surface), in slot order.
CATEGORICAL: tuple[str, ...] = tuple(_dt._CATEGORICAL)
#: The same eight hues for a dark surface.
CATEGORICAL_DARK: tuple[str, ...] = tuple(_dt._CATEGORICAL_DARK)
#: Neutral connector colour (lines and arrows) when the theme gives none.
EDGE_COLOUR: str = _dt._EDGE
#: The folded "Other" slot once the eight categorical colours are used.
OTHER_COLOUR: str = _dt._OTHER
#: Status colour reserved for critical items (for example ``crit`` Gantt tasks).
CRITICAL_COLOUR: str = _dt._CRITICAL

diagram_theme = _dt.diagram_theme
extract_theme_from_css = _dt.extract_theme_from_css
css_color_to_hex = _dt.css_color_to_hex


def resolve_theme_css(
    config: dict[str, Any], repo_root: Path | None, doc_path: Path | None = None
) -> str | None:
    """The document's theme CSS with ``@import``s merged, or ``None`` if there is none.

    Resolved like the PDF builder resolves it (``pdf_theme``, then
    ``_pdf-theme.css``/``_theme.css`` from the document's folder up).
    """
    from .builders.pdf import _resolve_css
    from .docx_theme import _load_css_with_imports

    css = _resolve_css(config, repo_root, doc_path=doc_path)
    if css is None or not css.exists():
        return None
    return _load_css_with_imports(css)


def theme_tokens(theme: dict[str, str] | None = None) -> dict[str, str]:
    """The full colour and type token set for *theme* (a :func:`diagram_theme` dict).

    Keys include ``primary``, ``accent``, ``ink``, ``ink2``, ``chrome``, ``grid``,
    ``edge``, ``surface``, ``node_fill``, ``node_stroke``, ``font`` and, when the
    brand drives the series, ``series``. Also makes ``theme``'s font the one
    :func:`text_width` measures with.
    """
    return _dt._tokens(theme)


def dark_surface() -> str:
    """The dark panel colour set by the last :func:`theme_tokens` call, or ``""``.

    Empty for a light theme. A diagram drawn on a dark surface should bring its own
    panel in that colour, so it reads on a light page too.
    """
    return _dt._ACTIVE_SURFACE.get()


def series_colours(tokens: dict[str, str]) -> list[str]:
    """The data-series colours, in order, for a :func:`theme_tokens` result."""
    return list(_dt._palette(tokens))


def mix(colour: str, toward: str, factor: float) -> str:
    """Blend hex *colour* toward *toward* by *factor* (0 = colour, 1 = toward)."""
    return _dt._mix(colour, toward, factor)


def luminance(colour: str) -> float:
    """Relative luminance (0 black .. 1 white) of a hex colour."""
    return _dt._luminance(colour)


def lighten(colour: str, factor: float) -> str:
    """Lighten a hex colour toward white by *factor* (0 = unchanged, 1 = white)."""
    return _dt._lighten(colour, factor)


# ---------------------------------------------------------------------------
# Text measurement
# ---------------------------------------------------------------------------

#: Type scale in SVG px (1px prints as 0.75pt): labels, secondary text, titles.
FONT_SIZE: float = _dt._FS
FONT_SIZE_SMALL: float = _dt._FS_SM
FONT_SIZE_TITLE: float = _dt._FS_TITLE

register_fonts = _dt.register_fonts
font_generation = _dt.font_generation
svg_natural_width = _dt.svg_natural_width


def text_width(
    text: str, size: float = _dt._FS, weight: int = 400, font: str | None = None
) -> float:
    """Width in px of *text* at *size* px, measured from the real font file.

    *font* is a CSS font stack; without it, the font of the last
    :func:`theme_tokens` call in this context (else the default theme's font).
    Falls back to an estimate when no font file can be found.
    """
    if font is None:
        return _dt._text_w(text, size, weight)
    token = _dt._ACTIVE_FONT.set(font)
    try:
        return _dt._text_w(text, size, weight)
    finally:
        _dt._ACTIVE_FONT.reset(token)


# ---------------------------------------------------------------------------
# Assets
# ---------------------------------------------------------------------------


def resolve_asset(name: str, doc_path: Path | None, repo_root: Path | None) -> Path | None:
    """Find an asset the way images are found: doc dir, its ancestors, repo root."""
    from .builders._assets import _resolve_asset

    return _resolve_asset(name, doc_path, repo_root)


def svg_to_png(svg: str, scale: float = 2.0) -> tuple[bytes, int, int] | None:
    """Rasterise *svg* to ``(png_bytes, width_px, height_px)``; ``None`` without cairosvg."""
    from .builders._assets import _svg_to_png

    return _svg_to_png(svg, scale)


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------


def load_config(doc_path: Path, repo_root: Path | None = None) -> dict[str, Any]:
    """The merged ``_meta.yml`` cascade plus frontmatter for a document or folder."""
    from .config import load_config as _load

    return _load(Path(doc_path), repo_root=repo_root)


def find_repo_root(start: Path) -> Path:
    """The project root above *start* (``.git``, ``pyproject.toml``, top ``_meta.yml``)."""
    from .config import _find_repo_root

    return _find_repo_root(Path(start))


def coerce_bool(value: Any, default: bool = False) -> bool:
    """Read a config value as a bool (``true``, ``"yes"``, ``"off"``, ...)."""
    from .config import coerce_bool as _coerce

    return _coerce(value, default)


def load_merge_fields(doc_path: Path, repo_root: Path | None = None) -> dict[str, Any]:
    """The ``_merge_fields.yml`` cascade for a document or folder."""
    from .config import load_merge_fields as _load

    return _load(Path(doc_path), repo_root=repo_root)


# ---------------------------------------------------------------------------
# Lint
# ---------------------------------------------------------------------------


def lint_file(doc_path: Path, repo_root: Path | None = None) -> list[LintIssue]:
    """Lint one document; a list of :class:`LintIssue` (empty when clean)."""
    from .linter import lint_file as _lint

    return _lint(Path(doc_path), repo_root=repo_root)


def lint_directory(root: Path, repo_root: Path | None = None) -> dict[Path, list[LintIssue]]:
    """Lint every document under *root*: ``{path: [LintIssue, ...]}``."""
    from .linter import lint_directory as _lint

    return _lint(Path(root), repo_root=repo_root)


def iter_fences(body: str, first_line: int = 1) -> Iterator[tuple[str, str, int]]:
    """``(language, source, line)`` for each fenced code block in Markdown *body*."""
    from .fences import iter_fences as _iter

    return _iter(body, first_line)


__all__ = [
    "API_VERSION",
    "BuildHook",
    "BuildOption",
    "CATEGORICAL",
    "CATEGORICAL_DARK",
    "CRITICAL_COLOUR",
    "ConfigKey",
    "DEFAULT_THEME",
    "Directive",
    "DirectiveCall",
    "DirectiveError",
    "DirectiveExpander",
    "DocumentContext",
    "DoctorHook",
    "DoctorReport",
    "EDGE_COLOUR",
    "EditorContext",
    "EditorExtension",
    "FONT_SIZE",
    "FONT_SIZE_SMALL",
    "FONT_SIZE_TITLE",
    "FenceRenderer",
    "Figure",
    "HOOK_EVENTS",
    "HookContext",
    "HookError",
    "HookFunction",
    "JinjaFunction",
    "LintContext",
    "LintIssue",
    "LintMessage",
    "LintRule",
    "OTHER_COLOUR",
    "STAGES",
    "StageEvent",
    "Plugin",
    "RenderContext",
    "RenderMode",
    "coerce_bool",
    "build_document",
    "css_color_to_hex",
    "dark_surface",
    "diagram_theme",
    "extract_markdown",
    "extract_theme_from_css",
    "find_directives",
    "find_repo_root",
    "font_generation",
    "iter_fences",
    "lighten",
    "lint_directory",
    "lint_file",
    "load_config",
    "load_merge_fields",
    "luminance",
    "mix",
    "register_fonts",
    "render_document",
    "render_html",
    "resolve_asset",
    "resolve_theme_css",
    "series_colours",
    "subscribe_stages",
    "svg_natural_width",
    "svg_to_png",
    "text_width",
    "theme_tokens",
]
