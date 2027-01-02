"""
Markdown document linter.

Checks documents for issues that would cause build failures or likely
indicate mistakes, without running the full build pipeline.

Checks performed:
  - YAML frontmatter parses correctly
  - outputs: values are recognised formats (pdf / docx / dotx)
  - Jinja2 body syntax is valid
  - {{ variable }} references exist in the resolved config cascade
  - {% include "path" %} targets resolve in the template search path
  - [[field]] references exist in the _merge_fields.yml cascade
    (only checked when at least one _merge_fields.yml is present)
  - ``::: figure`` component options are valid YAML with known keys
  - ``chart`` block data files (``data: {url: ...}``) stay inside the project
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from jinja2 import Environment, TemplateSyntaxError, meta

from .config import _find_repo_root, load_config, load_merge_fields
from .config_schema import validate_config
from .discovery import walk_files
from .renderer import (
    _build_search_dirs,
    _MarkdownLoader,
    _strip_frontmatter,
    protect_mermaid_hexagons,
)

_FIELD_RE = re.compile(r"\[\[(\w+)\]\]")
_PIPE_LINE_RE = re.compile(r"^\s*\|")
_SEP_ROW_RE = re.compile(r"^\s*\|[\s\-:|]*-[\s\-:|]*\|\s*$")
_FENCE_RE = re.compile(r"^(`{3,}|~{3,})")
_CHART_FENCE_RE = re.compile(
    r"^(?P<fence>`{3,}|~{3,})[ \t]*(?:chart|vega-lite|vega)[ \t]*\n(?P<src>.*?)^(?P=fence)[ \t]*$",
    re.MULTILINE | re.DOTALL,
)


@dataclass
class LintIssue:
    path: Path
    message: str
    severity: str  # "error" or "warning"
    line: int | None = None  # 1-based line in the file, when the issue has one
    category: str | None = None  # "accessibility" for the accessibility checks

    def __str__(self) -> str:
        return f"[{self.severity.upper()}] {self.path.name}: {self.message}"


def _frontmatter_jinja_vars(
    frontmatter: dict[str, Any],
    env: Environment,
    _key_prefix: str = "",
) -> dict[str, str]:
    """Find every ``{{ var }}`` reference inside frontmatter string values.

    Walks the frontmatter dict recursively (nested dicts and lists) and
    returns a map of *variable name → first key path* where it appears.
    The key path (e.g. ``"sync_config.path"``) is used by the linter to
    point users at the offending value.

    Templates that fail to parse are skipped — the body-syntax check
    in :func:`lint_file` already reports general template errors.
    """
    found: dict[str, str] = {}

    def _walk(value: Any, key_path: str) -> None:
        if isinstance(value, str):
            try:
                ast = env.parse(value)
            except TemplateSyntaxError:
                return
            for var in _unguarded_undeclared(ast):
                found.setdefault(var, key_path)
        elif isinstance(value, dict):
            for k, v in value.items():
                _walk(v, f"{key_path}.{k}" if key_path else str(k))
        elif isinstance(value, list):
            for i, item in enumerate(value):
                _walk(item, f"{key_path}[{i}]")

    for k, v in frontmatter.items():
        _walk(v, str(k))

    return found


def _unguarded_undeclared(ast: Any) -> set[str]:
    """Undeclared variables that are not only used as ``{{ var | default(...) }}``.

    A variable whose every use is the direct operand of ``default``/``d`` cannot
    render empty, so reporting it as undefined would be a false positive.
    """
    from jinja2 import nodes

    guarded: set[str] = set()
    unguarded: set[str] = set()

    def visit(node: Any) -> None:
        if (
            isinstance(node, nodes.Filter)
            and node.name in ("default", "d")
            and isinstance(node.node, nodes.Name)
        ):
            guarded.add(node.node.name)
            for child in node.iter_child_nodes():
                if child is not node.node:
                    visit(child)
            return
        if isinstance(node, nodes.Name):
            unguarded.add(node.name)
        for child in node.iter_child_nodes():
            visit(child)

    visit(ast)
    return {v for v in meta.find_undeclared_variables(ast) if v in unguarded or v not in guarded}


def _check_table_separators(body: str, path: Path, issues: list[LintIssue]) -> None:
    """Warn about groups of pipe-table-like lines that have no GFM separator row.

    GFM tables require a separator as the second row (|---|---|).  Without it
    the content is not parsed as a table and renders as plain text in Word.
    """
    lines = body.split("\n")
    in_fence = False
    i = 0
    while i < len(lines):
        line = lines[i]
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            i += 1
            continue
        if in_fence:
            i += 1
            continue
        if _PIPE_LINE_RE.match(line):
            start = i
            group: list[str] = []
            while i < len(lines) and not in_fence and _PIPE_LINE_RE.match(lines[i]):
                group.append(lines[i])
                i += 1
            if len(group) >= 2 and not any(_SEP_ROW_RE.match(ln) for ln in group):
                issues.append(
                    LintIssue(
                        path=path,
                        message=(
                            f"Table at line {start + 1} is missing a separator row "
                            f"(e.g. |---|---|) — without it the table renders as "
                            f"plain text, not a Word table"
                        ),
                        severity="warning",
                    )
                )
        else:
            i += 1


_TABLE_SEPARATOR_RE = re.compile(r"^\s*\|?[\s:|-]*-[\s:|-]*\|?\s*$")


def _check_adjacent_tables(body: str, doc_path: Path, issues: list[LintIssue]) -> None:
    """Warn when two tables are jammed together without a blank line.

    Markdown parses a contiguous run of ``|``-rows as ONE table — the second
    table's header and separator become data rows of the first, so the tables
    silently merge. Detect a second header-separator row inside a contiguous
    table block.
    """
    in_table = False
    separators = 0
    for lineno, line in enumerate(body.split("\n"), start=1):
        is_row = "|" in line and line.strip() != ""
        if not is_row:
            in_table = False
            separators = 0
            continue
        if _TABLE_SEPARATOR_RE.match(line):
            separators += 1
            if in_table and separators > 1:
                issues.append(
                    LintIssue(
                        path=doc_path,
                        message=(
                            f"Two tables jammed together at line {lineno} (no blank "
                            f"line between them) — the build auto-separates them, "
                            f"but add a blank line so other markdown tools don't "
                            f"merge them into one table"
                        ),
                        severity="warning",
                    )
                )
                separators = 1  # report once per boundary
        in_table = True


_COL_WIDTHS_LINT_RE = re.compile(r"<!--\s*col-widths:\s*([^>]*?)\s*-->", re.IGNORECASE)


def _check_col_width_comments(body: str, doc_path: Path, issues: list[LintIssue]) -> None:
    """Warn when a ``<!-- col-widths -->`` comment can't apply to its table.

    The builders silently ignore a comment whose weight count doesn't match
    the next table's column count (columns fall back to equal/config widths).
    A comment with no table after it in the same file is skipped — the table
    may live in an ``{% include %}`` template.
    """

    def _cell_count(row: str) -> int:
        row = row.strip()
        if row.startswith("|"):
            row = row[1:]
        if row.endswith("|"):
            row = row[:-1]
        return len(row.split("|"))

    lines = body.split("\n")
    for idx, line in enumerate(lines):
        m = _COL_WIDTHS_LINT_RE.search(line)
        if not m:
            continue
        lineno = idx + 1
        try:
            weights = [float(w) for w in m.group(1).split(",") if w.strip()]
        except ValueError:
            issues.append(
                LintIssue(
                    path=doc_path,
                    message=(
                        f"col-widths comment at line {lineno} has non-numeric "
                        f"widths ({m.group(1).strip()!r}) — it will be ignored"
                    ),
                    severity="warning",
                )
            )
            continue
        if not weights:
            issues.append(
                LintIssue(
                    path=doc_path,
                    message=f"col-widths comment at line {lineno} has no widths — it will be ignored",
                    severity="warning",
                )
            )
            continue

        # Find the next table in this file; a later col-widths comment
        # supersedes this one, so stop looking if we hit one first.
        j = idx + 1
        while j < len(lines) and not ("|" in lines[j] and lines[j].strip()):
            if _COL_WIDTHS_LINT_RE.search(lines[j]):
                break
            j += 1
        if j >= len(lines) or not ("|" in lines[j] and lines[j].strip()):
            continue  # table may come from an include — can't check here

        # Column count = the widest row of the contiguous table block
        # (that's how the builders size the grid).
        ncols = 0
        while j < len(lines) and "|" in lines[j] and lines[j].strip():
            if not _TABLE_SEPARATOR_RE.match(lines[j]):
                ncols = max(ncols, _cell_count(lines[j]))
            j += 1
        if ncols and len(weights) != ncols:
            issues.append(
                LintIssue(
                    path=doc_path,
                    message=(
                        f"col-widths comment at line {lineno} has "
                        f"{len(weights)} width(s) but the next table has "
                        f"{ncols} column(s) — the widths are ignored and the "
                        f"columns fall back to equal/config widths"
                    ),
                    severity="warning",
                )
            )


def _check_form_fields(
    body: str, config: dict[str, Any], doc_path: Path, issues: list[LintIssue]
) -> None:
    """Validate ``?[...]`` form-field shorthand.

    Catches the failure modes that are otherwise silent: unknown field types
    (rendered as an HTML comment — the field just vanishes), duplicate field
    names (AcroForm treats same-named fields as ONE linked field — typing in
    one fills all of them), and fields in a document that never sets
    ``pdf_forms: true`` (they render as dead, non-interactive boxes).
    """
    from .forms import FIELD_RE, KNOWN_FIELD_TYPES, iter_field_specs, parse_field_spec

    if not FIELD_RE.search(body):
        return

    # Unknown field types
    for m in FIELD_RE.finditer(body):
        spec = m.group(1).strip()
        parsed = parse_field_spec(spec)
        if parsed is None:
            continue
        ftype = parsed[0]
        if ftype not in KNOWN_FIELD_TYPES:
            issues.append(
                LintIssue(
                    path=doc_path,
                    message=(
                        f"Unknown form field type '{ftype}' in '?[{spec}]' — "
                        f"the field will be dropped from the output"
                    ),
                    severity="warning",
                )
            )

    # Duplicate names — AcroForm links same-named fields together.
    seen: dict[str, int] = {}
    for ftype, name, _options, _attrs in iter_field_specs(body):
        if ftype == "yesno":
            names = [f"{name}_yes", f"{name}_no"]
        else:
            names = [name]
        for n in names:
            seen[n] = seen.get(n, 0) + 1
    for name, count in sorted(seen.items()):
        if count > 1:
            issues.append(
                LintIssue(
                    path=doc_path,
                    message=(
                        f"Duplicate form field name '{name}' ({count}×) — PDF viewers "
                        f"link same-named fields, so filling one fills all of them"
                    ),
                    severity="warning",
                )
            )

    # Fields without pdf_forms: true → non-interactive boxes.
    outputs = config.get("outputs", ["pdf"])
    outputs = outputs if isinstance(outputs, list) else [outputs]
    if seen and not config.get("pdf_forms") and "pdf" in [str(o).lower() for o in outputs]:
        issues.append(
            LintIssue(
                path=doc_path,
                message=(
                    "Document contains ?[...] form fields but does not set "
                    "'pdf_forms: true' — fields will render as non-interactive boxes"
                ),
                severity="warning",
            )
        )


def _check_layout_blocks(body: str, doc_path: Path, issues: list[LintIssue]) -> None:
    """``<!-- columns: N -->`` / ``<!-- grid: N -->`` blocks must be closed."""
    from .pdf_features import unbalanced_directives

    for line, message in unbalanced_directives(body):
        issues.append(LintIssue(path=doc_path, message=f"line {line}: {message}", severity="error"))


def _check_review_markup(
    body: str, config: dict[str, Any], doc_path: Path, issues: list[LintIssue]
) -> None:
    """CriticMarkup must be well formed, and a final document should have none left."""
    from .critic import has_markup, problems

    for line, message in problems(body):
        issues.append(LintIssue(path=doc_path, message=f"line {line}: {message}", severity="error"))
    if str(config.get("status", "")).strip().lower() == "final" and has_markup(body):
        issues.append(
            LintIssue(
                path=doc_path,
                message=(
                    "status is 'final' but the document still has CriticMarkup review marks "
                    "(resolve them, or build with --review accept/reject)"
                ),
                severity="warning",
            )
        )


def _check_review_markup_outside_code(
    body: str, config: dict[str, Any], doc_path: Path, issues: list[LintIssue]
) -> None:
    from .literal import transform_outside_code

    def check(prose: str) -> str:
        _check_review_markup(prose, config, doc_path, issues)
        return prose

    transform_outside_code(body, check)


@lru_cache(maxsize=64)
def _theme_css_text(path: str, _mtime_ns: int) -> str:
    """A theme file with its ``@import``s, read once per file version per run."""
    from .docx_theme import _load_css_with_imports

    return _load_css_with_imports(Path(path))


def _check_accessibility(
    body: str,
    body_start: int,
    config: dict[str, Any],
    doc_path: Path,
    repo_root: Path,
    issues: list[LintIssue],
) -> None:
    """Accessibility checks (docs/handbook.md#accessibility).

    Warnings by default; ``accessibility: strict`` makes them errors and
    ``accessibility: off`` skips them.
    """
    from .accessibility import (
        accessibility_mode,
        find_theme_css,
        lang_problem,
        markdown_problems,
        theme_contrast_problems,
    )

    mode = accessibility_mode(config.get("accessibility"))
    if mode == "off":
        return
    severity = "error" if mode == "strict" else "warning"

    def add(message: str, line: int | None = None) -> None:
        where = f"line {line}: " if line else ""
        issues.append(
            LintIssue(
                path=doc_path,
                message=f"{where}accessibility: {message}",
                severity=severity,
                line=line,
                category="accessibility",
            )
        )

    for line, message in markdown_problems(body, first_line=body_start):
        add(message, line)
    problem = lang_problem(config)
    if problem:
        add(problem)
    css_path = find_theme_css(config, doc_path, repo_root)
    if css_path is not None:
        try:
            css_text = _theme_css_text(str(css_path), css_path.stat().st_mtime_ns)
        except OSError:
            css_text = ""
        for message in theme_contrast_problems(css_text, config):
            add(f"{message} (theme {css_path.name})")


def _check_pdf_assets(
    config: dict[str, Any], doc_path: Path, repo_root: Path, issues: list[LintIssue]
) -> None:
    """Fonts, attachments, XMP and ICC files named in config must resolve."""
    from .builders.pdf import _resolve_logo

    wanted: list[tuple[str, str]] = []
    for key in ("pdf_attachments", "pdf_xmp"):
        raw = config.get(key)
        wanted += [(key, str(item)) for item in (raw if isinstance(raw, list) else [raw]) if item]
    if config.get("pdf_color_profile"):
        wanted.append(("pdf_color_profile", str(config["pdf_color_profile"])))
    fonts = config.get("fonts")
    for entry in fonts if isinstance(fonts, list) else []:
        if isinstance(entry, str):
            wanted.append(("fonts", entry))
        elif isinstance(entry, dict):
            for slot in ("path", "src", "regular", "bold", "italic", "bold_italic"):
                if entry.get(slot):
                    wanted.append(("fonts", str(entry[slot])))
    for key, value in wanted:
        path = _resolve_logo(value, repo_root, doc_path)
        if path is None or not path.is_file():
            issues.append(
                LintIssue(
                    path=doc_path,
                    message=f"'{key}': file not found (or outside the project): {value}",
                    severity="warning",
                )
            )


def _check_chart_data_paths(
    body: str, doc_path: Path, repo_root: Path, issues: list[LintIssue]
) -> None:
    """Local chart data files must resolve inside the project (the build refuses them otherwise)."""
    from .charts import ChartError, local_data_urls, parse_spec, resolve_data_path

    for match in _CHART_FENCE_RE.finditer(body):
        try:
            spec = parse_spec(match.group("src"))
        except ChartError:
            continue  # an unparseable spec is reported by the build
        for url in local_data_urls(spec, doc_path.parent):
            try:
                resolve_data_path(url, doc_path.parent, repo_root)
            except ChartError as exc:
                issues.append(LintIssue(path=doc_path, message=str(exc), severity="error"))


def _check_plugin_fences(
    body: str, first_line: int, doc_path: Path, issues: list[LintIssue]
) -> None:
    """A fence whose plugin is not installed renders as plain code: name the plugin."""
    from .fences import iter_fences
    from .plugins import install_hint, registry

    reg = registry()
    for language, _source, line in iter_fences(body, first_line):
        hint = install_hint(language)
        if hint and reg.fence(language) is None:
            issues.append(
                LintIssue(
                    path=doc_path,
                    message=(
                        f"line {line}: ```{language} block needs {hint}; "
                        "without it the block renders as plain code"
                    ),
                    severity="warning",
                )
            )


def _run_plugin_rules(
    doc_path: Path,
    repo_root: Path,
    body: str,
    first_line: int,
    config: dict[str, Any],
    frontmatter: dict[str, Any],
    issues: list[LintIssue],
) -> None:
    """Lint rules registered by plugins (``Plugin.lint``)."""
    from .plugins import LintContext, registry

    ctx = LintContext(
        doc_path=doc_path,
        repo_root=repo_root,
        body=body,
        body_start_line=first_line,
        config=config,
        frontmatter=frontmatter,
    )
    for name, rule in registry().lint_rules:
        try:
            found = list(rule(ctx))
        except Exception as exc:  # a broken rule must not stop the lint run
            issues.append(
                LintIssue(
                    path=doc_path,
                    message=f"plugin {name!r} lint rule failed: {type(exc).__name__}: {exc}",
                    severity="warning",
                )
            )
            continue
        for item in found:
            prefix = f"line {item.line}: " if item.line else ""
            issues.append(
                LintIssue(path=doc_path, message=f"{prefix}{item.message}", severity=item.severity)
            )


def _check_plugin_directives(
    body: str, first_line: int, doc_path: Path, issues: list[LintIssue]
) -> None:
    """Syntax of plugin comment directives (``<!-- ai: … -->``); no plugin code runs."""
    from .plugins.source import directive_problems

    for line, message in directive_problems(body, first_line):
        issues.append(LintIssue(path=doc_path, message=f"line {line}: {message}", severity="error"))


def _check_template_copies(doc_path: Path, repo_root: Path, issues: list[LintIssue]) -> None:
    """Hint at paragraphs that repeat a template: include it instead (see ``md-doc refactor``)."""
    from .refactor import similar_templates

    for hint in similar_templates(doc_path, repo_root):
        try:
            name = hint.template.relative_to(repo_root).as_posix()
        except ValueError:
            name = hint.template.as_posix()
        alike = (
            f"repeats {name}"
            if hint.score >= 1
            else f"is {int(hint.score * 100)}% similar to {name}"
        )
        issues.append(
            LintIssue(
                path=doc_path,
                message=f"line {hint.line}: this paragraph {alike}; include the template "
                "instead, or run md-doc refactor",
                severity="warning",
            )
        )


def lint_file(doc_path: Path, repo_root: Path | None = None) -> list[LintIssue]:
    """
    Lint a single Markdown document and return all found issues.

    Parameters
    ----------
    doc_path:
        Path to the ``.md`` file to lint.
    repo_root:
        Optional repo root override; auto-detected if omitted.

    Returns
    -------
    list[LintIssue]
        Empty list means the document is clean.
    """
    doc_path = Path(doc_path).resolve()
    issues: list[LintIssue] = []

    if repo_root is None:
        repo_root = _find_repo_root(doc_path.parent)
    else:
        repo_root = Path(repo_root).resolve()

    raw = doc_path.read_text(encoding="utf-8")

    # ------------------------------------------------------------------
    # 0. Line endings
    # ------------------------------------------------------------------
    if "\r\n" in raw or raw.endswith("\r"):
        issues.append(
            LintIssue(
                path=doc_path,
                message="File has Windows (CRLF) line endings — run `md-doc lint --fix` to convert to LF",
                severity="warning",
            )
        )

    if "\x1a" in raw:
        issues.append(
            LintIssue(
                path=doc_path,
                message="File contains ^Z (Windows EOF marker, 0x1A) — run `md-doc lint --fix` to remove",
                severity="warning",
            )
        )

    frontmatter_block, body = _strip_frontmatter(raw)

    # ------------------------------------------------------------------
    # 1. Frontmatter YAML validity
    # ------------------------------------------------------------------
    frontmatter: dict[str, Any] = {}
    if frontmatter_block:
        inner = re.sub(r"^---\s*\n|---\s*\n?$", "", frontmatter_block, flags=re.DOTALL)
        try:
            parsed = yaml.safe_load(inner)
            frontmatter = parsed if isinstance(parsed, dict) else {}
        except yaml.YAMLError as exc:
            issues.append(
                LintIssue(
                    path=doc_path,
                    message=f"Frontmatter YAML is invalid: {exc}",
                    severity="error",
                )
            )
            # Can't continue without valid frontmatter
            return issues

    # ------------------------------------------------------------------
    # 2. Config schema: unknown keys (warning) + wrong-typed/enum values (error)
    # ------------------------------------------------------------------
    config = load_config(doc_path, repo_root=repo_root)
    for severity, message in validate_config(frontmatter):
        issues.append(LintIssue(path=doc_path, message=message, severity=severity))

    # ------------------------------------------------------------------
    # 3. Jinja2 body syntax + undeclared variable scan
    # ------------------------------------------------------------------
    search_dirs = _build_search_dirs(doc_path, repo_root)
    loader = _MarkdownLoader(search_dirs)
    env = Environment(
        loader=loader,
        autoescape=False,
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )

    try:
        ast = env.parse(protect_mermaid_hexagons(body))
    except TemplateSyntaxError as exc:
        issues.append(
            LintIssue(
                path=doc_path,
                message=f"Jinja2 syntax error: {exc}",
                severity="error",
            )
        )
        # Can't check variables or includes if template doesn't parse
        return issues

    # Undefined variables
    undeclared = _unguarded_undeclared(ast)
    from .plugins import registry as _plugin_registry

    # Plugin Jinja functions ({{ ai("…") }}) are defined in every document.
    known_vars = set(config.keys()) | set(_plugin_registry().jinja_globals)
    for var in sorted(undeclared - known_vars):
        issues.append(
            LintIssue(
                path=doc_path,
                message=f"Undefined variable '{{{{ {var} }}}}' — not found in config cascade",
                severity="warning",
            )
        )

    # ------------------------------------------------------------------
    # 3b. {{ var }} references inside frontmatter string values
    # ------------------------------------------------------------------
    # Frontmatter values like ``output_filename: "{{ product }}-proposal"`` are
    # evaluated at build time but the body-only check above misses them.  Scan
    # every string value (recursively for nested dicts/lists) for {{ var }}
    # references and verify they exist in the config cascade.
    fm_undeclared = _frontmatter_jinja_vars(frontmatter, env)
    for var, key_path in sorted(fm_undeclared.items()):
        if var not in known_vars:
            issues.append(
                LintIssue(
                    path=doc_path,
                    message=(
                        f"Undefined variable '{{{{ {var} }}}}' in frontmatter "
                        f"value '{key_path}' — not found in config cascade"
                    ),
                    severity="warning",
                )
            )

    # ------------------------------------------------------------------
    # 3c. ?[...] form-field shorthand
    # ------------------------------------------------------------------
    from .literal import transform_outside_code

    def check_directives(prose: str) -> str:
        _check_form_fields(prose, config, doc_path, issues)
        _check_col_width_comments(prose, doc_path, issues)
        _check_layout_blocks(prose, doc_path, issues)
        return prose

    transform_outside_code(body, check_directives)

    # ------------------------------------------------------------------
    # 3d. ::: figure component options (unknown keys, broken YAML)
    # ------------------------------------------------------------------
    from .components import component_problems

    body_start = frontmatter_block.count("\n") + 1
    for line, message in component_problems(body, first_line=body_start):
        issues.append(
            LintIssue(path=doc_path, message=f"line {line}: {message}", severity="warning")
        )

    _check_pdf_assets(config, doc_path, repo_root, issues)
    _check_chart_data_paths(body, doc_path, repo_root, issues)
    _check_plugin_fences(body, body_start, doc_path, issues)
    _run_plugin_rules(doc_path, repo_root, body, body_start, config, frontmatter, issues)
    _check_plugin_directives(body, body_start, doc_path, issues)
    _check_review_markup_outside_code(body, config, doc_path, issues)

    # ------------------------------------------------------------------
    # 3d. Adjacent tables without a blank line (silently merge into one)
    # ------------------------------------------------------------------
    _check_adjacent_tables(body, doc_path, issues)

    # ------------------------------------------------------------------
    # 3e. Accessibility (images, headings, links, tables, lang, contrast)
    # ------------------------------------------------------------------
    _check_accessibility(body, body_start, config, doc_path, repo_root, issues)

    # ------------------------------------------------------------------
    # 4. {% include %} resolution
    # ------------------------------------------------------------------
    referenced_templates = meta.find_referenced_templates(ast)
    for tmpl_name in sorted(t for t in referenced_templates if t is not None):
        resolved = False
        for directory in search_dirs:
            if (directory / tmpl_name).is_file():
                resolved = True
                break
        if not resolved:
            issues.append(
                LintIssue(
                    path=doc_path,
                    message=f"Include not found: '{tmpl_name}'",
                    severity="error",
                )
            )

    # ------------------------------------------------------------------
    # 4b. Text that (nearly) repeats a template the document can include
    # ------------------------------------------------------------------
    _check_template_copies(doc_path, repo_root, issues)

    # ------------------------------------------------------------------
    # 5. [[field]] references
    # ------------------------------------------------------------------
    merge_fields = load_merge_fields(doc_path, repo_root=repo_root)
    if merge_fields:
        used_fields = _FIELD_RE.findall(body)
        for field_name in sorted(set(used_fields)):
            if field_name not in merge_fields:
                issues.append(
                    LintIssue(
                        path=doc_path,
                        message=f"Undefined merge field '[[{field_name}]]' — not in _merge_fields.yml cascade",
                        severity="warning",
                    )
                )

    # ------------------------------------------------------------------
    # 6. Pipe-table content missing GFM separator row
    # ------------------------------------------------------------------
    _check_table_separators(body, doc_path, issues)

    return issues


def lint_template_file(tmpl_path: Path, repo_root: Path | None = None) -> list[LintIssue]:
    """
    Lint a template fragment (.md file inside a ``templates/`` or ``themes/``
    directory).

    Template partials have no frontmatter and receive their ``{{ variable }}``
    context from whichever document includes them, so the checks are narrower
    than :func:`lint_file`:

    Checks performed:
      - CRLF / ^Z line endings
      - Jinja2 syntax is valid
      - ``{% include %}`` targets resolve in the template search path
      - ``[[field]]`` references exist in the ``_merge_fields.yml`` cascade

    Intentionally **not** checked:
      - Frontmatter (templates have none)
      - ``outputs:`` values
      - Undefined ``{{ variable }}`` references (context comes from the caller)
    """
    tmpl_path = Path(tmpl_path).resolve()
    issues: list[LintIssue] = []

    if repo_root is None:
        repo_root = _find_repo_root(tmpl_path.parent)
    else:
        repo_root = Path(repo_root).resolve()

    raw = tmpl_path.read_text(encoding="utf-8")

    # ------------------------------------------------------------------
    # 1. Line endings
    # ------------------------------------------------------------------
    if "\r\n" in raw or raw.endswith("\r"):
        issues.append(
            LintIssue(
                path=tmpl_path,
                message="File has Windows (CRLF) line endings — run `md-doc lint --fix` to convert to LF",
                severity="warning",
            )
        )

    if "\x1a" in raw:
        issues.append(
            LintIssue(
                path=tmpl_path,
                message="File contains ^Z (Windows EOF marker, 0x1A) — run `md-doc lint --fix` to remove",
                severity="warning",
            )
        )

    # ------------------------------------------------------------------
    # 2. Jinja2 syntax
    # ------------------------------------------------------------------
    # Build search dirs from the *document context* — the first ancestor
    # directory that isn't itself inside a templates/ or themes/ subtree.
    # At build time Jinja2 resolves includes using the including document's
    # search dirs (which include the templates/ parent), not the template's
    # own directory.  Using the template file's own dir produces false
    # "include not found" errors for siblings and cousins in the tree.
    if repo_root:
        ctx_dir = tmpl_path.parent
        while ctx_dir != repo_root and ctx_dir.parent != ctx_dir:
            try:
                parts = ctx_dir.relative_to(repo_root).parts
            except ValueError:
                break
            if not any(p in {"templates", "themes"} for p in parts):
                break
            ctx_dir = ctx_dir.parent
        # Pass ctx_dir directly — _build_search_dirs uses doc_path.parent when
        # it's a file, or doc_path as-is when it's a directory, so passing the
        # directory itself gives the right search root without needing a
        # synthetic placeholder file.
        search_dirs = _build_search_dirs(ctx_dir, repo_root)
    else:
        search_dirs = [tmpl_path.parent]
    loader = _MarkdownLoader(search_dirs)
    env = Environment(
        loader=loader,
        autoescape=False,
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )

    try:
        ast = env.parse(protect_mermaid_hexagons(raw))
    except TemplateSyntaxError as exc:
        issues.append(
            LintIssue(
                path=tmpl_path,
                message=f"Jinja2 syntax error: {exc}",
                severity="error",
            )
        )
        return issues

    # ------------------------------------------------------------------
    # 3. {% include %} resolution
    # ------------------------------------------------------------------
    referenced_templates = meta.find_referenced_templates(ast)
    for tmpl_name in sorted(t for t in referenced_templates if t is not None):
        resolved = any((directory / tmpl_name).is_file() for directory in search_dirs)
        if not resolved:
            issues.append(
                LintIssue(
                    path=tmpl_path,
                    message=f"Include not found: '{tmpl_name}'",
                    severity="error",
                )
            )

    # ------------------------------------------------------------------
    # 4. [[field]] references
    # ------------------------------------------------------------------
    merge_fields = load_merge_fields(tmpl_path, repo_root=repo_root)
    if merge_fields:
        for field_name in sorted(set(_FIELD_RE.findall(raw))):
            if field_name not in merge_fields:
                issues.append(
                    LintIssue(
                        path=tmpl_path,
                        message=f"Undefined merge field '[[{field_name}]]' — not in _merge_fields.yml cascade",
                        severity="warning",
                    )
                )

    return issues


def lint_meta_file(meta_path: Path) -> list[LintIssue]:
    """
    Lint a ``_meta.yml`` file for structural issues.

    The cascade only reads ``_meta.yml`` as a single YAML mapping. Common
    mistakes that silently lose data:

    1. **Markdown-style frontmatter delimiters** (``---`` … ``---``).  PyYAML
       reads the first document only, so anything after the second ``---`` is
       silently dropped from the cascade.
    2. **Top-level isn't a mapping** — e.g. a list, a string, or null.

    Both produce errors so they fail loudly during ``md-doc lint``.

    Parameters
    ----------
    meta_path:
        Path to a ``_meta.yml`` file.

    Returns
    -------
    list[LintIssue]
        Empty list when the file is structurally clean.
    """
    meta_path = Path(meta_path).resolve()
    issues: list[LintIssue] = []

    try:
        text = meta_path.read_text(encoding="utf-8")
    except OSError as exc:
        issues.append(LintIssue(meta_path, f"Cannot read file: {exc}", "error"))
        return issues

    try:
        docs = list(yaml.safe_load_all(text))
    except yaml.YAMLError as exc:
        issues.append(LintIssue(meta_path, f"Invalid YAML: {exc}", "error"))
        return issues

    # Multiple YAML documents (i.e. extra '---' separators in the file) — only
    # the first is read, so config silently goes missing.  This is the bug the
    # check exists to catch.
    if len(docs) > 1:
        issues.append(
            LintIssue(
                meta_path,
                f"_meta.yml contains {len(docs)} YAML documents (separated by "
                f"'---'); only the first is read by the cascade. Remove the "
                f"extra '---' separators and any markdown-style content — "
                f"_meta.yml should be plain key: value pairs.",
                "error",
            )
        )

    if not docs or docs[0] is None:
        # Empty file is fine — treated as no overrides
        return issues

    if not isinstance(docs[0], dict):
        issues.append(
            LintIssue(
                meta_path,
                f"_meta.yml top-level must be a YAML mapping (key: value pairs); "
                f"got {type(docs[0]).__name__}.",
                "error",
            )
        )
        return issues

    # Schema: unknown keys (warning) + wrong-typed/enum values (error)
    for severity, message in validate_config(docs[0]):
        issues.append(LintIssue(meta_path, message, severity))

    return issues


def lint_directory(
    root: Path,
    repo_root: Path | None = None,
    *,
    include: Callable[[Path], bool] | None = None,
) -> dict[Path, list[LintIssue]]:
    """
    Lint all buildable Markdown documents under *root*.

    Uses the same discovery logic as ``md-doc build`` to find documents.
    *include*, when given, picks the documents to lint (``md-doc build`` leaves
    out those whose ``build_stages`` turns lint off); templates and ``_meta.yml``
    files are always linted.

    Returns
    -------
    dict[Path, list[LintIssue]]
        Mapping of document path → issues.  Documents with no issues are
        not included in the returned dict.
    """
    from .cli import _discover_markdown

    root = Path(root).resolve()
    if repo_root is None:
        repo_root = _find_repo_root(root)

    results: dict[Path, list[LintIssue]] = {}
    for doc_path in _discover_markdown(root):
        if include is not None and not include(doc_path):
            continue
        doc_issues = lint_file(doc_path, repo_root=repo_root)
        if doc_issues:
            results[doc_path] = doc_issues

    # Lint template/theme fragments — different rule set (no frontmatter checks,
    # no undefined-variable checks; Jinja2 syntax + include resolution only).
    _TEMPLATE_DIRS = {"templates", "themes"}
    for tmpl_path in walk_files(root, "*.md"):
        if not any(part in _TEMPLATE_DIRS for part in tmpl_path.parts):
            continue
        tmpl_issues = lint_template_file(tmpl_path, repo_root=repo_root)
        if tmpl_issues:
            results[tmpl_path] = tmpl_issues

    # Also lint every _meta.yml in the tree for structural issues (extra '---'
    # separators, non-mapping top-level, invalid YAML).
    for meta_path in walk_files(root, "_meta.yml"):
        meta_issues = lint_meta_file(meta_path)
        if meta_issues:
            results[meta_path] = meta_issues

    return results
