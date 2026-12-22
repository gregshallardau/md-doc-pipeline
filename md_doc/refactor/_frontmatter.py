"""Frontmatter keys repeated across a folder's documents, suggested for its ``_meta.yml``.

A key with the same value in every document under a folder moves to that folder's
``_meta.yml``. When at least :data:`SHARE` of the documents agree and the rest set
their own value, it moves *with overrides*: the documents that differ keep their
key, which still wins over ``_meta.yml``. A key missing from any document is never
suggested, since that document would start inheriting it.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

import yaml

from ._detect import Group, Occurrence, Part
from ._text import Doc, Unit

SHARE = 0.75
# Read straight from a document's frontmatter by `md-doc export`, so they cannot move.
EXCLUDED = {"export_path", "export_filename", "export_format"}


def _value_id(value: Any) -> str:
    return json.dumps(value, sort_keys=True, default=str)


def _load(text: str) -> dict[str, Any] | None:
    try:
        data = yaml.safe_load(text) if text.strip() else {}
    except yaml.YAMLError:
        return None
    return data if isinstance(data, dict) else None


def key_span(lines: list[str], first: int, last: int, key: str) -> tuple[int, int] | None:
    """Line range ``[start, end)`` of top-level ``key`` between lines ``first`` and ``last``."""
    start = None
    for i in range(first, last):
        line = lines[i].rstrip("\r")
        head = line.split(":", 1)[0].strip().strip("\"'")
        if line[:1] not in {" ", "\t", "#", "-", ""} and ":" in line and head == key:
            start = i
            break
    if start is None:
        return None
    end = start + 1
    while end < last:
        line = lines[end].rstrip("\r")
        if (
            line
            and line[:1] not in {" ", "\t"}
            and not line.startswith(("- ", "-\t"))
            and line != "-"
        ):
            break
        end += 1
    while end - 1 > start and not lines[end - 1].strip():
        end -= 1  # leave blank lines that separate keys alone
    return start, end


def remove_key(text: str, key: str, frontmatter: bool) -> tuple[int, int] | None:
    """Character span that removes ``key`` from YAML ``text`` (a document or ``_meta.yml``).

    With ``frontmatter`` the YAML sits between the leading ``---`` lines, and when the
    key is the only one the whole block goes. ``None`` if the key cannot be cut out
    cleanly (the rest must parse to the same mapping without it).
    """
    lines = text.split("\n")
    close = -1
    starts = [0]
    for line in lines[:-1]:
        starts.append(starts[-1] + len(line) + 1)
    if frontmatter:
        if not lines or lines[0].rstrip("\r").strip() != "---":
            return None
        close = next(
            (i for i in range(1, len(lines)) if lines[i].rstrip("\r").strip() == "---"), -1
        )
        if close < 0:
            return None
        first, last = 1, close
    else:
        first, last = 0, len(lines)
    span = key_span(lines, first, last, key)
    if span is None:
        return None
    a, b = span
    cs = starts[a]
    ce = starts[b] if b < len(lines) else len(text)
    before = _load("\n".join(lines[first:last]))
    after = _load("\n".join(lines[first:a] + lines[b:last]))
    if before is None or after is None or key not in before:
        return None
    expected = {k: v for k, v in before.items() if k != key}
    if after != expected:
        return None
    if (
        close > 0
        and not expected
        and not any(lines[i].strip() for i in [*range(first, a), *range(b, last)])
    ):
        end = starts[close + 1] if close + 1 < len(lines) else len(text)
        if close + 2 < len(lines) and not lines[close + 1].strip():
            end = starts[close + 2]  # and the blank line after the block
        return 0, end
    return cs, ce


def meta_text(text: str, key: str, line: str) -> str:
    """``_meta.yml`` content ``text`` with ``key`` set by ``line`` (replacing any earlier value)."""
    span = remove_key(text, key, frontmatter=False) if text else None
    if span is not None:
        text = text[: span[0]] + text[span[1] :]
    if text and not text.endswith("\n"):
        text += "\n"
    return text + line.rstrip("\n") + "\n"


def frontmatter_groups(docs: list[Doc], root: Path, min_docs: int) -> list[Group]:
    focus = [d for d in docs if d.path.is_relative_to(root)]
    folders = sorted(
        {
            p
            for d in focus
            for p in [d.path.parent, *d.path.parent.parents]
            if p.is_relative_to(root)
        },
        key=lambda p: (len(p.parts), str(p)),
    )
    done: dict[str, list[Path]] = {}
    groups: list[Group] = []
    for folder in folders:
        members = [d for d in focus if d.path.is_relative_to(folder)]
        if len(members) < min_docs:
            continue
        for key in sorted({k for d in members for k in d.meta if isinstance(k, str)}):
            if key in EXCLUDED or any(folder.is_relative_to(f) for f in done.get(key, [])):
                continue
            if not all(key in d.meta for d in members):
                continue
            counts = Counter(_value_id(d.meta[key]) for d in members)
            value_id, count = counts.most_common(1)[0]
            if count < min_docs or count / len(members) < SHARE:
                continue
            group = _group(folder, key, value_id, members)
            if group is not None:
                groups.append(group)
                done.setdefault(key, []).append(folder)
    return groups


def _group(folder: Path, key: str, value_id: str, members: list[Doc]) -> Group | None:
    agree = [d for d in members if _value_id(d.meta[key]) == value_id]
    others = [d.path for d in members if _value_id(d.meta[key]) != value_id]
    occurrences: list[Occurrence] = []
    reason = ""
    for doc in agree:
        span = remove_key(doc.content, key, frontmatter=True)
        if span is None:
            return None
        a, b = span
        unit = Unit(-1, -1, -1, "frontmatter", a, b, doc.content[a:b], [], key, b - a)
        occurrences.append(Occurrence(doc, [[unit]]))
        for parent in [doc.path.parent, *doc.path.parent.parents]:
            if parent == folder:
                break
            meta = parent / "_meta.yml"
            if meta.is_file() and key in (_load(meta.read_text(encoding="utf-8")) or {}):
                reason = f"{meta.relative_to(folder).as_posix()} also sets {key}"
    lines = occurrences[0].doc.lines
    span = key_span(lines, 1, occurrences[0].doc.body_line, key)
    line = "\n".join(x.rstrip("\r") for x in lines[span[0] : span[1]]) if span else ""
    if not line:
        line = yaml.safe_dump({key: agree[0].meta[key]}, sort_keys=False, allow_unicode=True)
    target = folder / "_meta.yml"
    group = Group(
        kind="frontmatter",
        parts=[Part(key, target, "", line.rstrip("\n") + "\n")],
        occurrences=occurrences,
        chars=len(line),
        key="f" + hashlib.sha256(f"{folder}\x1e{key}\x1e{value_id}".encode()).hexdigest()[:15],
        field_name=key,
        value=agree[0].meta[key],
        overrides=sorted(others),
    )
    if reason:
        group.applicable = False
        group.reason = reason
    return group
