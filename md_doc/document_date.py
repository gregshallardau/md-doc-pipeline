"""The default document date: when the document's content last changed.

Every builder shows a date (PDF and Word cover and running date, PDF metadata).
When no ``date`` is configured, :func:`resolve` works it out in this order:

1. An explicit ``date`` in frontmatter or ``_meta.yml`` always wins.
2. ``SOURCE_DATE_EPOCH``, if set (reproducible builds).
3. The latest change across the document's *content inputs*:

   - the body of the source ``.md`` (its frontmatter is handled per key, below);
   - every template fragment the render actually loaded, transitively;
   - each config key the content actually reads (``{{ client_name }}``, names in
     ``output_filename``, and keys those values themselves reference). A key's
     date is when its *resolved* value last changed, so a key that moves between
     cascade levels with the same value does not re-date anything.

   For each input: an uncommitted change means today; otherwise the date of the
   last commit that changed it; an untracked file, or no git at all, uses the
   file's modification time. Themes, styling keys and ``[[fields]]`` never count.

Shallow clones whose history stops before the answer fall back to modification
times (logged at debug level). Git results are cached per process and keyed on
the commit (``HEAD``) and blob ids, so a workspace build of many documents that
share ``_meta.yml`` files and templates pays for each lookup once; the caches
are guarded by a lock for threaded callers, and each build worker process has
its own.
"""

from __future__ import annotations

import datetime
import logging
import os
import re
import shutil
import subprocess
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import yaml

logger = logging.getLogger(__name__)

_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*(?:\n|$)", re.DOTALL)
_MISSING = object()


@dataclass(frozen=True)
class DocumentDate:
    """A resolved document date.

    ``text`` is what covers and running dates display (an explicit ``date``
    verbatim, otherwise ``20 December 2026``). ``date`` is the calendar date
    behind it (``None`` only when an explicit ``date`` is not ISO and nothing
    else is known). ``rule`` names what produced it: ``explicit``,
    ``source_date_epoch``, ``pinned``, ``git``, ``today`` or ``mtime``.
    ``inputs`` lists the content files that were considered.
    """

    text: str
    date: datetime.date | None
    rule: str
    inputs: tuple[Path, ...] = field(default=(), compare=False)

    @property
    def iso(self) -> str | None:
        return self.date.isoformat() if self.date else None


def format_date(day: datetime.date) -> str:
    """Display format shared by every builder: ``20 December 2026``."""
    return f"{day.day} {day:%B %Y}"


# ---------------------------------------------------------------------------
# Pinned dates (editor snapshots)
# ---------------------------------------------------------------------------

_PINNED: dict[Path, datetime.date] = {}
_PIN_LOCK = threading.Lock()


def pin_document_date(doc_path: Path, day: datetime.date | None) -> None:
    """Use *day* as the computed date of *doc_path* in this process.

    For builds of a copy of the document (the web editor renders a snapshot
    without git history, where every file looks new): the caller resolves the
    real document's date and pins it on the copy. An explicit ``date`` and
    ``SOURCE_DATE_EPOCH`` still win. ``None`` removes the pin.
    """
    key = Path(doc_path).resolve()
    with _PIN_LOCK:
        if day is None:
            _PINNED.pop(key, None)
        else:
            _PINNED[key] = day


# ---------------------------------------------------------------------------
# Git helpers (cached per process)
# ---------------------------------------------------------------------------

_CACHE: dict[tuple[Any, ...], Any] = {}
_CACHE_LOCK = threading.Lock()


def _cached(key: tuple[Any, ...], compute: Callable[[], Any]) -> Any:
    with _CACHE_LOCK:
        if key in _CACHE:
            return _CACHE[key]
    value = compute()
    with _CACHE_LOCK:
        _CACHE.setdefault(key, value)
        return _CACHE[key]


def clear_cache() -> None:
    """Forget every cached git lookup (tests; long-running processes)."""
    with _CACHE_LOCK:
        _CACHE.clear()


def _git(root: Path, *args: str) -> str | None:
    """Run git in *root*; ``None`` when git is missing or the command fails."""
    if shutil.which("git") is None:
        return None
    try:
        proc = subprocess.run(
            ["git", "-c", "core.quotepath=off", *args],
            cwd=root,
            capture_output=True,
            check=False,
            timeout=60,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.decode("utf-8", errors="replace")


def _git_root(directory: Path) -> Path | None:
    def compute() -> Path | None:
        out = _git(directory, "rev-parse", "--show-toplevel")
        return Path(out.strip()).resolve() if out and out.strip() else None

    return _cached(("root", directory), compute)  # type: ignore[no-any-return]


def _shallow_commits(root: Path) -> frozenset[str]:
    def compute() -> frozenset[str]:
        out = _git(root, "rev-parse", "--git-path", "shallow")
        if not out:
            return frozenset()
        path = Path(out.strip())
        path = path if path.is_absolute() else root / path
        try:
            return frozenset(path.read_text().split())
        except OSError:
            return frozenset()

    return _cached(("shallow", root), compute)  # type: ignore[no-any-return]


def _blob_text(root: Path, blob: str | None) -> str | None:
    if not blob:
        return None
    return _cached(  # type: ignore[no-any-return]
        ("blob", root, blob), lambda: _normal(_git(root, "cat-file", "blob", blob))
    )


def _head_blobs(root: Path, head: str, rels: tuple[str, ...]) -> dict[str, str]:
    def compute() -> dict[str, str]:
        out = _git(root, "ls-tree", "-z", head, "--", *rels) or ""
        blobs: dict[str, str] = {}
        for entry in out.split("\0"):
            meta, _, path = entry.partition("\t")
            parts = meta.split()
            if path and len(parts) == 3 and parts[1] == "blob":
                blobs[path] = parts[2]
        return blobs

    return _cached(("ls-tree", root, head, rels), compute)  # type: ignore[no-any-return]


_Change = tuple[str, str | None, str | None]  # path, old blob, new blob
_Commit = tuple[str, datetime.date, list[_Change]]


def _history(root: Path, head: str, rels: tuple[str, ...]) -> list[_Commit]:
    """First-parent commits touching *rels*, newest first, with blob changes.

    ``--first-parent -m`` keeps the walk linear (merges diff against their
    first parent), so stepping back through each commit's changes rebuilds
    the exact state of the files at every commit.
    """

    def compute() -> list[_Commit]:
        out = _git(
            root,
            "log",
            "--first-parent",
            "-m",
            "--no-renames",
            "--raw",
            "--abbrev=40",
            "--format=%x01%H %cs",
            head,
            "--",
            *rels,
        )
        commits: list[_Commit] = []
        for chunk in (out or "").split("\x01")[1:]:
            lines = chunk.strip("\n").split("\n")
            sha, _, day = lines[0].partition(" ")
            changes: list[_Change] = []
            for line in lines[1:]:
                if not line.startswith(":"):
                    continue
                meta, _, path = line.partition("\t")
                parts = meta.split()
                if len(parts) < 4:
                    continue
                old = None if set(parts[2]) == {"0"} else parts[2]
                new = None if set(parts[3]) == {"0"} else parts[3]
                changes.append((path, old, new))
            try:
                commits.append((sha, datetime.date.fromisoformat(day), changes))
            except ValueError:
                continue
        return commits

    return _cached(("log", root, head, rels), compute)  # type: ignore[no-any-return]


def _last_commit(root: Path, head: str, rel: str) -> tuple[str, datetime.date] | None:
    """``git log -1 --format=%cs -- rel`` (plus the commit id)."""

    def compute() -> tuple[str, datetime.date] | None:
        out = (_git(root, "log", "-1", "--format=%H %cs", head, "--", rel) or "").strip()
        sha, _, day = out.partition(" ")
        try:
            return sha, datetime.date.fromisoformat(day)
        except ValueError:
            return None

    return _cached(("last", root, head, rel), compute)  # type: ignore[no-any-return]


@dataclass
class _Repo:
    root: Path
    head: str
    untracked: set[str]
    shallow: frozenset[str]

    def rel(self, path: Path) -> str | None:
        try:
            return path.resolve().relative_to(self.root).as_posix()
        except ValueError:
            return None


def _open_repo(directory: Path, paths: list[Path]) -> _Repo | None:
    root = _git_root(directory)
    if root is None:
        return None
    head = (_git(root, "rev-parse", "--verify", "-q", "HEAD") or "").strip()
    if not head:
        return None  # a repository with no commits yet: nothing is committed
    rels = []
    for path in paths:
        try:
            rels.append(path.resolve().relative_to(root).as_posix())
        except ValueError:
            continue
    untracked: set[str] = set()
    if rels:
        out = _git(root, "status", "--porcelain=v1", "-z", "--ignored", "--", *rels) or ""
        for entry in out.split("\0"):
            if entry[:2] in ("??", "!!"):
                untracked.add(entry[3:].rstrip("/"))
    return _Repo(root, head, untracked, _shallow_commits(root))


# ---------------------------------------------------------------------------
# Per-input dates
# ---------------------------------------------------------------------------


def _mtime(path: Path) -> datetime.date | None:
    try:
        return datetime.date.fromtimestamp(path.stat().st_mtime)
    except OSError:
        return None


def _normal(text: str | None) -> str | None:
    """Line endings normalised, so ``core.autocrlf`` checkouts compare equal."""
    return text.replace("\r\n", "\n") if text is not None else None


def _read(path: Path) -> str | None:
    try:
        return _normal(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return None


def _is_untracked(repo: _Repo, rel: str) -> bool:
    return rel in repo.untracked or any(rel.startswith(u + "/") for u in repo.untracked)


def _file_date(path: Path, repo: _Repo | None, today: datetime.date) -> datetime.date | None:
    """A whole file (template fragment): uncommitted → today, else last commit."""
    rel = repo.rel(path) if repo else None
    if repo is None or rel is None or _is_untracked(repo, rel):
        return _mtime(path)
    blob = _head_blobs(repo.root, repo.head, (rel,)).get(rel)
    if blob is None:  # staged but never committed
        return today
    if _read(path) != _blob_text(repo.root, blob):
        return today
    last = _last_commit(repo.root, repo.head, rel)
    if last is None:
        return _mtime(path)
    if last[0] in repo.shallow:
        logger.debug("%s: history is shallow; using its modification time", path)
        return _mtime(path)
    return last[1]


_SHALLOW = object()


def _value_date(
    repo: _Repo,
    rels: tuple[str, ...],
    value_at: Callable[[dict[str, str | None]], Any],
    current: Any,
    today: datetime.date,
) -> Any:
    """When the value derived from the files *rels* last changed to *current*.

    Walks first-parent history newest first, rebuilding the files' blobs at
    each commit. Returns today when ``HEAD`` already differs (an uncommitted
    change), the date of the oldest commit in the newest run that still gives
    *current*, or ``_SHALLOW`` when that run reaches a shallow-clone boundary.
    """
    state: dict[str, str | None] = dict.fromkeys(rels)
    state.update(_head_blobs(repo.root, repo.head, rels))
    commits = _history(repo.root, repo.head, rels)
    if value_at(state) != current:
        return today  # the working tree differs from HEAD: being edited now
    if not commits:
        return None  # no history: the caller falls back to the modification time
    since: datetime.date | None = None
    for sha, day, changes in commits:
        if value_at(state) != current:
            break
        since = day
        if sha in repo.shallow:
            return _SHALLOW
        for path, old, _new in changes:
            if path in state:
                state[path] = old
    return since


def _split_frontmatter(text: str | None) -> tuple[dict[str, Any], str | None]:
    if text is None:
        return {}, None
    match = _FRONTMATTER_RE.match(text)
    if not match:
        return {}, text
    try:
        data = yaml.safe_load(match.group(1))
    except yaml.YAMLError:
        data = None
    return (data if isinstance(data, dict) else {}), text[match.end() :]


def _yaml(text: str | None) -> dict[str, Any]:
    if text is None:
        return {}
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError:
        return {}
    return data if isinstance(data, dict) else {}


def _body_date(doc_path: Path, repo: _Repo | None, today: datetime.date) -> datetime.date | None:
    """The ``.md`` body (frontmatter excluded): when it last changed."""
    rel = repo.rel(doc_path) if repo else None
    if repo is None or rel is None or _is_untracked(repo, rel):
        return _mtime(doc_path)
    current = _split_frontmatter(_read(doc_path))[1]

    def body_at(state: dict[str, str | None]) -> str | None:
        return _split_frontmatter(_blob_text(repo.root, state[rel]))[1]

    result = _value_date(repo, (rel,), body_at, current, today)
    if result is _SHALLOW or result is None:
        if result is _SHALLOW:
            logger.debug("%s: history is shallow; using its modification time", doc_path)
        return _mtime(doc_path)
    return result  # type: ignore[no-any-return]


def _cascade_files(doc_path: Path, repo_root: Path) -> list[Path]:
    """``_meta.yml`` paths from the repo root down to the document's folder."""
    doc_dir = doc_path.parent
    try:
        rel = doc_dir.relative_to(repo_root)
        dirs = [repo_root] + [
            repo_root / Path(*rel.parts[:i]) for i in range(1, len(rel.parts) + 1)
        ]
    except ValueError:
        dirs = [doc_dir]
    return [d / "_meta.yml" for d in dirs]


def _key_dates(
    keys: set[str],
    doc_path: Path,
    repo_root: Path,
    repo: _Repo | None,
    today: datetime.date,
) -> list[datetime.date]:
    """For each used key, when its resolved cascade value last changed."""
    metas = _cascade_files(doc_path, repo_root)
    layers: list[tuple[Path, dict[str, Any]]] = [(m, _yaml(_read(m))) for m in metas]
    layers.append((doc_path, _split_frontmatter(_read(doc_path))[0]))

    def resolved(values: list[dict[str, Any]], key: str) -> Any:
        for layer in reversed(values):
            if key in layer:
                return layer[key]
        return _MISSING

    current_layers = [data for _path, data in layers]
    rel_of = {path: (repo.rel(path) if repo else None) for path, _data in layers}
    rels = tuple(r for r in rel_of.values() if r is not None)
    parsed: dict[str, list[dict[str, Any]]] = {}

    def layers_at(state: dict[str, str | None]) -> list[dict[str, Any]]:
        assert repo is not None
        token = "\0".join(str(state.get(r)) for r in rels)
        if token not in parsed:
            values = []
            for path, _data in layers:
                rel = rel_of[path]
                text = _blob_text(repo.root, state.get(rel)) if rel else None
                if path == doc_path:
                    values.append(_split_frontmatter(text)[0])
                else:
                    values.append(_yaml(text))
            parsed[token] = values
        return parsed[token]

    dates: list[datetime.date] = []
    for key in sorted(keys):
        current = resolved(current_layers, key)
        if current is _MISSING:
            continue
        # The file that supplies the winning value.
        winner = next(path for path, data in reversed(layers) if key in data)
        rel = rel_of[winner]
        if repo is None or rel is None or _is_untracked(repo, rel):
            day = _mtime(winner)
        else:

            def key_at(state: dict[str, str | None], k: str = key) -> Any:
                return resolved(layers_at(state), k)

            result = _value_date(repo, rels, key_at, current, today)
            if result is _SHALLOW or result is None:
                if result is _SHALLOW:
                    logger.debug(
                        "%s: history is shallow; using %s's modification time", key, winner
                    )
                day = _mtime(winner)
            else:
                day = result
        if day is not None:
            dates.append(day)
    return dates


def _referenced_names(text: str) -> set[str]:
    from jinja2 import meta
    from jinja2.sandbox import SandboxedEnvironment

    try:
        return set(meta.find_undeclared_variables(SandboxedEnvironment().parse(text)))
    except Exception:
        return set()


def used_keys(names: set[str], raw_config: dict[str, Any]) -> set[str]:
    """Config keys the content reads: *names* ∩ config, plus ``output_filename``
    references, plus keys that those values themselves reference
    (``title: "{{ product }} guide"``)."""
    pending = {n for n in names if n in raw_config}
    raw_name = raw_config.get("output_filename")
    if isinstance(raw_name, str):
        pending |= {n for n in _referenced_names(raw_name) if n in raw_config}
    keys: set[str] = set()
    while pending:
        key = pending.pop()
        if key in keys:
            continue
        keys.add(key)
        value = raw_config.get(key)
        if isinstance(value, str) and "{{" in value:
            pending |= {n for n in _referenced_names(value) if n in raw_config} - keys
    keys.discard("date")
    return keys


# ---------------------------------------------------------------------------
# Public resolver
# ---------------------------------------------------------------------------


def _epoch_date() -> datetime.date | None:
    epoch = os.environ.get("SOURCE_DATE_EPOCH", "").strip()
    if not epoch.isdigit():
        return None
    return datetime.datetime.fromtimestamp(int(epoch), datetime.timezone.utc).date()


def _explicit(config: dict[str, Any]) -> tuple[str, datetime.date | None] | None:
    raw = config.get("date")
    if raw in (None, ""):
        return None
    if isinstance(raw, datetime.datetime):
        return str(raw), raw.date()
    if isinstance(raw, datetime.date):
        return str(raw), raw
    text = str(raw)
    try:
        return text, datetime.date.fromisoformat(text.strip()[:10])
    except ValueError:
        return text, None


def resolve(
    doc_path: Path | None,
    config: dict[str, Any],
    *,
    repo_root: Path | None = None,
    trace: Any = None,
    today: datetime.date | None = None,
) -> DocumentDate:
    """Resolve the date to show for *doc_path* (see the module docstring).

    *trace* is the :class:`~md_doc.renderer.RenderTrace` of the render whose
    output is being built. Without one, the trace of the last render of
    *doc_path* in this process is used, or the document is rendered once to
    record it.
    """
    today = today or datetime.date.today()
    explicit = _explicit(config)
    if explicit is not None and explicit[1] is not None:
        return DocumentDate(explicit[0], explicit[1], "explicit")
    computed = _computed(doc_path, config, repo_root=repo_root, trace=trace, today=today)
    if explicit is not None:  # free text ("Spring 2026") is shown as written
        return DocumentDate(explicit[0], computed.date, "explicit", computed.inputs)
    return computed


def _computed(
    doc_path: Path | None,
    config: dict[str, Any],
    *,
    repo_root: Path | None,
    trace: Any,
    today: datetime.date,
) -> DocumentDate:
    epoch = _epoch_date()
    if epoch is not None:
        return DocumentDate(format_date(epoch), epoch, "source_date_epoch")
    if doc_path is None:
        return DocumentDate(format_date(today), today, "today")
    doc_path = Path(doc_path).resolve()
    with _PIN_LOCK:
        pinned = _PINNED.get(doc_path)
    if pinned is not None:
        return DocumentDate(format_date(pinned), pinned, "pinned")
    if not doc_path.is_file():
        return DocumentDate(format_date(today), today, "today")

    from .config import _find_repo_root, load_config
    from .renderer import RenderTrace, last_trace, render

    root = Path(repo_root).resolve() if repo_root else _find_repo_root(doc_path.parent)
    if trace is None:
        trace = last_trace(doc_path)
    if trace is None:
        trace = RenderTrace()
        try:
            render(doc_path, repo_root=root, trace=trace)
        except Exception as exc:  # a broken template still has a source date
            logger.debug("%s: could not render to trace its inputs: %s", doc_path, exc)

    templates = [Path(p) for p in trace.templates if Path(p).resolve() != doc_path]
    keys = used_keys(set(trace.names), load_config(doc_path, repo_root=root))
    metas = _cascade_files(doc_path, root)
    repo = _open_repo(doc_path.parent, [doc_path, *templates, *metas])

    candidates: list[tuple[datetime.date, str]] = []
    body = _body_date(doc_path, repo, today)
    if body is not None:
        candidates.append((body, "body"))
    for template in templates:
        day = _file_date(template, repo, today)
        if day is not None:
            candidates.append((day, "template"))
    for day in _key_dates(keys, doc_path, root, repo, today):
        candidates.append((day, "key"))

    inputs = (doc_path, *templates)
    if not candidates:
        return DocumentDate(format_date(today), today, "today", inputs)
    newest = max(day for day, _what in candidates)
    if newest >= today:
        rule = "today"
    elif repo is None:
        rule = "mtime"
    else:
        rule = "git"
    return DocumentDate(format_date(newest), newest, rule, inputs)
