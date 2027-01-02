"""Text alternatives for Mermaid diagrams.

Mermaid's own accessibility syntax wins: ``accTitle: …`` is the short text,
``accDescr: …`` (or a ``accDescr { … }`` block) the long description. Without
``accTitle`` the short text is generated from the diagram: its kind, its
``title`` (a ``title`` line or the ``---`` front-matter title) and a count, e.g.
``"Pie chart: Sales by region, 4 slices"``. Generated text is in English; an
author who needs another language writes ``accTitle`` or ``<!-- alt: … -->``.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from . import render as mermaid

_ACC_TITLE_RE = re.compile(r"^\s*accTitle\s*:\s*(.+?)\s*$", re.MULTILINE)
_ACC_DESCR_RE = re.compile(r"^\s*accDescr\s*:\s*(.+?)\s*$", re.MULTILINE)
_ACC_DESCR_BLOCK_RE = re.compile(r"^\s*accDescr\s*\{(.*?)\}", re.MULTILINE | re.DOTALL)
_TITLE_RE = re.compile(r"^\s*title\s*:?\s+(.+?)\s*$", re.MULTILINE | re.IGNORECASE)
_PIE_TITLE_RE = re.compile(r"^\s*pie\b.*?\btitle\s+(.+?)\s*$", re.MULTILINE | re.IGNORECASE)

#: Display name of each diagram kind ``render._detect_diagram_type`` returns.
KIND_NAMES = {
    "flowchart": "Flowchart",
    "sequence": "Sequence diagram",
    "pie": "Pie chart",
    "donut": "Donut chart",
    "bar": "Bar chart",
    "gauge": "Gauge",
    "timeline": "Timeline",
    "gantt": "Gantt chart",
    "mindmap": "Mind map",
    "er": "Entity-relationship diagram",
    "state": "State diagram",
    "class": "Class diagram",
    "journey": "User journey",
    "git": "Git graph",
    "quadrant": "Quadrant chart",
    "sankey": "Sankey diagram",
    "radar": "Radar chart",
    "treemap": "Treemap",
    "packet": "Packet diagram",
    "block": "Block diagram",
    "kanban": "Kanban board",
    "architecture": "Architecture diagram",
    "c4": "C4 diagram",
    "requirement": "Requirement diagram",
    "zenuml": "Sequence diagram",
    "usecase": "Use case diagram",
    "swimlanes": "Swimlane diagram",
    "agentflow": "Agent flow diagram",
    "bpmn": "BPMN process diagram",
    "treeview": "Tree view",
    "venn": "Venn diagram",
    "cynefin": "Cynefin framework",
    "wardley": "Wardley map",
    "railroad": "Railroad diagram",
    "eventmodeling": "Event model",
    "ishikawa": "Ishikawa diagram",
}


def _plural(n: int, word: str) -> str:
    if n == 1:
        return f"{n} {word}"
    if word.endswith("y") and word[-2:-1] not in "aeiou":
        return f"{n} {word[:-1]}ies"
    return f"{n} {word}s"


def _mind_count(node: Any) -> int:
    return 1 + sum(_mind_count(c) for c in node.children)


def _counter(kind: str) -> Callable[[str], str] | None:
    """A function giving the "4 slices" part for *kind*, when there is one."""
    counters: dict[str, Callable[[str], str]] = {
        "flowchart": lambda b: _plural(len(mermaid.parse(b).nodes), "step"),
        "pie": lambda b: _plural(len(mermaid.parse_pie(b).slices), "slice"),
        "donut": lambda b: _plural(len(mermaid.parse_pie(b).slices), "slice"),
        "bar": lambda b: _plural(len(mermaid.parse_bar(b).labels), "category"),
        "sequence": lambda b: (
            f"{_plural(len(mermaid.parse_sequence(b).participants), 'participant')}, "
            f"{_plural(len(mermaid.parse_sequence(b).messages), 'message')}"
        ),
        "timeline": lambda b: _plural(len(mermaid.parse_timeline(b).entries), "period"),
        "gantt": lambda b: _plural(len(mermaid.parse_gantt(b).tasks), "task"),
        "mindmap": lambda b: _plural(_mind_count(mermaid.parse_mindmap(b)), "node"),
        "er": lambda b: _plural(len(mermaid.parse_er(b).entities), "entity"),
        "state": lambda b: _plural(len(mermaid.parse_state(b).states), "state"),
    }
    return counters.get(kind)


def describe(source: str) -> tuple[str, str | None]:
    """``(alt, long_desc)`` for one Mermaid source."""
    acc_title = _ACC_TITLE_RE.search(source)
    block = _ACC_DESCR_BLOCK_RE.search(source)
    line = _ACC_DESCR_RE.search(source)
    long_desc: str | None = None
    if block:
        long_desc = " ".join(block.group(1).split()) or None
    elif line:
        long_desc = line.group(1)
    if acc_title:
        return acc_title.group(1), long_desc

    body = mermaid._strip_preamble(source)
    kind = mermaid._detect_diagram_type(body)
    name = KIND_NAMES.get(kind, "Diagram")
    title = str(mermaid._diagram_config(source).get("title") or "").strip()
    if not title:
        m = _PIE_TITLE_RE.search(body) or _TITLE_RE.search(body)
        title = m.group(1).strip().strip("\"'") if m else ""
    count = ""
    counter = _counter(kind)
    if counter is not None:
        try:
            count = counter(body)
        except Exception:  # a description must never stop the build
            count = ""
        if count.startswith("0 "):
            count = ""
    detail = ", ".join(part for part in (title, count) if part)
    return (f"{name}: {detail}" if detail else name), long_desc
