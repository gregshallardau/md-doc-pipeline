"""AI assistant APIs for the studio (only active when the pipeline's ``llm`` switch is on).

Safety model: AI never writes the user's files. Every run works in an isolated snapshot
(disk + unsaved buffers, built by :func:`snapshots.make_snapshot`). Files the model changes
there come back as *proposals* that the browser shows as a diff and applies to editor
buffers; the normal Save then writes them with its usual revision checks and history.
The one exception is the generation cache (``.md-doc/ai-cache/*.json``): content-addressed
results that are never authored by hand, copied into the project by "Generate".
"""

from __future__ import annotations

import asyncio
import hashlib
import secrets
import shutil
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Literal

from fastapi import HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from md_doc.config import _find_repo_root, load_brief, load_config

from .snapshots import atomic_write, make_snapshot, safe_path

MAX_BUFFERS = 100
MAX_ACTIVE_JOBS = 4
JOB_TTL_SECONDS = 1800
MAX_CONVERSATIONS = 50
MAX_PROPOSAL_BYTES = 2 * 1024 * 1024
#: Files the browser can create from an accepted proposal (studio ``file_action`` "new").
CREATABLE_SUFFIXES = {".md", ".css", ".yml", ".yaml"}


class AgentRequest(BaseModel):
    task: str = Field(default="", max_length=20_000)
    preset: Literal["agent", "ask", "review", "fix"] = "agent"
    path: str = ""
    scope: Literal["folder", "workspace"] = "folder"
    buffers: dict[str, str] = Field(default_factory=dict)
    conversation: str = Field(default="", max_length=64)
    lint_issues: list[dict[str, Any]] = Field(default_factory=list)


class InlineRequest(BaseModel):
    action: str
    text: str = Field(max_length=200_000)
    instruction: str = Field(default="", max_length=5_000)
    path: str = ""


class DocumentRequest(BaseModel):
    path: str
    buffers: dict[str, str] = Field(default_factory=dict)
    refresh: bool = False


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class AssistantJobs:
    """In-memory AI jobs and chat histories for one workspace."""

    def __init__(self) -> None:
        self.jobs: dict[str, dict[str, Any]] = {}
        self.conversations: dict[str, list[Any]] = {}
        self.lock = threading.Lock()

    def prune(self) -> None:
        cutoff = time.time() - JOB_TTL_SECONDS
        for identifier, job in list(self.jobs.items()):
            if job["created"] < cutoff and job["state"] not in {"queued", "running"}:
                self.jobs.pop(identifier, None)
        while len(self.conversations) > MAX_CONVERSATIONS:
            self.conversations.pop(next(iter(self.conversations)))

    def active(self) -> int:
        return sum(job["state"] in {"queued", "running"} for job in self.jobs.values())

    def new(self, kind: str, **extra: Any) -> dict[str, Any]:
        self.prune()
        if self.active() >= MAX_ACTIVE_JOBS:
            raise HTTPException(429, "The assistant is busy; wait for a running request")
        identifier = secrets.token_urlsafe(18)
        job = {
            "id": identifier,
            "kind": kind,
            "state": "queued",
            "created": time.time(),
            "events": [],
            "answer": "",
            "error": "",
            "proposals": [],
            "stop": False,
            **extra,
        }
        self.jobs[identifier] = job
        return job

    def public(self, job: dict[str, Any], after: int = 0) -> dict[str, Any]:
        return {
            "id": job["id"],
            "kind": job["kind"],
            "state": job["state"],
            "events": job["events"][after:],
            "next": len(job["events"]),
            "answer": job["answer"],
            "error": job["error"],
            "proposals": job["proposals"] if job["state"] == "done" else [],
            "conversation": job.get("conversation", ""),
            "generated": job.get("generated", []),
        }


def install_assistant(app, workspace: Path, build_root: Path) -> None:
    from md_doc.llm import providers as llm_providers
    from md_doc.llm import prompts
    from md_doc.llm.settings import LLMError, resolve_settings, user_config_path

    workspace = workspace.resolve()
    root = _find_repo_root(workspace)
    if not workspace.is_relative_to(root):
        root = workspace
    jobs = AssistantJobs()
    app.state.assistant = jobs

    # ── helpers ──────────────────────────────────────────────────────────────

    def start(target, *args: Any) -> None:
        """Run a job on its own thread, independent of any request's event loop."""
        threading.Thread(target=target, args=args, daemon=True, name="md-doc-ai").start()

    def settings():
        return resolve_settings(load_config(workspace) if workspace.exists() else {})

    def enabled_settings():
        try:
            s = settings()
            return s.require_enabled()
        except LLMError as exc:
            raise HTTPException(409, str(exc)) from exc

    def check_buffers(buffers: dict[str, str]) -> None:
        if len(buffers) > MAX_BUFFERS:
            raise HTTPException(413, f"At most {MAX_BUFFERS} unsaved buffers can be included")

    def api_path(real: Path) -> str:
        """Editor API path for a real project file (workspace-relative or ``project:``)."""
        if real.is_relative_to(workspace):
            return real.relative_to(workspace).as_posix()
        return "project:" + real.relative_to(root).as_posix()

    def doc_dir(rel: str) -> Path:
        if not rel:
            return workspace
        try:
            full = safe_path(workspace, rel)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        return full if full.is_dir() else full.parent

    def snapshot(directory: Path, buffers: dict[str, str]) -> Path:
        """Snapshot the project; returns the snapshot's project root."""
        snap_workspace, _ = make_snapshot(workspace, directory / "project", buffers)
        return directory / "project"

    def unmap(text: str, snap_root: Path) -> str:
        return text.replace(str(snap_root), str(root))

    # ── status ───────────────────────────────────────────────────────────────

    @app.get("/api/ai/status")
    def status():
        info: dict[str, Any] = {"userConfig": str(user_config_path())}
        try:
            s = settings()
        except LLMError as exc:
            return {**info, "enabled": False, "error": str(exc)}
        info.update(
            enabled=s.enabled,
            provider=s.provider,
            model=s.model,
            http=s.is_http,
            sources=s.sources,
        )
        if s.is_http:
            info.update(
                endpoint=s.resolved_base_url(),
                keyVariable=s.resolved_key_env(),
                keySet=bool(s.api_key()),
            )
        else:
            info["binary"] = "claude" if s.provider == "claude-code" else "codex"
            info["binaryFound"] = bool(shutil.which(info["binary"]))
        return info

    @app.post("/api/ai/ping")
    async def ping():
        s = enabled_settings()

        def run() -> dict[str, Any]:
            started = time.perf_counter()
            reply = llm_providers.get_provider(s).complete(
                "Reply with the single word: pong", [{"role": "user", "content": "ping"}]
            )
            return {"reply": reply.text.strip()[:80], "seconds": time.perf_counter() - started}

        try:
            return await asyncio.to_thread(run)
        except LLMError as exc:
            raise HTTPException(502, str(exc)) from exc

    # ── brief (available with AI off) ────────────────────────────────────────

    @app.get("/api/brief")
    def brief(path: str = ""):
        folder = doc_dir(path)
        layers = load_brief(folder, repo_root=root)
        own = folder / "_brief.md"
        return {
            "layers": [
                {
                    "path": api_path(layer.path),
                    "folder": layer.folder,
                    "text": layer.text,
                    "inherit": layer.inherit,
                }
                for layer in layers
            ],
            "create": None if own.exists() else api_path(own),
        }

    # ── inline actions ───────────────────────────────────────────────────────

    @app.post("/api/ai/inline")
    async def inline(req: InlineRequest):
        s = enabled_settings()
        from md_doc.config import render_brief

        try:
            system, message = prompts.inline_task(req.action, req.text, req.instruction)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        brief_text = render_brief(load_brief(doc_dir(req.path), repo_root=root))
        if brief_text:
            system += "\n\n## Project brief\n\n" + brief_text

        def run():
            return llm_providers.get_provider(s).complete(
                system, [{"role": "user", "content": message}]
            )

        try:
            reply = await asyncio.to_thread(run)
        except LLMError as exc:
            raise HTTPException(502, str(exc)) from exc
        from md_doc.llm.generate import _tidy

        text = _tidy(reply.text)
        if req.action == "explain":
            return {"answer": text}
        return {"replacement": text}

    # ── agent jobs ───────────────────────────────────────────────────────────

    def agent_task(req: AgentRequest, rel_doc: str | None, rel_folder: str) -> tuple[str, bool]:
        """(task text, read_only) for a request; paths are project-root relative."""
        target = rel_doc or rel_folder
        if req.preset == "ask":
            return prompts.ask_task(target, req.task or "Summarise this document."), True
        if req.preset == "review":
            if not rel_doc:
                raise HTTPException(400, "Open a document to review")
            return prompts.review_task(rel_doc, rel_doc, req.task), False
        if req.preset == "fix":
            task = prompts.fix_task(target, req.task)
            if req.lint_issues:
                listed = "\n".join(
                    f"- {i.get('path', '?')}: {i.get('severity', '')}: {i.get('message', '')}"
                    for i in req.lint_issues[:200]
                )
                task += f"\n\nThe editor's diagnostics currently list:\n{listed}"
            return task, False
        if not req.task.strip():
            raise HTTPException(400, "Type an instruction")
        context = f"The author is working on `{rel_doc}`. " if rel_doc else ""
        return f"{context}{req.task}", False

    def run_agent(job: dict[str, Any], req: AgentRequest, s, directory: Path) -> None:
        from md_doc.llm.agent import (
            WRITABLE_SUFFIXES,
            AgentCancelled,
            AgentOptions,
            ToolBox,
            build_system,
            run_cli_agent,
            run_tool_loop,
        )

        job["state"] = "running"
        try:
            snap_root = snapshot(directory, req.buffers)
            rel_doc = None
            if req.path:
                rel_doc = (workspace.relative_to(root) / req.path).as_posix()
            folder = doc_dir(req.path) if req.scope == "folder" else workspace
            snap_write = snap_root / folder.relative_to(root)
            rel_folder = folder.relative_to(root).as_posix() or "."
            task, read_only = agent_task(req, rel_doc, rel_folder)

            def text_files() -> dict[Path, bytes]:
                found = {}
                for p in snap_write.rglob("*"):
                    rel = p.relative_to(snap_write)
                    if any(part.startswith(".") for part in rel.parts):
                        continue
                    if p.is_file() and p.suffix.lower() in WRITABLE_SUFFIXES:
                        try:
                            found[p] = p.read_bytes()
                        except OSError:
                            continue
                return found

            before = text_files()
            opts = AgentOptions(
                read_root=snap_root,
                write_root=snap_write,
                yes=True,  # writes only reach the snapshot; the user reviews the diff
                read_only=read_only,
                echo=lambda _t: None,
            )
            target = snap_root / rel_doc if rel_doc else snap_write

            def on_event(event: dict[str, Any]) -> None:
                event = {
                    k: (unmap(v, snap_root) if isinstance(v, str) else v) for k, v in event.items()
                }
                job["events"].append(event)

            conversation = req.conversation or secrets.token_urlsafe(12)
            job["conversation"] = conversation
            history = jobs.conversations.get(conversation, [])
            if s.is_http:
                provider = llm_providers.get_provider(s)
                system = build_system(opts, target, cli=False)
                answer, messages = run_tool_loop(
                    provider,
                    system,
                    task,
                    ToolBox(opts),
                    max_steps=s.agent_max_steps,
                    history=history,
                    on_event=on_event,
                    should_stop=lambda: job["stop"],
                    echo=lambda _t: None,
                )
                jobs.conversations[conversation] = messages
            else:
                system = build_system(opts, target, cli=True)
                prior = "\n\n".join(f"{role}: {text}" for role, text in history)
                full = f"Earlier in this conversation:\n{prior}\n\nNow: {task}" if prior else task

                def keep(proc) -> None:
                    job["process"] = proc

                on_event({"type": "text", "text": f"Handed to {s.provider}…"})
                code, output = run_cli_agent(  # type: ignore[misc]
                    s, system, full, opts, capture=True, on_process=keep
                )
                job.pop("process", None)
                if job["stop"]:
                    raise AgentCancelled("stopped")
                if code:
                    raise LLMError(f"{s.provider} exited {code}: {output.strip()[-600:]}")
                answer = output.strip()
                jobs.conversations[conversation] = history + [("User", task), ("Assistant", answer)]
            job["answer"] = unmap(answer, snap_root)

            proposals = []
            for p, data in sorted(text_files().items()):
                old = before.get(p)
                if old == data or len(data) > MAX_PROPOSAL_BYTES:
                    continue
                real = root / p.relative_to(snap_root)
                proposals.append(
                    {
                        "path": api_path(real),
                        "status": "modified" if old is not None else "added",
                        "base": unmap(old.decode("utf-8", "replace"), snap_root) if old else "",
                        "content": unmap(data.decode("utf-8", "replace"), snap_root),
                        "creatable": old is not None or p.suffix.lower() in CREATABLE_SUFFIXES,
                    }
                )
            job["proposals"] = proposals
            job["state"] = "done"
        except AgentCancelled:
            job["state"] = "cancelled"
        except HTTPException as exc:
            job["state"], job["error"] = "failed", str(exc.detail)
        except LLMError as exc:
            job["state"], job["error"] = "failed", str(exc)
        except (ValueError, OSError) as exc:
            job["state"], job["error"] = "failed", f"{type(exc).__name__}: {exc}"
        finally:
            shutil.rmtree(directory, ignore_errors=True)

    @app.post("/api/ai/jobs")
    async def create_agent_job(req: AgentRequest):
        s = enabled_settings()
        check_buffers(req.buffers)
        if req.path:
            doc_dir(req.path)  # validates the path
        job = jobs.new("agent", preset=req.preset)
        directory = Path(tempfile.mkdtemp(prefix="ai-", dir=build_root))
        start(run_agent, job, req, s, directory)
        return JSONResponse(jobs.public(job), status_code=202)

    @app.get("/api/ai/jobs/{identifier}")
    def get_agent_job(identifier: str, after: int = 0):
        job = jobs.jobs.get(identifier)
        if job is None:
            raise HTTPException(404, "Assistant request expired")
        return jobs.public(job, max(0, after))

    @app.delete("/api/ai/jobs/{identifier}")
    def cancel_agent_job(identifier: str):
        job = jobs.jobs.get(identifier)
        if job is None:
            raise HTTPException(404, "Assistant request expired")
        job["stop"] = True
        proc = job.get("process")
        if proc is not None and proc.poll() is None:
            proc.terminate()
        return {"ok": True}

    # ── build-time directives ────────────────────────────────────────────────

    def directive_events(req: DocumentRequest, mode: str, directory: Path) -> tuple[list, Path]:
        from md_doc.renderer import render

        snap_root = snapshot(directory, req.buffers)
        doc = snap_root / workspace.relative_to(root) / req.path
        if doc.suffix != ".md" or not doc.is_file():
            raise HTTPException(400, "Choose a Markdown document")
        events: list[dict[str, Any]] = []
        render(doc, repo_root=snap_root, ai=mode, ai_refresh=req.refresh, ai_events=events)
        return events, snap_root

    def summary(events: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "total": len(events),
            "missing": sum(e["status"] == "missing" for e in events),
            "items": [
                {"kind": e["kind"], "prompt": e["prompt"][:200], "status": e["status"]}
                for e in events
            ],
        }

    @app.post("/api/ai/directives")
    async def directives(req: DocumentRequest):
        check_buffers(req.buffers)
        try:
            ai_on = settings().enabled
        except LLMError:
            ai_on = False

        def run():
            with tempfile.TemporaryDirectory(prefix="ai-scan-", dir=build_root) as directory:
                events, _ = directive_events(req, "cache", Path(directory))
                return events

        try:
            events = await asyncio.to_thread(run)
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001 - template errors etc. surface in preview
            return {"total": 0, "missing": 0, "items": [], "error": str(exc), "enabled": ai_on}
        return {**summary(events), "enabled": ai_on}

    def run_generate(job: dict[str, Any], req: DocumentRequest, directory: Path) -> None:
        job["state"] = "running"
        try:
            events, snap_root = directive_events(req, "generate", directory)
            cache = snap_root / ".md-doc" / "ai-cache"
            target = root / ".md-doc" / "ai-cache"
            written = []
            wanted = {e["key"] for e in events if e["status"] == "generated"}
            for key in sorted(wanted):
                entry = cache / f"{key}.json"
                if entry.is_file():
                    target.mkdir(parents=True, exist_ok=True)
                    atomic_write(target / entry.name, unmap(entry.read_text(), snap_root))
                    written.append(key)
            job["generated"] = written
            job["answer"] = f"Generated {len(written)} part(s)."
            job["summary"] = summary(events)
            job["state"] = "done"
        except HTTPException as exc:
            job["state"], job["error"] = "failed", str(exc.detail)
        except Exception as exc:  # noqa: BLE001 - reported to the browser
            job["state"], job["error"] = "failed", str(exc)
        finally:
            shutil.rmtree(directory, ignore_errors=True)

    @app.post("/api/ai/generate")
    async def generate(req: DocumentRequest):
        enabled_settings()
        check_buffers(req.buffers)
        job = jobs.new("generate")
        directory = Path(tempfile.mkdtemp(prefix="ai-gen-", dir=build_root))
        start(run_generate, job, req, directory)
        return JSONResponse(jobs.public(job), status_code=202)
