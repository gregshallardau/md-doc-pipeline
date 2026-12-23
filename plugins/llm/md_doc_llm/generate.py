"""Build-time generation: the ``<!-- ai: … -->`` directive and the Jinja ``ai()`` function.

Results are cached under ``<repo root>/.md-doc/ai-cache/`` keyed on the prompt, its
context, the ``brief`` and the document metadata — not on the model — so a cached result
is reused by anyone who builds the project, with or without LLM access.

The model is called only when the render's mode allows side effects (``md-doc build`` and
``export``: ``DocumentContext.allow_side_effects``) and the ``llm`` switch is on. Previews,
``md-doc lint --render`` and the editor read the cache only. ``--ai-refresh`` (the
``ai_refresh`` build option) regenerates.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import tempfile
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from md_doc.api import DirectiveCall, DocumentContext

from .prompts import GENERATION_PROMPT_VERSION, brief_of, generation_system
from .settings import LLMError

logger = logging.getLogger(__name__)

CACHE_DIR = Path(".md-doc") / "ai-cache"
#: Glob of the cache files, relative to the project root (copied into editor previews).
CACHE_GLOB = ".md-doc/ai-cache/*.json"
CONTEXTS = ("document", "section", "none")
OPTIONS = frozenset({"context"})
#: Metadata keys sent with (and keyed into) every generation.
METADATA_KEYS = ("title", "product", "document_type", "author", "audience")
#: The build option ``--ai-refresh`` as ``DocumentContext.options`` names it.
REFRESH_OPTION = "ai_refresh"

_OUTER_FENCE_RE = re.compile(r"^```[a-zA-Z]*\n(.*)\n```$", re.DOTALL)
_STATE_KEY = "generator"


class GenerationError(LLMError):
    """A directive is malformed or its generation failed."""


def directive_problems(call: DirectiveCall) -> list[str]:
    """What is wrong with an ``ai`` directive (beyond the syntax the core checks)."""
    problems: list[str] = []
    for key, value in call.options.items():
        if key not in OPTIONS:
            problems.append(f"unknown ai option '{key}' (known: {', '.join(sorted(OPTIONS))})")
        elif value not in CONTEXTS:
            problems.append(f"ai context must be one of {list(CONTEXTS)}")
    if not call.argument:
        problems.append("ai directive has an empty prompt")
    return problems


def _tidy(response: str) -> str:
    """The reply without surrounding whitespace or one outer code fence."""
    text = response.strip()
    m = _OUTER_FENCE_RE.match(text)
    return m.group(1).strip() if m else text


class Generator:
    """Generates (or looks up) the ``ai`` parts of one document render.

    With *may_call* false (previews, lint, the editor) only the cache is read.
    *events* receives one ``{"kind", "prompt", "status", "key"}`` record per directive or
    ``ai()`` call; status is ``cached``, ``missing`` or ``generated``.
    """

    def __init__(
        self,
        doc_path: Path,
        repo_root: Path,
        config: Mapping[str, Any],
        *,
        may_call: bool = False,
        refresh: bool = False,
        events: list[dict[str, Any]] | None = None,
    ) -> None:
        from .settings import resolve_settings

        self.doc_path = doc_path
        self.repo_root = repo_root
        self.may_call = may_call
        self.refresh = refresh and may_call
        self.settings = resolve_settings(config)
        self.brief = brief_of(config)
        self.metadata = {k: str(config[k]) for k in METADATA_KEYS if config.get(k)}
        self._provider: Any = None
        self.misses = 0
        self.events = events if events is not None else []

    # -- cache ---------------------------------------------------------------
    def cache_dir(self) -> Path:
        return self.repo_root / CACHE_DIR

    def key(self, prompt: str, context: str) -> str:
        payload = json.dumps(
            [GENERATION_PROMPT_VERSION, prompt, context, self.brief, self.metadata],
            ensure_ascii=False,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def _read(self, key: str) -> str | None:
        try:
            data = json.loads((self.cache_dir() / f"{key}.json").read_text(encoding="utf-8"))
            return str(data["response"])
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def _write(self, key: str, prompt: str, context: str, response: str) -> None:
        directory = self.cache_dir()
        directory.mkdir(parents=True, exist_ok=True)
        try:
            doc = self.doc_path.relative_to(self.repo_root).as_posix()
        except ValueError:
            doc = str(self.doc_path)
        entry = {
            "doc": doc,
            "prompt": prompt,
            "context_sha256": hashlib.sha256(context.encode("utf-8")).hexdigest(),
            "response": response,
            "provider": self.settings.provider,
            "model": self.settings.model,
            "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        fd, tmp = tempfile.mkstemp(dir=directory, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(entry, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp, directory / f"{key}.json")

    # -- generation ----------------------------------------------------------
    def generate(self, prompt: str, context: str, *, kind: str) -> str | None:
        """The text for one ``ai`` part, or ``None`` when it cannot be had here."""
        key = self.key(prompt, context)
        record = {"kind": kind, "prompt": prompt, "status": "cached", "key": key}
        self.events.append(record)
        if not self.refresh:
            cached = self._read(key)
            if cached is not None:
                return cached
        if not self.may_call or not self.settings.enabled:
            record["status"] = "missing"
            self.misses += 1
            # A build with the switch off is worth a warning; previews and lint are not
            # (the lint rule reports documents with nothing cached itself).
            log = logger.warning if self.may_call else logger.debug
            log(
                "%s: no cached result for ai %s %r and the LLM is off — rendering %s",
                self.doc_path.name,
                kind,
                prompt[:60],
                "the original text" if kind == "block" else "nothing",
            )
            return None
        if self._provider is None:
            from . import providers

            self._provider = providers.get_provider(self.settings)
        user = prompt if not context else f"{prompt}\n\n<context>\n{context}\n</context>"
        system = generation_system(self.brief, self.metadata)
        try:
            reply = self._provider.complete(system, [{"role": "user", "content": user}])
        except LLMError as exc:
            raise GenerationError(f"ai {kind} {prompt[:60]!r}: {exc}") from exc
        text = _tidy(reply.text)
        record["status"] = "generated"
        if self.settings.cache:
            self._write(key, prompt, context, text)
        return text


def generator_for(ctx: DocumentContext) -> Generator:
    """The render's :class:`Generator`, shared by ``ai()`` and the directive via ``ctx.state``."""
    found = ctx.state.get(_STATE_KEY)
    if isinstance(found, Generator):
        return found
    generator = Generator(
        ctx.doc_path,
        ctx.repo_root,
        ctx.config,
        may_call=ctx.allow_side_effects,
        refresh=bool(ctx.option(REFRESH_OPTION, False)),
        events=ctx.state.setdefault("events", []),
    )
    ctx.state[_STATE_KEY] = generator
    return generator


def jinja_ai(ctx: DocumentContext, prompt: Any = "", context: Any = "") -> str:
    """``{{ ai("…") }}``: inline generation; *context* is optional literal text."""
    text = " ".join(str(prompt).split())
    result = generator_for(ctx).generate(text, str(context or ""), kind="call")
    return result or ""


def expand_directive(call: DirectiveCall, ctx: DocumentContext) -> str | None:
    """``<!-- ai: … -->`` and the ``<!-- ai: … -->`` … ``<!-- /ai -->`` block."""
    problems = directive_problems(call)
    if problems:
        raise GenerationError(f"line {call.line} of the rendered document: {problems[0]}")
    if call.body is not None:
        context, kind = call.body.strip(), "block"
    else:
        choice = call.options.get("context", "document")
        context = {"none": "", "section": call.section}.get(choice, call.document)
        kind = "directive"
    # None keeps a block's own text and drops a single directive.
    return generator_for(ctx).generate(call.argument, context.strip(), kind=kind)


def cache_entries(repo_root: Path) -> list[tuple[Path, dict[str, Any]]]:
    """``(file, entry)`` for each cached generation under *repo_root*."""
    directory = repo_root / CACHE_DIR
    entries = []
    for path in sorted(directory.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            entries.append((path, data))
    return entries
