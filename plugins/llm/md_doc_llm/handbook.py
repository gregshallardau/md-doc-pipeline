"""Serve the md-doc handbook to the model a section at a time.

The handbook (``docs/handbook.md``) is the authoring prompt, but at ~100k tokens it is too
big to send whole, so the system prompt carries its authoring rules and contents and the
agent asks for the sections it needs.
"""

from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path

_ANCHOR_RE = re.compile(r'^<a id="([^"]+)"></a>\s*$')
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
_FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")


#: Overrides where the handbook is read from (tests, or an install without a checkout).
HANDBOOK_ENV = "MD_DOC_HANDBOOK"


def handbook_path() -> Path | None:
    """``docs/handbook.md`` of the md-doc checkout this plugin is installed from.

    First-party plugins are installed from a repository checkout (``uv sync``), so the
    handbook sits beside them: ``<checkout>/plugins/llm/md_doc_llm`` → ``<checkout>/docs``.
    ``$MD_DOC_HANDBOOK`` names another copy.
    """
    explicit = os.environ.get(HANDBOOK_ENV)
    candidates = [Path(explicit).expanduser()] if explicit else []
    here = Path(__file__).resolve().parent
    candidates.append(here.parents[2] / "docs" / "handbook.md")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


@lru_cache(maxsize=1)
def _lines() -> tuple[str, ...]:
    path = handbook_path()
    if path is None:
        return ()
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"^---\n.*?\n---\n", "", text, count=1, flags=re.DOTALL)
    text = text.replace("{% raw %}", "").replace("{% endraw %}", "")
    return tuple(text.split("\n"))


@lru_cache(maxsize=1)
def _index() -> tuple[tuple[str, str, int, int], ...]:
    """(anchor, heading text, heading level, line index) for each heading outside code."""
    lines = _lines()
    out: list[tuple[str, str, int, int]] = []
    fence: str | None = None
    pending_anchor: str | None = None
    for i, line in enumerate(lines):
        m = _FENCE_RE.match(line)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
            continue
        if m:
            fence = m.group(1)
            continue
        a = _ANCHOR_RE.match(line)
        if a:
            pending_anchor = a.group(1)
            continue
        h = _HEADING_RE.match(line)
        if h:
            slug = re.sub(r"[^a-z0-9]+", "-", h.group(2).lower()).strip("-")
            out.append((pending_anchor or slug, h.group(2), len(h.group(1)), i))
            pending_anchor = None
        elif line.strip():
            pending_anchor = None
    return tuple(out)


def available() -> bool:
    return bool(_lines())


def section(name: str) -> str | None:
    """Text of the section whose anchor or heading matches *name* (``#`` optional)."""
    key = name.strip().lstrip("#").strip().lower()
    index = _index()
    lines = _lines()
    for pos, (anchor, heading, level, start) in enumerate(index):
        if key in (anchor.lower(), heading.lower()):
            end = len(lines)
            for _a, _h, lvl, line_no in index[pos + 1 :]:
                if lvl <= level:
                    end = line_no
                    break
            return "\n".join(ln for ln in lines[start:end] if not _ANCHOR_RE.match(ln)).strip()
    return None


def contents(max_level: int = 3) -> str:
    """An outline of anchors the agent can request, one per line."""
    rows = []
    for anchor, heading, level, _ in _index():
        if 2 <= level <= max_level:
            rows.append(f"{'  ' * (level - 2)}- {heading}  [{anchor}]")
    return "\n".join(rows)


def authoring_rules() -> str:
    return section("Using this handbook with a draft") or ""
