"""``md-doc ai …``: the LLM-assisted commands, mounted on ``md-doc`` by the plugin."""

from __future__ import annotations

import functools
import sys
import time
from pathlib import Path
from typing import Any, Callable

import click

from md_doc.api import extract_markdown, find_repo_root, load_config

from . import prompts
from .settings import LLMError, LLMSettings, resolve_settings


def _conn_options(fn: Callable[..., Any]) -> Callable[..., Any]:
    """--provider / --model / --base-url: one-off overrides of the user settings."""
    fn = click.option(
        "--base-url", default=None, help="Endpoint for this run (overrides llm_base_url)."
    )(fn)
    fn = click.option("--model", "-m", default=None, help="Model for this run (llm_model).")(fn)
    fn = click.option(
        "--provider",
        default=None,
        type=click.Choice(["openai", "anthropic", "claude-code", "codex"]),
        help="Provider for this run (llm_provider).",
    )(fn)
    return fn


def _write_options(fn: Callable[..., Any]) -> Callable[..., Any]:
    fn = click.option(
        "--dry-run", is_flag=True, default=False, help="Show proposed changes; write nothing."
    )(fn)
    fn = click.option(
        "--yes", "-y", is_flag=True, default=False, help="Write changes without asking."
    )(fn)
    return fn


def _handle_errors(fn: Callable[..., Any]) -> Callable[..., Any]:
    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            return fn(*args, **kwargs)
        except LLMError as exc:
            raise click.ClickException(str(exc)) from None

    return wrapper


def _settings(
    target: Path, provider: str | None, model: str | None, base_url: str | None
) -> LLMSettings:
    config = load_config(target) if target.exists() else {}
    overrides = {"llm_provider": provider, "llm_model": model, "llm_base_url": base_url}
    return resolve_settings(config, overrides)


def _confirm(question: str) -> str:
    answer = click.prompt(
        f"{question} [y]es / [n]o / [a]ll",
        default="n",
        show_default=False,
        type=click.Choice(["y", "n", "a"], case_sensitive=False),
        show_choices=False,
    )
    return str(answer).lower()


def _run_task(
    target: Path,
    task: str,
    settings: LLMSettings,
    *,
    yes: bool = False,
    dry_run: bool = False,
    read_only: bool = False,
    interactive: bool = False,
) -> None:
    """Run *task* with the agent: md-doc's tool loop for HTTP, delegation for CLI agents."""
    from .agent import AgentOptions, ToolBox, build_system, run_cli_agent, run_tool_loop

    settings.require_enabled()
    target = target.resolve()
    folder = target if target.is_dir() else target.parent
    repo_root = find_repo_root(folder)
    opts = AgentOptions(
        read_root=repo_root,
        write_root=folder,
        yes=yes,
        dry_run=dry_run,
        read_only=read_only,
        echo=lambda text: click.echo(click.style(text, dim=True)),
        confirm=_confirm,
    )
    click.echo(click.style(f"md-doc ai · {settings.label()}", bold=True), err=True)

    if not settings.is_http:
        system = build_system(opts, target, cli=True)
        if not (yes or read_only or dry_run):
            name = "Claude Code" if settings.provider == "claude-code" else "Codex"
            if not click.confirm(f"Let {name} edit files under {folder}?", default=True):
                raise click.Abort()
        code = run_cli_agent(settings, system, task, opts, interactive=interactive)
        if code:
            sys.exit(int(code) if isinstance(code, int) else code[0])
        return

    from .providers import get_provider

    provider = get_provider(settings)
    system = build_system(opts, target, cli=False)
    toolbox = ToolBox(opts)
    history = None
    while True:
        answer, history = run_tool_loop(
            provider,
            system,
            task,
            toolbox,
            max_steps=settings.agent_max_steps,
            history=history,
            echo=opts.echo,
        )
        click.echo(answer.strip())
        if not interactive:
            break
        try:
            task = click.prompt(click.style("\nyou", bold=True), prompt_suffix="› ")
        except (click.Abort, EOFError):
            click.echo("")
            break
        if task.strip().lower() in {"exit", "quit", ":q"}:
            break
    if opts.written:
        click.echo(click.style(f"\n✓ {len(opts.written)} file(s) written", fg="green"))


@click.group("ai")
def ai() -> None:
    """LLM-assisted authoring (off unless `llm: true`; see docs/handbook.md#llm).

    From the llm plugin. Requests carry the `brief` config value of the document or
    folder they work on.

    The endpoint is configured once in ~/.config/md-doc/llm.yml (or MD_DOC_LLM_*
    environment variables): an OpenAI-compatible server, the Anthropic API, or your
    Claude Code / Codex login.
    """


@ai.command()
@click.argument("path", default=".", type=click.Path(path_type=Path))
@_conn_options
@_handle_errors
def ping(path: Path, provider: str | None, model: str | None, base_url: str | None) -> None:
    """Check the configured endpoint answers (one short request)."""
    from .providers import get_provider

    settings = _settings(path.resolve(), provider, model, base_url).require_enabled()
    click.echo(
        f"provider  {settings.provider}  ({settings.sources.get('llm_provider', 'default')})"
    )
    click.echo(f"model     {settings.model or '(CLI default)'}")
    if settings.is_http:
        click.echo(f"endpoint  {settings.resolved_base_url()}")
        env = settings.resolved_key_env()
        click.echo(f"key       ${env} {'set' if settings.api_key() else 'not set'}")
    client = get_provider(settings)
    started = time.perf_counter()
    reply = client.complete(
        "Reply with the single word: pong", [{"role": "user", "content": "ping"}]
    )
    elapsed = time.perf_counter() - started
    click.echo(
        click.style("✓ ", fg="green", bold=True) + f"{reply.text.strip()[:80]!r} in {elapsed:.1f}s"
    )


@ai.command()
@click.argument("path", default=".", type=click.Path(exists=True, path_type=Path))
@click.argument("instruction", required=False)
@click.option("--read-only", is_flag=True, default=False, help="Offer no tools that change files.")
@_conn_options
@_write_options
@_handle_errors
def agent(
    path: Path,
    instruction: str | None,
    read_only: bool,
    provider: str | None,
    model: str | None,
    base_url: str | None,
    yes: bool,
    dry_run: bool,
) -> None:
    """Run the authoring agent on PATH with INSTRUCTION (no instruction: interactive).

    The agent reads the project, writes documents, then lints and builds them. It can
    only change files under PATH (or PATH's folder) and asks before each write unless
    --yes is given.

    \b
    Examples:
      md-doc ai agent workspace/acme "Write a renewal letter for Stormfront from notes.txt"
      md-doc ai agent workspace/acme/clients/stormfront
    """
    settings = _settings(path.resolve(), provider, model, base_url)
    interactive = instruction is None
    task = instruction or click.prompt(click.style("you", bold=True), prompt_suffix="› ")
    _run_task(
        path,
        task,
        settings,
        yes=yes,
        dry_run=dry_run,
        read_only=read_only,
        interactive=interactive,
    )


@ai.command()
@click.argument("sources", nargs=-1, required=True, type=click.Path(exists=True, path_type=Path))
@click.option(
    "--output",
    "-o",
    required=True,
    type=click.Path(dir_okay=False, path_type=Path),
    help="The .md file to create.",
)
@click.option(
    "--as",
    "kind",
    default="report",
    type=click.Choice(list(prompts.DRAFT_KINDS)),
    help="What to make: report (default), letter, deck, form or template.",
)
@click.option("--instructions", "-i", default="", help="Extra guidance for the draft.")
@_conn_options
@_write_options
@_handle_errors
def draft(
    sources: tuple[Path, ...],
    output: Path,
    kind: str,
    instructions: str,
    provider: str | None,
    model: str | None,
    base_url: str | None,
    yes: bool,
    dry_run: bool,
) -> None:
    """Draft a new md-doc document from SOURCES (notes, an old .docx, a PDF …).

    \b
    Examples:
      md-doc ai draft notes.txt -o workspace/acme/q3-report.md
      md-doc ai draft call.txt brief.docx -o workspace/acme/decks/kickoff.md --as deck
    """
    output = output.resolve()
    if output.suffix != ".md":
        raise click.UsageError("--output must be a .md file")
    output.parent.mkdir(parents=True, exist_ok=True)
    root = find_repo_root(output.parent)
    inside: list[str] = []
    attached: list[tuple[str, str]] = []
    for src in sources:
        src = src.resolve()
        try:
            src.relative_to(root)
            inside.append(_rel(src, root))
        except ValueError:  # outside the agent's sandbox: hand the content over directly
            attached.append((src.name, _read_source(src)))
    settings = _settings(output.parent, provider, model, base_url)
    task = prompts.draft_task(
        inside + [n for n, _ in attached], _rel(output, root), kind, instructions
    )
    for name, text in attached:
        task += f'\n\n<source name="{name}">\n{text}\n</source>'
    _run_task(output.parent, task, settings, yes=yes, dry_run=dry_run)


@ai.command()
@click.argument("document", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option(
    "--output",
    "-o",
    default=None,
    type=click.Path(dir_okay=False, path_type=Path),
    help="Write the reviewed copy here instead of changing DOCUMENT.",
)
@click.option("--focus", default="", help="What to concentrate on (tone, clarity, legal terms …).")
@_conn_options
@_write_options
@_handle_errors
def review(
    document: Path,
    output: Path | None,
    focus: str,
    provider: str | None,
    model: str | None,
    base_url: str | None,
    yes: bool,
    dry_run: bool,
) -> None:
    """Proofread DOCUMENT and record suggestions as CriticMarkup.

    Build with `--review show` (or `review_markup: show`) to see them as tracked changes,
    or accept them all with the default `accept`.
    """
    document = document.resolve()
    out = (output or document).resolve()
    root = find_repo_root(document.parent)
    settings = _settings(document, provider, model, base_url)
    task = prompts.review_task(_rel(document, root), _rel(out, root), focus)
    _run_task(out.parent, task, settings, yes=yes, dry_run=dry_run)


@ai.command()
@click.argument("path", default=".", type=click.Path(exists=True, path_type=Path))
@click.option("--instructions", "-i", default="", help="Extra guidance for the fixes.")
@_conn_options
@_write_options
@_handle_errors
def fix(
    path: Path,
    instructions: str,
    provider: str | None,
    model: str | None,
    base_url: str | None,
    yes: bool,
    dry_run: bool,
) -> None:
    """Fix what `md-doc lint` reports under PATH, re-linting until clean."""
    path = path.resolve()
    root = find_repo_root(path if path.is_dir() else path.parent)
    settings = _settings(path, provider, model, base_url)
    _run_task(
        path, prompts.fix_task(_rel(path, root), instructions), settings, yes=yes, dry_run=dry_run
    )


@ai.command()
@click.argument("path", type=click.Path(exists=True, path_type=Path))
@click.argument("question")
@_conn_options
@_handle_errors
def ask(
    path: Path, question: str, provider: str | None, model: str | None, base_url: str | None
) -> None:
    """Answer QUESTION about the documents or settings at PATH (read-only).

    \b
    Examples:
      md-doc ai ask workspace/acme/contract.md "What are the termination terms?"
      md-doc ai ask workspace/acme "Which documents are still status: draft?"
    """
    path = path.resolve()
    root = find_repo_root(path if path.is_dir() else path.parent)
    settings = _settings(path, provider, model, base_url)
    _run_task(path, prompts.ask_task(_rel(path, root), question), settings, read_only=True)


@ai.group()
def cache() -> None:
    """Inspect or clear cached build-time generations (.md-doc/ai-cache/)."""


def _cache_rows(path: Path) -> tuple[Path, list[tuple[Path, dict[str, Any]]]]:
    from .generate import cache_entries

    path = path.resolve()
    root = find_repo_root(path if path.is_dir() else path.parent)
    entries = cache_entries(root)
    if path != root:
        scope = _rel(path, root)
        entries = [
            (p, e)
            for p, e in entries
            if str(e.get("doc", "")) == scope or str(e.get("doc", "")).startswith(scope + "/")
        ]
    return root, entries


@cache.command("list")
@click.argument("path", default=".", type=click.Path(exists=True, path_type=Path))
def cache_list(path: Path) -> None:
    """List cached generations for documents under PATH."""
    _root, entries = _cache_rows(path)
    if not entries:
        click.echo(click.style("No cached generations.", dim=True))
        return
    for p, e in entries:
        prompt = " ".join(str(e.get("prompt", "")).split())
        click.echo(
            f"{click.style(str(e.get('doc', '?')), fg='cyan')}  {prompt[:70]!r}  "
            + click.style(
                f"{e.get('model') or e.get('provider')} · {e.get('created')} · {p.stem[:10]}",
                dim=True,
            )
        )


@cache.command("clear")
@click.argument("path", default=".", type=click.Path(exists=True, path_type=Path))
@click.option("--yes", "-y", is_flag=True, default=False, help="Do not ask for confirmation.")
def cache_clear(path: Path, yes: bool) -> None:
    """Delete cached generations for documents under PATH (they regenerate on next build)."""
    _root, entries = _cache_rows(path)
    if not entries:
        click.echo(click.style("No cached generations.", dim=True))
        return
    if not yes and not click.confirm(f"Delete {len(entries)} cached generation(s)?"):
        raise click.Abort()
    for p, _e in entries:
        p.unlink(missing_ok=True)
    click.echo(click.style(f"✓ removed {len(entries)}", fg="green"))


def _read_source(path: Path) -> str:
    from .agent import EXTRACTABLE_SUFFIXES

    if path.is_dir():
        raise click.UsageError(f"{path}: give files, not folders, as draft sources")
    if path.suffix.lower() in EXTRACTABLE_SUFFIXES:
        return extract_markdown(path)
    return path.read_text(encoding="utf-8", errors="replace")


def _rel(p: Path, root: Path) -> str:
    try:
        return p.resolve().relative_to(root).as_posix() or "."
    except ValueError:
        return str(p.resolve())
