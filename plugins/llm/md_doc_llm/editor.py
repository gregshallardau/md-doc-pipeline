"""The AI assistant's routes in the browser editor (``/api/plugins/llm/…``).

Safety model: AI never writes the author's files. Every run works in an isolated snapshot
(the project plus unsaved buffers, ``EditorContext.snapshot``). Files the model changes
there come back as *proposals* that the browser shows as a diff and applies to editor
buffers; the editor's normal Save then writes them with its usual revision checks and
history. The one exception is the generation cache (``.md-doc/ai-cache/*.json``):
content-addressed results that are never authored by hand, copied into the project by
"Generate".

Every route needs the editor session token (the editor checks it for all plugin routes).
"""

from __future__ import annotations

import asyncio
import os
import secrets
import shutil
import tempfile
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal

from md_doc.api import EditorContext, load_config, render_document
from pydantic import BaseModel, Field  # the editor's own dependency (this module is editor-only)

from . import prompts
from .generate import CACHE_DIR, _tidy
from .settings import LLMError, LLMSettings, resolve_settings, user_config_path

MAX_BUFFERS = 100
MAX_ACTIVE_JOBS = 4
JOB_TTL_SECONDS = 1800
MAX_CONVERSATIONS = 50
MAX_PROPOSAL_BYTES = 2 * 1024 * 1024
#: Files the browser can create from an accepted proposal (the editor's "new file" action).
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
        from fastapi import HTTPException

        with self.lock:
            self.prune()
            if self.active() >= MAX_ACTIVE_JOBS:
                raise HTTPException(429, "The assistant is busy; wait for a running request")
            identifier = secrets.token_urlsafe(18)
            job: dict[str, Any] = {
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

    @staticmethod
    def public(job: dict[str, Any], after: int = 0) -> dict[str, Any]:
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
            "summary": job.get("summary"),
        }


def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(content)
    os.replace(tmp, path)


def routes(ctx: EditorContext) -> Any:
    """The assistant's FastAPI router (mounted at ``/api/plugins/llm``)."""
    from fastapi import APIRouter, HTTPException
    from fastapi.responses import JSONResponse

    workspace = ctx.workspace.resolve()
    root = ctx.project_root.resolve()
    if not workspace.is_relative_to(root):
        root = workspace
    jobs = AssistantJobs()
    router = APIRouter()

    # ── helpers ──────────────────────────────────────────────────────────────

    def start(target: Callable[..., None], *args: Any) -> None:
        """Run a job on its own thread, independent of any request's event loop."""
        threading.Thread(target=target, args=args, daemon=True, name="md-doc-ai").start()

    def settings() -> LLMSettings:
        return resolve_settings(load_config(workspace) if workspace.exists() else {})

    def enabled_settings() -> LLMSettings:
        try:
            return settings().require_enabled()
        except LLMError as exc:
            raise HTTPException(409, str(exc)) from exc

    def check_buffers(buffers: dict[str, str]) -> None:
        if len(buffers) > MAX_BUFFERS:
            raise HTTPException(413, f"At most {MAX_BUFFERS} unsaved buffers can be included")

    def api_path(real: Path) -> str:
        """Editor path for a real project file (workspace-relative or ``project:``)."""
        if real.is_relative_to(workspace):
            return real.relative_to(workspace).as_posix()
        return "project:" + real.relative_to(root).as_posix()

    def resolve(rel: str) -> Path:
        try:
            return ctx.resolve(rel)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

    def doc_dir(rel: str) -> Path:
        if not rel:
            return workspace
        full = resolve(rel)
        return full if full.is_dir() else full.parent

    def snapshot(directory: Path, buffers: dict[str, str]) -> Path:
        """Snapshot the project; returns the snapshot's project root."""
        if ctx.snapshot is None:
            raise HTTPException(501, "This editor cannot make snapshots for plugins")
        return ctx.snapshot(directory / "project", buffers)

    def unmap(text: str, snap_root: Path) -> str:
        return text.replace(str(snap_root), str(root))

    def scratch(prefix: str) -> Path:
        return Path(tempfile.mkdtemp(prefix=prefix))

    # ── status ───────────────────────────────────────────────────────────────

    @router.get("/status")
    def status() -> dict[str, Any]:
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

    @router.post("/ping")
    async def ping() -> dict[str, Any]:
        s = enabled_settings()

        def run() -> dict[str, Any]:
            from . import providers

            started = time.perf_counter()
            reply = providers.get_provider(s).complete(
                "Reply with the single word: pong", [{"role": "user", "content": "ping"}]
            )
            return {"reply": reply.text.strip()[:80], "seconds": time.perf_counter() - started}

        try:
            return await asyncio.to_thread(run)
        except LLMError as exc:
            raise HTTPException(502, str(exc)) from exc

    # ── brief (available with AI off) ────────────────────────────────────────

    @router.get("/brief")
    def brief(path: str = "") -> dict[str, Any]:
        """The ``brief`` that applies at *path*, and whether the document itself sets it."""
        target = resolve(path) if path else workspace
        text = prompts.brief_of(load_config(target, repo_root=root))
        folder_text = text
        if target.is_file():
            folder_text = prompts.brief_of(load_config(target.parent, repo_root=root))
        return {"brief": text, "fromDocument": target.is_file() and text != folder_text}

    # ── inline actions ───────────────────────────────────────────────────────

    @router.post("/inline")
    async def inline(req: InlineRequest) -> dict[str, Any]:
        s = enabled_settings()
        try:
            system, message = prompts.inline_task(req.action, req.text, req.instruction)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        target = resolve(req.path) if req.path else workspace
        system = prompts.with_brief(system, prompts.brief_of(load_config(target, repo_root=root)))

        def run() -> Any:
            from . import providers

            return providers.get_provider(s).complete(
                system, [{"role": "user", "content": message}]
            )

        try:
            reply = await asyncio.to_thread(run)
        except LLMError as exc:
            raise HTTPException(502, str(exc)) from exc
        text = _tidy(reply.text)
        return {"answer": text} if req.action == "explain" else {"replacement": text}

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

    def run_agent(job: dict[str, Any], req: AgentRequest, s: LLMSettings, scratch_dir: Path):
        from .agent import (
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
            snap_root = snapshot(scratch_dir, req.buffers)
            rel_doc = None
            if req.path:
                rel_doc = resolve(req.path).relative_to(root).as_posix()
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
                yes=True,  # writes only reach the snapshot; the author reviews the diff
                read_only=read_only,
                echo=lambda _t: None,
            )
            target = snap_root / rel_doc if rel_doc else snap_write

            def on_event(event: dict[str, Any]) -> None:
                job["events"].append(
                    {
                        k: (unmap(v, snap_root) if isinstance(v, str) else v)
                        for k, v in event.items()
                    }
                )

            conversation = req.conversation or secrets.token_urlsafe(12)
            job["conversation"] = conversation
            history = jobs.conversations.get(conversation, [])
            if s.is_http:
                from . import providers

                provider = providers.get_provider(s)
                system = build_system(opts, target, cli=False)
                answer, messages = run_tool_loop(
                    provider,
                    system,
                    task,
                    ToolBox(opts),
                    max_steps=s.agent_max_steps,
                    history=history,
                    on_event=on_event,
                    should_stop=lambda: bool(job["stop"]),
                    echo=lambda _t: None,
                )
                jobs.conversations[conversation] = messages
            else:
                system = build_system(opts, target, cli=True)
                prior = "\n\n".join(f"{role}: {text}" for role, text in history)
                full = f"Earlier in this conversation:\n{prior}\n\nNow: {task}" if prior else task

                def keep(proc: Any) -> None:
                    job["process"] = proc

                on_event({"type": "text", "text": f"Handed to {s.provider}…"})
                result = run_cli_agent(s, system, full, opts, capture=True, on_process=keep)
                code, output = result if isinstance(result, tuple) else (result, "")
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
            shutil.rmtree(scratch_dir, ignore_errors=True)

    @router.post("/jobs")
    async def create_agent_job(req: AgentRequest) -> Any:
        s = enabled_settings()
        check_buffers(req.buffers)
        if req.path:
            doc_dir(req.path)  # validates the path
        job = jobs.new("agent", preset=req.preset)
        start(run_agent, job, req, s, scratch("md-doc-ai-"))
        return JSONResponse(jobs.public(job), status_code=202)

    @router.get("/jobs/{identifier}")
    def get_agent_job(identifier: str, after: int = 0) -> dict[str, Any]:
        job = jobs.jobs.get(identifier)
        if job is None:
            raise HTTPException(404, "Assistant request expired")
        return jobs.public(job, max(0, after))

    @router.delete("/jobs/{identifier}")
    def cancel_agent_job(identifier: str) -> dict[str, Any]:
        job = jobs.jobs.get(identifier)
        if job is None:
            raise HTTPException(404, "Assistant request expired")
        job["stop"] = True
        proc = job.get("process")
        if proc is not None and proc.poll() is None:
            proc.terminate()
        return {"ok": True}

    # ── build-time directives ────────────────────────────────────────────────

    def directive_events(
        req: DocumentRequest, mode: Literal["build", "preview"], scratch_dir: Path
    ) -> tuple[list[dict[str, Any]], Path]:
        snap_root = snapshot(scratch_dir, req.buffers)
        doc = snap_root / resolve(req.path).relative_to(root)
        if doc.suffix != ".md" or not doc.is_file():
            raise HTTPException(400, "Choose a Markdown document")
        state: dict[str, dict[str, Any]] = {}
        render_document(
            doc,
            repo_root=snap_root,
            mode=mode,
            options={"ai_refresh": req.refresh},
            plugin_state=state,
        )
        return list(state.get(ctx.plugin, {}).get("events", [])), snap_root

    def summary(events: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "total": len(events),
            "missing": sum(e["status"] == "missing" for e in events),
            "items": [
                {"kind": e["kind"], "prompt": e["prompt"][:200], "status": e["status"]}
                for e in events
            ],
        }

    @router.post("/directives")
    async def directives(req: DocumentRequest) -> dict[str, Any]:
        check_buffers(req.buffers)
        try:
            ai_on = settings().enabled
        except LLMError:
            ai_on = False

        def run() -> list[dict[str, Any]]:
            directory = scratch("md-doc-ai-scan-")
            try:
                return directive_events(req, "preview", directory)[0]
            finally:
                shutil.rmtree(directory, ignore_errors=True)

        try:
            events = await asyncio.to_thread(run)
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001 - template errors etc. surface in preview
            return {"total": 0, "missing": 0, "items": [], "error": str(exc), "enabled": ai_on}
        return {**summary(events), "enabled": ai_on}

    def run_generate(job: dict[str, Any], req: DocumentRequest, scratch_dir: Path) -> None:
        job["state"] = "running"
        try:
            events, snap_root = directive_events(req, "build", scratch_dir)
            cache = snap_root / CACHE_DIR
            target = root / CACHE_DIR
            written = []
            wanted = {e["key"] for e in events if e["status"] == "generated"}
            with ctx.write_lock:
                for key in sorted(wanted):
                    entry = cache / f"{key}.json"
                    if entry.is_file():
                        _atomic_write(target / entry.name, unmap(entry.read_text(), snap_root))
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
            shutil.rmtree(scratch_dir, ignore_errors=True)

    @router.post("/generate")
    async def generate(req: DocumentRequest) -> Any:
        enabled_settings()
        check_buffers(req.buffers)
        job = jobs.new("generate")
        start(run_generate, job, req, scratch("md-doc-ai-gen-"))
        return JSONResponse(jobs.public(job), status_code=202)

    return router
