"""
md-doc CLI entrypoint.

Commands:
  md-doc build [ROOT] [--workspace NAME] [--output DIR] [--format pdf|docx|dotx|all]
  md-doc workspaces
  md-doc export [SOURCE] [--output DIR] [--format pdf|docx|dotx|all]
  md-doc register [ROOT]
  md-doc sync [ROOT] [--backend azure|s3|local]
  md-doc theme init [DIR]
  md-doc theme override [DIR]

Wired via pyproject.toml:
  [project.scripts]
  md-doc = "md_doc.cli:main"
"""

from __future__ import annotations

import logging
import os
import sys
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import click
import yaml

from . import stages
from .config import _find_repo_root, get_output_formats, load_config, load_merge_fields
from .plugins.cli import PluginGroup, PluginOptionsCommand, forces_rebuild, option_values
from .renderer import render

logger = logging.getLogger(__name__)

# ─── Output styling helpers ──────────────────────────────────────────────────
# Click's colour output auto-disables when stdout is piped, so these are safe
# to use everywhere.  Set MD_DOC_NO_COLOR=1 to force colour off.

_NO_COLOR = bool(os.environ.get("MD_DOC_NO_COLOR"))


def _style(text: str, **kw: Any) -> str:
    """``click.style`` wrapper that respects the MD_DOC_NO_COLOR env var."""
    if _NO_COLOR:
        return text
    return click.style(text, **kw)


def _err(text: str) -> str:
    """Red, bold — for errors."""
    return _style(text, fg="red", bold=True)


def _warn(text: str) -> str:
    """Yellow — for warnings."""
    return _style(text, fg="yellow")


def _ok(text: str) -> str:
    """Green, bold — for success."""
    return _style(text, fg="green", bold=True)


def _info(text: str) -> str:
    """Cyan — for paths and identifiers."""
    return _style(text, fg="cyan")


def _dim(text: str) -> str:
    """Dim — for muted / secondary text."""
    return _style(text, dim=True)


def _bold(text: str) -> str:
    return _style(text, bold=True)


def _short_path(p: Path, *, verbose: bool = False) -> str:
    """Return a short, cwd-relative path string when sensible.

    Default: use ``os.path.relpath`` so paths under cwd come out as
    ``workspace/acme/proposal.md`` and paths outside cwd come out as
    ``../../shared/x``.  Falls back to the absolute path on Windows
    cross-drive errors.

    With ``verbose=True``, always returns the absolute path.
    """
    if verbose:
        return str(p)
    try:
        return os.path.relpath(Path(p), Path.cwd())
    except ValueError:
        return str(p)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

# Directories never containing buildable documents
_SKIP_DIRS = {
    ".git",
    ".github",
    ".gitlab",
    ".venv",
    "venv",
    ".tox",
    "node_modules",
    "__pycache__",
    "site-packages",
    "dist",
    "build",
    ".mypy_cache",
    ".ruff_cache",
}

# Well-known repo infrastructure files that are not documents
_SKIP_FILES = {
    "readme.md",
    "changelog.md",
    "license.md",
    "licence.md",
    "claude.md",
    "agents.md",
    "gemini.md",
    "contributing.md",
    "history.md",
    "authors.md",
    "install.md",
    "security.md",
    "code_of_conduct.md",
}


def _discover_markdown(root: Path) -> list[Path]:
    """Return all buildable .md files under root.

    Excludes:
    - Files whose name starts with ``_`` (config/meta files)
    - Files inside ``templates/`` or ``themes/`` directories
    - Files inside hidden directories (``.editor-history``, ``.editor-trash``,
      ``.git`` …) and dependency/tooling directories (node_modules, etc.)
    - Well-known repo infrastructure files (README.md, AGENTS.md, CLAUDE.md, etc.)
    """
    from .discovery import walk_files

    return sorted(
        p
        for p in walk_files(root, "*.md")
        if not p.name.startswith("_")
        and p.name.lower() not in _SKIP_FILES
        and not _SKIP_DIRS.intersection(p.parts)
        and "templates" not in p.parts
        and "themes" not in p.parts
    )


def _resolve_output_path(
    doc_path: Path, root: Path, output_dir: Path | None, ext: str, *, flat: bool = False
) -> Path:
    """
    Compute output file path.

    If output_dir is given and flat=False (CLI --output), mirror the source tree under it.
    If output_dir is given and flat=True, place the file directly in
    output_dir without mirroring the source tree.
    Otherwise, write output alongside the source file.

    ext can be ".pdf", ".docx", etc., or "-form.pdf" for PDF forms.
    """
    # Handle "-form.pdf" style extensions that don't start with a dot
    if ext.startswith("-") and "." in ext:
        stem_addition, file_ext = ext.rsplit(".", 1)
        file_ext = "." + file_ext
        new_stem = doc_path.stem + stem_addition
        if output_dir is not None:
            if flat:
                return output_dir / (new_stem + file_ext)
            rel = doc_path.relative_to(root)
            return output_dir / rel.parent / (new_stem + file_ext)
        return doc_path.parent / (new_stem + file_ext)
    else:
        # Standard suffix (e.g., ".pdf", ".docx")
        if output_dir is not None:
            if flat:
                return output_dir / (doc_path.stem + ext)
            rel = doc_path.relative_to(root)
            return output_dir / rel.with_suffix(ext)
        return doc_path.with_suffix(ext)


_BUILD_DEP_NAMES = (
    "_meta.yml",
    "_pdf-theme.css",
    "_theme.css",
    "_docx-theme.css",
    "_merge_fields.yml",
)


_PIPELINE_MTIME: float | None = None


def _pipeline_mtime() -> float:
    """Newest mtime across the installed ``md_doc`` package (cached).

    The pipeline code is a build input too: upgrading md-doc changes what the
    builders produce, so existing outputs must count as stale — otherwise an
    incremental build keeps saying "up to date" after an upgrade and the fixes
    never reach the documents.
    """
    global _PIPELINE_MTIME
    if _PIPELINE_MTIME is None:
        try:
            pkg = Path(__file__).resolve().parent
            _PIPELINE_MTIME = max((p.stat().st_mtime for p in pkg.rglob("*.py")), default=0.0)
        except Exception:
            _PIPELINE_MTIME = 0.0
    return _PIPELINE_MTIME


def _newest_dep_mtime(doc_path: Path, repo_root: Path, extra: list[Path] | None = None) -> float:
    """Return the newest mtime among a document's build inputs.

    Inputs are the source ``.md`` plus, at every directory from *repo_root* down
    to the document, any ``_meta.yml``/theme/``_merge_fields.yml`` file and every
    file under a ``templates/`` subdir (include fragments) — and the installed
    md_doc package itself (a pipeline upgrade invalidates outputs). Used to
    decide whether an existing output is stale. Returns ``inf`` if nothing is
    found so the caller always rebuilds.
    """
    deps: list[Path] = [doc_path]
    doc_dir = doc_path.parent
    dirs: list[Path]
    try:
        rel = doc_dir.relative_to(repo_root)
        dirs = [repo_root] + [
            repo_root / Path(*rel.parts[:i]) for i in range(1, len(rel.parts) + 1)
        ]
    except ValueError:
        dirs = [doc_dir]
    for d in dirs:
        for name in _BUILD_DEP_NAMES:
            deps.append(d / name)
        tdir = d / "templates"
        if tdir.is_dir():
            deps.extend(p for p in tdir.rglob("*") if p.is_file())
    if extra:
        deps.extend(extra)
    mtimes = [p.stat().st_mtime for p in deps if p.exists()]
    mtimes.append(_pipeline_mtime())
    return max(mtimes) if mtimes else float("inf")


def _set_image_cache(enabled: bool) -> None:
    """Turn the PDF builder's shared image cache on or off (a no-op without WeasyPrint)."""
    try:
        from .builders import pdf as pdf_builder
    except Exception:  # WeasyPrint or its system libraries are missing: nothing to cache
        return
    pdf_builder.use_shared_image_cache(enabled)


def _review_variants(config: dict[str, Any]) -> list[tuple[str, str | None]]:
    """``(file-name suffix, review_markup mode)`` per ``review_exports`` variant.

    Without ``review_exports`` there is one plain build: ``("", None)``.
    """
    from .critic import VARIANTS

    raw = config.get("review_exports")
    names = raw if isinstance(raw, list) else [raw] if raw else []
    variants: list[tuple[str, str | None]] = []
    for name in names:
        entry = VARIANTS.get(str(name).strip().lower())
        if entry is not None and (entry[1], entry[0]) not in [(s, m) for s, m in variants]:
            variants.append((entry[1], entry[0]))
    return variants or [("", None)]


def _build_document(
    doc_path: Path,
    *,
    root: Path,
    cascade_root: Path,
    output: Path | None,
    theme: Path | None,
    fmt: str,
    strict: bool,
    force: bool,
    verbose: bool,
    review: str | None = None,
    skip: frozenset[str] = frozenset(),
    plugin_options: Mapping[str, Any] | None = None,
    render_mode: str = "build",
    allow_command_hooks: bool = False,
) -> dict[str, Any]:
    """Build one document to all its formats. Pure/worker-safe: returns a result
    dict (no console I/O) so it can run in a process pool.

    The document's ``build_hooks`` run here too (in the worker that builds it);
    *allow_command_hooks* lets command hooks run in a workspace the user has not
    trusted (``--allow-command-hooks``).

    *plugin_options* are the plugin build option values (``--ai-refresh``);
    *render_mode* is ``"build"`` here and ``"preview"`` for editor previews, which
    must not let plugins make network calls (see ``md_doc.renderer.render``).

    Result keys: ``rel`` (str), ``formats`` (list[str]), ``events``
    (list of ``(level, text)`` where level is wrote|skip|error|warn),
    ``built`` (int), ``skipped`` (int), ``errored`` (bool), ``stages`` (the
    document's ``end`` :class:`~md_doc.stages.StageEvent` dicts, in order) and
    ``seconds`` (wall time). *skip* is the stages ``--skip`` turned off; the
    document's ``build_stages`` config can turn off more.
    """
    with stages.run(doc=_rel(doc_path, root), skip=skip) as run:
        result = _build_document_stages(
            doc_path,
            run,
            root=root,
            cascade_root=cascade_root,
            output=output,
            theme=theme,
            fmt=fmt,
            strict=strict,
            force=force,
            verbose=verbose,
            review=review,
            plugin_options=plugin_options,
            render_mode=render_mode,
            allow_command_hooks=allow_command_hooks,
        )
    if run.hooks is not None:
        result["events"].extend(run.hooks.messages)
    result["stages"] = [event.to_dict() for event in run.events if event.kind == "end"]
    result["seconds"] = run.elapsed
    return result


def _build_document_stages(
    doc_path: Path,
    run: stages.Run,
    *,
    root: Path,
    cascade_root: Path,
    output: Path | None,
    theme: Path | None,
    fmt: str,
    strict: bool,
    force: bool,
    verbose: bool,
    review: str | None,
    plugin_options: Mapping[str, Any] | None,
    render_mode: str,
    allow_command_hooks: bool = False,
) -> dict[str, Any]:
    """:func:`_build_document` inside its stage run."""
    from .hooks import HookConfigError, HookRunner
    from .plugins import HookError

    events: list[tuple[str, str]] = []
    built = 0
    skipped = 0
    errored = False

    config_stage = stages.begin("config")
    config = load_config(doc_path, repo_root=cascade_root)
    config = _render_config_strings(config)
    if theme is not None:
        config["pdf_theme"] = str(theme.resolve())
    if review is not None:
        config["review_markup"] = review
        config.pop("review_exports", None)  # an explicit --review is a single build

    formats = get_output_formats(config) if fmt == "all" else [fmt]
    try:
        run.skip = run.skip | stages.config_skips(config)
        runner = HookRunner.from_config(
            config,
            doc_path=doc_path,
            repo_root=cascade_root,
            mode=render_mode,
            options=plugin_options,
            allow_commands=allow_command_hooks,
        )
    except (stages.StageError, HookConfigError) as exc:
        config_stage.end("failed", str(exc))
        events.append(("error", str(exc)))
        return {
            "rel": _rel(doc_path, root),
            "formats": formats,
            "events": events,
            "built": built,
            "skipped": skipped,
            "errored": True,
        }

    effective_output = output
    if effective_output is None:
        cfg_out = config.get("output_dir")
        if cfg_out:
            cfg_out_path = Path(str(cfg_out)).expanduser()
            effective_output = (
                (cascade_root / cfg_out_path).resolve()
                if not cfg_out_path.is_absolute()
                else cfg_out_path.resolve()
            )

    theme_dep = [theme.resolve()] if theme is not None else None
    # Forced builds cannot reuse outputs, so avoid scanning inputs until the
    # builders have finished (and possibly initialised a default theme).
    dep_mtime = 0.0 if force else _newest_dep_mtime(doc_path, cascade_root, extra=theme_dep)

    from .dependencies import signature

    dependency_signature = "" if force else signature(cascade_root, config, theme_dep)
    stale: list[tuple[str, Path, str | None]] = []
    variants = _review_variants(config)
    for format_name, (suffix, review_mode) in [(f, v) for f in formats for v in variants]:
        ext = (
            "-form.pdf" if (format_name == "pdf" and config.get("pdf_forms")) else f".{format_name}"
        )
        out_path = _resolve_output_path(doc_path, cascade_root, effective_output, ext)
        try:
            out_path = _apply_filename_override(out_path, config, format_name)
        except Exception as exc:
            events.append(("error", f"output_filename render failed: {type(exc).__name__}: {exc}"))
            errored = True
            continue
        if suffix:  # one file per review_exports variant: report-clean.pdf, report-markup.pdf …
            out_path = out_path.with_name(out_path.name[: -len(ext)] + suffix + ext)
        state_path = out_path.with_name("." + out_path.name + ".md-doc-state")
        same_inputs = False
        if not force:
            try:
                same_inputs = state_path.read_text() == dependency_signature
            except OSError:
                pass
        if (
            not force
            and same_inputs
            and out_path.exists()
            and out_path.stat().st_mtime >= dep_mtime
        ):
            events.append(("skip", f"up to date {out_path.name}"))
            skipped += 1
        else:
            stale.append((format_name, out_path, review_mode))
    config_stage.end()

    if not stale:
        return {
            "rel": _rel(doc_path, root),
            "formats": formats,
            "events": events,
            "built": built,
            "skipped": skipped,
            "errored": errored,
        }

    # Hooks only run for a document that is being built. They may change a copy
    # of the config (and the source) at pre_build/before_render; the up-to-date
    # signature stays on the config as written, so a stamping hook does not
    # make every later build stale.
    hook_config = dict(config)
    plugin_state: dict[str, dict[str, Any]] = {}
    render_kwargs: dict[str, Any] = {}
    if runner is not None:
        run.hooks = runner
        runner.plugin_state = plugin_state
        try:
            render_kwargs = _run_pre_render_hooks(
                runner, doc_path, cascade_root, config, hook_config
            )
        except HookError as exc:
            events.append(("error", str(exc)))
            return {
                "rel": _rel(doc_path, root),
                "formats": formats,
                "events": events,
                "built": built,
                "skipped": skipped,
                "errored": True,
            }

    try:
        with stages.stage("render"):
            rendered_md = render(
                doc_path,
                repo_root=cascade_root,
                strict=strict,
                mode=render_mode,
                options=plugin_options,
                plugin_state=plugin_state,
                **render_kwargs,
            )
        if runner is not None:
            runner.markdown = rendered_md
            runner.document_event("after_render", hook_config)
    except HookError as exc:
        events.append(("error", str(exc)))
        return {
            "rel": _rel(doc_path, root),
            "formats": formats,
            "events": events,
            "built": built,
            "skipped": skipped,
            "errored": True,
        }
    except Exception as exc:
        msg = f"render failed: {type(exc).__name__}: {exc}"
        if verbose:
            import traceback

            msg += "\n" + traceback.format_exc()
        events.append(("error", msg))
        return {
            "rel": _rel(doc_path, root),
            "formats": formats,
            "events": events,
            "built": built,
            "skipped": skipped,
            "errored": True,
        }

    outputs: list[Path] = []
    for format_name, out_path, review_mode in stale:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        build_config = {**hook_config, "review_markup": review_mode} if review_mode else hook_config
        try:
            builder = _builder_for(format_name)
            if builder is None:
                events.append(("warn", f"unknown format '{format_name}' — skipped"))
                continue
            with stages.output_format(format_name):
                if runner is not None:
                    runner.begin_format(format_name, build_config)
                try:
                    builder(
                        rendered_md,
                        build_config,
                        out_path,
                        doc_path=doc_path,
                        repo_root=cascade_root,
                    )
                except BaseException as exc:
                    stages.fail_open(exc)
                    if runner is not None:
                        runner.end_format(None)
                    raise
                # after_write (and any after_ hook still due) runs once the file exists;
                # a required one that fails leaves no up-to-date record, so the next
                # build runs it again.
                if runner is not None:
                    runner.end_format([out_path])
            # Builders may initialise a default theme; record the final inputs.
            out_path.with_name("." + out_path.name + ".md-doc-state").write_text(
                signature(cascade_root, config, theme_dep)
            )
            built += 1
            outputs.append(out_path)
            if out_path.is_relative_to(root):
                rel_out = str(out_path.relative_to(root))
            else:
                rel_out = _short_path(out_path, verbose=verbose)
            events.append(("wrote", rel_out))
        except ImportError as exc:
            events.append(
                (
                    "error",
                    f"builder not available for '{format_name}': {exc}\n"
                    f"      run `md-doc doctor` to check dependencies",
                )
            )
            errored = True
        except Exception as exc:
            msg = f"build failed ({format_name}): {type(exc).__name__}: {exc}"
            # Missing WeasyPrint system libraries surface as OSError — point the
            # user at the preflight command instead of a bare stack trace.
            if isinstance(exc, OSError):
                msg += "\n      likely a missing system library — run `md-doc doctor`"
            if verbose:
                import traceback

                msg += "\n" + traceback.format_exc()
            events.append(("error", msg))
            errored = True

    if runner is not None:
        if errored or not outputs:
            runner.skip_document_event("post_build", "the document failed")
        else:
            try:
                runner.document_event("post_build", hook_config, outputs=outputs)
            except HookError as exc:
                events.append(("error", str(exc)))
                errored = True

    return {
        "rel": _rel(doc_path, root),
        "formats": formats,
        "events": events,
        "built": built,
        "skipped": skipped,
        "errored": errored,
    }


def _run_pre_render_hooks(
    runner: Any,
    doc_path: Path,
    cascade_root: Path,
    config: Mapping[str, Any],
    hook_config: dict[str, Any],
) -> dict[str, Any]:
    """Run ``pre_build`` and ``before_render``; the ``render()`` arguments their changes need.

    The hooks change *hook_config* in place and may replace the source. A changed
    key reaches Jinja and plugins through ``render(config=…)``; a changed source
    replaces the file's text for this render only.
    """
    original = doc_path.read_text(encoding="utf-8")
    source: str | None = original
    for event in ("pre_build", "before_render"):
        source = runner.document_event(event, hook_config, source=source)
    kwargs: dict[str, Any] = {}
    changed = {k: v for k, v in hook_config.items() if k not in config or config[k] != v}
    removed = [k for k in config if k not in hook_config]
    if changed or removed:
        render_config = load_config(doc_path, repo_root=cascade_root)
        render_config.update(changed)
        for key in removed:
            render_config.pop(key, None)
        kwargs["config"] = render_config
    if source is not None and source != original:
        target = doc_path.resolve()
        replaced = source

        def _replace_source(raw: str, path: Path) -> str:
            return replaced if Path(path).resolve() == target else raw

        kwargs["source_transform"] = _replace_source
    return kwargs


def _builder_for(format_name: str) -> Any:
    """The ``build(rendered_md, config, out_path, *, doc_path, repo_root)`` for a format.

    ``None`` for an unknown format; an ``ImportError`` when its builder's
    dependencies are missing.
    """
    if format_name == "pdf":
        from .builders.pdf import build as build_pdf  # type: ignore[import]

        return build_pdf
    if format_name == "docx":
        from .builders.docx import build as build_docx  # type: ignore[import]

        return build_docx
    if format_name == "dotx":
        from .builders.dotx import build as build_dotx  # type: ignore[import]

        return build_dotx
    if format_name == "pptx":
        from .builders.pptx import build as build_pptx  # type: ignore[import]

        return build_pptx
    return None


def _rel(p: Path, root: Path) -> str:
    try:
        return str(p.relative_to(root))
    except ValueError:
        return str(p)


def _print_doc_result(res: dict[str, Any], *, show_stages: bool = False) -> None:
    """Render a :func:`_build_document` result to the console."""
    click.echo(f"  {_info(res['rel'])}  →  {_bold(', '.join(res['formats']))}")
    for level, text in res["events"]:
        if level == "wrote":
            click.echo(f"    {_ok('✓')} wrote {_info(text)}")
        elif level == "skip":
            click.echo(f"    {_dim('·')} {_dim(text)}")
        elif level == "warn":
            click.echo(f"    {_warn('WARN')} {text}", err=True)
        else:  # error
            click.echo(f"    {_err('ERROR')} {text}", err=True)
    if show_stages:
        _print_stage_rows(stages.summarize(res.get("stages", ())), indent="      ")


_STATUS_MARK = {"ok": "✓", "warning": "!", "failed": "✗", "skipped": "–"}


def _stage_label(row: stages.StageSummary) -> str:
    label = f"{row.fmt}/{row.stage}" if row.fmt else row.stage
    return label if row.plugin == stages.CORE else f"{label} [{row.plugin}]"


def _stage_line(row: stages.StageSummary) -> str:
    """One plain-text line of the ``--stages`` view (no colour)."""
    if row.status == "skipped":
        timing = "skipped"
    else:
        timing = f"{row.duration * 1000:7.1f} ms"
    extra = ""
    if row.count > 1 and row.plugin != stages.CORE:
        extra = f"  ({row.count} blocks)"
    if row.warnings:
        extra += f"  {len(row.warnings)} warning(s)"
    if row.error:
        extra += f"  {row.error}"
    return f"{_STATUS_MARK[row.status]} {_stage_label(row):<28} {timing}{extra}"


def _print_stage_rows(rows: list[stages.StageSummary], *, indent: str) -> None:
    """The compact per-stage view for ``md-doc build --stages``."""
    paint = {"ok": _ok, "warning": _warn, "failed": _err, "skipped": _dim}
    for row in rows:
        click.echo(indent + paint[row.status](_stage_line(row)))
        for warning in row.warnings[:3]:
            click.echo(indent + "    " + _dim(warning.splitlines()[0] if warning else warning))
        if len(row.warnings) > 3:
            click.echo(indent + "    " + _dim(f"… {len(row.warnings) - 3} more"))


def _log_stage_timing(res: dict[str, Any]) -> None:
    """``--debug`` timing for one document, read from its stage events."""
    if not logger.isEnabledFor(logging.INFO):
        return
    logger.info("%s → %d built in %.2fs", res["rel"], res["built"], res.get("seconds", 0.0))
    if logger.isEnabledFor(logging.DEBUG):
        for row in stages.summarize(res.get("stages", ())):
            logger.debug("%s   %s", res["rel"], _stage_line(row))


def _lint_enabled(doc_path: Path, cascade_root: Path) -> bool:
    """Does the document's ``build_stages`` leave lint on? (An invalid value: yes.)"""
    try:
        config = load_config(doc_path, repo_root=cascade_root)
        return "lint" not in stages.config_skips(config)
    except stages.StageError:
        return True  # lint reports the bad build_stages value
    except Exception:
        return True


def _preflight_lint(
    root: Path,
    single_file: Path | None,
    docs: list[Path],
    cascade_root: Path,
    skip: frozenset[str],
) -> None:
    """The ``lint`` stage: lint what is about to be built; exit on errors.

    Abort on errors so users see all issues in one pass rather than having the
    build halt-and-resume on the first broken doc. Warnings are printed but
    don't abort. Scope the lint to what we're actually building: a single-file
    build lints only that file, so an unrelated sibling's lint error can't block
    the file you asked for. Documents whose ``build_stages`` turns lint off are
    left out.
    """
    if "lint" in skip:
        stages.skipped("lint", detail="--skip lint")
        return
    handle = stages.begin("lint", detail=f"{len(docs)} document(s)")
    if single_file is not None:
        from .linter import lint_file as _lint_file

        lint_results = (
            {single_file: _lint_file(single_file, repo_root=cascade_root)}
            if _lint_enabled(single_file, cascade_root)
            else {}
        )
    else:
        from .linter import lint_directory as _lint_dir

        lint_results = _lint_dir(
            root,
            repo_root=cascade_root,
            include=lambda doc: _lint_enabled(doc, cascade_root),
        )
    lint_errors: list[str] = []
    lint_warnings: list[str] = []
    for path, issues in sorted(lint_results.items()):
        try:
            rel = path.relative_to(root)
        except ValueError:
            rel = path
        for issue in issues:
            line = f"  {_info(str(rel))}: {issue.message}"
            if issue.severity == "error":
                lint_errors.append(f"  {_err('ERROR')}{line}")
                handle.warnings.append(f"{rel}: {issue.message}")
            else:
                lint_warnings.append(f"  {_warn('warn ')}{line}")
                handle.warnings.append(f"{rel}: {issue.message}")

    if lint_warnings:
        click.echo(_dim("Lint warnings:"))
        for w in lint_warnings:
            click.echo(w)

    if lint_errors:
        handle.end("failed", f"{len(lint_errors)} lint error(s)")
        click.echo(
            _err("Lint errors — aborting build (use --skip lint or --no-lint to skip):"),
            err=True,
        )
        for e in lint_errors:
            click.echo(e, err=True)
        sys.exit(1)
    handle.end()


def _render_config_strings(config: dict[str, Any]) -> dict[str, Any]:
    """Render Jinja2 expressions in string config values against the config itself.

    Frontmatter values like ``title: "{{ product_name | title }} Guidelines"``
    are stored as raw strings by load_config().  This function resolves them so
    builders receive the final text rather than the template expression.

    Uses DebugUndefined so that references to genuinely missing variables are
    kept as ``{{ var }}`` rather than silently becoming empty strings.
    """
    from jinja2 import DebugUndefined
    from jinja2.sandbox import SandboxedEnvironment

    from .config import coerce_bool
    from .config_schema import BOOL_KEYS, plugin_keys

    env = SandboxedEnvironment(undefined=DebugUndefined, trim_blocks=True, lstrip_blocks=True)
    result = dict(config)
    for key, value in config.items():
        if isinstance(value, str) and "{{" in value:
            try:
                result[key] = env.from_string(value).render(**config)
            except Exception:
                pass  # leave unrendered on any error

    # Coerce boolean keys to real bools *after* rendering.  A rendered template
    # (or a quoted YAML value) yields the string "false", and plain bool("false")
    # is True — so builders must receive a proper bool, not a truthy string.
    bool_keys = set(BOOL_KEYS) | {k for k, spec in plugin_keys().items() if spec.type == "bool"}
    for key in bool_keys:
        if key in result and not isinstance(result[key], bool):
            result[key] = coerce_bool(result[key])
    return result


def _apply_filename_override(out_path: Path, config: dict[str, Any], format_name: str) -> Path:
    """Apply output_filename override from config, with Jinja2 variable support.

    The value is rendered against the config dict so ``{{ version }}`` etc. work.
    Any extension the user included is stripped; the correct one for *format_name*
    is always appended automatically.

    Uses StrictUndefined so that an undefined variable in ``output_filename``
    raises ``UndefinedError`` rather than silently rendering as an empty
    string (which produced filenames like ``"-proposal.pdf"``).
    """
    raw = config.get("output_filename")
    if not raw:
        return out_path

    from jinja2 import StrictUndefined
    from jinja2.sandbox import SandboxedEnvironment

    rendered = (
        SandboxedEnvironment(undefined=StrictUndefined).from_string(str(raw)).render(**config)
    )
    if (
        not rendered.strip()
        or rendered in (".", "..")
        or any(c in rendered for c in ("/", "\\", "\x00", ":"))
    ):
        raise ValueError("output_filename must be a filename, without directory components")
    # Strip any extension the user may have typed
    stem = Path(rendered).stem if Path(rendered).suffix else rendered

    if format_name == "pdf" and config.get("pdf_forms"):
        filename = stem + "-form.pdf"
    else:
        filename = stem + f".{format_name}"

    result = out_path.parent / filename
    if not result.resolve().is_relative_to(out_path.parent.resolve()):
        raise ValueError("output_filename escapes the output directory")
    return result


_REMOTE_WORKSPACES_FILE = "workspace/remote-workspaces.yml"


def _load_remote_workspaces(repo_root: Path) -> dict[str, Any]:
    """Load workspace/remote-workspaces.yml from the repo root. Returns {} if absent."""
    rw_file = repo_root / _REMOTE_WORKSPACES_FILE
    if not rw_file.exists():
        return {}
    with rw_file.open() as f:
        data = yaml.safe_load(f) or {}
    return data if isinstance(data, dict) else {}


def _resolve_workspace(name: str, repo_root: Path) -> Path:
    """Resolve a named workspace to a Path. Raises UsageError if not found."""
    workspaces = _load_remote_workspaces(repo_root)
    if name not in workspaces:
        defined = ", ".join(workspaces.keys()) if workspaces else "(none defined)"
        raise click.UsageError(
            f"Workspace '{name}' not found in {_REMOTE_WORKSPACES_FILE}. "
            f"Defined workspaces: {defined}"
        )
    entry = workspaces[name]
    if isinstance(entry, dict):
        raw_path = entry.get("path", "")
    else:
        raw_path = str(entry)
    resolved = Path(str(raw_path)).expanduser().resolve()
    if not resolved.exists():
        raise click.UsageError(
            f"Workspace '{name}' path does not exist: {resolved}\n"
            f"Check that the share is mounted."
        )
    return resolved


def _resolve_workspace_root(workspace: str, root: Path, repo_root: Path) -> Path:
    """Resolve ``-w workspace`` + optional ``ROOT`` subdir into a single path.

    When the user runs e.g. ``md-doc build -w acme products/nova``, the
    positional ``ROOT`` is interpreted as a path *relative to the workspace*
    rather than relative to the current directory.  This avoids forcing users
    to type out absolute paths or ``cd`` into the workspace just to operate
    on a sub-tree.

    Prints the standard "Workspace: ..." confirmation line so users see
    exactly where the operation is happening.

    Rejects subdirs that escape the workspace root (``..`` traversal etc.)
    and subdirs that don't exist.
    """
    workspace_root = _resolve_workspace(workspace, repo_root)

    # ``Path(".")`` is the Click default — user didn't provide a positional arg.
    if str(root) == ".":
        click.echo(
            f"{_bold('Workspace:')} {_info(workspace)}  →  " f"{_info(_short_path(workspace_root))}"
        )
        return workspace_root

    candidate = (workspace_root / root).resolve()
    workspace_root_resolved = workspace_root.resolve()

    # Block path traversal: a sub-arg like "../other-workspace" must not escape.
    try:
        candidate.relative_to(workspace_root_resolved)
    except ValueError as exc:
        raise click.UsageError(
            f"Subpath '{root}' escapes workspace '{workspace}': {candidate}"
        ) from exc

    if not candidate.exists():
        raise click.UsageError(
            f"Subpath '{root}' not found in workspace '{workspace}': {candidate}"
        )

    rel = candidate.relative_to(workspace_root_resolved)
    click.echo(
        f"{_bold('Workspace:')} {_info(workspace)}/{_info(str(rel))}  →  "
        f"{_info(_short_path(candidate))}"
    )
    return candidate


# ---------------------------------------------------------------------------
# CLI group
# ---------------------------------------------------------------------------


@click.group(cls=PluginGroup)
@click.version_option(package_name="md-doc-pipeline")
@click.option(
    "--log-level",
    type=click.Choice(["debug", "info", "warning", "error"], case_sensitive=False),
    default=None,
    help="Logging verbosity for md_doc (default: warning).",
)
@click.option("--debug", is_flag=True, default=False, help="Shortcut for --log-level debug.")
@click.option("--quiet", is_flag=True, default=False, help="Shortcut for --log-level error.")
def main(log_level: str | None, debug: bool, quiet: bool) -> None:
    """Markdown → PDF/DOCX/DOTX document pipeline with cascading config and sync.

    Global logging can be raised with ``--debug`` (surfaces sync-retry and
    config/theme warnings and per-document timing) or lowered with ``--quiet``.
    Place the flag before the subcommand: ``md-doc --debug build workspace/``.
    """
    import logging

    name = "debug" if debug else "error" if quiet else (log_level or "warning")
    level = getattr(logging, name.upper())
    pkg_logger = logging.getLogger("md_doc")
    # Put the logger back when the command finishes, so in-process callers
    # (CliRunner, the web editor) don't inherit a handler bound to this run's
    # stderr or a logger that no longer propagates to theirs.
    saved = pkg_logger.level, list(pkg_logger.handlers), pkg_logger.propagate

    def _restore_logger() -> None:
        pkg_logger.setLevel(saved[0])
        pkg_logger.handlers[:] = saved[1]
        pkg_logger.propagate = saved[2]

    click.get_current_context().call_on_close(_restore_logger)
    pkg_logger.setLevel(level)
    if not any(getattr(h, "_md_doc", False) for h in pkg_logger.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
        handler._md_doc = True  # type: ignore[attr-defined]
        pkg_logger.addHandler(handler)
    pkg_logger.propagate = False


# ---------------------------------------------------------------------------
# doctor
# ---------------------------------------------------------------------------

_WEASYPRINT_APT = (
    "libpango-1.0-0 libpangoft2-1.0-0 libpangocairo-1.0-0 "
    "libgdk-pixbuf2.0-0 libcairo2 libffi-dev shared-mime-info"
)


@main.command()
def doctor() -> None:
    """Check that the environment can build documents.

    Verifies the Python version, core dependencies, WeasyPrint's system
    libraries (via a tiny in-memory render), and reports which optional extras
    (S3, Azure, Mermaid-in-Word) are installed. Exits non-zero if a required
    check fails so it can gate CI.
    """
    import platform

    ok = True

    def _check(label: str, passed: bool, hint: str = "") -> None:
        nonlocal ok
        if passed:
            click.echo(f"  {_ok('✓')} {label}")
        else:
            ok = False
            click.echo(f"  {_err('✗')} {label}" + (f"\n      {_dim(hint)}" if hint else ""))

    click.echo(_bold("Environment"))
    py = sys.version_info
    _check(
        f"Python {py.major}.{py.minor}.{py.micro} (>= 3.11 required)",
        py >= (3, 11),
        f"md-doc needs Python 3.11+; this is {platform.python_version()}.",
    )

    click.echo("\n" + _bold("Core dependencies"))
    for module, pip_name in (
        ("weasyprint", "weasyprint"),
        ("markdown", "markdown"),
        ("docx", "python-docx"),
        ("pptx", "python-pptx"),
        ("jinja2", "jinja2"),
        ("yaml", "pyyaml"),
        ("click", "click"),
    ):
        try:
            __import__(module)
            _check(f"import {module}", True)
        except Exception as exc:  # noqa: BLE001
            _check(f"import {module}", False, f"pip install {pip_name}  ({exc})")

    click.echo("\n" + _bold("WeasyPrint system libraries"))
    try:
        import weasyprint

        weasyprint.HTML(string="<p>ok</p>").write_pdf()
        _check("render a test PDF", True)
    except Exception as exc:  # noqa: BLE001 — surfaces missing libpango/libcairo, etc.
        _check(
            "render a test PDF",
            False,
            f"{type(exc).__name__}: {exc}\n      "
            f"Install system libs — Debian/Ubuntu: sudo apt-get install {_WEASYPRINT_APT}\n      "
            "macOS: brew install pango gdk-pixbuf libffi  ·  "
            "docs: https://doc.courtbouillon.org/weasyprint/stable/first_steps.html",
        )

    click.echo("\n" + _bold("Optional extras") + _dim(" (not required)"))
    for module, label, note in (
        ("boto3", "S3 sync  [s3]", "install the [s3] extra (README › Installation)"),
        (
            "azure.storage.fileshare",
            "Azure sync  [azure]",
            "install the [azure] extra (README › Installation)",
        ),
        (
            "cairosvg",
            "Mermaid diagrams in Word  [mermaid]",
            "install the [mermaid] extra (README › Installation) — without it, diagrams fall back to code blocks in .docx/.dotx",
        ),
        (
            "vl_convert",
            "Vega-Lite charts  [charts]",
            "install the [charts] extra (README › Installation) — without it, chart blocks stay as code",
        ),
    ):
        try:
            __import__(module)
            click.echo(f"  {_ok('✓')} {label}")
        except Exception:  # noqa: BLE001
            click.echo(f"  {_dim('·')} {label} — {_dim(note)}")

    click.echo("\n" + _bold("Editor state") + _dim(" (history, trash, layout; not content)"))
    from . import editor_state

    state_path = editor_state.db_path()
    if state_path.exists():
        click.echo(f"  {_dim('·')} database {state_path}  ({_human_size(editor_state.db_size())})")
    else:
        click.echo(f"  {_dim('·')} database {state_path}  {_dim('(not created yet)')}")
    click.echo(f"  {_dim('·')} preview cache {editor_state.cache_dir()}")
    click.echo(f"  {_dim('·')} {_dim('shrink it with: md-doc editor-state prune')}")

    _doctor_plugins()

    click.echo("")
    if ok:
        click.echo(_ok("✓ All required checks passed."))
    else:
        click.echo(_err("✗ Some required checks failed — see hints above."), err=True)
        sys.exit(1)


def _human_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"  # pragma: no cover


# ---------------------------------------------------------------------------
# editor-state
# ---------------------------------------------------------------------------


@main.group("editor-state")
def editor_state_cmd() -> None:
    """Inspect, prune and migrate the web editor's state database.

    The browser editor keeps revision history, the trash, hidden shared-content
    matches and UI layout in one SQLite file per user (see ``md-doc doctor`` for
    where). Deleting it loses only that convenience data, never a document.
    """


@editor_state_cmd.command("info")
def editor_state_info() -> None:
    """Show the database location, size and what it holds per workspace."""
    from .editor_state import StateDB

    info = StateDB().info()
    click.echo(f"Database: {info['path']}")
    if not info["exists"]:
        click.echo(_dim("  (not created yet — the editor creates it on first use)"))
        return
    click.echo(
        f"Size: {_human_size(info['size'])}  ·  {info['revisions']} revisions, "
        f"{info['blobs']} stored versions ({_human_size(info['stored_bytes'])} compressed), "
        f"{info['trash']} in trash"
    )
    for ws in info["workspaces"]:
        click.echo(
            f"  {ws['path']}\n    {ws['revisions']} revisions of {ws['files']} files · "
            f"{ws['trash']} in trash · {ws['ignored']} hidden matches · {ws['ui_keys']} UI settings"
        )


@editor_state_cmd.command("prune")
@click.option(
    "--trash-days",
    type=click.IntRange(min=0),
    default=None,
    help="Purge trash older than this many days (default 30).",
)
@click.option(
    "--no-vacuum",
    is_flag=True,
    default=False,
    help="Skip VACUUM (rewriting the file to return free space to the disk).",
)
def editor_state_prune(trash_days: int | None, no_vacuum: bool) -> None:
    """Apply history retention, empty old trash and compact the database.

    Keeps every revision for 7 days, then one per day up to 30 days, then one per
    week; a file's newest revision is always kept. The editor does the same pruning
    once a day on its own; this command also runs VACUUM.
    """
    from .editor_state import TRASH_DAYS, StateDB, db_size

    db = StateDB()
    if not db.path.exists():
        click.echo(f"Nothing to prune: {db.path} does not exist.")
        return
    before = db_size(db.path)
    stats = db.prune(trash_days=TRASH_DAYS if trash_days is None else trash_days)
    if not no_vacuum:
        db.vacuum()
    click.echo(
        f"Removed {stats['revisions']} revisions, {stats['trash']} trash items and "
        f"{stats['blobs']} unused versions. "
        f"{_human_size(before)} → {_human_size(db_size(db.path))}."
    )


@editor_state_cmd.command("history")
@click.argument("file", type=click.Path(path_type=Path, dir_okay=False))
@click.option(
    "--revision",
    "revision",
    default=None,
    help="Print this revision (a hash, or a unique prefix of one) to stdout.",
)
def editor_state_history(file: Path, revision: str | None) -> None:
    """List the editor's saved revisions of FILE, or print one.

    For recovery without the editor: ``md-doc editor-state history doc.md
    --revision 3fa2 > recovered.md``.
    """
    import datetime

    from .editor_state import StateDB, legacy_history

    full = file.resolve()
    scope = _find_repo_root(full.parent)
    relative = full.relative_to(scope).as_posix()
    db = StateDB()
    items = db.revisions(scope, relative) if db.path.exists() else []
    known = {item["hash"] for item in items}
    items += [item for item in legacy_history(full) if item["hash"] not in known]
    if revision is None:
        if not items:
            click.echo(f"No saved revisions of {file}.")
        for item in sorted(items, key=lambda r: r["created_at"], reverse=True):
            when = datetime.datetime.fromtimestamp(item["created_at"]).strftime("%Y-%m-%d %H:%M")
            click.echo(f"{item['hash'][:12]}  {when}  {_human_size(item['size'])}")
        return
    matches = [item for item in items if item["hash"].startswith(revision.lower())]
    if len(matches) != 1:
        raise click.UsageError(
            f"{'No' if not matches else 'More than one'} revision of {file} matches {revision!r}."
        )
    content = (
        matches[0]["file"].read_bytes()
        if "file" in matches[0]
        else db.revision_content(scope, relative, matches[0]["hash"])
    )
    click.echo((content or b"").decode("utf-8", errors="replace"), nl=False)


@editor_state_cmd.command("migrate")
@click.argument("root", default=".", type=click.Path(path_type=Path, file_okay=False))
@click.option(
    "--delete-old",
    is_flag=True,
    default=False,
    help="After a verified import, delete the old .editor-* files (asks first).",
)
@click.option("--yes", is_flag=True, default=False, help="Do not ask before deleting.")
def editor_state_migrate(root: Path, delete_old: bool, yes: bool) -> None:
    """Import .editor-history/, .editor-trash/ and .editor-ignored-matches.json.

    Older editors kept these inside the workspace. The editor imports them on its
    own when it opens a workspace; this command does it for ROOT's project without
    starting the editor. Nothing is deleted unless you pass --delete-old and confirm,
    and only copies that were verified and have not changed since are deleted.
    """
    from .editor_state import StateDB

    scope = _find_repo_root(root.resolve())
    db = StateDB()
    report = db.import_legacy(scope)
    click.echo(f"Project: {scope}")
    if not report.sources:
        click.echo("No old editor state files found.")
        return
    click.echo(
        f"Imported {report.revisions} revisions, {report.trash} trash items and "
        f"{report.ignored} hidden matches into {db.path}."
    )
    for error in report.errors:
        click.echo(_warn(f"  ! {error}"))
    sources = db.legacy_sources(scope)
    for entry in sources:
        mark = _ok("✓ verified") if entry["deletable"] else _warn("✗ not verified")
        click.echo(f"  {mark}  {entry['source']}  ({entry['items']} items)")
    deletable = [e for e in sources if e["deletable"]]
    if not delete_old:
        if deletable:
            click.echo(_dim("Run again with --delete-old to remove the verified copies."))
        return
    if not deletable:
        click.echo("Nothing can be deleted safely.")
        return
    if not yes and not click.confirm(f"Delete {len(deletable)} old editor state location(s)?"):
        click.echo("Kept the old files.")
        return
    for source in db.delete_legacy(scope):
        click.echo(f"  deleted {source}")


def _doctor_plugins() -> None:
    """List loaded, failed, disabled and known-but-missing plugins (never fails doctor).

    Each plugin's doctor hook adds lines under its entry; a section the hook opens
    is printed after the list.
    """
    from .plugins import API_VERSION, DISABLE_ENV, INSTALL_HINTS, DoctorReport, registry
    from .plugins.cli import refused_commands

    marks = {"ok": _ok("✓"), "warn": _warn("!"), "info": _dim("·")}
    reg = registry()
    hooks = dict(reg.doctor_hooks)
    sections: list[str] = []
    click.echo("\n" + _bold("Plugins") + _dim(f" (md-doc plugin API {API_VERSION})"))
    for name, plugin in sorted(reg.plugins.items()):
        origin = "built in" if reg.is_builtin(name) else f"v{plugin.version or '?'}"
        parts = [
            ", ".join(f"```{lang}" for lang in sorted(plugin.fences)),
            ", ".join(key.name for key in plugin.config_keys),
            ", ".join(f"md-doc {cmd}" for cmd in sorted(plugin.commands)),
            ", ".join(option.flag for option in plugin.build_options),
            ", ".join(f"{fn}()" for fn in sorted(plugin.jinja_globals)),
            ", ".join(f"<!-- {d}: -->" for d in sorted(plugin.directives)),
            ", ".join(f"hook {h}" for h in sorted(plugin.build_hooks)),
            "editor" if plugin.editor is not None else "",
        ]
        detail = "; ".join(part for part in parts if part)
        click.echo(
            f"  {_ok('✓')} {name}  {_dim(origin)}" + (f" — {_dim(detail)}" if detail else "")
        )
        hook = hooks.get(name)
        if hook is None:
            continue
        below: list[str] = []  # lines from the first section on, printed after the list

        def emit(kind: str, text: str, note: str, _below: list[str] = below) -> None:
            mark = marks.get(kind, marks["info"])
            if kind == "section":
                _below.append("\n" + _bold(text) + (_dim(f" ({note})") if note else ""))
            elif _below:
                _below.append(f"  {mark} {text}")
            else:
                click.echo(f"      {mark} {text}")

        try:
            hook(DoctorReport(emit))
        except Exception as exc:  # noqa: BLE001 — a plugin's check never fails doctor
            click.echo(f"      {_warn('!')} doctor check failed: {type(exc).__name__}: {exc}")
        sections.extend(below)
    for plugin_name, command in refused_commands(main.commands):
        click.echo(
            f"  {_warn('!')} {plugin_name} — {_dim(f'command {command!r} refused: md-doc has one')}"
        )
    for name, reason in sorted(reg.failed.items()):
        click.echo(f"  {_err('✗')} {name} — {reason}")
    for name in sorted(reg.disabled):
        click.echo(f"  {_dim('·')} {name} — {_dim(f'disabled by {DISABLE_ENV}')}")
    for name, hint in sorted(INSTALL_HINTS.items()):
        if name not in reg.plugins and name not in reg.failed and name not in reg.disabled:
            click.echo(f"  {_dim('·')} {name} — {_dim(f'not installed ({hint})')}")
    for line in sections:
        click.echo(line)


# ---------------------------------------------------------------------------
# plugins, setup (md_doc/plugins/manage_cli.py)
# ---------------------------------------------------------------------------

from .plugins.manage_cli import plugins_cmd, setup_cmd  # noqa: E402

main.add_command(plugins_cmd)
main.add_command(setup_cmd)


# ---------------------------------------------------------------------------
# build
# ---------------------------------------------------------------------------


@main.command(cls=PluginOptionsCommand)
@click.argument("root", default=".", type=click.Path(path_type=Path))
@click.option(
    "--output",
    "-o",
    default=None,
    type=click.Path(file_okay=False, path_type=Path),
    help="Output directory (mirrors source tree). Defaults to writing alongside source files.",
)
@click.option(
    "--workspace",
    "-w",
    default=None,
    type=str,
    help="Named workspace from workspace/remote-workspaces.yml. Overrides ROOT.",
)
@click.option(
    "--format",
    "-f",
    "fmt",
    default="all",
    type=click.Choice(["pdf", "docx", "dotx", "pptx", "all"], case_sensitive=False),
    help="Output format(s). Overrides per-document 'outputs' config when set explicitly.",
)
@click.option(
    "--theme",
    "-t",
    default=None,
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help="Path to a _pdf-theme.css file. Overrides the normal theme cascade for this build.",
)
@click.option("--strict", is_flag=True, default=False, help="Fail on undefined Jinja2 variables.")
@click.option(
    "--no-lint",
    is_flag=True,
    default=False,
    help=(
        "Skip the pre-flight lint check that runs before build (same as --skip lint). "
        "Lint errors normally abort the build with a clear list of issues; "
        "use this flag to build anyway (e.g. while iterating)."
    ),
)
@click.option(
    "--skip",
    "skip_stages",
    multiple=True,
    metavar="STAGE",
    type=click.Choice(list(stages.STAGES), case_sensitive=False),
    help=(
        "Turn a build stage off for this run (repeatable). Only "
        + " and ".join(sorted(stages.SKIPPABLE))
        + " can be skipped; the other stages are needed for the output. "
        "Adds to the build_stages config key."
    ),
)
@click.option(
    "--stages",
    "show_stages",
    is_flag=True,
    default=False,
    help="Print each document's build stages: status, time, plugin and warnings.",
)
@click.option(
    "--dry-run", is_flag=True, default=False, help="Print what would be built without building."
)
@click.option(
    "--force",
    is_flag=True,
    default=False,
    help=(
        "Rebuild every document even if its output is newer than the source, "
        "config, theme and templates. By default up-to-date outputs are skipped."
    ),
)
@click.option(
    "--review",
    default=None,
    type=click.Choice(["accept", "reject", "show", "simple", "hybrid"], case_sensitive=False),
    help=(
        "What to do with CriticMarkup review marks ({++add++}, {--delete--}, {~~old~>new~~}, "
        "{==highlight==}{>>comment<<}): accept or reject every change, show them (PDF "
        "colours, Word tracked changes and comments), simple (final text with change bars, "
        "highlights and comments), or hybrid (final text with a light highlight and bars, "
        "the changes and comments written out in a margin column). "
        "Overrides 'review_markup' and 'review_exports' for this build. Default: accept."
    ),
)
@click.option(
    "--jobs",
    "-j",
    default=1,
    type=click.IntRange(min=1),
    help="Build this many documents in parallel (process pool). Default: 1 (sequential).",
)
@click.option(
    "--allow-command-hooks",
    is_flag=True,
    default=False,
    help=(
        "Run the command hooks in build_hooks for this run, even in a workspace you "
        "have not trusted in ~/.config/md-doc/hooks.yml. Without it, command hooks "
        "in an untrusted workspace are skipped with a warning."
    ),
)
@click.option(
    "--verbose", "-v", is_flag=True, default=False, help="Print full tracebacks on errors."
)
def build(
    root: Path,
    output: Path | None,
    workspace: str | None,
    fmt: str,
    theme: Path | None,
    strict: bool,
    no_lint: bool,
    skip_stages: tuple[str, ...],
    show_stages: bool,
    dry_run: bool,
    force: bool,
    review: str | None,
    jobs: int,
    allow_command_hooks: bool,
    verbose: bool,
) -> None:
    """Build all Markdown documents under ROOT to PDF and/or DOCX.

    ROOT defaults to the current directory. Use --workspace / -w to build a
    named remote workspace defined in workspace/remote-workspaces.yml instead.

    \b
    Examples:
      md-doc build
      md-doc build products/ --output build/
      md-doc build products/ --format pdf
      md-doc build --workspace acme
      md-doc build -w acme --format dotx
      md-doc build report.md --stages --skip diagrams
    """
    try:
        skip = stages.check_skips([*skip_stages, *(["lint"] if no_lint else [])])
    except stages.StageError as exc:
        raise click.UsageError(str(exc)) from exc
    repo_root = _find_repo_root(Path.cwd())
    # Plugin build options (e.g. --ai-refresh); one may also force a rebuild.
    plugin_values = option_values()
    if forces_rebuild(plugin_values):
        force = True

    if workspace is not None:
        root = _resolve_workspace_root(workspace, root, repo_root)
    else:
        root = root.resolve()
        if not root.exists():
            raise click.UsageError(f"Path does not exist: {root}")

    if output is not None:
        output = output.resolve()

    # Accept a single .md file as ROOT — build only that file
    single_file: Path | None = None
    if root.is_file():
        if root.suffix != ".md":
            raise click.UsageError(f"Not a Markdown file: {root}")
        single_file = root
        root = root.parent

    docs = [single_file] if single_file else _discover_markdown(root)
    if not docs:
        click.echo(
            _dim(f"No Markdown documents found under {_short_path(root, verbose=verbose)}"),
            err=True,
        )
        sys.exit(0)

    click.echo(
        f"{_bold(f'Found {len(docs)} document(s)')} under "
        f"{_info(_short_path(root, verbose=verbose))}"
    )

    # Walk *up* from the build target to find the actual git repo root.  The
    # config / theme / template cascade walks UP from each doc to this root,
    # so building a sub-tree (e.g. ``md-doc build workspace/acme/``) still
    # picks up _meta.yml files defined higher up the directory tree.
    cascade_root = _find_repo_root(root)

    # Pre-flight lint — abort on errors so users see all issues in one pass
    # rather than having the build halt-and-resume on the first broken doc.
    # Warnings are printed but don't abort.  Scope the lint to what we're
    # actually building: a single-file build lints only that file, so an
    # unrelated sibling's lint error can't block the file you asked for.
    with stages.run(skip=skip) as lint_run:
        _preflight_lint(root, single_file, docs, cascade_root, skip)
    if show_stages:
        _print_stage_rows(stages.summarize(lint_run.events), indent="  ")

    errors: list[str] = []
    skipped = 0

    # Dry-run: just list what would be built (per-document config/formats).
    if dry_run:
        for doc_path in docs:
            config = _render_config_strings(load_config(doc_path, repo_root=cascade_root))
            formats = get_output_formats(config) if fmt == "all" else [fmt]
            click.echo(f"  {_info(_rel(doc_path, root))}  →  {_bold(', '.join(formats))}")
        click.echo(_dim("Dry run — nothing built."))
        return

    def _build_one(d: Path) -> dict[str, Any]:
        # _build_document must be called by reference (module-level, picklable)
        # in the pool path; keyword args below are all picklable.
        return _build_document(
            d,
            root=root,
            cascade_root=cascade_root,
            output=output,
            theme=theme,
            fmt=fmt,
            strict=strict,
            force=force,
            verbose=verbose,
            review=review.lower() if review else None,
            skip=skip,
            plugin_options=plugin_values,
            allow_command_hooks=allow_command_hooks,
        )

    built_total = 0

    def _tally(res: dict[str, Any]) -> None:
        nonlocal skipped, built_total
        skipped += res["skipped"]
        built_total += res["built"]
        if res["errored"]:
            errors.append(res["rel"])

    started = time.perf_counter()

    # One image cache for the whole run: logos shared by many documents are
    # decoded once per process. Only here, where files cannot change mid-run.
    _set_image_cache(True)
    try:
        if jobs > 1 and len(docs) > 1:
            from concurrent.futures import ProcessPoolExecutor

            logger.info("building %d document(s) with %d workers", len(docs), jobs)
            with ProcessPoolExecutor(
                max_workers=jobs, initializer=_set_image_cache, initargs=(True,)
            ) as pool:
                futures = [
                    pool.submit(
                        _build_document,
                        d,
                        root=root,
                        cascade_root=cascade_root,
                        output=output,
                        theme=theme,
                        fmt=fmt,
                        strict=strict,
                        force=force,
                        verbose=verbose,
                        review=review.lower() if review else None,
                        skip=skip,
                        plugin_options=plugin_values,
                        allow_command_hooks=allow_command_hooks,
                    )
                    for d in docs
                ]
                for fut in futures:  # submission order → deterministic output
                    res = fut.result()
                    _log_stage_timing(res)
                    _print_doc_result(res, show_stages=show_stages)
                    _tally(res)
        else:
            logger.info("building %d document(s) sequentially", len(docs))
            for doc_path in docs:
                res = _build_one(doc_path)
                _log_stage_timing(res)
                _print_doc_result(res, show_stages=show_stages)
                _tally(res)
    finally:
        _set_image_cache(False)

    elapsed = time.perf_counter() - started

    if errors:
        click.echo("\n" + _err(f"{len(errors)} error(s)") + " — check output above.", err=True)
        sys.exit(1)

    if not dry_run:
        parts = [f"{built_total} built"]
        if skipped:
            parts.append(f"{skipped} up to date")
        summary = ", ".join(parts) + f", {elapsed:.1f}s"
        click.echo(_ok("✓ Build complete.") + _dim(f" ({summary})"))


# ---------------------------------------------------------------------------
# workspaces
# ---------------------------------------------------------------------------


@main.command("workspaces")
def workspaces_cmd() -> None:
    """List remote workspaces defined in workspace/remote-workspaces.yml.

    \b
    Example:
      md-doc workspaces
    """
    repo_root = _find_repo_root(Path.cwd())
    data = _load_remote_workspaces(repo_root)
    rw_file = repo_root / _REMOTE_WORKSPACES_FILE

    if not data:
        click.echo(_dim(f"No remote workspaces defined in {rw_file}"))
        click.echo(_dim("Create workspace/remote-workspaces.yml to define named remote paths."))
        return

    click.echo(_bold(f"Remote workspaces ({rw_file}):") + "\n")
    for name, entry in data.items():
        if isinstance(entry, dict):
            path = entry.get("path", "")
            description = entry.get("description", "")
        else:
            path = str(entry)
            description = ""
        resolved = Path(str(path)).expanduser().resolve()
        if resolved.exists():
            status = _ok("✓")
        else:
            status = _err("✗") + _dim(" (not mounted)")
        desc_str = f"  {_dim(description)}" if description else ""
        click.echo(f"  {_bold(f'{name:<20}')} {status}  {_info(str(resolved))}{desc_str}")

    click.echo("\n" + _dim("Usage: md-doc build --workspace <name>"))


# ---------------------------------------------------------------------------
# export
# ---------------------------------------------------------------------------


@main.command(cls=PluginOptionsCommand)
@click.argument(
    "source", default=".", type=click.Path(file_okay=False, path_type=Path), required=False
)
@click.option(
    "--workspace",
    "-w",
    default=None,
    type=str,
    help="Named workspace from workspace/remote-workspaces.yml. Overrides SOURCE.",
)
@click.option(
    "--output",
    "-o",
    default=None,
    type=click.Path(file_okay=False, path_type=Path),
    help="Destination directory for built outputs. Defaults to SOURCE/Exports/.",
)
@click.option(
    "--format",
    "-f",
    "fmt",
    default="all",
    type=click.Choice(["pdf", "docx", "dotx", "pptx", "all"], case_sensitive=False),
    help="Output format(s). Defaults to per-document 'export_format' or 'pdf'.",
)
@click.option(
    "--tag", "-t", "tags", multiple=True, help="Only export notes with this tag. Repeatable."
)
@click.option(
    "--no-symlinks", is_flag=True, default=False, help="Copy files instead of symlinking."
)
@click.option(
    "--dry-run", is_flag=True, default=False, help="Show what would be exported without building."
)
@click.option(
    "--verbose", "-v", is_flag=True, default=False, help="Print full tracebacks on errors."
)
def export(
    source: Path | None,
    workspace: str | None,
    output: Path | None,
    fmt: str,
    tags: tuple[str, ...],
    no_symlinks: bool,
    dry_run: bool,
    verbose: bool,
) -> None:
    """Scan SOURCE for Markdown files with ``export: true`` and build them.

    Searches SOURCE recursively for any .md file with ``export: true`` in
    its YAML frontmatter. Notes with ``draft: true`` are skipped. Use --tag
    to filter by tags. Use --workspace / -w to target a named remote workspace.

    Matching files are staged into an internal workspace, built to the
    requested format(s), and outputs are copied to the destination.

    \b
    Examples:
      md-doc export /mnt/NAS/Obsidian/MyVault
      md-doc export -w acme
      md-doc export -w acme --output /mnt/NAS/Exports
      md-doc export /mnt/NAS/Obsidian/MyVault --tag cheatsheet
      md-doc export . --format pdf --dry-run
    """
    from .exporter import find_exportable, stage_files

    repo_root = _find_repo_root(Path.cwd())

    if workspace is not None:
        # When -w is given, treat the (default-or-given) source positional as
        # a sub-path within the workspace.
        source = _resolve_workspace_root(
            workspace, source if source is not None else Path("."), repo_root
        )
    elif source is not None:
        source = source.resolve()
        if not source.exists():
            raise click.UsageError(f"Path does not exist: {source}")
    else:
        source = Path.cwd()

    source = source.resolve()

    # Resolve destination: CLI -o > _meta.yml export_folder (walks up from source) > source/Exports/
    if output is not None:
        dest = output.resolve()
    else:
        import yaml as _yaml

        cfg_folder = None
        # Walk up from source looking for export_folder in any _meta.yml
        for candidate in [source, *source.parents]:
            _meta_file = candidate / "_meta.yml"
            if _meta_file.is_file():
                _meta = _yaml.safe_load(_meta_file.read_text())
                if isinstance(_meta, dict) and _meta.get("export_folder"):
                    cfg_folder = _meta["export_folder"]
                    break
        if cfg_folder:
            cfg_path = Path(str(cfg_folder)).expanduser()
            dest = (
                (source / cfg_path).resolve() if not cfg_path.is_absolute() else cfg_path.resolve()
            )
        else:
            dest = (source / "Exports").resolve()

    click.echo(f"{_bold('Exporting to:')} {_info(str(dest))}")

    # Scan for exportable notes
    tag_list = list(tags) if tags else None
    exportable = find_exportable(source, tags=tag_list, repo_root=repo_root)
    if not exportable:
        click.echo(_dim(f"No Markdown files with 'export: true' found under {source}"))
        sys.exit(0)

    click.echo(_bold(f"Found {len(exportable)} exportable note(s):"))
    for f, fm in exportable:
        try:
            rel = f.relative_to(source)
        except ValueError:
            rel = f
        export_path = fm.get("export_path")
        suffix = f"  → {_info(str(export_path))}/" if export_path else ""
        click.echo(f"  {_info(str(rel))}{suffix}")

    if dry_run:
        click.echo("\n" + _dim(f"Would export to: {dest}"))
        return

    # Stage into a unique per-invocation directory so concurrent exports (e.g. a
    # local run overlapping a CI job) can't clobber each other's staging area.
    import shutil
    import tempfile

    staging_dir = Path(tempfile.mkdtemp(prefix="md-doc-export-"))
    try:
        staged = stage_files(
            exportable, staging_dir, use_symlinks=not no_symlinks, source_dir=source
        )
        _run_export_build(staged, staging_dir, source, dest, fmt, verbose, option_values())
    finally:
        shutil.rmtree(staging_dir, ignore_errors=True)
    return


def _run_export_build(
    staged: list,
    staging_dir: Path,
    source: Path,
    dest: Path,
    fmt: str,
    verbose: bool,
    plugin_options: Mapping[str, Any] | None = None,
) -> None:
    from .exporter import collect_outputs

    click.echo("\n" + _dim(f"Staged {len(staged)} file(s) for build."))

    # Build using the same logic as the build command. Track each produced
    # output alongside its original source note and frontmatter so outputs are
    # placed correctly even when output_filename renames them.
    built_outputs: list[tuple[Path, Path | None, dict]] = []
    errors: list[str] = []
    for doc_path, orig_path, fm in staged:
        config = _render_config_strings(load_config(orig_path, repo_root=source))

        # Determine formats: CLI flag > frontmatter export_format > outputs > pdf
        if fmt == "all":
            export_fmt = fm.get("export_format") or config.get("export_format")
            if export_fmt:
                formats = [export_fmt] if isinstance(export_fmt, str) else export_fmt
            else:
                formats = get_output_formats(config)
        else:
            formats = [fmt]

        click.echo(f"  {_info(doc_path.name)}  →  {_bold(', '.join(formats))}")

        try:
            rendered_md = render(
                orig_path,
                repo_root=source,
                strict=False,
                mode="build",
                options=plugin_options,
            )
        except Exception as exc:
            click.echo(f"    {_err('ERROR')} render failed: {type(exc).__name__}: {exc}", err=True)
            if verbose:
                import traceback

                traceback.print_exc()
            errors.append(str(doc_path))
            continue

        for format_name in formats:
            if format_name == "pdf" and config.get("pdf_forms"):
                ext = "-form.pdf"
            else:
                ext = f".{format_name}"
            out_path = staging_dir / ".outputs" / doc_path.stem / (doc_path.stem + ext)
            try:
                out_path = _apply_filename_override(out_path, config, format_name)
            except Exception as exc:
                click.echo(
                    f"    {_err('ERROR')} bad output_filename: {type(exc).__name__}: {exc}",
                    err=True,
                )
                errors.append(str(doc_path))
                continue
            out_path.parent.mkdir(parents=True, exist_ok=True)

            try:
                if format_name == "pdf":
                    from .builders.pdf import build as build_pdf

                    build_pdf(rendered_md, config, out_path, doc_path=orig_path, repo_root=source)
                elif format_name == "docx":
                    from .builders.docx import build as build_docx

                    build_docx(rendered_md, config, out_path, doc_path=orig_path, repo_root=source)
                elif format_name == "dotx":
                    from .builders.dotx import build as build_dotx

                    build_dotx(rendered_md, config, out_path, doc_path=orig_path, repo_root=source)
                else:
                    click.echo(
                        f"    {_warn('WARN')} unknown format '{format_name}' — skipped",
                        err=True,
                    )
                    continue
                built_outputs.append((out_path, orig_path, fm))
                click.echo(f"    {_ok('✓')} built {_info(out_path.name)}")
            except ImportError as exc:
                click.echo(
                    f"    {_err('ERROR')} builder not available for '{format_name}': {exc}",
                    err=True,
                )
                errors.append(str(doc_path))
            except Exception as exc:
                click.echo(
                    f"    {_err('ERROR')} build failed ({format_name}): "
                    f"{type(exc).__name__}: {exc}",
                    err=True,
                )
                if verbose:
                    import traceback

                    traceback.print_exc()
                errors.append(str(doc_path))

    # Collect outputs to destination, preserving folder structure
    copied = collect_outputs(built_outputs, dest, source)
    click.echo("\n" + _ok(f"✓ {len(copied)} output(s) exported to ") + _info(str(dest)))
    for p in copied:
        try:
            click.echo(f"  {_info(str(p.relative_to(dest)))}")
        except ValueError:
            click.echo(f"  {_info(str(p))}")

    if errors:
        click.echo(_err(f"{len(errors)} error(s)") + " — check output above.", err=True)
        sys.exit(1)

    click.echo(_ok("✓ Export complete."))


# ---------------------------------------------------------------------------
# lint
# ---------------------------------------------------------------------------


@main.command()
@click.argument("root", default=".", type=click.Path(path_type=Path))
@click.option(
    "--workspace",
    "-w",
    default=None,
    help="Lint a named remote workspace defined in workspace/remote-workspaces.yml.",
)
@click.option(
    "--render",
    is_flag=True,
    default=False,
    help=(
        "Also dry-run a strict Jinja2 render of every doc (body + frontmatter "
        "values) so any missing variable surfaces as an error, not silently as "
        "an empty string."
    ),
)
@click.option(
    "--fix",
    is_flag=True,
    default=False,
    help="Auto-fix repairable issues in-place (currently: CRLF → LF line endings).",
)
def lint(root: Path, workspace: str | None, render: bool, fix: bool) -> None:
    """Lint all Markdown documents under ROOT for build errors.

    Checks:
      - Frontmatter YAML is valid
      - outputs: values are recognised formats
      - Jinja2 syntax is valid
      - {{ variables }} in the body exist in the config cascade (warning)
      - {{ variables }} in frontmatter string values exist in the config cascade (warning)
      - {% include %} targets resolve (error)
      - [[fields]] exist in _merge_fields.yml cascade (warning, if schema present)

    With --render, additionally runs a full strict render of every document.
    This catches variables used in conditionals, loops, or filters that escape
    the static AST scan. Any UndefinedError is reported as an error.

    Use -w / --workspace to lint a named remote workspace defined in
    workspace/remote-workspaces.yml.

    Exits non-zero if any errors are found. Warnings are displayed but
    do not affect the exit code.

    \b
    Examples:
      md-doc lint
      md-doc lint workspace/acme/
      md-doc lint -w acme
      md-doc lint --render workspace/   # full dry-run of every doc
    """
    from jinja2 import UndefinedError

    from .linter import LintIssue, lint_directory
    from .renderer import render as _render_doc

    if workspace is not None:
        repo_root = _find_repo_root(Path.cwd())
        root = _resolve_workspace_root(workspace, root, repo_root)
    else:
        root = Path(root).resolve()
        if not root.exists():
            raise click.UsageError(f"Path does not exist: {root}")

    # Walk *up* from the lint target to find the actual repo root so the
    # config / merge-fields cascade picks up _meta.yml files defined above
    # the user's chosen subdirectory.
    cascade_root = _find_repo_root(root)

    # Accept a single .md file as ROOT — lint only that file
    if root.is_file():
        if root.suffix != ".md":
            raise click.UsageError(f"Not a Markdown file: {root}")
        from .linter import lint_file as _lint_file, lint_template_file as _lint_tmpl_file

        single_file = root
        root = root.parent  # needed so _discover_markdown checks below work
        is_template = any(part in {"templates", "themes"} for part in single_file.parts)
        file_issues = (
            _lint_tmpl_file(single_file, repo_root=cascade_root)
            if is_template
            else _lint_file(single_file, repo_root=cascade_root)
        )
        results = {single_file: file_issues} if file_issues else {}
    else:
        results = lint_directory(root, repo_root=cascade_root)

    # --fix: rewrite CRLF files to LF before reporting
    if fix:
        fixed: list[Path] = []
        # Fix documents that the linter flagged
        for path, issues in results.items():
            if any("CRLF" in issue.message or "^Z" in issue.message for issue in issues):
                # Files flagged for line-ending problems may contain non-UTF-8
                # bytes; tolerate them so one bad file doesn't abort the run.
                try:
                    text = path.read_text(encoding="utf-8", errors="replace")
                except OSError as exc:
                    click.echo(_err("ERROR") + f"  could not read {path}: {exc}", err=True)
                    continue
                text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x1a", "")
                path.write_text(text, encoding="utf-8")
                fixed.append(path)
        if fixed:
            for p in fixed:
                click.echo(_ok("fixed") + f"  {p.relative_to(root)}  (CRLF → LF)")
            # Re-lint so the CRLF warnings are cleared from the report
            results = lint_directory(root, repo_root=cascade_root)

    error_count = 0
    warning_count = 0

    # --render: do a strict render of every doc and capture undefined-variable
    # errors that the static AST scan can't see (vars hidden behind filters,
    # conditionals, loops, etc.).
    if render:
        for doc_path in _discover_markdown(root):
            try:
                _render_doc(doc_path, repo_root=cascade_root, strict=True, mode="lint")
            except UndefinedError as exc:
                results.setdefault(doc_path, []).append(
                    LintIssue(
                        path=doc_path,
                        message=f"Strict render: {exc}",
                        severity="error",
                    )
                )
            except Exception as exc:  # noqa: BLE001
                # Other render errors (template syntax, missing include, etc.)
                # are also surfaced so users see the full picture in one pass.
                results.setdefault(doc_path, []).append(
                    LintIssue(
                        path=doc_path,
                        message=f"Strict render failed: {exc}",
                        severity="error",
                    )
                )

    if not results:
        if list(_discover_markdown(root)):
            click.echo(_ok("✓ All documents OK."))
        else:
            click.echo(_dim("No documents found."))
        return

    for doc_path, issues in sorted(results.items()):
        try:
            rel = doc_path.relative_to(root)
        except ValueError:
            rel = doc_path
        for issue in issues:
            if issue.severity == "error":
                marker = _err("ERROR")
                error_count += 1
            else:
                marker = _warn("warn ")
                warning_count += 1
            click.echo(f"  {marker}  {_info(str(rel))}: {issue.message}")

    parts = []
    if error_count:
        parts.append(_err(f"{error_count} error(s)"))
    if warning_count:
        parts.append(_warn(f"{warning_count} warning(s)"))
    if not parts:
        parts.append(_ok("clean"))
    click.echo("\n" + ", ".join(parts))

    if error_count:
        sys.exit(1)


# ---------------------------------------------------------------------------
# register
# ---------------------------------------------------------------------------


@main.command()
@click.argument("root", default=".", type=click.Path(file_okay=False, path_type=Path))
@click.option(
    "--workspace",
    "-w",
    default=None,
    help="Register a named remote workspace defined in workspace/remote-workspaces.yml.",
)
@click.option(
    "--output",
    "-o",
    default=None,
    type=click.Path(path_type=Path),
    help="Output path for register.json (default: ROOT/register.json).",
)
@click.option(
    "--md/--no-md",
    "write_md",
    default=True,
    show_default=True,
    help="Also write a Markdown register alongside the JSON.",
)
def register(root: Path, workspace: str | None, output: Path | None, write_md: bool) -> None:
    """Generate a document register (register.json + register.md) for ROOT.

    Scans ROOT for built documents and config metadata, then writes a
    machine-readable register.

    \b
    Examples:
      md-doc register
      md-doc register products/
      md-doc register -w acme
      md-doc register products/ --output products/register.json
    """
    if workspace is not None:
        repo_root = _find_repo_root(Path.cwd())
        root = _resolve_workspace_root(workspace, root, repo_root)
    else:
        root = root.resolve()
        if not root.exists():
            raise click.UsageError(f"Path does not exist: {root}")
    json_path = (output or root / "register.json").resolve()

    try:
        from .register import generate  # type: ignore[import]
    except ImportError as exc:
        click.echo(_err("ERROR") + f" register module not available: {exc}", err=True)
        sys.exit(1)

    click.echo(f"{_dim('Scanning')} {_info(str(root))} …")
    try:
        generate(root, json_path=json_path, write_md=write_md)
    except Exception as exc:
        click.echo(f"{_err('ERROR')} {exc}", err=True)
        sys.exit(1)

    click.echo(_ok("✓") + f" Register written to {_info(str(json_path))}")
    if write_md:
        click.echo(
            _ok("✓") + f" Markdown register written to {_info(str(json_path.with_suffix('.md')))}"
        )


# ---------------------------------------------------------------------------
# fields
# ---------------------------------------------------------------------------


@main.command()
@click.argument(
    "directory", default=".", type=click.Path(exists=True, file_okay=False, path_type=Path)
)
@click.option(
    "--workspace",
    "-w",
    default=None,
    help="List fields for a named remote workspace from workspace/remote-workspaces.yml.",
)
def fields(directory: Path, workspace: str | None) -> None:
    """List available [[merge fields]] at DIRECTORY level.

    Shows all fields from the _merge_fields.yml cascade at this location,
    grouped by the file they come from (shallowest to deepest).

    \b
    Examples:
      md-doc fields
      md-doc fields workspace/acme/
      md-doc fields workspace/acme/clients/stormfront/
      md-doc fields -w acme
    """
    from .config import _find_repo_root as _local_find_repo_root
    from .config import _load_yaml_file

    if workspace is not None:
        repo_root_outer = _find_repo_root(Path.cwd())
        directory = _resolve_workspace_root(workspace, directory, repo_root_outer)
    else:
        directory = Path(directory).resolve()
    repo_root = _local_find_repo_root(directory)

    try:
        rel = directory.relative_to(repo_root)
        parts = [repo_root] + [
            repo_root / Path(*rel.parts[:i]) for i in range(1, len(rel.parts) + 1)
        ]
    except ValueError:
        parts = [directory]

    found_any = False
    for level_dir in parts:
        field_file = level_dir / "_merge_fields.yml"
        layer = _load_yaml_file(field_file)
        if not layer:
            continue
        found_any = True
        try:
            label = field_file.relative_to(repo_root)
        except ValueError:
            label = field_file
        click.echo("\n" + _bold(str(label)))
        click.echo(_dim("-" * len(str(label))))
        for name, description in layer.items():
            click.echo(f"  {_info(f'[[{name}]]')}  —  {description}")

    if not found_any:
        click.echo(_dim("No merge fields defined at this level or above."))
        click.echo(_dim("Create a _merge_fields.yml file to define available [[fields]]."))


# ---------------------------------------------------------------------------
# refactor
# ---------------------------------------------------------------------------


@main.command()
@click.argument(
    "directory", default=".", type=click.Path(exists=True, file_okay=False, path_type=Path)
)
@click.option(
    "--workspace",
    "-w",
    default=None,
    help="Scan a named remote workspace from workspace/remote-workspaces.yml.",
)
@click.option(
    "--within",
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    default=None,
    help="Compare with every document under this folder (default: the project root).",
)
@click.option(
    "--min-docs",
    default=2,
    show_default=True,
    help="Only report text found in this many documents.",
)
@click.option(
    "--min-chars", default=80, show_default=True, help="Ignore shared text shorter than this."
)
@click.option(
    "--similarity",
    type=click.FloatRange(0.5, 1.0),
    default=0.9,
    show_default=True,
    help="Lowest score for near-duplicates; 1 matches identical text only.",
)
@click.option(
    "--heading-levels",
    is_flag=True,
    help="Match headings of any level (such matches are reported, never applied).",
)
@click.option(
    "--no-frontmatter",
    is_flag=True,
    help="Don't suggest frontmatter keys for a folder's _meta.yml.",
)
@click.option(
    "--templates-dir",
    type=click.Path(file_okay=False, path_type=Path),
    default=None,
    help="Write fragments here instead of a templates/ folder next to the shared documents.",
)
@click.option(
    "--match",
    "only",
    multiple=True,
    metavar="ID",
    help="Only this match (its id in brackets); repeat for several.",
)
@click.option(
    "--name",
    "names",
    multiple=True,
    metavar="ID=NAME",
    help="Name the new template of a match; repeat for several.",
)
@click.option(
    "--preview",
    is_flag=True,
    help="Show each template and a diff of every file that would change.",
)
@click.option(
    "--apply",
    "apply_changes",
    is_flag=True,
    help="Write the templates and replace the repeated text with {% include %} lines.",
)
@click.option(
    "--undo",
    "undo_id",
    default=None,
    metavar="ID",
    help="Undo a refactor: the id --apply printed, or 'last'.",
)
@click.option(
    "--force", is_flag=True, help="With --undo: also restore files changed since the refactor."
)
@click.option(
    "--inline",
    "inline_doc",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    default=None,
    help="Replace an include in this document with the template's text.",
)
@click.option(
    "--fragment",
    default=None,
    metavar="NAME",
    help="With --inline: the template to inline, when the document includes several.",
)
def refactor(
    directory: Path,
    workspace: str | None,
    within: Path | None,
    min_docs: int,
    min_chars: int,
    similarity: float,
    heading_levels: bool,
    no_frontmatter: bool,
    templates_dir: Path | None,
    only: tuple[str, ...],
    names: tuple[str, ...],
    preview: bool,
    apply_changes: bool,
    undo_id: str | None,
    force: bool,
    inline_doc: Path | None,
    fragment: str | None,
) -> None:
    """Find text repeated across documents and move it to a template.

    Reports text repeated in several documents under DIRECTORY (whole sections,
    list items, table rows, sentences, near-duplicates that differ in a name or
    an amount), text that duplicates an existing template, and frontmatter keys a
    folder's documents share. Each match has an id in brackets. Without --apply
    nothing is changed; --preview shows the diffs. With --apply each match is
    saved as a template and replaced by an {% include %} (frontmatter keys move
    to _meta.yml); the documents are rendered to HTML first and last and
    everything is rolled back if the output would differ. --undo reverses an
    applied refactor and --inline reverses one include.

    \b
    Examples:
      md-doc refactor workspace/acme/
      md-doc refactor workspace/acme/ --preview --match 1a2b3c4d
      md-doc refactor workspace/acme/ --apply --match 1a2b3c4d --name 1a2b3c4d=about-us
      md-doc refactor --undo last
      md-doc refactor --inline workspace/acme/proposal.md --fragment about-us.md
    """
    import re

    from .refactor import (
        UndoConflict,
        apply_refactor,
        find_shared_sections,
        inline_include,
        undo_refactor,
    )
    from .refactor._report import describe
    from .refactor._report import preview as preview_lines

    if workspace is not None:
        directory = _resolve_workspace_root(workspace, directory, _find_repo_root(Path.cwd()))
        within = within or directory
    directory = Path(directory).resolve()
    repo_root = _find_repo_root(directory)

    def rel(p: Path) -> str:
        try:
            return str(p.relative_to(repo_root))
        except ValueError:
            return str(p)

    if undo_id is not None:
        try:
            restored = undo_refactor(undo_id, directory, force=force)
        except UndoConflict as exc:
            raise click.ClickException(
                "Not undone; these files changed since the refactor: "
                + ", ".join(rel(p) for p in exc.paths)
                + ". Re-run with --force to overwrite them."
            ) from exc
        except (LookupError, ValueError) as exc:
            raise click.ClickException(str(exc)) from exc
        click.echo(_info(f"Undone: {len(restored)} file(s) restored."))
        return

    if inline_doc is not None:
        try:
            inline_doc = Path(inline_doc).resolve()
            done = inline_include(inline_doc, fragment, _find_repo_root(inline_doc.parent))
        except Exception as exc:
            raise click.ClickException(f"Not inlined, no files changed: {exc}") from exc
        click.echo(_info(f"Inlined into {rel(inline_doc)}; output is unchanged."))
        if done.id:
            click.echo(_dim(f"Undo with: md-doc refactor --undo {done.id}"))
        return

    groups = find_shared_sections(
        directory,
        min_docs,
        min_chars,
        templates_dir,
        within=(within or repo_root).resolve(),
        similarity=similarity,
        heading_levels=heading_levels,
        frontmatter=not no_frontmatter,
    )
    if only:
        unknown = [i for i in only if not any(g.key.startswith(i) for g in groups)]
        if unknown:
            raise click.ClickException("No match with id " + ", ".join(unknown))
        groups = [g for g in groups if any(g.key.startswith(i) for i in only)]
    for entry in names:
        ident, _, new_name = entry.partition("=")
        target = [g for g in groups if g.key.startswith(ident)] if ident else []
        if not new_name or len(target) != 1:
            raise click.ClickException(f"--name {entry}: expected ID=NAME for one match")
        if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{0,60}", new_name.removesuffix(".md")):
            raise click.ClickException(
                f"--name {entry}: use lowercase letters, digits, '-', '_' and '.'"
            )
        target[0].rename(new_name.removesuffix(".md"))
    if not groups:
        click.echo(_dim("No repeated sections found."))
        return

    for g in groups:
        click.echo("")
        for line in describe(g, lambda p: rel(p), _bold, _dim):
            click.echo(line)

    if preview:
        for line in preview_lines(groups, lambda p: rel(p)):
            click.echo(line)

    if not apply_changes:
        click.echo(
            _dim(
                "\nDry run — re-run with --apply (and --match ID for one match) to make the changes."
            )
        )
        return

    ready = [g for g in groups if g.applicable]
    skipped = [g for g in groups if not g.applicable]
    if not ready:
        raise click.ClickException("Nothing to apply: no match can be applied unchanged.")
    try:
        done = apply_refactor(ready, repo_root)
    except Exception as exc:
        raise click.ClickException(f"Refactor rolled back, no files changed: {exc}") from exc
    click.echo(
        _info(
            f"\n{len(done.created)} new file(s), {len(done.changed)} file(s) updated; "
            "output of every document is unchanged."
        )
    )
    if skipped:
        click.echo(_dim(f"{len(skipped)} match(es) skipped because the output would change."))
    if done.id:
        click.echo(_dim(f"Undo with: md-doc refactor --undo {done.id}"))


# ---------------------------------------------------------------------------
# new
# ---------------------------------------------------------------------------


@main.group()
def new() -> None:
    """Scaffold new folders and documents."""


@new.command("folder")
@click.argument("name")
@click.option(
    "--in",
    "parent",
    default=".",
    type=click.Path(file_okay=False, path_type=Path),
    help="Parent directory to create the folder in (default: current directory).",
)
def new_folder(name: str, parent: Path) -> None:
    """Create a new project folder NAME with a starter _meta.yml.

    NAME may be a relative path (e.g. clients/acme) — intermediate
    directories are created automatically.

    \b
    Examples:
      md-doc new folder clients/acme --in workspace/blueshift/
      md-doc new folder products/pulse --in workspace/blueshift/
    """
    parent = Path(parent).resolve()
    target = parent / name

    if target.exists():
        raise click.ClickException(f"{target} already exists.")

    target.mkdir(parents=True)

    # Load inherited config so we know what keys are already resolved
    config = load_config(parent, repo_root=None)
    inherited_keys = set(config.keys())

    # Write a minimal _meta.yml — only prompt for keys not already inherited
    meta_lines = ["# Add keys specific to this level.\n"]
    meta_path = target / "_meta.yml"
    meta_path.write_text("".join(meta_lines), encoding="utf-8")

    click.echo(f"  {_ok('✓')} created  {_info(str(target))}/")
    click.echo(f"  {_ok('✓')} created  {_info(str(meta_path))}")
    if inherited_keys:
        click.echo(
            "\n" + _dim(f"Inherited from parent config: {', '.join(sorted(inherited_keys))}")
        )
    click.echo("\n" + _dim("Edit _meta.yml to add keys specific to this level."))


@new.command("doc")
@click.argument("name")
@click.option(
    "--in",
    "parent",
    default=".",
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    help="Directory to create the document in (default: current directory).",
)
def new_doc(name: str, parent: Path) -> None:
    """Create a new Markdown document NAME.

    Prompts for output format and cover page preference, then writes a
    ready-to-edit .md file with correct frontmatter.

    \b
    Examples:
      md-doc new doc proposal --in workspace/blueshift/clients/acme/
      md-doc new doc q1-report --in workspace/blueshift/products/nova/
    """
    parent = Path(parent).resolve()

    # Strip .md suffix if user included it
    stem = name[:-3] if name.lower().endswith(".md") else name
    doc_path = parent / f"{stem}.md"

    if doc_path.exists():
        raise click.ClickException(f"{doc_path} already exists.")

    # Load cascade context so we can show inherited values
    config = load_config(parent, repo_root=None)
    available_fields = load_merge_fields(parent, repo_root=None)

    click.echo("\n" + _bold(f"Creating {doc_path.name}") + "\n")
    if config:
        click.echo(
            _dim("Inherited config: ")
            + _dim(", ".join(f"{k}={v!r}" for k, v in sorted(config.items())))
        )
    if available_fields:
        click.echo(
            _dim("Available [[fields]]: ")
            + ", ".join(_info(f"[[{k}]]") for k in sorted(available_fields))
        )
    click.echo()

    fmt = click.prompt(
        "Output format",
        type=click.Choice(["pdf", "docx", "dotx"], case_sensitive=False),
        default=(
            config.get("outputs", ["pdf"])[0]
            if isinstance(config.get("outputs"), list)
            else config.get("outputs", "pdf")
        ),
    )
    cover = click.confirm("Include cover page?", default=True)

    title = stem.replace("-", " ").replace("_", " ").title()

    frontmatter = (
        f"---\n"
        f"title: {title}\n"
        f"outputs: [{fmt}]\n"
        f"cover_page: {'true' if cover else 'false'}\n"
        f"---\n"
        f"\n"
        f"# {title}\n"
        f"\n"
    )

    doc_path.write_text(frontmatter, encoding="utf-8")
    click.echo("\n" + f"  {_ok('✓')} created  {_info(str(doc_path))}")
    click.echo("\n" + _dim("Edit the file to add your content."))


# ---------------------------------------------------------------------------
# sync
# ---------------------------------------------------------------------------


@main.command()
@click.argument("root", default=".", type=click.Path(file_okay=False, path_type=Path))
@click.option(
    "--workspace",
    "-w",
    default=None,
    help="Sync a named remote workspace defined in workspace/remote-workspaces.yml.",
)
@click.option(
    "--backend",
    "-b",
    default=None,
    type=click.Choice(["azure", "s3", "local"], case_sensitive=False),
    help="Storage backend. Auto-detected from environment/config if omitted.",
)
@click.option(
    "--dry-run", is_flag=True, default=False, help="Print what would be synced without uploading."
)
def sync(root: Path, workspace: str | None, backend: str | None, dry_run: bool) -> None:
    """Sync built documents under ROOT to remote storage.

    Backend configuration (connection strings, share names, bucket names, etc.)
    is read from environment variables and/or _meta.yml config.

    \b
    Examples:
      md-doc sync
      md-doc sync products/
      md-doc sync -w acme
      md-doc sync products/ --backend azure
      md-doc sync products/ --dry-run
    """
    if workspace is not None:
        repo_root = _find_repo_root(Path.cwd())
        root = _resolve_workspace_root(workspace, root, repo_root)
    else:
        root = root.resolve()
        if not root.exists():
            raise click.UsageError(f"Path does not exist: {root}")

    try:
        from .sync import run as run_sync  # type: ignore[import]
    except ImportError as exc:
        click.echo(f"{_err('ERROR')} sync module not available: {exc}", err=True)
        sys.exit(1)

    click.echo(f"{_dim('Syncing')} {_info(str(root))} …")
    try:
        run_sync(root, backend=backend, dry_run=dry_run)
    except Exception as exc:
        click.echo(f"{_err('ERROR')} {exc}", err=True)
        sys.exit(1)

    if dry_run:
        click.echo(_dim("Dry run complete — nothing uploaded."))
    else:
        click.echo(_ok("✓ Sync complete."))


# ---------------------------------------------------------------------------
# theme
# ---------------------------------------------------------------------------


def _prompt_color(prompt: str, default: str) -> str:
    """Prompt for a hex colour with validation."""
    from .theme import validate_hex_color

    while True:
        raw = click.prompt(prompt, default=default)
        try:
            return validate_hex_color(raw)
        except ValueError as exc:
            click.echo(f"  {_warn(str(exc))} — try again.", err=True)


@main.group()
def theme() -> None:
    """Create and manage PDF themes."""


@theme.command("init")
@click.argument(
    "directory",
    default=".",
    type=click.Path(file_okay=False, path_type=Path),
)
@click.option("--force", is_flag=True, default=False, help="Overwrite an existing _pdf-theme.css.")
def theme_init(directory: Path, force: bool) -> None:
    """Generate a full _pdf-theme.css for a project or company root.

    \b
    Examples:
      md-doc theme init
      md-doc theme init examples/blueshift/
    """
    from .theme import generate_base_theme, generate_meta_yml

    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=True)

    css_path = directory / "_pdf-theme.css"
    if css_path.exists() and not force:
        raise click.ClickException(f"{css_path} already exists. Use --force to overwrite.")

    click.echo(
        _bold("Creating a new PDF theme.") + " " + _dim("Press Enter to accept defaults.") + "\n"
    )

    org_name = click.prompt("Organisation name (used in page footer)", default="My Organisation")
    primary = _prompt_color("Primary colour  (cover, headings, table headers)", "#1b4f72")
    accent = _prompt_color("Accent colour   (h2, links, code borders)        ", "#2e86c1")
    body_text = _prompt_color("Body text colour                                 ", "#1a1a2e")
    muted = _prompt_color("Muted text colour (h3, captions, footer)         ", "#5d6d7e")
    body_font = click.prompt(
        "Body font family",
        default="'Segoe UI', 'Helvetica Neue', Arial, sans-serif",
    )
    mono_font = click.prompt(
        "Monospace font   ",
        default="'Consolas', 'Courier New', 'Liberation Mono', monospace",
    )
    page_size = click.prompt(
        "Page size", default="A4", type=click.Choice(["A4", "Letter"], case_sensitive=False)
    )
    cover_page = click.confirm("Include cover page by default?", default=False)

    css = generate_base_theme(
        org_name=org_name,
        primary=primary,
        accent=accent,
        body_text=body_text,
        muted=muted,
        body_font=body_font,
        mono_font=mono_font,
        page_size=page_size.upper(),
    )

    css_path = directory / "_pdf-theme.css"
    css_path.write_text(css, encoding="utf-8")
    click.echo(f"\n  {_ok('✓')} wrote {_info(str(css_path))}")

    meta_path = directory / "_meta.yml"
    if meta_path.exists():
        click.echo(f"  {_dim('·')} skipped {_dim(str(meta_path))}  {_dim('(already exists)')}")
    else:
        meta_path.write_text(generate_meta_yml(org_name, cover_page), encoding="utf-8")
        click.echo(f"  {_ok('✓')} wrote {_info(str(meta_path))}")

    click.echo("\n" + _ok("✓ Theme created.") + " " + _dim("Edit _pdf-theme.css to fine-tune."))


@theme.command("override")
@click.argument(
    "directory",
    default=".",
    type=click.Path(file_okay=False, path_type=Path),
)
@click.option("--force", is_flag=True, default=False, help="Overwrite an existing _pdf-theme.css.")
def theme_override(directory: Path, force: bool) -> None:
    """Generate a minimal colour-override _pdf-theme.css for a sub-folder.

    Finds the nearest parent _pdf-theme.css automatically and writes an
    @import + colour overrides only. Everything else is inherited.

    \b
    Examples:
      md-doc theme override
      md-doc theme override examples/blueshift/products/pulse/
    """
    from .theme import (
        find_parent_theme,
        generate_override_theme,
        relative_import_path,
    )

    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=True)

    css_path = directory / "_pdf-theme.css"
    if css_path.exists() and not force:
        raise click.ClickException(f"{css_path} already exists. Use --force to overwrite.")

    # Find parent theme
    parent = find_parent_theme(directory)
    if parent:
        import_path = relative_import_path(directory, parent)
        click.echo(f"  {_dim('Found parent theme:')} {_info(str(parent))}")
        click.echo(f"  {_dim('Will import as:    ')} {_info(import_path)}\n")
    else:
        click.echo(_warn("  No parent _pdf-theme.css found in ancestor directories."))
        import_path = click.prompt("  Enter @import path manually", default="../_pdf-theme.css")

    sub_name = click.prompt(
        "Sub-brand name (used in page footer)", default="My Organisation — Sub Brand"
    )
    primary = _prompt_color("Primary colour  (cover, headings, table headers)", "#1b4f72")
    accent = _prompt_color("Accent colour   (h2, links, code borders)        ", "#2e86c1")

    css = generate_override_theme(
        sub_name=sub_name,
        import_path=import_path,
        primary=primary,
        accent=accent,
    )

    css_path = directory / "_pdf-theme.css"
    css_path.write_text(css, encoding="utf-8")
    click.echo(f"\n  {_ok('✓')} wrote {_info(str(css_path))}")


# ---------------------------------------------------------------------------
# extract
# ---------------------------------------------------------------------------


@main.command()
@click.argument("file_path", type=click.Path())
@click.option(
    "--dest",
    type=str,
    default="templates/",
    help="Destination folder or path pattern for extracted Markdown. Default: templates/",
)
@click.option(
    "--force",
    is_flag=True,
    default=False,
    help="Overwrite existing output file without prompting.",
)
def extract(file_path: str, dest: str, force: bool) -> None:
    """Extract Markdown from a Word, PowerPoint, Excel, HTML or PDF file.

    Converts the file to Markdown and saves it to the specified destination.
    Output filename is derived from the source filename (with .md extension).
    Merge fields and form fields in a .docx or .dotx come out as [[field]] and are listed.
    Excel (.xlsx) needs the optional extra: uv sync --extra xlsx

    \b
    Examples:
        md-doc extract proposal.pdf --dest templates/
        md-doc extract contract.docx --dest snippets/
        md-doc extract letter.dotx --dest templates/  # fields become [[field]]
        md-doc extract form.pdf  # defaults to templates/
    """
    from md_doc.extractors import extract_document

    try:
        extraction = extract_document(file_path)
        markdown_content = extraction.markdown

        source_path = Path(file_path)
        dest_path = Path(dest)
        dest_path.mkdir(parents=True, exist_ok=True)

        output_name = source_path.stem + ".md"
        output_file = dest_path / output_name

        if output_file.exists() and not force:
            raise click.ClickException(f"{output_file} already exists. Use --force to overwrite.")

        output_file.write_text(markdown_content or "", encoding="utf-8")

        click.echo(f"{_ok('✓')} Extracted: {_info(source_path.name)} → {_info(str(output_file))}")
        if extraction.fields:
            click.echo(f"  Fields: {', '.join(extraction.fields)}")

    except FileNotFoundError as e:
        click.echo(f"{_err('ERROR')} {e}", err=True)
        sys.exit(1)
    except ValueError as e:
        click.echo(f"{_err('ERROR')} {e}", err=True)
        sys.exit(1)
