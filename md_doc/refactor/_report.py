"""Plain-text reports of matches for ``md-doc refactor``."""

from __future__ import annotations

import difflib
from collections.abc import Callable
from pathlib import Path

from ._apply import plan
from ._detect import Group

Style = Callable[[str], str]


def _plain(text: str) -> str:
    return text


def kind_label(g: Group) -> str:
    docs = len(g.docs)
    if g.kind == "existing":
        return f"matches an existing template · {len(g.occurrences)} copies in {docs} documents"
    if g.kind == "frontmatter":
        keep = f", {len(g.overrides)} keep their own value" if g.overrides else ""
        return f"frontmatter key in {docs} documents{keep}"
    what = {
        "block": "copies",
        "item": "copies of list items",
        "row": "copies of table rows",
        "sentence": "copies of sentences",
    }[g.kind]
    return f"{len(g.occurrences)} {what} in {docs} documents"


def score_label(g: Group) -> str:
    return "identical" if g.score >= 1 else f"{g.score:.0%} similar"


def describe(
    g: Group, rel: Callable[[Path], str], bold: Style = _plain, dim: Style = _plain
) -> list[str]:
    """The summary lines of one match."""
    lines = [
        f"{bold(g.field_name if g.kind == 'frontmatter' else g.name)}  [{g.id}]  —  {kind_label(g)}, "
        f"{g.chars} characters, {score_label(g)}"
    ]
    for ln in [x for x in g.text.splitlines() if x.strip()][:2]:
        lines.append(dim(f"    {ln[:90]}"))
    if g.kind == "frontmatter":
        lines.append(f"  → {rel(g.target)}")
    else:
        for part in g.parts:
            lines.append(f"  → {'uses ' if part.existing else ''}{rel(part.target)}")
    for occ in g.occurrences:
        where = f"{rel(occ.doc.path)}:{occ.start_line}"
        if occ.end_line != occ.start_line:
            where += f"-{occ.end_line}"
        lines.append(f"    {where}")
    for path in g.overrides:
        lines.append(dim(f"    {rel(path)} (keeps its own value)"))
    for var in g.variables:
        values = " | ".join(o.values.get(var.name, "") for o in g.occurrences)
        source = " (from config)" if var.config else ""
        lines.append(f"  {{{{ {var.name} }}}}{source}: {values}")
    if not g.applicable:
        lines.append(dim(f"  not applied: {g.reason}"))
    return lines


def _diff(before: str, after: str, label: str) -> list[str]:
    return [
        line.rstrip("\n")
        for line in difflib.unified_diff(
            before.replace("\r", "").splitlines(keepends=True),
            after.replace("\r", "").splitlines(keepends=True),
            f"a/{label}",
            f"b/{label}",
        )
    ]


def copy_diffs(g: Group, rel: Callable[[Path], str]) -> list[str]:
    """How each copy differs from the first one."""
    ref = g.occurrences[0]
    lines: list[str] = []
    for occ in g.occurrences[1:]:
        if occ.text != ref.text:
            lines += _diff(ref.text + "\n", occ.text + "\n", rel(occ.doc.path))
    return lines


def preview(groups: list[Group], rel: Callable[[Path], str]) -> list[str]:
    """Each fragment that would be written and a diff of every file that would change."""
    lines: list[str] = []
    for g in groups:
        lines.append("")
        lines.append(f"── {g.field_name if g.kind == 'frontmatter' else g.name} [{g.id}]")
        if not g.applicable:
            lines.append(f"not applied: {g.reason}")
            lines += copy_diffs(g, rel)
            continue
        try:
            changes = plan([g])
        except (ValueError, FileExistsError) as exc:
            lines.append(f"not applied: {exc}")
            continue
        if g.score < 1:
            lines += copy_diffs(g, rel)
        for path, (before, after) in sorted(changes.files.items()):
            lines += _diff(before or "", after, rel(path))
    return lines
