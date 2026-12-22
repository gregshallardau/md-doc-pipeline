"""Apply matches: write fragments, splice includes, prove the output is unchanged."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from ..renderer import _strip_frontmatter, render
from ._detect import Group, Occurrence
from ._text import collapse, read_text, write_text

Writer = Callable[[Path, str], None]


def rendered_html(path: Path, repo_root: Path | None = None) -> str:
    """The document body as HTML (Jinja, then Markdown), whitespace collapsed.

    This is what the safety net compares. Markdown written differently but
    rendering the same (``-``/``*`` bullets, ``**``/``__``, soft wraps) gives the
    same HTML; anything a reader would see differently does not.
    """
    from ..builders.pdf import _MD_EXTENSIONS
    from ..config import coerce_bool, load_config
    from ..math import markdown_html
    from ..toc import toc_extension_config

    path = Path(path)
    _, body = _strip_frontmatter(render(path, repo_root=repo_root))
    config = load_config(path, repo_root=repo_root)
    html = markdown_html(
        body,
        list(_MD_EXTENSIONS),
        coerce_bool(config.get("preserve_line_breaks")),
        toc_extension_config(config),
    )
    return collapse(html)


def _literal(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def include_tag(group: Group, part: int, occ: Occurrence) -> str:
    """The ``{% include %}`` that replaces one copy.

    Values that no config key holds are passed with ``{% with %}`` around it.
    """
    tag = '{% include "' + group.parts[part].include + '" %}'
    config = {v.name for v in group.variables if v.config}
    passed = [
        f"{name} = {_literal(occ.values[name])}"
        for name in group.parts[part].variables
        if name not in config and name in occ.values
    ]
    if not passed:
        return tag
    return "{% with " + ", ".join(passed) + " %}" + tag + "{% endwith %}"


@dataclass
class Plan:
    """The files a set of matches would write."""

    documents: dict[Path, str] = field(default_factory=dict)  # path -> new content
    originals: dict[Path, str] = field(default_factory=dict)
    fragments: dict[Path, str] = field(default_factory=dict)  # new fragment files


def _edits(group: Group, occ: Occurrence) -> list[tuple[int, int, str]]:
    content = occ.doc.content
    out: list[tuple[int, int, str]] = []
    for n, (start, end) in enumerate(occ.spans):
        tag = include_tag(group, n, occ)
        if occ.inline == "start":
            while end < len(content) and content[end] in " \t\r\n":
                end += 1
            out.append((start, end, tag + " "))
        elif occ.inline == "end":
            while start > 0 and content[start - 1] in " \t\r\n":
                start -= 1
            out.append((start, end, " " + tag))
        else:
            out.append((start, end, tag))
    return out


def plan(groups: list[Group]) -> Plan:
    """Work out every file the matches would change, without writing anything."""
    result = Plan()
    edits: dict[Path, list[tuple[int, int, str]]] = {}
    docs: dict[Path, str] = {}
    for g in groups:
        if not g.applicable:
            raise ValueError(f"{g.name}: not applied because {g.reason}")
        for part in g.parts:
            if part.existing:
                continue
            if part.target.exists() or part.target in result.fragments:
                raise FileExistsError(f"{part.target} already exists")
            result.fragments[part.target] = part.text
        for occ in g.occurrences:
            docs[occ.doc.path] = occ.doc.content
            edits.setdefault(occ.doc.path, []).extend(_edits(g, occ))
    for path, spans in edits.items():
        spans.sort()
        for (_, end), (start, _, _) in zip(
            [(s, e) for s, e, _ in spans], [(s, e, r) for s, e, r in spans[1:]]
        ):
            if start < end:
                raise ValueError(f"overlapping matches in {path}")
        text = docs[path]
        for start, end, repl in reversed(spans):
            text = text[:start] + repl + text[end:]
        result.originals[path] = docs[path]
        result.documents[path] = text
    return result


def apply_groups(
    groups: list[Group],
    repo_root: Path | None = None,
    on_progress: Callable[[str], None] | None = None,
    write: Writer | None = None,
) -> list[Path]:
    """Write fragments and splice includes into the documents.

    Every affected document is rendered to HTML before and after; if any output
    differs, all files are restored and ``RuntimeError`` is raised. A match that
    is not ``applicable`` raises ``ValueError`` before anything is written.
    ``write(path, text)`` replaces the default plain file write (the editor
    passes one that keeps recovery copies); it also performs the rollback.
    Returns the fragment files written.
    """
    write = write or write_text
    changes = plan(groups)
    for path, scanned in changes.originals.items():
        if read_text(path) != scanned:
            raise RuntimeError(f"{path} changed since the scan; scan again")
    affected = sorted(changes.documents)
    before = {p: rendered_html(p, repo_root) for p in affected}
    created: list[Path] = []
    try:
        for target, text in changes.fragments.items():
            target.parent.mkdir(parents=True, exist_ok=True)
            write(target, text)
            created.append(target)
        for path in affected:
            write(path, changes.documents[path])
            if on_progress:
                on_progress(str(path))
        for p in affected:
            if rendered_html(p, repo_root) != before[p]:
                raise RuntimeError(f"rendered output of {p} would change")
    except Exception:
        for p, text in changes.originals.items():
            write(p, text)
        for f in created:
            f.unlink(missing_ok=True)
        raise
    return created
