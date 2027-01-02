"""
Jinja2 template renderer for Markdown documents.

Processes a Markdown file through Jinja2 before passing rendered content
to the build step. Supports {% include "templates/fragment.md" %} syntax
for document composition from reusable blocks (headers, footers, product
intros, etc.).

All merged config variables from load_config() are available as template
context, plus a special ``include_path`` helper for fragment discovery.
"""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass, field
from pathlib import Path
from collections.abc import Mapping
from typing import Any, Callable

from jinja2 import (
    BaseLoader,
    Environment,
    TemplateNotFound,
    Undefined,
    StrictUndefined,
)
from jinja2.runtime import Context
from jinja2.sandbox import SandboxedEnvironment

from .config import coerce_bool, load_config


@dataclass
class RenderTrace:
    """What one render actually used: the fragments loaded and the names read.

    ``templates`` lists every file the loader read for ``{% include %}``,
    ``{% import %}`` and ``{% from %}`` (transitively, in load order).
    ``names`` holds every variable name a template looked up in its context,
    including inside included fragments and imported macros. Names set locally
    with ``{% set %}`` or bound by ``{% for %}`` never reach the context and are
    not recorded. :func:`md_doc.document_date.resolve` uses both.
    """

    templates: list[Path] = field(default_factory=list)
    names: set[str] = field(default_factory=set)


class _RecordingContext(Context):
    """Jinja context that logs each name it resolves into the environment's trace."""

    def resolve_or_missing(self, key: str) -> Any:
        trace = getattr(self.environment, "md_doc_trace", None)
        if trace is not None:
            trace.names.add(key)
        return super().resolve_or_missing(key)


_TRACES: dict[Path, RenderTrace] = {}
_TRACES_LOCK = threading.Lock()


def last_trace(doc_path: Path) -> RenderTrace | None:
    """The trace of the most recent :func:`render` of *doc_path* in this process."""
    with _TRACES_LOCK:
        return _TRACES.get(Path(doc_path).resolve())


BLANK_MARKER = "<!-- md-doc-blank -->"
BLANK_MARKER_RE = re.compile(r"[ \t]*" + re.escape(BLANK_MARKER) + r"[ \t]*")
_FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")


def mark_blank_lines(text: str) -> str:
    """Mark each blank line typed beyond the first (``preserve_blank_lines``).

    Run on the *source* before Jinja, so ``trim_blocks`` swallowing the newline
    after a ``{% %}`` tag can neither invent nor hide a blank line. Markdown
    sees an HTML comment (ignored); the PDF/Word builders turn the markers into
    spacers. Fenced code and leading blank lines are left alone.
    """
    out: list[str] = []
    blanks = 0
    fence: str | None = None

    def flush() -> None:
        nonlocal blanks
        if blanks > 1 and out:
            out.append("")
            for _ in range(blanks - 1):
                out.extend([BLANK_MARKER, ""])
        else:
            out.extend([""] * blanks)
        blanks = 0

    for line in text.split("\n"):
        m = _FENCE_RE.match(line)
        if fence is not None:
            out.append(line)
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
        elif m:
            flush()
            fence = m.group(1)
            out.append(line)
        elif not line.strip():
            blanks += 1
        else:
            flush()
            out.append(line)
    out.extend([""] * blanks)  # trailing blanks: nothing follows to space from
    return "\n".join(out)


_HEXAGON_RE = re.compile(r"(?<=[\w\])\"'])\{\{([^{}\n]*)\}\}")


def protect_mermaid_hexagons(text: str) -> str:
    """Keep Mermaid's hexagon node ``id{{label}}`` out of Jinja's hands.

    ``{{label}}`` is a Jinja expression too, so ``MQ{{Message queue}}`` aborted the
    build with a syntax error and ``h{{Hexagon}}`` was replaced by nothing. Inside
    ``mermaid`` fences, a ``{{ ... }}`` written straight after a node id (no space)
    is the shape, and is rewritten to a Jinja string that prints itself. A standalone
    ``{{ variable }}`` is still a variable.
    """
    out: list[str] = []
    fence: str | None = None
    in_mermaid = False
    for line in text.split("\n"):
        m = _FENCE_RE.match(line)
        if fence is not None:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence, in_mermaid = None, False
            elif in_mermaid and "{{" in line:
                line = _HEXAGON_RE.sub(lambda h: "{{ '{{' }}" + h.group(1) + "{{ '}}' }}", line)
        elif m:
            fence = m.group(1)
            in_mermaid = line.strip()[len(fence) :].strip().lower().startswith("mermaid")
        out.append(line)
    return "\n".join(out)


_MACRO_LIBRARY_RE = re.compile(r"(?:^|[-_])macros\.md$")


def _is_macro_library(template: str) -> bool:
    """True for ``macros.md`` and names ending ``-macros.md`` / ``_macros.md``."""
    return bool(_MACRO_LIBRARY_RE.search(Path(template).name))


class _MarkdownLoader(BaseLoader):
    """
    Jinja2 loader that resolves template paths relative to a list of search
    directories.  Searches in order:

    1. The document's own directory
    2. A ``templates/`` subdirectory inside the document's directory
    3. ``templates/`` subdirectories in each ancestor directory (deepest first)
    4. A ``templates/`` subdirectory at the repo root
    5. Any additional ``search_dirs`` supplied by the caller
    """

    def __init__(
        self,
        search_dirs: list[Path],
        allowed_roots: list[Path] | None = None,
        source_transform: Callable[[str, Path], str] | None = None,
        mark_blanks: bool = False,
        trace: RenderTrace | None = None,
    ) -> None:
        self._source_transform = source_transform
        self._mark_blanks = mark_blanks
        self._trace = trace
        roots = [p.resolve() for p in (allowed_roots or search_dirs)]
        self._roots = roots
        self._dirs = [
            Path(d).resolve()
            for d in search_dirs
            if any(Path(d).resolve().is_relative_to(r) for r in roots)
        ]

    def _read(self, candidate: Path) -> str:
        source = candidate.read_text(encoding="utf-8")
        if self._source_transform:
            source = self._source_transform(source, candidate)
        if self._mark_blanks:
            source = mark_blank_lines(source)
        return source.rstrip() + "\n"

    def _candidates(self, template: str) -> list[Path]:
        """Existing files for *template*, most specific search directory first."""
        found: list[Path] = []
        for directory in self._dirs:
            candidate = (directory / template).resolve()
            if (
                any(candidate.is_relative_to(root) for root in self._roots)
                and candidate.is_file()
                and candidate not in found
            ):
                found.append(candidate)
        return found

    def _record(self, paths: list[Path]) -> None:
        if self._trace is not None:
            for path in paths:
                if path not in self._trace.templates:
                    self._trace.templates.append(path)

    def get_source(self, environment: Environment, template: str) -> tuple[str, str, Any]:
        found = self._candidates(template)
        if not found:
            raise TemplateNotFound(template)
        self._record(found if _is_macro_library(template) else found[:1])
        if _is_macro_library(template) and len(found) > 1:
            # Macro libraries layer instead of replacing: shared definitions first,
            # then each deeper folder's, so a macro redefined deeper wins and every
            # other shared macro is still inherited.
            source = "\n".join(self._read(path) for path in reversed(found))
            mtimes = {path: path.stat().st_mtime for path in found}
            return (
                source,
                str(found[0]),
                lambda: all(p.is_file() and p.stat().st_mtime == m for p, m in mtimes.items()),
            )
        candidate = found[0]
        mtime = candidate.stat().st_mtime
        return self._read(candidate), str(candidate), lambda: candidate.stat().st_mtime == mtime

    def list_templates(self) -> list[str]:  # pragma: no cover
        templates: list[str] = []
        for directory in self._dirs:
            if directory.is_dir():
                for p in directory.rglob("*"):
                    if p.is_file():
                        templates.append(str(p.relative_to(directory)))
        return templates


def _build_search_dirs(doc_path: Path, repo_root: Path) -> list[Path]:
    """Return ordered list of directories to search for included fragments.

    Resolution order (deepest/most-specific first):
    1. Document's own directory  ({% include "fragment.md" %})
    2. doc-local templates/ subdir  ({% include "templates/x.md" %} via local override)
    3. templates/ subdirs in intermediate ancestor dirs (deepest first)
    4. repo root  ({% include "templates/fragment.md" %} resolves to repo_root/templates/...)
    5. repo-root templates/ subdir  ({% include "fragment.md" %} falls back to shared)

    This mirrors the cascading behaviour of ``_meta.yml`` — deeper directories
    take precedence over shallower ones, so a project-level ``templates/``
    overrides the repo-level one.
    """
    doc_dir = doc_path.parent if doc_path.is_file() else doc_path

    # Collect intermediate ancestor dirs between repo_root and doc_dir (exclusive)
    try:
        rel = doc_dir.relative_to(repo_root)
        # Parts from shallowest to deepest, not including repo_root or doc_dir itself
        ancestor_dirs = [repo_root / Path(*rel.parts[:i]) for i in range(1, len(rel.parts))]
    except ValueError:
        ancestor_dirs = []

    dirs: list[Path] = [doc_dir, doc_dir / "templates"]
    # Intermediate ancestor dirs, deepest first.
    # Each ancestor is added both as-is (so "templates/x.md" resolves as
    # ancestor/templates/x.md) and as its templates/ subdir (so "x.md"
    # resolves as ancestor/templates/x.md directly).
    for ancestor in reversed(ancestor_dirs):
        dirs.append(ancestor / "templates")
        dirs.append(ancestor)
    dirs.extend([repo_root / "templates", repo_root])

    return [d for d in dict.fromkeys(dirs)]  # deduplicate, preserve order


def _strip_frontmatter(md_content: str) -> tuple[str, str]:
    """
    Split YAML frontmatter from the body of a Markdown file.

    Returns
    -------
    (frontmatter_block, body)
        ``frontmatter_block`` is the raw ``---\\n...\\n---\\n`` block (or empty
        string if none).  ``body`` is the remaining Markdown.
    """
    pattern = re.compile(r"^(---\s*\n.*?\n---\s*(?:\n|$))", re.DOTALL)
    match = pattern.match(md_content)
    if match:
        return match.group(1), md_content[match.end() :]
    return "", md_content


def render(
    doc_path: Path,
    repo_root: Path | None = None,
    extra_context: dict[str, Any] | None = None,
    extra_search_dirs: list[Path] | None = None,
    strict: bool = False,
    source_transform: Callable[[str, Path], str] | None = None,
    trace: RenderTrace | None = None,
    mode: str = "preview",
    options: Mapping[str, Any] | None = None,
    plugin_state: dict[str, dict[str, Any]] | None = None,
    config: Mapping[str, Any] | None = None,
) -> str:
    """
    Render a Markdown file through Jinja2.

    The frontmatter block (if present) is preserved verbatim and is not
    processed through Jinja2 — only the document body is templated.

    Parameters
    ----------
    doc_path:
        Path to the source ``.md`` file.
    repo_root:
        Optional repo root override; auto-detected from ``doc_path`` if omitted.
    extra_context:
        Additional variables to inject into the Jinja2 context (override
        config values if keys collide).
    extra_search_dirs:
        Extra directories to search for included template fragments.
    strict:
        When True, use :class:`~jinja2.StrictUndefined` so any missing
        variable raises an error.  Default is False (silently renders blank).
    source_transform:
        Optional in-memory source annotation for editor tooling. Applied to the
        document and loaded fragments without changing files or configuration.
    trace:
        Optional :class:`RenderTrace` to fill with the fragments loaded and the
        variable names read. Every render also stores its trace for
        :func:`last_trace`, which the document-date resolver reads.
    mode:
        What plugin Jinja globals and directives may do: ``"build"`` (builds and
        exports: network calls and side effects allowed), ``"preview"`` (default:
        editors, :func:`md_doc.api.render_document`) or ``"lint"``; the last two
        use cached results only.
    options:
        Plugin build option values (``{"ai_refresh": True}``), passed to plugins
        as ``DocumentContext.options``.
    plugin_state:
        Optional dict that receives each used plugin's ``DocumentContext.state``,
        keyed by plugin name. A state already in it for a plugin is reused.
    config:
        The document's resolved config, when the caller already has it (build
        hooks may have changed it); otherwise it is loaded from the cascade.

    Returns
    -------
    str
        Fully rendered Markdown content (frontmatter + rendered body).
    """
    doc_path = Path(doc_path).resolve()

    config = dict(config) if config is not None else load_config(doc_path, repo_root=repo_root)

    if repo_root is None:
        from .config import _find_repo_root

        repo_root = _find_repo_root(doc_path.parent)
    else:
        repo_root = Path(repo_root).resolve()

    search_dirs = _build_search_dirs(doc_path, repo_root)
    if extra_search_dirs:
        search_dirs = search_dirs + [Path(d) for d in extra_search_dirs]

    mark_blanks = coerce_bool(config.get("preserve_blank_lines"), True)
    trace = trace if trace is not None else RenderTrace()
    loader = _MarkdownLoader(
        search_dirs,
        [repo_root] + list(extra_search_dirs or []),
        source_transform,
        mark_blanks=mark_blanks,
        trace=trace,
    )

    undefined_cls = StrictUndefined if strict else Undefined
    # SandboxedEnvironment blocks access to unsafe attributes/dunders so a
    # document body authored by a third party can't execute arbitrary code at
    # build time. Normal templating (vars, filters, includes) is unaffected.
    env = SandboxedEnvironment(
        loader=loader,
        undefined=undefined_cls,
        keep_trailing_newline=True,
        trim_blocks=True,  # remove newline after {% %} tags so included
        lstrip_blocks=True,  # fragments join without blank lines between them
        autoescape=False,  # Markdown — no HTML escaping
    )
    # Record every name a template resolves (document, fragments, macros) so
    # the document date can follow exactly the config keys the content reads.
    env.context_class = _RecordingContext
    env.md_doc_trace = trace  # type: ignore[attr-defined]

    raw = doc_path.read_text(encoding="utf-8")
    if source_transform:
        raw = source_transform(raw, doc_path)
    frontmatter, body = _strip_frontmatter(raw)

    context: dict[str, Any] = dict(config)
    if extra_context:
        context.update(extra_context)

    # Imported macros ({% from "macros.md" import badge %}) do not see the document's
    # context by default.  Exposing the config cascade as globals lets a shared macro use
    # the variables of whichever folder the document lives in.
    env.globals.update(context)

    # Plugin Jinja globals ({{ ai("…") }}) and comment directives (<!-- ai: … -->).
    # Plugin code runs only when a document calls the function or uses the directive.
    from .plugins import RENDER_MODES
    from .plugins.source import Session, expand, install_globals

    if mode not in RENDER_MODES:
        raise ValueError(f"render mode must be one of {list(RENDER_MODES)}, not {mode!r}")
    session = Session(
        doc_path=doc_path,
        repo_root=repo_root,
        config=config,
        mode=mode,  # type: ignore[arg-type]
        options=dict(options or {}),
        state_sink=plugin_state,
    )
    install_globals(env.globals, context, session)

    if mark_blanks:
        body = mark_blank_lines(body)
    tmpl = env.from_string(protect_mermaid_hexagons(body))
    rendered_body = _separate_merged_tables(expand(tmpl.render(**context), session))
    with _TRACES_LOCK:
        _TRACES[doc_path] = trace

    return frontmatter + rendered_body


_TABLE_SEP_ROW_RE = re.compile(r"^\s*\|?[\s:|-]*-[\s:|-]*\|?\s*$")


def _separate_merged_tables(text: str) -> str:
    """Insert a blank line where two tables were jammed into one.

    ``trim_blocks`` joins ``{% include %}`` fragments tightly, so two templates
    that each end/start with a table butt together with no blank line — and
    markdown then parses the whole run as ONE table (the second table's header
    and separator become data rows). A second header-separator row inside a
    contiguous pipe-table run is unambiguous: a real table has exactly one.
    Split the run by inserting a blank line before the second table's header.
    """
    lines = text.split("\n")
    out: list[str] = []
    in_table = False
    seps = 0
    for line in lines:
        is_row = "|" in line and line.strip() != ""
        if not is_row:
            in_table = False
            seps = 0
            out.append(line)
            continue
        if _TABLE_SEP_ROW_RE.match(line):
            if in_table and seps >= 1 and out and "|" in out[-1]:
                # `line` is the second table's separator; out[-1] its header.
                header = out.pop()
                out.extend(["", header])
                seps = 1
            else:
                seps += 1
        in_table = True
        out.append(line)
    return "\n".join(out)


def render_string(
    source: str,
    context: dict[str, Any],
    search_dirs: list[Path] | None = None,
    strict: bool = False,
) -> str:
    """
    Render a raw Markdown string through Jinja2.

    Useful for testing or when the source does not live on disk.

    Parameters
    ----------
    source:
        Raw Markdown (may include Jinja2 directives).
    context:
        Template variables.
    search_dirs:
        Directories to search for ``{% include %}`` fragments.
    strict:
        Raise on undefined variables when True.

    Returns
    -------
    str
        Rendered Markdown string.
    """
    undefined_cls = StrictUndefined if strict else Undefined
    loader = _MarkdownLoader(search_dirs or [])
    env = SandboxedEnvironment(
        loader=loader,
        undefined=undefined_cls,
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
        autoescape=False,
    )
    env.globals.update(context)  # imported macros see the same variables
    tmpl = env.from_string(protect_mermaid_hexagons(source))
    return tmpl.render(**context)
