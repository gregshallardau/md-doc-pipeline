"""Build-time generation: ``<!-- ai: … -->`` directives and the Jinja ``ai()`` function.

Results are cached under ``<repo root>/.md-doc/ai-cache/`` keyed on the prompt, its
context and the folder brief — not on the model — so a cached result is reused by anyone
who builds the project, with or without LLM access. ``--ai-refresh`` regenerates.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .prompts import GENERATION_PROMPT_VERSION, generation_system
from .settings import LLMError

logger = logging.getLogger(__name__)

CACHE_DIR = Path(".md-doc") / "ai-cache"
CONTEXTS = ("document", "section", "none")

_OPEN_RE = re.compile(r"^\s*<!--\s*ai(?=[\s:])")
_DIRECTIVE_RE = re.compile(
    r"^\s*<!--\s*ai((?:\s+[a-z_]+=[^\s:]+)*)\s*:(.*?)-->\s*$", re.DOTALL | re.IGNORECASE
)
_CLOSE_RE = re.compile(r"^\s*<!--\s*/ai\s*-->\s*$")
_FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_HEADING_RE = re.compile(r"^(#{1,6})\s")
_BLANK_MARKER_RE = re.compile(r"[ \t]*<!-- md-doc-blank -->[ \t]*\n?")
_OUTER_FENCE_RE = re.compile(r"^```[a-zA-Z]*\n(.*)\n```$", re.DOTALL)


class GenerationError(LLMError):
    """A directive is malformed or its generation failed."""


@dataclass
class Directive:
    start: int  # first line index of the opening comment
    end: int  # line index after the directive (after <!-- /ai --> for a block)
    prompt: str
    options: dict[str, str]
    body: str | None  # enclosed text for the block form


def _code_mask(lines: list[str]) -> list[bool]:
    mask = []
    fence: str | None = None
    for line in lines:
        m = _FENCE_RE.match(line)
        if fence:
            mask.append(True)
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
        elif m:
            fence = m.group(1)
            mask.append(True)
        else:
            mask.append(False)
    return mask


def parse_directives(text: str) -> tuple[list[Directive], list[tuple[int, str]]]:
    """Find directives outside code fences. Returns (directives, [(line no, problem)])."""
    lines = text.split("\n")
    code = _code_mask(lines)
    found: list[Directive] = []
    problems: list[tuple[int, str]] = []
    i = 0
    while i < len(lines):
        if code[i]:
            i += 1
            continue
        if _CLOSE_RE.match(lines[i]):
            problems.append((i + 1, "`<!-- /ai -->` without an opening `<!-- ai: … -->`"))
            i += 1
            continue
        if not _OPEN_RE.match(lines[i]):
            i += 1
            continue
        j = i
        while j < len(lines) and "-->" not in lines[j]:
            j += 1
        if j >= len(lines):
            problems.append((i + 1, "unclosed `<!-- ai:` comment"))
            break
        raw = "\n".join(lines[i : j + 1])
        m = _DIRECTIVE_RE.match(raw)
        if not m:
            problems.append((i + 1, "malformed ai directive; expected `<!-- ai: prompt -->`"))
            i = j + 1
            continue
        options = dict(opt.split("=", 1) for opt in m.group(1).split())
        prompt = " ".join(m.group(2).split())
        for key, value in options.items():
            if key != "context":
                problems.append((i + 1, f"unknown ai option '{key}' (known: context)"))
            elif value not in CONTEXTS:
                problems.append((i + 1, f"ai context must be one of {list(CONTEXTS)}"))
        if not prompt:
            problems.append((i + 1, "ai directive has an empty prompt"))
        # A block runs to the next <!-- /ai --> that comes before another directive.
        body = None
        end = j + 1
        k = j + 1
        while k < len(lines):
            if not code[k] and _OPEN_RE.match(lines[k]):
                break
            if not code[k] and _CLOSE_RE.match(lines[k]):
                body = "\n".join(lines[j + 1 : k]).strip("\n")
                end = k + 1
                break
            k += 1
        found.append(Directive(i, end, prompt, options, body))
        i = end
    return found, problems


def _section_of(lines: list[str], at: int) -> str:
    """The heading section containing line *at* (heading to the next same-or-higher one)."""
    code = _code_mask(lines)
    start, level = 0, 7
    for i in range(at, -1, -1):
        m = None if code[i] else _HEADING_RE.match(lines[i])
        if m:
            start, level = i, len(m.group(1))
            break
    end = len(lines)
    for i in range(at + 1, len(lines)):
        m = None if code[i] else _HEADING_RE.match(lines[i])
        if m and len(m.group(1)) <= level:
            end = i
            break
    return "\n".join(lines[start:end])


def _clean(text: str) -> str:
    return _BLANK_MARKER_RE.sub("", text).strip()


def _tidy(response: str) -> str:
    text = response.strip()
    m = _OUTER_FENCE_RE.match(text)
    return m.group(1).strip() if m else text


class Generator:
    """Expands directives for one document render.

    *mode* ``generate`` calls the model on a cache miss (when the ``llm`` switch is on);
    ``cache`` only ever reads the cache — used by lint, the editor and previews.
    """

    def __init__(
        self,
        doc_path: Path,
        repo_root: Path,
        config: dict[str, Any],
        *,
        mode: str = "cache",
        refresh: bool = False,
        events: list[dict[str, Any]] | None = None,
    ) -> None:
        from ..config import load_brief, render_brief
        from .settings import resolve_settings

        self.doc_path = doc_path
        self.repo_root = repo_root
        self.mode = mode
        self.refresh = refresh and mode == "generate"
        self.settings = resolve_settings(config)
        self.brief = render_brief(load_brief(doc_path, repo_root=repo_root))
        self.metadata = {
            k: str(config[k])
            for k in ("title", "product", "document_type", "author", "audience")
            if config.get(k)
        }
        self._provider: Any = None
        self.misses = 0
        #: One record per directive / ai() call: kind, prompt, status (cached|missing|generated).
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
        except (OSError, ValueError, KeyError):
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
        key = self.key(prompt, context)
        record = {"kind": kind, "prompt": prompt, "status": "cached", "key": key}
        self.events.append(record)
        if not self.refresh:
            cached = self._read(key)
            if cached is not None:
                return cached
        if self.mode != "generate" or not self.settings.enabled:
            record["status"] = "missing"
            self.misses += 1
            # A build with the switch off is worth a warning; lint and previews
            # (cache mode) are not — lint reports missing results itself.
            log = logger.warning if self.mode == "generate" else logger.debug
            log(
                "%s: no cached result for ai %s %r and the LLM is off — rendering %s",
                self.doc_path.name,
                kind,
                prompt[:60],
                "the original text" if kind == "block" else "nothing",
            )
            return None
        if self._provider is None:
            from .providers import get_provider

            self._provider = get_provider(self.settings)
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

    def jinja_ai(self, prompt: Any = "", context: str = "") -> str:
        """``{{ ai("…") }}`` — inline generation; *context* is optional literal text."""
        result = self.generate(" ".join(str(prompt).split()), str(context or ""), kind="call")
        return result or ""

    def expand(self, body: str) -> str:
        directives, problems = parse_directives(body)
        if problems:
            line, message = problems[0]
            raise GenerationError(f"line {line} of the rendered body: {message}")
        if not directives:
            return body
        lines = body.split("\n")
        without = _clean(
            "\n".join(
                ln
                for idx, ln in enumerate(lines)
                if not any(d.start <= idx < d.end and d.body is None for d in directives)
            )
        )
        out: list[str] = []
        cursor = 0
        for d in directives:
            out.extend(lines[cursor : d.start])
            if d.body is not None:
                context = _clean(d.body)
                kind = "block"
            else:
                choice = d.options.get("context", "document")
                context = (
                    ""
                    if choice == "none"
                    else _clean(_section_of(lines, d.start)) if choice == "section" else without
                )
                kind = "directive"
            result = self.generate(d.prompt, context, kind=kind)
            if result is None:
                if d.body is not None:
                    out.append(d.body)  # keep the source text rather than lose it
            else:
                out.append(result)
            cursor = d.end
        out.extend(lines[cursor:])
        return "\n".join(out)


class LazyGenerator:
    """The Jinja ``ai`` global: builds the :class:`Generator` on first use."""

    def __init__(self, doc_path: Path, repo_root: Path, config: dict[str, Any], **kw: Any):
        self._args = (doc_path, repo_root, config)
        self._kw = kw
        self._gen: Generator | None = None

    def get(self) -> Generator:
        if self._gen is None:
            self._gen = Generator(*self._args, **self._kw)
        return self._gen

    def __call__(self, prompt: Any = "", context: str = "") -> str:
        return self.get().jinja_ai(prompt, context)


_ANY_DIRECTIVE_RE = re.compile(r"<!--\s*/?ai[\s:-]")


def has_ai_directive(text: str) -> bool:
    """Cheap pre-check: could *text* contain an ``<!-- ai: … -->`` directive?"""
    return "<!--" in text and bool(_ANY_DIRECTIVE_RE.search(text))


def cache_entries(repo_root: Path) -> list[tuple[Path, dict[str, Any]]]:
    directory = repo_root / CACHE_DIR
    entries = []
    for path in sorted(directory.glob("*.json")):
        try:
            entries.append((path, json.loads(path.read_text(encoding="utf-8"))))
        except (OSError, ValueError):
            continue
    return entries
