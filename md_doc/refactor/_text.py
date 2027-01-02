"""Reading documents for the refactor tool: blocks, smaller units and normalised tokens.

A document body is split into *blocks* (blank-line separated: paragraphs, lists,
tables, fenced code, ...). Lists are also split into top-level items, tables into
body rows and paragraphs into sentences; those *sub-units* let a match cover part
of a block.

Every unit is compared as a sequence of normalised Markdown tokens rather than raw
text, so text that renders the same but is written differently still matches:

- whitespace and soft line wraps are ignored;
- ``-``, ``*`` and ``+`` bullets are one token, as is any ``1.``/``1)`` list number;
- ``__`` is ``**``; curly quotes are straight quotes;
- runs of table/rule punctuation (``---``, ``|``) collapse to one character;
- heading levels are compared unless ``heading_levels`` is set.

Fenced code is compared verbatim (one token). Each token keeps its character span
in the source, so a match can be mapped back to the exact text to replace.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from ..renderer import _strip_frontmatter

SKIP_DIRS = {"templates", "Exports", "node_modules", "__pycache__"}
FENCE = re.compile(r"^\s*(```|~~~)")
HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
JINJA_OPEN = re.compile(r"\{%-?\s*(?:if|for|block|macro|call|filter|with|raw|set\s+\w+\s*%)\b")
JINJA_CLOSE = re.compile(r"\{%-?\s*end\w+")
JINJA_INCLUDE = re.compile(r"^\s*(?:\{%-?\s*with\b.*?%\}\s*)?\{%-?\s*include\b")
_BULLET = re.compile(r"^(\s*)([-*+])(\s+)")
_ORDERED = re.compile(r"^(\s*)(\d{1,9})([.)])(\s+)")
_TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
_WORD = r"[^\W_]+(?:['’][^\W_]+)*"
_TOKEN = re.compile(_WORD + r"|([^\w\s])\1*|_+")
_QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"'})
# Punctuation whose run length matters (emphasis, inline code, strike-through).
_KEEP_RUNS = {"*", "`", "~"}
_ENDS = {".", "!", "?"}


@dataclass
class Token:
    canon: str
    start: int  # offset in the unit's ``raw`` text
    end: int
    structural: bool = False  # a list marker or heading marker at the start of a line


@dataclass
class Unit:
    """A block, list item, table row or sentence: the thing that is compared."""

    doc: int  # index of the document
    block: int  # index of the block in the document
    sub: int  # -1 for a block, else the item/row/sentence index inside the block
    kind: str  # paragraph, heading, list, table, code, quote, html, jinja, item, row, sentence
    start: int  # character offset in the document content
    end: int
    raw: str
    tokens: list[Token]
    key: str  # the normalised text: equal keys render alike (or nearly)
    chars: int  # length of the whitespace-collapsed text, for ``min_chars``


@dataclass
class Doc:
    path: Path
    content: str
    lines: list[str]
    line_starts: list[int]
    body_line: int  # first line after the frontmatter
    frontmatter: str
    meta: dict[str, Any]  # parsed frontmatter (empty when there is none or it is invalid)
    blocks: list[Unit] = field(default_factory=list)
    subs: dict[int, list[Unit]] = field(default_factory=dict)  # block index -> sub-units

    def line_of(self, offset: int) -> int:
        """0-based line containing character ``offset``."""
        lo, hi = 0, len(self.line_starts) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if self.line_starts[mid] <= offset:
                lo = mid
            else:
                hi = mid - 1
        return lo


def read_text(path: Path) -> str:
    """Read without newline translation so CRLF files are written back as CRLF."""
    return path.read_bytes().decode("utf-8")


def write_text(path: Path, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="") as stream:
        stream.write(text)


def discover(root: Path) -> list[Path]:
    """Markdown documents under ``root`` (not templates, ``_`` files or hidden folders)."""
    found: list[Path] = []
    base = Path(root).resolve()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames if d not in SKIP_DIRS and not d.startswith((".", "_"))
        )
        for name in sorted(filenames):
            if name.endswith(".md") and not name.startswith(("_", ".")):
                path = Path(dirpath) / name
                # A link to a file outside the folder is not part of it: reading it
                # would copy outside text in, and applying would replace the link.
                if path.resolve().is_relative_to(base):
                    found.append(path)
    return found


def balanced(text: str) -> bool:
    return len(JINJA_OPEN.findall(text)) == len(JINJA_CLOSE.findall(text))


def collapse(text: str) -> str:
    return " ".join(text.split())


def tokenize(raw: str, heading_levels: bool = False, verbatim: bool = False) -> list[Token]:
    """Normalised tokens of ``raw`` (see the module docstring)."""
    if verbatim:
        text = "\n".join(line.rstrip() for line in raw.replace("\r", "").split("\n"))
        return [Token(text, 0, len(raw))]
    tokens: list[Token] = []
    offset = 0
    for line in raw.split("\n"):
        pos = 0
        m = _BULLET.match(line) or _ORDERED.match(line)
        h = HEADING.match(line)
        if m:
            indent = len(m.group(1).expandtabs(4)) // 2
            canon = ("\u2022" if m.re is _BULLET else "1.") + (f"/{indent}" if indent else "")
            tokens.append(
                Token(canon, offset + m.start(2), offset + m.end(2 if m.re is _BULLET else 3), True)
            )
            pos = m.end()
        elif h:
            marks = h.group(1)
            canon = "#" if heading_levels else marks
            start = line.index(marks)
            tokens.append(Token(canon, offset + start, offset + start + len(marks), True))
            pos = start + len(marks)
        elif _TABLE_SEP.match(line):
            # Alignment colons matter; dash counts do not.
            canon = "|" + "|".join(
                ("l" if c.strip().startswith(":") else "")
                + ("r" if c.strip().endswith(":") else "")
                for c in line.strip().strip("|").split("|")
            )
            tokens.append(Token("sep" + canon, offset, offset + len(line), True))
            offset += len(line) + 1
            continue
        for t in _TOKEN.finditer(line, pos):
            text = t.group(0)
            if text[0] == "_" and len(text) >= 2:
                canon = "*" * len(text)
            elif not text[0].isalnum() and text[0] not in _KEEP_RUNS:
                canon = text[0].translate(_QUOTES)
            else:
                canon = text.translate(_QUOTES)
            tokens.append(Token(canon, offset + t.start(), offset + t.end()))
        offset += len(line) + 1
    return tokens


def key_of(tokens: list[Token]) -> str:
    return "\x1f".join(t.canon for t in tokens)


def _kind(raw: str) -> str:
    first = raw.lstrip("\n").split("\n", 1)[0]
    stripped = first.strip()
    lines = raw.split("\n")
    if FENCE.match(first):
        return "code"
    if HEADING.match(stripped) and len(lines) == 1:
        return "heading"
    if JINJA_INCLUDE.match(stripped) or stripped.startswith(("{%", "{{", "{#")):
        return "jinja"
    if _BULLET.match(first) or _ORDERED.match(first):
        return "list"
    if stripped.startswith("|") and len(lines) >= 2 and _TABLE_SEP.match(lines[1]):
        return "table"
    if stripped.startswith(">"):
        return "quote"
    if stripped.startswith("<"):
        return "html"
    return "paragraph"


def _unit(
    doc: int, block: int, sub: int, kind: str, content: str, start: int, end: int, levels: bool
) -> Unit:
    raw = content[start:end]
    tokens = tokenize(raw, levels, verbatim=kind == "code")
    return Unit(doc, block, sub, kind, start, end, raw, tokens, key_of(tokens), len(collapse(raw)))


def _sentences(unit: Unit, levels: bool) -> list[Unit]:
    """Sentences of a paragraph: split after ``.``/``!``/``?`` before a capital letter."""
    tokens = unit.tokens
    cuts: list[int] = []
    for i in range(len(tokens) - 1):
        t, nxt = tokens[i], tokens[i + 1]
        gap = unit.raw[t.end : nxt.start]
        if (
            t.canon in _ENDS
            and gap.strip() == ""
            and gap
            and (nxt.canon[:1].isupper() or nxt.canon[:1] in {'"', "'", "*", "[", "`"})
        ):
            cuts.append(i + 1)
    if not cuts:
        return []
    out: list[Unit] = []
    bounds = [0, *cuts, len(tokens)]
    for n in range(len(bounds) - 1):
        first, last = tokens[bounds[n]], tokens[bounds[n + 1] - 1]
        out.append(
            _unit(
                unit.doc,
                unit.block,
                n,
                "sentence",
                unit.raw,
                first.start,
                last.end,
                levels,
            )
        )
        out[-1].start += unit.start
        out[-1].end += unit.start
    return out


def _line_subs(doc: Doc, unit: Unit, kind: str, levels: bool) -> list[Unit]:
    """Top-level list items, or the body rows of a table, as whole-line units."""
    first = doc.line_of(unit.start)
    last = doc.line_of(unit.end - 1) if unit.end > unit.start else first
    lines = list(range(first, last + 1))
    starts: list[int] = []
    if kind == "item":
        m = _BULLET.match(doc.lines[first]) or _ORDERED.match(doc.lines[first])
        indent = len(m.group(1)) if m else 0
        for i in lines:
            mm = _BULLET.match(doc.lines[i]) or _ORDERED.match(doc.lines[i])
            if mm and len(mm.group(1)) == indent:
                starts.append(i)
    else:
        starts = lines[2:]
    if len(starts) < 2 and kind == "item":
        return []
    out: list[Unit] = []
    for n, s in enumerate(starts):
        e = starts[n + 1] if n + 1 < len(starts) else last + 1
        cs = doc.line_starts[s]
        ce = doc.line_starts[e - 1] + len(doc.lines[e - 1].rstrip("\r"))
        out.append(_unit(unit.doc, unit.block, n, kind, doc.content, cs, ce, levels))
    return out


def read_doc(path: Path, index: int = 0, heading_levels: bool = False) -> Doc:
    content = read_text(path)
    frontmatter, _ = _strip_frontmatter(content)
    meta: dict[str, Any] = {}
    if frontmatter:
        try:
            inner = frontmatter.split("\n", 1)[1].rstrip().rsplit("\n", 1)[0]
            loaded = yaml.safe_load(inner if inner.strip() not in {"", "---"} else "{}")
        except yaml.YAMLError:
            loaded = None
        if isinstance(loaded, dict):
            meta = loaded
    lines = content.split("\n")
    starts = [0]
    for line in lines[:-1]:
        starts.append(starts[-1] + len(line) + 1)
    doc = Doc(path, content, lines, starts, frontmatter.count("\n"), frontmatter, meta)

    begin: int | None = None
    in_fence = False
    for i in range(doc.body_line, len(lines) + 1):
        line = lines[i] if i < len(lines) else ""
        if i < len(lines) and FENCE.match(line):
            in_fence = not in_fence
        blank = not line.strip() and not in_fence
        if blank or i == len(lines):
            if begin is not None:
                cs = starts[begin]
                ce = starts[i - 1] + len(lines[i - 1].rstrip("\r"))
                kind = _kind(content[cs:ce])
                unit = _unit(index, len(doc.blocks), -1, kind, content, cs, ce, heading_levels)
                doc.blocks.append(unit)
                begin = None
        elif begin is None:
            begin = i
    for b, unit in enumerate(doc.blocks):
        if unit.kind == "list":
            subs = _line_subs(doc, unit, "item", heading_levels)
        elif unit.kind == "table":
            subs = _line_subs(doc, unit, "row", heading_levels)
        elif unit.kind == "paragraph":
            subs = _sentences(unit, heading_levels)
        else:
            subs = []
        if subs:
            doc.subs[b] = subs
    return doc


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


_STOP = set(
    "a an and are as at be by for from has have in is it its of on or our that the this to "
    "we will with you your their they all any each every may must can".split()
)


def suggest_name(text: str) -> str:
    """A fragment name: the first heading, else the first significant words."""
    for line in text.splitlines():
        m = HEADING.match(line.strip())
        if m:
            name = slug(re.sub(r"[`*_\[\]]", "", m.group(2)))
            if name:
                return name[:40].strip("-")
    words = [
        w
        for w in re.findall(_WORD, re.sub(r"\{\{.*?\}\}|\{%.*?%\}", " ", text))
        if w.lower() not in _STOP
    ]
    return slug(" ".join(words[:4]))[:40].strip("-") or "shared"


def shadowing(include: str, doc: Path, target: Path) -> Path | None:
    """A file that ``{% include include %}`` in ``doc`` finds before ``target``, if any.

    Includes resolve from the document's folder first (see the renderer's search
    order), so a fragment named like a document next to it would include that
    document instead.
    """
    from ..config import _find_repo_root
    from ..renderer import _build_search_dirs

    doc = Path(doc).resolve()
    for directory in _build_search_dirs(doc, _find_repo_root(doc.parent)):
        candidate = (Path(directory) / include).resolve()
        if candidate == target.resolve():
            return None
        if candidate.is_file():
            return candidate
    return None
