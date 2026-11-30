"""The md-doc authoring agent.

HTTP providers (OpenAI-compatible, Anthropic) run md-doc's own tool loop: the model reads
and writes project files, lints and builds, all sandboxed to the project. Claude Code and
Codex are agents already, so for them md-doc hands over the task with the handbook rules
and the folder brief, restricted to the target folder and to ``md-doc`` shell commands.
"""

from __future__ import annotations

import difflib
import json
import logging
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from . import handbook, prompts
from .providers import Message, Provider, Tool, ToolCall
from .settings import LLMError, LLMSettings

logger = logging.getLogger(__name__)

#: Files the agent may create or change.
WRITABLE_SUFFIXES = frozenset({".md", ".yml", ".yaml", ".css", ".txt", ".csv", ".json"})
#: Converted to Markdown by ``read_file`` (via ``md-doc extract``).
EXTRACTABLE_SUFFIXES = frozenset({".docx", ".dotx", ".pdf", ".pptx", ".xlsx", ".html", ".htm"})
_SKIP_DIRS = frozenset({".git", ".venv", "venv", "node_modules", "__pycache__"})
MAX_RESULT_CHARS = 60_000


class AgentError(LLMError):
    pass


class AgentCancelled(AgentError):
    """The run was stopped by the user."""


@dataclass
class AgentOptions:
    read_root: Path  # the repo root: everything the agent may read
    write_root: Path  # the folder it may change
    yes: bool = False  # write without asking
    dry_run: bool = False  # never write; show diffs
    read_only: bool = False  # no write tools at all
    echo: Callable[[str], None] = print
    confirm: Callable[[str], str] = lambda _q: "n"  # returns y | n | a(ll)
    written: list[Path] = field(default_factory=list)


def _schema(props: dict[str, Any], required: list[str]) -> dict[str, Any]:
    return {"type": "object", "properties": props, "required": required}


_PATH = {"type": "string", "description": "Path relative to the project root."}


class ToolBox:
    """The tools offered to HTTP models; every path is checked against the sandbox."""

    def __init__(self, opts: AgentOptions) -> None:
        self.opts = opts
        self.read_root = opts.read_root.resolve()
        self.write_root = opts.write_root.resolve()

    # -- sandbox -------------------------------------------------------------
    def _resolve(self, raw: str, *, write: bool = False) -> Path:
        if not raw or not isinstance(raw, str):
            raise AgentError("a path is required")
        p = Path(raw).expanduser()
        p = (p if p.is_absolute() else self.read_root / p).resolve()
        root = self.write_root if write else self.read_root
        try:
            rel = p.relative_to(root)
        except ValueError:
            where = "inside the target folder" if write else "inside the project"
            raise AgentError(f"{raw}: outside the sandbox (must be {where})") from None
        for part in rel.parts:
            if part in _SKIP_DIRS or part.startswith(".env") or (write and part.startswith(".")):
                raise AgentError(f"{raw}: not accessible")
        if write and p.suffix.lower() not in WRITABLE_SUFFIXES:
            raise AgentError(f"{raw}: may only write {sorted(WRITABLE_SUFFIXES)} files")
        return p

    def _rel(self, p: Path) -> str:
        try:
            return p.relative_to(self.read_root).as_posix() or "."
        except ValueError:
            return str(p)

    # -- tool table ----------------------------------------------------------
    def tools(self) -> list[Tool]:
        tools = [
            Tool(
                "list_files",
                "List files under a folder (recursively). Hidden folders are skipped.",
                _schema({"path": _PATH, "pattern": {"type": "string", "default": "**/*"}}, []),
            ),
            Tool(
                "read_file",
                "Read a text file, optionally a line range. Word, PDF, PowerPoint, Excel and "
                "HTML files are converted to Markdown.",
                _schema(
                    {
                        "path": _PATH,
                        "start_line": {"type": "integer"},
                        "end_line": {"type": "integer"},
                    },
                    ["path"],
                ),
            ),
            Tool(
                "lint",
                "Run md-doc lint on a document or folder; returns every issue.",
                _schema({"path": _PATH}, ["path"]),
            ),
            Tool(
                "config",
                "The merged _meta.yml + frontmatter config for a document or folder.",
                _schema({"path": _PATH}, ["path"]),
            ),
            Tool(
                "brief",
                "The resolved _brief.md cascade (folder purpose and house rules) for a path.",
                _schema({"path": _PATH}, ["path"]),
            ),
            Tool(
                "fields",
                "The [[merge fields]] defined by _merge_fields.yml at a path.",
                _schema({"path": _PATH}, ["path"]),
            ),
            Tool(
                "handbook",
                "Read a section of the md-doc handbook by its id (see Handbook contents).",
                _schema({"section": {"type": "string"}}, ["section"]),
            ),
        ]
        if not self.opts.read_only:
            tools += [
                Tool(
                    "write_file",
                    "Create or replace a file with the full content given.",
                    _schema({"path": _PATH, "content": {"type": "string"}}, ["path", "content"]),
                ),
                Tool(
                    "edit_file",
                    "Replace one exact, unique occurrence of old_text with new_text.",
                    _schema(
                        {
                            "path": _PATH,
                            "old_text": {"type": "string"},
                            "new_text": {"type": "string"},
                        },
                        ["path", "old_text", "new_text"],
                    ),
                ),
                Tool(
                    "build",
                    "Build one document with md-doc (all its configured formats unless "
                    "format is given); returns the files written or the errors.",
                    _schema(
                        {
                            "path": _PATH,
                            "format": {
                                "type": "string",
                                "enum": ["pdf", "docx", "dotx", "pptx", "all"],
                            },
                        },
                        ["path"],
                    ),
                ),
            ]
        return tools

    def call(self, name: str, args: dict[str, Any]) -> str:
        handler = getattr(self, f"t_{name}", None)
        if handler is None or (
            self.opts.read_only and name in {"write_file", "edit_file", "build"}
        ):
            return f"error: unknown tool {name!r}"
        try:
            result = str(handler(**args))
        except AgentError as exc:
            return f"error: {exc}"
        except TypeError as exc:
            return f"error: bad arguments for {name}: {exc}"
        except Exception as exc:  # noqa: BLE001 — report to the model, keep going
            logger.debug("tool %s failed", name, exc_info=True)
            return f"error: {type(exc).__name__}: {exc}"
        if len(result) > MAX_RESULT_CHARS:
            result = result[:MAX_RESULT_CHARS] + "\n… (truncated; read a line range)"
        return result

    # -- read tools ----------------------------------------------------------
    def t_list_files(self, path: str = ".", pattern: str = "**/*") -> str:
        base = self._resolve(path or ".")
        rows = []
        for p in sorted(base.glob(pattern or "**/*")):
            rel = p.relative_to(self.read_root)
            if any(part in _SKIP_DIRS or part.startswith(".") for part in rel.parts):
                continue
            if p.is_file():
                rows.append(rel.as_posix())
            if len(rows) >= 500:
                rows.append("… (more; narrow the path or pattern)")
                break
        return "\n".join(rows) or "(no files)"

    def t_read_file(self, path: str, start_line: int | None = None, end_line: int | None = None):
        p = self._resolve(path)
        if not p.is_file():
            raise AgentError(f"{path}: no such file")
        if p.suffix.lower() in EXTRACTABLE_SUFFIXES:
            from ..extractors import extract_file

            text = extract_file(str(p))
        else:
            text = p.read_text(encoding="utf-8", errors="replace")
        if start_line or end_line:
            lines = text.split("\n")
            lo = max(1, int(start_line or 1))
            hi = min(len(lines), int(end_line or len(lines)))
            text = "\n".join(lines[lo - 1 : hi])
        return text

    def t_lint(self, path: str) -> str:
        from ..linter import lint_directory, lint_file

        p = self._resolve(path)
        results = (
            {p: lint_file(p, repo_root=self.read_root)}
            if p.is_file()
            else lint_directory(p, repo_root=self.read_root)
        )
        rows = [
            f"{self._rel(doc)}: {i.severity}: {i.message}"
            for doc, issues in sorted(results.items())
            for i in issues
        ]
        return "\n".join(rows) or "clean: no issues"

    def t_config(self, path: str) -> str:
        from ..config import load_config
        from .settings import CONNECTION_KEYS

        cfg = load_config(self._resolve(path), repo_root=self.read_root)
        cfg = {k: v for k, v in cfg.items() if k not in CONNECTION_KEYS}
        return json.dumps(cfg, indent=2, default=str)

    def t_brief(self, path: str) -> str:
        from ..config import load_brief, render_brief

        return render_brief(load_brief(self._resolve(path), self.read_root)) or "(no brief)"

    def t_fields(self, path: str) -> str:
        from ..config import load_merge_fields

        fields = load_merge_fields(self._resolve(path), repo_root=self.read_root)
        return json.dumps(fields, indent=2, default=str) if fields else "(no merge fields)"

    def t_handbook(self, section: str) -> str:
        text = handbook.section(section)
        if text is None:
            raise AgentError(f"no handbook section {section!r}; use an id from the contents")
        return text

    # -- write tools ---------------------------------------------------------
    def _commit(self, p: Path, new: str) -> str:
        old = p.read_text(encoding="utf-8") if p.exists() else ""
        if old == new:
            return f"{self._rel(p)}: unchanged"
        rel = self._rel(p)
        diff = "".join(
            difflib.unified_diff(
                old.splitlines(keepends=True),
                new.splitlines(keepends=True),
                fromfile=f"a/{rel}" if old else "/dev/null",
                tofile=f"b/{rel}",
            )
        )
        self.opts.echo(diff if len(diff) < 20_000 else diff[:20_000] + "\n… (diff truncated)\n")
        if self.opts.dry_run:
            return f"{rel}: dry run — not written (the diff was shown to the user)"
        if not self.opts.yes:
            answer = self.opts.confirm(f"Write {rel}?")
            if answer == "a":
                self.opts.yes = True
            elif answer != "y":
                return f"{rel}: the user declined this change"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(new, encoding="utf-8")
        self.opts.written.append(p)
        return f"{rel}: written ({len(new)} characters)"

    def t_write_file(self, path: str, content: str) -> str:
        return self._commit(self._resolve(path, write=True), content)

    def t_edit_file(self, path: str, old_text: str, new_text: str) -> str:
        p = self._resolve(path, write=True)
        if not p.is_file():
            raise AgentError(f"{path}: no such file (use write_file to create it)")
        text = p.read_text(encoding="utf-8")
        count = text.count(old_text) if old_text else 0
        if count != 1:
            raise AgentError(f"old_text occurs {count} times in {path}; it must match exactly once")
        return self._commit(p, text.replace(old_text, new_text, 1))

    def t_build(self, path: str, format: str = "all") -> str:  # noqa: A002 - tool schema
        from ..cli import _build_document

        p = self._resolve(path, write=True if not self.opts.dry_run else False)
        if p.suffix != ".md" or not p.is_file():
            raise AgentError(f"{path}: build takes one .md document")
        if self.opts.dry_run:
            return "dry run — not built"
        res = _build_document(
            p,
            root=p.parent,
            cascade_root=self.read_root,
            output=None,
            theme=None,
            fmt=(format or "all").lower(),
            strict=False,
            force=True,
            verbose=False,
        )
        lines = [f"{level}: {text}" for level, text in res["events"]]
        return ("build failed\n" if res["errored"] else "build ok\n") + "\n".join(lines)


def _describe(call: ToolCall) -> str:
    args = {
        k: (v if not isinstance(v, str) or len(v) < 60 else f"<{len(v)} chars>")
        for k, v in call.arguments.items()
    }
    inner = ", ".join(f"{k}={v!r}" for k, v in args.items())
    return f"{call.name}({inner})"


def run_tool_loop(
    provider: Provider,
    system: str,
    task: str,
    toolbox: ToolBox,
    *,
    max_steps: int,
    history: list[Message] | None = None,
    echo: Callable[[str], None] = print,
    on_event: Callable[[dict[str, Any]], None] | None = None,
    should_stop: Callable[[], bool] | None = None,
) -> tuple[str, list[Message]]:
    """Drive the model until it answers without calling a tool, or *max_steps* is reached.

    *on_event* receives structured progress (``text``, ``tool``, ``tool_error``, ``done``)
    for interfaces other than the terminal; *should_stop* is checked between steps.
    """

    def emit(event: dict[str, Any]) -> None:
        if on_event is not None:
            on_event(event)

    messages: list[Message] = list(history or []) + [{"role": "user", "content": task}]
    tools = toolbox.tools()
    for _ in range(max_steps):
        if should_stop is not None and should_stop():
            raise AgentCancelled("stopped")
        reply = provider.complete(system, messages, tools)
        if not reply.tool_calls:
            messages.append({"role": "assistant", "content": reply.text or "(no reply)"})
            emit({"type": "done", "text": reply.text})
            return reply.text, messages
        messages.append(
            {"role": "assistant", "content": reply.text, "tool_calls": reply.tool_calls}
        )
        if reply.text.strip():
            echo(reply.text.strip())
            emit({"type": "text", "text": reply.text.strip()})
        for call in reply.tool_calls:
            if should_stop is not None and should_stop():
                raise AgentCancelled("stopped")
            echo(f"→ {_describe(call)}")
            result = toolbox.call(call.name, call.arguments)
            failed = result.startswith("error:")
            if failed:
                echo(f"  {result}")
            emit(
                {
                    "type": "tool_error" if failed else "tool",
                    "name": call.name,
                    "summary": _describe(call),
                    "path": call.arguments.get("path"),
                    "result": result[:300],
                }
            )
            messages.append(
                {"role": "tool", "tool_call_id": call.id, "name": call.name, "content": result}
            )
    raise AgentError(
        f"stopped after {max_steps} steps without finishing (raise llm_agent_max_steps)"
    )


# ---------------------------------------------------------------------------
# Delegation to Claude Code / Codex
# ---------------------------------------------------------------------------


def cli_agent_command(
    settings: LLMSettings,
    system: str,
    opts: AgentOptions,
    *,
    interactive: bool,
    task: str = "",
) -> tuple[list[str], str | None]:
    """Return (argv, stdin) for handing *task* to the Claude Code or Codex CLI."""
    read_only = opts.read_only or opts.dry_run
    if settings.provider == "claude-code":
        exe = shutil.which("claude")
        if not exe:
            raise AgentError("llm_provider is 'claude-code' but `claude` is not on PATH")
        allowed = ["Read", "Glob", "Grep", "Bash(md-doc:*)", "Bash(uv run md-doc:*)"]
        if not read_only:
            allowed[3:3] = ["Edit", "Write"]
        cmd = [exe]
        if not interactive:
            cmd.append("-p")
        cmd += ["--append-system-prompt", system, "--allowedTools", ",".join(allowed)]
        if not read_only:
            cmd += ["--permission-mode", "acceptEdits"]
        else:
            cmd += ["--disallowedTools", "Edit,Write,NotebookEdit"]
        if opts.read_root != opts.write_root:
            cmd += ["--add-dir", str(opts.read_root)]
        if settings.model:
            cmd += ["--model", settings.model]
        return cmd, (task if not interactive else None)
    if settings.provider == "codex":
        exe = shutil.which("codex")
        if not exe:
            raise AgentError("llm_provider is 'codex' but `codex` is not on PATH")
        sandbox = "read-only" if read_only else "workspace-write"
        model = ["--model", settings.model] if settings.model else []
        if interactive:
            return [exe, "--cd", str(opts.write_root), "--sandbox", sandbox, *model, system], None
        cmd = [exe, "exec", "--cd", str(opts.write_root), "--sandbox", sandbox]
        cmd += ["--skip-git-repo-check", *model, "-"]
        return cmd, f"{system}\n\n---\n\n{task}"
    raise AgentError(f"{settings.provider} is not a command-line agent")


def run_cli_agent(
    settings: LLMSettings,
    system: str,
    task: str,
    opts: AgentOptions,
    *,
    interactive: bool = False,
    capture: bool = False,
    on_process: Callable[[subprocess.Popen[str]], None] | None = None,
) -> int | tuple[int, str]:
    """Hand *task* to the CLI agent. Streams to the terminal, or with *capture* returns
    ``(exit code, output)``; *on_process* receives the process (so a caller can stop it)."""
    if opts.dry_run:
        task += (
            "\n\nDry run: do not create or change any file. Show the full content you would "
            "write instead."
        )
    cmd, stdin = cli_agent_command(settings, system, opts, interactive=interactive, task=task)
    logger.debug("running %s", cmd[0])
    if not capture:
        proc = subprocess.run(cmd, cwd=opts.write_root, input=stdin, text=True, check=False)
        return proc.returncode
    popen = subprocess.Popen(
        cmd,
        cwd=opts.write_root,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    if on_process is not None:
        on_process(popen)
    out, _ = popen.communicate(stdin)
    return popen.returncode, out or ""


def build_system(opts: AgentOptions, target: Path, *, cli: bool) -> str:
    from ..config import load_brief, render_brief

    brief = render_brief(load_brief(target, opts.read_root))
    ref = str(handbook.handbook_path() or "docs/handbook.md")
    return prompts.agent_system(brief, cli=cli, handbook_ref=ref)
