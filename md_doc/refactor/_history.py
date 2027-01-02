"""Recorded refactors: apply with a history entry, undo it, and inline an include.

Each applied refactor is stored in the per-user state database
(:mod:`md_doc.editor_state`), never in the workspace: every file's content before
and after. :func:`undo_refactor` puts the files back as they were (deleting the
fragments it created) and refuses when any of them changed since, unless forced.
"""

from __future__ import annotations

import ast
import hashlib
import logging
import re
import secrets
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from ._apply import Plan, Writer, execute, plan
from ._detect import Group
from ._text import read_text, write_text

logger = logging.getLogger(__name__)

Remover = Callable[[Path], None]
_ID = re.compile(r"[0-9a-f]{8}")


@dataclass
class Applied:
    """What a recorded change wrote."""

    created: list[Path] = field(default_factory=list)  # new files (fragments, _meta.yml)
    changed: list[Path] = field(default_factory=list)  # existing files rewritten
    id: str | None = None  # history id for ``md-doc refactor --undo``; None if not recorded


class UndoConflict(RuntimeError):
    """Files changed since the refactor; undo would overwrite those changes."""

    def __init__(self, paths: list[Path]) -> None:
        super().__init__("changed since the refactor: " + ", ".join(str(p) for p in paths))
        self.paths = paths


def _scope(path: Path) -> Path:
    from ..config import _find_repo_root

    return _find_repo_root(path if path.is_dir() else path.parent)


def _key(root: Path, path: Path) -> str:
    path = path.resolve()
    return path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path)


def _record(changes: Plan, summary: str) -> str | None:
    from ..editor_state import get_db

    files = changes.files
    if not files:
        return None
    root = _scope(next(iter(files)))
    identifier = secrets.token_hex(4)
    try:
        get_db().add_refactor(
            root,
            identifier,
            summary,
            [
                (_key(root, p), None if b is None else b.encode("utf-8"), a.encode("utf-8"))
                for p, (b, a) in sorted(files.items())
            ],
        )
    except Exception as exc:  # noqa: BLE001 - the change itself succeeded
        logger.warning("Could not record the refactor for undo: %s", exc)
        return None
    return identifier


def _run(
    changes: Plan,
    summary: str,
    repo_root: Path | None,
    on_progress: Callable[[str], None] | None,
    write: Writer | None,
    record: bool,
) -> Applied:
    execute(changes, repo_root, on_progress, write)
    created = [p for p, (before, _) in changes.files.items() if before is None]
    changed = [p for p, (before, _) in changes.files.items() if before is not None]
    return Applied(sorted(created), sorted(changed), _record(changes, summary) if record else None)


def summarize(groups: list[Group]) -> str:
    names = [g.field_name if g.kind == "frontmatter" else g.name for g in groups]
    docs = len({d for g in groups for d in g.docs})
    head = ", ".join(names[:3]) + (f" and {len(names) - 3} more" if len(names) > 3 else "")
    return f"{head} ({docs} document{'s' if docs != 1 else ''})"


def apply_refactor(
    groups: list[Group],
    repo_root: Path | None = None,
    on_progress: Callable[[str], None] | None = None,
    write: Writer | None = None,
    *,
    record: bool = True,
) -> Applied:
    """Like :func:`apply_groups`, and record the change so it can be undone."""
    return _run(plan(groups), summarize(groups), repo_root, on_progress, write, record)


def refactor_history(root: Path, limit: int = 20) -> list[dict[str, object]]:
    """Recent refactors recorded for the project that holds ``root``, newest first."""
    from ..editor_state import get_db

    return get_db().refactors(_scope(Path(root).resolve()), limit)


def _hash(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def undo_refactor(
    identifier: str,
    root: Path | None = None,
    *,
    force: bool = False,
    write: Writer | None = None,
    remove: Remover | None = None,
) -> list[Path]:
    """Put back every file a recorded refactor changed; delete the files it created.

    ``identifier`` is the id :func:`apply_refactor` returned, or ``last`` for the
    newest refactor not yet undone in the project that holds ``root``. Raises
    :class:`UndoConflict` when a file changed since, unless ``force``.
    Returns the files restored or removed.
    """
    from ..editor_state import get_db

    db = get_db()
    if identifier == "last":
        if root is None:
            raise ValueError("--undo last needs a folder")
        recent = [r for r in refactor_history(root, 50) if not r["undone_at"]]
        if not recent:
            raise LookupError("no refactor to undo")
        identifier = str(recent[0]["id"])
    if not _ID.fullmatch(identifier):
        raise LookupError(f"unknown refactor id {identifier!r}")
    record = db.refactor(identifier)
    if record is None:
        raise LookupError(f"unknown refactor id {identifier!r}")
    if record["undone_at"]:
        raise ValueError(f"refactor {identifier} was already undone")
    scope = Path(record["root"])
    files = [(scope / f["path"], f) for f in record["files"]]
    changed = [
        path for path, f in files if not path.is_file() or _hash(path.read_bytes()) != f["after"]
    ]
    if changed and not force:
        raise UndoConflict(changed)
    write = write or write_text
    remove = remove or (lambda p: p.unlink(missing_ok=True))
    done: list[Path] = []
    for path, f in files:
        if f["before"] is None:
            remove(path)
            folder = path.parent
            if folder.name == "templates" and folder.is_dir() and not any(folder.iterdir()):
                folder.rmdir()
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            write(path, f["before"].decode("utf-8"))
        done.append(path)
    db.set_refactor_undone(identifier)
    return done


_INCLUDE = re.compile(
    r"(?P<with>\{%-?\s*with\s+(?P<args>.*?)\s*-?%\})?"
    r"\{%-?\s*include\s+(?P<q>[\"'])(?P<name>[^\"']+)(?P=q)\s*-?%\}"
    r"(?(with)\{%-?\s*endwith\s*-?%\})"
)
_ASSIGN = re.compile(r"\s*(\w+)\s*=\s*(\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')\s*(?:,|$)")


def includes_in(text: str) -> list[str]:
    """Names of the templates ``text`` includes, in order, once each."""
    seen: list[str] = []
    for m in _INCLUDE.finditer(text):
        if m.group("name") not in seen:
            seen.append(m.group("name"))
    return seen


def _resolve(name: str, doc: Path, repo_root: Path | None) -> Path | None:
    from ..config import _find_repo_root
    from ..renderer import _build_search_dirs

    root = repo_root or _find_repo_root(doc.parent)
    for directory in _build_search_dirs(doc, root):
        candidate = (directory / name).resolve()
        if candidate.is_file() and candidate.is_relative_to(root.resolve()):
            return candidate
    return None


def _values(args: str | None) -> dict[str, str]:
    values: dict[str, str] = {}
    pos = 0
    while args and pos < len(args):
        m = _ASSIGN.match(args, pos)
        if m is None:
            raise ValueError(f"cannot inline {{% with {args} %}}: only literal values")
        values[m.group(1)] = ast.literal_eval(m.group(2))
        pos = m.end()
    return values


def inline_include(
    doc: Path,
    name: str | None = None,
    repo_root: Path | None = None,
    write: Writer | None = None,
    *,
    record: bool = True,
) -> Applied:
    """Replace ``{% include %}`` of a template in ``doc`` with the template's text.

    The reverse of a refactor, for one document that should diverge from the shared
    text. Values passed with ``{% with %}`` are written in; variables that come
    from config stay ``{{ variables }}``. ``name`` may be omitted when ``doc``
    includes a single template. The rendered HTML must stay the same.
    """
    doc = Path(doc).resolve()
    content = read_text(doc)
    names = includes_in(content)
    if name is None:
        if len(names) != 1:
            raise ValueError(
                f"{doc.name} includes {len(names)} templates; choose one: " + ", ".join(names)
                if names
                else f"{doc.name} includes no template"
            )
        name = names[0]
    wanted = {name, name if name.endswith(".md") else name + ".md"}
    matches = [m for m in _INCLUDE.finditer(content) if m.group("name") in wanted]
    if not matches:
        raise ValueError(f"{doc.name} does not include {name}")
    template = _resolve(matches[0].group("name"), doc, repo_root)
    if template is None:
        raise FileNotFoundError(f"template {name} not found from {doc.name}")
    fragment = read_text(template).replace("\r", "").rstrip("\n")
    text = content
    for m in reversed(matches):
        body = fragment
        for var, value in _values(m.group("args")).items():
            body = re.sub(r"\{\{-?\s*" + re.escape(var) + r"\s*-?\}\}", lambda _: value, body)
        line_start = text.rfind("\n", 0, m.start()) + 1
        line_end = text.find("\n", m.end())
        line_end = len(text) if line_end < 0 else line_end
        whole_line = (
            not text[line_start : m.start()].strip()
            and not text[m.end() : line_end].strip("\r ").strip()
        )
        if not whole_line:
            body = " ".join(body.split())
        elif "\r" in text[m.end() : line_end + 1]:
            body = body.replace("\n", "\r\n")
        text = text[: m.start()] + body + text[m.end() :]
    changes = Plan(documents={doc: text}, originals={doc: content})
    return _run(changes, f"inline {name} in {doc.name}", repo_root, None, write, record)
