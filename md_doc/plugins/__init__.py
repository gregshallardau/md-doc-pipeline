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

Extension points (additive to API 1, all optional):

- **commands** -- Click commands or groups mounted under ``md-doc``;
- **build options** -- :class:`BuildOption`, extra options on ``build`` (and
  ``export``) whose values reach the plugin through :class:`DocumentContext`;
- **Jinja globals** -- functions such as ``{{ ai("...") }}`` in every document;
- **directives** -- :class:`Directive`, a ``<!-- name: ... -->`` comment
  expanded after Jinja and before Markdown;
- **doctor** -- lines and sections in ``md-doc doctor`` (:class:`DoctorReport`);
- **build hooks** -- :class:`BuildHook`, a function a document's ``build_hooks``
  config runs before or after a build stage (:class:`HookContext`);
- **editor** -- :class:`EditorExtension`: routes, scripts and styles for the
  browser editor (``md-doc-web-editor``).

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
import re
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

#: Comment directive names the core uses itself; a plugin cannot register them.
RESERVED_DIRECTIVES: frozenset[str] = frozenset(
    {
        "alt",
        "callout",
        "col",
        "col-widths",
        "columns",
        "grid",
        "md-doc-blank",
        "notes",
        "pagebreak",
        "sectionbreak",
        "slide",
        "slidebreak",
        "table-striping",
    }
)

#: Jinja's own globals; a plugin cannot replace them.
RESERVED_GLOBALS: frozenset[str] = frozenset(
    {"range", "dict", "lipsum", "cycler", "joiner", "namespace"}
)

MergeStrategy = Literal["replace", "append"]
#: How a render may behave. ``build`` (``md-doc build`` and ``export``) may use the
#: network and have side effects; ``preview`` (the editor, :func:`md_doc.api.render_document`)
#: and ``lint`` must use cached results only.
RenderMode = Literal["build", "preview", "lint"]
RENDER_MODES: tuple[str, ...] = ("build", "preview", "lint")
KeyType = Literal["any", "bool", "int", "float", "enum", "str", "list", "map"]


_DIRECTIVE_NAME_RE = re.compile(r"[a-z][a-z0-9_-]*")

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
class DocumentContext:
    """What a Jinja global or a directive knows about the document being rendered.

    One context is made per plugin per render. ``state`` is a scratch dict for
    that render: a plugin's Jinja function and its directive can share an object
    (a client, a list of what was generated) through it, and a caller of
    :func:`md_doc.api.render_document` can read it afterwards.
    """

    plugin: str
    doc_path: Path
    repo_root: Path
    config: Mapping[str, Any]
    mode: RenderMode = "preview"
    options: Mapping[str, Any] = field(default_factory=dict)
    state: dict[str, Any] = field(default_factory=dict)

    @property
    def allow_side_effects(self) -> bool:
        """True in a ``build``: network calls and writes are allowed. Otherwise use caches."""
        return self.mode == "build"

    def option(self, name: str, default: Any = None) -> Any:
        """The value of a build option (``"ai_refresh"`` for ``--ai-refresh``)."""
        value = self.options.get(name)
        return default if value is None else value


class HookError(RuntimeError):
    """A build hook failed, or tried to change what its event does not allow."""


@dataclass(frozen=True)
class HookContext(DocumentContext):
    """What a build hook knows: the document, the event, and what it may change.

    ``event`` is the hook event (``pre_build``, ``before_render``, ``after_html``,
    ``post_build`` ...), ``stage`` the stage it sits on (``None`` for ``pre_build``
    and ``post_build``) and ``fmt`` the output format (``None`` for the document-wide
    events). ``outputs`` are the files written so far: the one file for
    ``after_write``, every file for ``post_build``, otherwise empty.

    ``source`` is the document's source text, ``markdown`` the Markdown after Jinja
    and ``html`` the HTML the builder lays out, where the event has them. Only the
    events in :attr:`changes` may change anything: ``pre_build`` and
    ``before_render`` change the config (:meth:`set_config`) and the source
    (:meth:`set_source`); ``after_html`` changes the HTML of a PDF or Word build
    (:meth:`set_html`). Every other hook only observes, and a change raises
    :class:`HookError`.

    ``state`` is shared by the plugin's hooks, Jinja functions and directives for
    one document, so ``pre_build`` can hand something to ``post_build``.
    """

    event: str = ""
    stage: str | None = None
    fmt: str | None = None
    outputs: tuple[Path, ...] = ()
    changes: frozenset[str] = frozenset()
    values: dict[str, Any] = field(default_factory=dict, repr=False, compare=False)

    @property
    def source(self) -> str | None:
        """The document source (frontmatter and body) at ``pre_build``/``before_render``."""
        return self.values.get("source")

    @property
    def markdown(self) -> str | None:
        """The Markdown after Jinja: ``after_render`` and every format event."""
        return self.values.get("markdown")

    @property
    def html(self) -> str | None:
        """The builder's HTML at ``after_html`` (the whole page for a PDF)."""
        return self.values.get("html")

    def _change(self, what: str) -> None:
        if what not in self.changes:
            allowed = ", ".join(sorted(self.changes)) or "nothing"
            raise HookError(
                f"a {self.event} hook cannot change the {what} (it may change: {allowed})"
            )

    def set_config(self, key: str, value: Any) -> None:
        """Set a config key for the rest of this document's build."""
        self._change("config")
        target = self.values.get("config")
        if not isinstance(target, dict):  # pragma: no cover - set up by md_doc.hooks
            raise HookError("this hook has no config to change")
        target[key] = value

    def set_source(self, text: str) -> None:
        """Replace the source Jinja renders (the file on disk is not touched)."""
        self._change("source")
        if not isinstance(text, str):
            raise TypeError("the source must be a string")
        self.values["source"] = text

    def set_html(self, html: str) -> None:
        """Replace the HTML the builder lays out."""
        self._change("html")
        if not isinstance(html, str):
            raise TypeError("the HTML must be a string")
        self.values["html"] = html


#: ``hook(ctx)``: one build hook; raising fails it.
HookFunction = Callable[[HookContext], None]


@dataclass(frozen=True)
class BuildHook:
    """A function a document's ``build_hooks`` config can run at a hook event.

    Registered under a name in :attr:`Plugin.build_hooks`; a document runs it only
    when its config names it (``build_hooks: {pre_build: {stamp: true}}``).
    ``events`` limits where it may be used (``None``: any event). A hook that makes
    network calls or writes files checks ``ctx.allow_side_effects`` first.
    """

    run: HookFunction
    events: frozenset[str] | None = None
    doc: str = ""  # one line, shown by tooling


#: ``fn(ctx, *args, **kwargs)``: a Jinja global; the template calls it without ``ctx``.
JinjaFunction = Callable[..., Any]


@dataclass(frozen=True)
class DirectiveCall:
    """One ``<!-- name opt=value: argument -->`` comment in the rendered Markdown.

    - ``argument``: the text after the colon, whitespace collapsed.
    - ``options``: the ``key=value`` words between the name and the colon.
    - ``body``: for a block (``<!-- name: … -->`` … ``<!-- /name -->``) the text
      between the two comments; ``None`` for a single comment.
    - ``line``: 1-based line of the opening comment in the rendered body.
    - ``document``: the rendered body with every single-comment directive of this
      name removed; ``section``: the heading section the directive sits in.
    """

    name: str
    argument: str
    options: Mapping[str, str]
    body: str | None
    line: int
    document: str
    section: str


#: ``expand(call, ctx)``: Markdown to put in place of the directive. ``None`` keeps a
#: block's body and drops a single comment.
DirectiveExpander = Callable[[DirectiveCall, DocumentContext], "str | None"]


@dataclass(frozen=True)
class Directive:
    """A Markdown comment directive a plugin expands, e.g. ``<!-- ai: … -->``.

    ``block=True`` also accepts the paired form ``<!-- name: … -->`` … ``<!-- /name -->``.
    Directives inside fenced code are left alone.
    """

    expand: DirectiveExpander
    block: bool = False
    doc: str = ""  # one line, shown by tooling


@dataclass(frozen=True)
class BuildOption:
    """An extra option on ``md-doc build`` (and ``md-doc export`` when ``export``).

    The value reaches the plugin as ``ctx.options[name]`` (:class:`DocumentContext`),
    where ``name`` is the flag without dashes, ``-`` turned to ``_``
    (``--ai-refresh`` -> ``ai_refresh``). ``is_flag`` options are ``True``/``False``;
    others take a value, limited to ``choices`` when given. With ``forces_rebuild``,
    a truthy value rebuilds every document, as ``--force`` does.
    """

    flag: str
    help: str = ""
    is_flag: bool = True
    default: Any = None
    choices: tuple[str, ...] | None = None
    metavar: str | None = None
    export: bool = True
    forces_rebuild: bool = False

    @property
    def name(self) -> str:
        return self.flag.lstrip("-").replace("-", "_")


class DoctorReport:
    """What a plugin's doctor hook writes to: ``md-doc doctor`` prints each line.

    Lines go under the plugin's entry in the *Plugins* list until the hook opens a
    :meth:`section` of its own. A plugin's lines never fail ``doctor``.
    """

    def __init__(self, emit: Callable[[str, str, str], None]) -> None:
        self._emit = emit  # (kind, text, note); kind is section|ok|warn|info

    def section(self, title: str, note: str = "") -> None:
        """Start a heading of its own, e.g. ``section("LLM", "optional")``."""
        self._emit("section", title, note)

    def ok(self, text: str) -> None:
        """A check that passed (``✓``)."""
        self._emit("ok", text, "")

    def warn(self, text: str) -> None:
        """Something to fix that does not stop builds (``!``)."""
        self._emit("warn", text, "")

    def info(self, text: str) -> None:
        """A neutral fact (``·``), e.g. where a settings file lives."""
        self._emit("info", text, "")


#: ``hook(report)``: lines for ``md-doc doctor``.
DoctorHook = Callable[[DoctorReport], None]


@dataclass(frozen=True)
class EditorContext:
    """What the browser editor gives a plugin's ``routes`` factory.

    ``resolve(path)`` turns an editor API path into a file inside the workspace
    (raising ``ValueError`` for one that escapes it); ``write_lock`` is the lock
    the editor holds while it writes files. ``prefix`` is where the routes are
    mounted (``/api/plugins/<name>``).

    ``snapshot(destination, buffers)`` copies the project into the empty folder
    *destination* as previews see it, with *buffers* (editor path -> unsaved text)
    in place of the files on disk, and returns the copy's project root. A plugin
    can run anything there without touching the author's files.
    """

    plugin: str
    workspace: Path
    project_root: Path
    prefix: str
    resolve: Callable[[str], Path]
    write_lock: Any
    snapshot: Callable[[Path, Mapping[str, str]], Path] | None = None


@dataclass(frozen=True)
class EditorExtension:
    """What a plugin adds to the browser editor (``md-doc-web-editor``).

    - ``routes(ctx)``: returns a FastAPI ``APIRouter``, mounted at
      ``/api/plugins/<name>``. Every request to it needs the editor session token.
    - ``static_dir``: a folder of the plugin package, served at
      ``/static/plugins/<name>/``; ``scripts`` and ``styles`` are paths inside it
      the editor loads (scripts use ``window.MdDocEditor``).
    - ``preview_files``: glob patterns, relative to the project root, of extra
      files previews need (hidden folders allowed), e.g. a result cache.
    """

    routes: Callable[[EditorContext], Any] | None = None
    static_dir: Path | None = None
    scripts: Sequence[str] = ()
    styles: Sequence[str] = ()
    preview_files: Sequence[str] = ()


@dataclass(frozen=True)
class Plugin:
    """Everything one plugin contributes.

    ``commands`` maps a command name to a Click command or group, or to a
    zero-argument function that returns one (imported when the command is used).
    """

    name: str
    api: int = API_VERSION
    version: str = ""
    description: str = ""
    fences: Mapping[str, FenceRenderer] = field(default_factory=dict)
    config_keys: Sequence[ConfigKey] = ()
    lint: Sequence[LintRule] = ()
    commands: Mapping[str, Any] = field(default_factory=dict)
    build_options: Sequence[BuildOption] = ()
    jinja_globals: Mapping[str, JinjaFunction] = field(default_factory=dict)
    directives: Mapping[str, Directive] = field(default_factory=dict)
    doctor: DoctorHook | None = None
    editor: EditorExtension | None = None
    build_hooks: Mapping[str, BuildHook | HookFunction] = field(default_factory=dict)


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
    commands: dict[str, tuple[str, Any]] = field(default_factory=dict)
    build_options: dict[str, tuple[str, BuildOption]] = field(default_factory=dict)
    jinja_globals: dict[str, tuple[str, JinjaFunction]] = field(default_factory=dict)
    directives: dict[str, tuple[str, Directive]] = field(default_factory=dict)
    doctor_hooks: list[tuple[str, DoctorHook]] = field(default_factory=list)
    editor: dict[str, EditorExtension] = field(default_factory=dict)
    build_hooks: dict[str, tuple[str, BuildHook]] = field(default_factory=dict)

    def _claim(self, kind: str, table: dict[str, Any], key: str, plugin: str, value: Any) -> None:
        """First plugin to register *key* keeps it; a later one is refused with a warning."""
        previous = table.get(key)
        if previous is not None and previous[0] != plugin:
            logger.warning(
                "Plugin %r cannot register the %s %r: plugin %r already has it",
                plugin,
                kind,
                key,
                previous[0],
            )
            return
        table[key] = (plugin, value)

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
        # Command and build option names that clash with the core are refused by the CLI,
        # which owns those names (md_doc.plugins.cli).
        for command_name, command in plugin.commands.items():
            self._claim("command", self.commands, command_name, plugin.name, command)
        for option in plugin.build_options:
            self._claim("build option", self.build_options, option.name, plugin.name, option)
        for global_name, function in plugin.jinja_globals.items():
            if global_name in RESERVED_GLOBALS:
                logger.warning(
                    "Plugin %r cannot replace Jinja's %r global", plugin.name, global_name
                )
                continue
            self._claim("Jinja global", self.jinja_globals, global_name, plugin.name, function)
        for directive_name, directive in plugin.directives.items():
            if directive_name in RESERVED_DIRECTIVES or not _DIRECTIVE_NAME_RE.fullmatch(
                directive_name
            ):
                logger.warning(
                    "Plugin %r cannot register the directive %r: the name is reserved or "
                    "not a lowercase word",
                    plugin.name,
                    directive_name,
                )
                continue
            self._claim("directive", self.directives, directive_name, plugin.name, directive)
        if plugin.doctor is not None:
            self.doctor_hooks.append((plugin.name, plugin.doctor))
        for hook_name, hook in plugin.build_hooks.items():
            spec = hook if isinstance(hook, BuildHook) else BuildHook(run=hook)
            self._claim("build hook", self.build_hooks, hook_name, plugin.name, spec)
        if plugin.editor is not None:
            self.editor[plugin.name] = plugin.editor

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
    "BuildHook",
    "BuildOption",
    "ConfigKey",
    "DISABLE_ENV",
    "Directive",
    "DirectiveCall",
    "DirectiveExpander",
    "DocumentContext",
    "DoctorHook",
    "DoctorReport",
    "ENTRY_POINT_GROUP",
    "EditorContext",
    "EditorExtension",
    "FenceRenderer",
    "Figure",
    "HookContext",
    "HookError",
    "HookFunction",
    "INSTALL_HINTS",
    "JinjaFunction",
    "KNOWN_FENCES",
    "LintContext",
    "LintMessage",
    "LintRule",
    "Plugin",
    "RENDER_MODES",
    "RESERVED_DIRECTIVES",
    "RESERVED_GLOBALS",
    "Registry",
    "RenderContext",
    "RenderMode",
    "install_hint",
    "registry",
    "reset",
]
