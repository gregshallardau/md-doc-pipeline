"""Per-user SQLite store for the web editor's state.

The browser editor keeps convenience data: revision history, the trash, dismissed
shared-content matches and UI preferences. All of it lives in one SQLite database
per user, never in a workspace folder, so workspaces contain only content. Losing
the database loses history, trash and layout, never a document.

Location: ``platformdirs.user_data_dir("md-doc")`` (``$MD_DOC_DATA_DIR``
overrides it). Preview scratch files go to ``platformdirs.user_cache_dir("md-doc")``
(``$MD_DOC_CACHE_DIR`` overrides it).

The database runs in WAL mode with a busy timeout and short transactions, so the
editor server, its preview workers and the ``md-doc editor-state`` command can use
it at the same time. Every operation opens its own connection, which also makes a
:class:`StateDB` safe to share between threads.

Older editors wrote ``.editor-history/``, ``.editor-trash/`` and
``.editor-ignored-matches.json`` into the workspace. :func:`StateDB.import_legacy`
copies them in and verifies the copy; :func:`StateDB.delete_legacy` removes only
verified, unchanged copies. The editor calls it right after the first import of a
workspace; the CLI only on request (``--delete-old``).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sqlite3
import threading
import time
import zlib
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ENV_DATA_DIR = "MD_DOC_DATA_DIR"
ENV_CACHE_DIR = "MD_DOC_CACHE_DIR"
DB_NAME = "editor-state.sqlite3"
SCHEMA_VERSION = 3

# Names older editors wrote into workspaces. Still skipped everywhere, and read as a
# fallback, for one release after the move to SQLite.
LEGACY_HISTORY = ".editor-history"
LEGACY_TRASH = ".editor-trash"
LEGACY_IGNORED = ".editor-ignored-matches.json"
LEGACY_NAMES = frozenset({LEGACY_HISTORY, LEGACY_TRASH, LEGACY_IGNORED})

DAY = 86_400.0
# Retention: every revision for KEEP_ALL_DAYS, then the newest per day until
# KEEP_DAILY_DAYS, then the newest per week. A file's newest revision is always kept.
KEEP_ALL_DAYS = 7
KEEP_DAILY_DAYS = 30
TRASH_DAYS = 30
PRUNE_INTERVAL = DAY

_HASH = re.compile(r"[0-9a-f]{64}")
_TRASH_ID = re.compile(r"[0-9a-f]{24}")
_WALK_SKIP = frozenset({"node_modules", "__pycache__", "venv", "site-packages"})

_MIGRATIONS: dict[int, list[str]] = {
    1: [
        """CREATE TABLE workspaces (
            id INTEGER PRIMARY KEY,
            path TEXT NOT NULL UNIQUE,
            created_at REAL NOT NULL
        )""",
        """CREATE TABLE blobs (
            hash TEXT PRIMARY KEY,
            size INTEGER NOT NULL,
            data BLOB NOT NULL
        )""",
        """CREATE TABLE revisions (
            id INTEGER PRIMARY KEY,
            workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
            path TEXT NOT NULL,
            hash TEXT NOT NULL REFERENCES blobs(hash),
            created_at REAL NOT NULL,
            source TEXT NOT NULL DEFAULT 'save'
        )""",
        "CREATE INDEX revisions_by_path ON revisions(workspace_id, path, created_at)",
        "CREATE INDEX revisions_by_hash ON revisions(hash)",
        """CREATE TABLE trash (
            id TEXT PRIMARY KEY,
            workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
            path TEXT NOT NULL,
            hash TEXT NOT NULL REFERENCES blobs(hash),
            mode INTEGER,
            deleted_at REAL NOT NULL
        )""",
        "CREATE INDEX trash_by_hash ON trash(hash)",
        """CREATE TABLE ignored_matches (
            workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
            key TEXT NOT NULL,
            name TEXT NOT NULL DEFAULT '',
            created_at REAL NOT NULL,
            PRIMARY KEY (workspace_id, key)
        )""",
        """CREATE TABLE ui_state (
            workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
            key TEXT NOT NULL,
            value TEXT NOT NULL,
            updated_at REAL NOT NULL,
            PRIMARY KEY (workspace_id, key)
        )""",
        """CREATE TABLE legacy_sources (
            workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
            source TEXT NOT NULL,
            kind TEXT NOT NULL,
            digest TEXT NOT NULL,
            items INTEGER NOT NULL,
            verified INTEGER NOT NULL,
            imported_at REAL NOT NULL,
            deleted_at REAL,
            PRIMARY KEY (workspace_id, source)
        )""",
        "CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    ],
    # A trashed folder is one item: its blob is a ZIP of everything inside it.
    2: ["ALTER TABLE trash ADD COLUMN kind TEXT NOT NULL DEFAULT 'file'"],
    # `md-doc refactor` and the editor's Shared content panel: one row per applied
    # refactor, with each file's content before and after, for a one-step undo.
    3: [
        """CREATE TABLE refactors (
            id TEXT PRIMARY KEY,
            workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
            summary TEXT NOT NULL,
            created_at REAL NOT NULL,
            undone_at REAL
        )""",
        "CREATE INDEX refactors_by_workspace ON refactors(workspace_id, created_at)",
        """CREATE TABLE refactor_files (
            refactor_id TEXT NOT NULL REFERENCES refactors(id) ON DELETE CASCADE,
            path TEXT NOT NULL,
            before_hash TEXT REFERENCES blobs(hash),
            after_hash TEXT NOT NULL REFERENCES blobs(hash),
            PRIMARY KEY (refactor_id, path)
        )""",
    ],
}


class StateDBError(RuntimeError):
    """The state database cannot be used (newer schema, corrupt file …)."""


def data_dir() -> Path:
    """Folder that holds the per-user state database."""
    override = os.environ.get(ENV_DATA_DIR)
    if override:
        return Path(override).expanduser()
    import platformdirs

    return Path(platformdirs.user_data_dir("md-doc", appauthor=False))


def cache_dir() -> Path:
    """Folder for disposable editor files such as preview PDFs."""
    override = os.environ.get(ENV_CACHE_DIR)
    if override:
        return Path(override).expanduser()
    import platformdirs

    return Path(platformdirs.user_cache_dir("md-doc", appauthor=False))


def db_path() -> Path:
    return data_dir() / DB_NAME


def content_hash(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def db_files(path: Path | None = None) -> list[Path]:
    """The database file plus its WAL and shared-memory companions that exist."""
    path = path or db_path()
    return [p for p in (path, Path(f"{path}-wal"), Path(f"{path}-shm")) if p.exists()]


def db_size(path: Path | None = None) -> int:
    return sum(p.stat().st_size for p in db_files(path))


@dataclass
class LegacyReport:
    """What :meth:`StateDB.import_legacy` found and copied for one scope."""

    root: Path
    revisions: int = 0
    trash: int = 0
    ignored: int = 0
    errors: list[str] = field(default_factory=list)
    sources: list[dict[str, Any]] = field(default_factory=list)

    @property
    def verified(self) -> bool:
        return not self.errors and all(s["verified"] for s in self.sources)


def _now() -> float:
    return time.time()


def _tree_digest(path: Path) -> str:
    """Stable fingerprint of a legacy file or folder (names and contents)."""
    digest = hashlib.sha256()
    if path.is_file():
        digest.update(path.read_bytes())
        return digest.hexdigest()
    for item in sorted(path.rglob("*")):
        if item.is_file() and not item.is_symlink():
            digest.update(item.relative_to(path).as_posix().encode() + b"\0")
            digest.update(content_hash(item.read_bytes()).encode())
    return digest.hexdigest()


def find_legacy(root: Path) -> list[Path]:
    """Every legacy editor state file or folder below *root* (without following links)."""
    root = Path(root)
    found: list[Path] = []
    if not root.is_dir():
        return found
    for directory, dirs, files in os.walk(root, followlinks=False):
        base = Path(directory)
        for name in (LEGACY_HISTORY, LEGACY_TRASH):
            if name in dirs and not (base / name).is_symlink():
                found.append(base / name)
        if LEGACY_IGNORED in files and not (base / LEGACY_IGNORED).is_symlink():
            found.append(base / LEGACY_IGNORED)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in _WALK_SKIP)
    return sorted(found)


def legacy_history(path: Path) -> list[dict[str, Any]]:
    """Revisions an older editor kept beside *path* (fallback reading)."""
    folder = path.parent / LEGACY_HISTORY / path.name
    if not folder.is_dir() or folder.is_symlink():
        return []
    items = []
    for item in folder.glob("*.txt"):
        if _HASH.fullmatch(item.stem) and item.is_file() and not item.is_symlink():
            stat = item.stat()
            items.append(
                {"hash": item.stem, "created_at": stat.st_mtime, "size": stat.st_size, "file": item}
            )
    return sorted(items, key=lambda r: r["created_at"], reverse=True)


class StateDB:
    """The editor state database. Cheap to construct; the file is created on first use."""

    def __init__(self, path: Path | None = None, *, timeout: float = 30.0) -> None:
        self.path = Path(path) if path is not None else db_path()
        self.timeout = timeout
        self._ready = False
        self._lock = threading.Lock()

    # ── connections ─────────────────────────────────────────────────────────

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=self.timeout, isolation_level=None)
        conn.execute(f"PRAGMA busy_timeout = {int(self.timeout * 1000)}")
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA synchronous = NORMAL")
        return conn

    def _ensure(self) -> None:
        if self._ready:
            return
        with self._lock:
            if self._ready:
                return
            new = not self.path.exists()
            self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            conn = self._connect()
            try:
                if new and os.name == "posix":
                    os.chmod(self.path, 0o600)  # holds copies of documents
                mode = conn.execute("PRAGMA journal_mode = WAL").fetchone()[0]
                if str(mode).lower() != "wal":  # pragma: no cover - exotic filesystems
                    raise StateDBError(f"SQLite WAL mode is unavailable for {self.path}")
                conn.execute("BEGIN IMMEDIATE")
                try:
                    conn.execute(
                        "CREATE TABLE IF NOT EXISTS schema_version "
                        "(version INTEGER NOT NULL, applied_at REAL NOT NULL)"
                    )
                    row = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()
                    current = row[0] or 0
                    if current > SCHEMA_VERSION:
                        raise StateDBError(
                            f"{self.path} was written by a newer md-doc (schema {current}); "
                            "upgrade md-doc or move the file away"
                        )
                    for version in sorted(v for v in _MIGRATIONS if v > current):
                        for statement in _MIGRATIONS[version]:
                            conn.execute(statement)
                        conn.execute("INSERT INTO schema_version VALUES (?, ?)", (version, _now()))
                    conn.execute("COMMIT")
                except BaseException:
                    conn.execute("ROLLBACK")
                    raise
            except sqlite3.DatabaseError as exc:
                raise StateDBError(f"Editor state database {self.path} is unusable: {exc}") from exc
            finally:
                conn.close()
            self._ready = True

    @contextmanager
    def _tx(self, write: bool = True) -> Iterator[sqlite3.Connection]:
        self._ensure()
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            try:
                yield conn
                conn.execute("COMMIT")
            except BaseException:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
        finally:
            conn.close()

    # ── helpers ─────────────────────────────────────────────────────────────

    @staticmethod
    def _scope(conn: sqlite3.Connection, root: Path, create: bool = True) -> int | None:
        key = str(Path(root).resolve())
        row = conn.execute("SELECT id FROM workspaces WHERE path = ?", (key,)).fetchone()
        if row:
            return int(row[0])
        if not create:
            return None
        cursor = conn.execute(
            "INSERT INTO workspaces (path, created_at) VALUES (?, ?)", (key, _now())
        )
        return int(cursor.lastrowid or 0)

    @staticmethod
    def _put_blob(conn: sqlite3.Connection, content: bytes) -> str:
        digest = content_hash(content)
        conn.execute(
            "INSERT OR IGNORE INTO blobs (hash, size, data) VALUES (?, ?, ?)",
            (digest, len(content), zlib.compress(content, 6)),
        )
        return digest

    @staticmethod
    def _blob(conn: sqlite3.Connection, digest: str) -> bytes | None:
        row = conn.execute("SELECT data FROM blobs WHERE hash = ?", (digest,)).fetchone()
        return zlib.decompress(row[0]) if row else None

    def get_meta(self, key: str) -> str | None:
        with self._tx(write=False) as conn:
            row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return row[0] if row else None

    def set_meta(self, key: str, value: str) -> None:
        with self._tx() as conn:
            conn.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (key, value))

    # ── history ─────────────────────────────────────────────────────────────

    def add_revision(
        self,
        root: Path,
        path: str,
        content: bytes,
        *,
        at: float | None = None,
        source: str = "save",
    ) -> str:
        """Record *content* as a revision of *path*; consecutive duplicates are skipped."""
        with self._tx() as conn:
            scope = self._scope(conn, root)
            digest = self._put_blob(conn, content)
            last = conn.execute(
                "SELECT hash FROM revisions WHERE workspace_id = ? AND path = ? "
                "ORDER BY created_at DESC, id DESC LIMIT 1",
                (scope, path),
            ).fetchone()
            if not last or last[0] != digest:
                conn.execute(
                    "INSERT INTO revisions (workspace_id, path, hash, created_at, source) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (scope, path, digest, _now() if at is None else at, source),
                )
        return digest

    def revisions(self, root: Path, path: str) -> list[dict[str, Any]]:
        """Revisions of *path*, newest first."""
        with self._tx(write=False) as conn:
            scope = self._scope(conn, root, create=False)
            if scope is None:
                return []
            rows = conn.execute(
                "SELECT r.id, r.hash, r.created_at, b.size, r.source FROM revisions r "
                "JOIN blobs b ON b.hash = r.hash WHERE r.workspace_id = ? AND r.path = ? "
                "ORDER BY r.created_at DESC, r.id DESC",
                (scope, path),
            ).fetchall()
        return [
            {"id": r[0], "hash": r[1], "created_at": r[2], "size": r[3], "source": r[4]}
            for r in rows
        ]

    def revision_content(self, root: Path, path: str, digest: str) -> bytes | None:
        with self._tx(write=False) as conn:
            scope = self._scope(conn, root, create=False)
            if scope is None:
                return None
            row = conn.execute(
                "SELECT 1 FROM revisions WHERE workspace_id = ? AND path = ? AND hash = ?",
                (scope, path, digest),
            ).fetchone()
            return self._blob(conn, digest) if row else None

    def rename_path(self, root: Path, old: str, new: str) -> None:
        """Move a file's history with it; for a folder, the history of every file inside."""
        with self._tx() as conn:
            scope = self._scope(conn, root, create=False)
            if scope is not None:
                conn.execute(
                    "UPDATE revisions SET path = ? || substr(path, ?) WHERE workspace_id = ? "
                    "AND (path = ? OR substr(path, 1, ?) = ?)",
                    (new, len(old) + 1, scope, old, len(old) + 1, old + "/"),
                )

    # ── trash ───────────────────────────────────────────────────────────────

    def trash_put(
        self,
        root: Path,
        path: str,
        content: bytes,
        *,
        mode: int | None = None,
        identifier: str | None = None,
        at: float | None = None,
        kind: str = "file",
    ) -> str:
        """Keep *content* in the trash. *kind* is ``file``, or ``folder`` for a ZIP of one."""
        import secrets

        if kind not in {"file", "folder"}:
            raise ValueError(f"Unknown trash item kind: {kind}")
        identifier = identifier or secrets.token_hex(12)
        with self._tx() as conn:
            scope = self._scope(conn, root)
            digest = self._put_blob(conn, content)
            conn.execute(
                "INSERT INTO trash (id, workspace_id, path, hash, mode, deleted_at, kind) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (identifier, scope, path, digest, mode, _now() if at is None else at, kind),
            )
        return identifier

    def trash_items(self, root: Path) -> list[dict[str, Any]]:
        with self._tx(write=False) as conn:
            scope = self._scope(conn, root, create=False)
            if scope is None:
                return []
            rows = conn.execute(
                "SELECT t.id, t.path, t.deleted_at, b.size, t.kind FROM trash t "
                "JOIN blobs b ON b.hash = t.hash WHERE t.workspace_id = ? "
                "ORDER BY t.deleted_at DESC",
                (scope,),
            ).fetchall()
        return [
            {"id": r[0], "path": r[1], "deleted_at": r[2], "size": r[3], "kind": r[4]} for r in rows
        ]

    def trash_get(self, root: Path, identifier: str) -> dict[str, Any] | None:
        with self._tx(write=False) as conn:
            scope = self._scope(conn, root, create=False)
            row = conn.execute(
                "SELECT path, hash, mode, deleted_at, kind FROM trash "
                "WHERE id = ? AND workspace_id = ?",
                (identifier, scope),
            ).fetchone()
            if not row:
                return None
            content = self._blob(conn, row[1])
        return {
            "id": identifier,
            "path": row[0],
            "content": content,
            "mode": row[2],
            "kind": row[4],
        }

    def trash_delete(self, identifier: str) -> None:
        with self._tx() as conn:
            conn.execute("DELETE FROM trash WHERE id = ?", (identifier,))

    # ── ignored shared-content matches ──────────────────────────────────────

    def ignored(self, root: Path) -> dict[str, dict[str, str]]:
        with self._tx(write=False) as conn:
            scope = self._scope(conn, root, create=False)
            rows = conn.execute(
                "SELECT key, name FROM ignored_matches WHERE workspace_id = ?", (scope,)
            ).fetchall()
        return {r[0]: {"name": r[1]} for r in rows}

    def set_ignored(self, root: Path, key: str, ignored: bool, name: str = "") -> None:
        with self._tx() as conn:
            scope = self._scope(conn, root)
            if ignored:
                conn.execute(
                    "INSERT OR REPLACE INTO ignored_matches VALUES (?, ?, ?, ?)",
                    (scope, key, name, _now()),
                )
            else:
                conn.execute(
                    "DELETE FROM ignored_matches WHERE workspace_id = ? AND key = ?", (scope, key)
                )

    # ── UI state ────────────────────────────────────────────────────────────

    def ui_state(self, root: Path) -> dict[str, Any]:
        with self._tx(write=False) as conn:
            scope = self._scope(conn, root, create=False)
            rows = conn.execute(
                "SELECT key, value FROM ui_state WHERE workspace_id = ?", (scope,)
            ).fetchall()
        return {r[0]: json.loads(r[1]) for r in rows}

    def set_ui_state(self, root: Path, values: Mapping[str, Any]) -> None:
        """Store each key's JSON value; a ``None`` value removes the key."""
        with self._tx() as conn:
            scope = self._scope(conn, root)
            for key, value in values.items():
                if value is None:
                    conn.execute(
                        "DELETE FROM ui_state WHERE workspace_id = ? AND key = ?", (scope, key)
                    )
                else:
                    conn.execute(
                        "INSERT OR REPLACE INTO ui_state VALUES (?, ?, ?, ?)",
                        (scope, key, json.dumps(value), _now()),
                    )

    # ── maintenance ─────────────────────────────────────────────────────────

    def prune(
        self,
        *,
        now: float | None = None,
        keep_all_days: float = KEEP_ALL_DAYS,
        keep_daily_days: float = KEEP_DAILY_DAYS,
        trash_days: float = TRASH_DAYS,
    ) -> dict[str, int]:
        """Apply history retention, purge old trash and drop unreferenced blobs."""
        now = _now() if now is None else now
        with self._tx(write=False) as conn:
            rows = conn.execute(
                "SELECT id, workspace_id, path, created_at FROM revisions "
                "ORDER BY workspace_id, path, created_at DESC, id DESC"
            ).fetchall()
        drop: list[int] = []
        group: tuple[int, str] | None = None
        buckets: set[tuple[str, int]] = set()
        for identifier, scope, path, created in rows:
            age = (now - created) / DAY
            if age <= keep_daily_days:
                bucket = ("d", int(created // DAY))
            else:
                bucket = ("w", int(created // (7 * DAY)))
            if (scope, path) != group:
                # The newest revision of every file is always kept.
                group, buckets = (scope, path), {bucket}
            elif age <= keep_all_days:
                buckets.add(bucket)
            elif bucket in buckets:
                drop.append(identifier)
            else:
                buckets.add(bucket)
        for start in range(0, len(drop), 500):  # short transactions
            chunk = drop[start : start + 500]
            with self._tx() as conn:
                conn.execute(
                    f"DELETE FROM revisions WHERE id IN ({','.join('?' * len(chunk))})", chunk
                )
        with self._tx() as conn:
            trash = conn.execute(
                "DELETE FROM trash WHERE deleted_at < ?", (now - trash_days * DAY,)
            ).rowcount
            conn.execute(
                "DELETE FROM refactors WHERE created_at < ?", (now - keep_daily_days * DAY,)
            )
            blobs = conn.execute(
                "DELETE FROM blobs WHERE hash NOT IN (SELECT hash FROM revisions) "
                "AND hash NOT IN (SELECT hash FROM trash) "
                "AND hash NOT IN (SELECT before_hash FROM refactor_files "
                "WHERE before_hash IS NOT NULL) "
                "AND hash NOT IN (SELECT after_hash FROM refactor_files)"
            ).rowcount
            conn.execute("INSERT OR REPLACE INTO meta VALUES ('last_prune', ?)", (repr(now),))
        return {"revisions": len(drop), "trash": trash, "blobs": blobs}

    def prune_due(self, interval: float = PRUNE_INTERVAL) -> bool:
        last = self.get_meta("last_prune")
        return last is None or float(last) < _now() - interval

    def vacuum(self) -> None:
        self._ensure()
        conn = self._connect()
        try:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            conn.execute("VACUUM")
        finally:
            conn.close()

    def info(self) -> dict[str, Any]:
        """Location, size and row counts, per workspace (paths that have rows)."""
        result: dict[str, Any] = {
            "path": str(self.path),
            "exists": self.path.exists(),
            "size": db_size(self.path),
            "workspaces": [],
        }
        if not self.path.exists():
            return result
        with self._tx(write=False) as conn:
            totals = conn.execute(
                "SELECT (SELECT COUNT(*) FROM revisions), (SELECT COUNT(*) FROM blobs), "
                "(SELECT COALESCE(SUM(LENGTH(data)), 0) FROM blobs), (SELECT COUNT(*) FROM trash)"
            ).fetchone()
            for row in conn.execute(
                "SELECT w.path, "
                "(SELECT COUNT(*) FROM revisions r WHERE r.workspace_id = w.id), "
                "(SELECT COUNT(DISTINCT path) FROM revisions r WHERE r.workspace_id = w.id), "
                "(SELECT COUNT(*) FROM trash t WHERE t.workspace_id = w.id), "
                "(SELECT COUNT(*) FROM ignored_matches i WHERE i.workspace_id = w.id), "
                "(SELECT COUNT(*) FROM ui_state u WHERE u.workspace_id = w.id) "
                "FROM workspaces w ORDER BY w.path"
            ):
                result["workspaces"].append(
                    dict(zip(("path", "revisions", "files", "trash", "ignored", "ui_keys"), row))
                )
        result.update(revisions=totals[0], blobs=totals[1], stored_bytes=totals[2], trash=totals[3])
        return result

    # ── refactor history ────────────────────────────────────────────────────

    def add_refactor(
        self,
        root: Path,
        identifier: str,
        summary: str,
        files: list[tuple[str, bytes | None, bytes]],
    ) -> None:
        """Record an applied refactor: each file's path, content before (``None`` if
        the refactor created it) and content after."""
        with self._tx() as conn:
            scope = self._scope(conn, root)
            conn.execute(
                "INSERT INTO refactors (id, workspace_id, summary, created_at) VALUES (?, ?, ?, ?)",
                (identifier, scope, summary, _now()),
            )
            for path, before, after in files:
                conn.execute(
                    "INSERT INTO refactor_files VALUES (?, ?, ?, ?)",
                    (
                        identifier,
                        path,
                        None if before is None else self._put_blob(conn, before),
                        self._put_blob(conn, after),
                    ),
                )

    def refactors(self, root: Path, limit: int = 20) -> list[dict[str, Any]]:
        """Recent refactors in *root*, newest first."""
        with self._tx(write=False) as conn:
            scope = self._scope(conn, root, create=False)
            if scope is None:
                return []
            rows = conn.execute(
                "SELECT r.id, r.summary, r.created_at, r.undone_at, "
                "(SELECT COUNT(*) FROM refactor_files f WHERE f.refactor_id = r.id) "
                "FROM refactors r WHERE r.workspace_id = ? "
                "ORDER BY r.created_at DESC, r.rowid DESC LIMIT ?",
                (scope, limit),
            ).fetchall()
        keys = ("id", "summary", "created_at", "undone_at", "files")
        return [dict(zip(keys, row)) for row in rows]

    def refactor(self, identifier: str) -> dict[str, Any] | None:
        """One refactor with its workspace path and files (``before`` content, ``after`` hash)."""
        with self._tx(write=False) as conn:
            row = conn.execute(
                "SELECT r.id, w.path, r.summary, r.created_at, r.undone_at FROM refactors r "
                "JOIN workspaces w ON w.id = r.workspace_id WHERE r.id = ?",
                (identifier,),
            ).fetchone()
            if row is None:
                return None
            files = [
                {
                    "path": path,
                    "before": None if before is None else self._blob(conn, before),
                    "after": after,
                }
                for path, before, after in conn.execute(
                    "SELECT path, before_hash, after_hash FROM refactor_files "
                    "WHERE refactor_id = ? ORDER BY path",
                    (identifier,),
                )
            ]
        keys = ("id", "root", "summary", "created_at", "undone_at")
        return {**dict(zip(keys, row)), "files": files}

    def set_refactor_undone(self, identifier: str) -> None:
        with self._tx() as conn:
            conn.execute("UPDATE refactors SET undone_at = ? WHERE id = ?", (_now(), identifier))

    # ── migration from workspace files ──────────────────────────────────────

    def import_legacy(self, root: Path, only: list[Path] | None = None) -> LegacyReport:
        """Copy every legacy state file below *root* (or just *only*) into the database.

        Each copy is read back and compared before it counts as verified. Idempotent:
        importing again adds nothing new. Nothing in the workspace is changed; see
        :meth:`delete_legacy`.
        """
        root = Path(root).resolve()
        report = LegacyReport(root)
        for source in find_legacy(root) if only is None else only:
            if source.name == LEGACY_HISTORY:
                kind = "history"
                items, verified = self._import_history(root, source, report)
            elif source.name == LEGACY_TRASH:
                kind = "trash"
                items, verified = self._import_trash(root, source, report)
            else:
                kind = "ignored"
                items, verified = self._import_ignored(root, source, report)
            relative = source.relative_to(root).as_posix()
            entry = {
                "source": relative,
                "kind": kind,
                "items": items,
                "verified": verified,
                "digest": _tree_digest(source),
            }
            report.sources.append(entry)
            with self._tx() as conn:
                scope = self._scope(conn, root)
                conn.execute(
                    "INSERT OR REPLACE INTO legacy_sources "
                    "(workspace_id, source, kind, digest, items, verified, imported_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (scope, relative, kind, entry["digest"], items, int(verified), _now()),
                )
        return report

    def _import_history(self, root: Path, folder: Path, report: LegacyReport) -> tuple[int, bool]:
        items, ok = 0, True
        for file_dir in sorted(p for p in folder.iterdir() if p.is_dir() and not p.is_symlink()):
            relative = (folder.parent / file_dir.name).relative_to(root).as_posix()
            copies = sorted(
                (p for p in file_dir.glob("*.txt") if p.is_file() and not p.is_symlink()),
                key=lambda p: (p.stat().st_mtime, p.name),
            )
            for copy in copies:
                content = copy.read_bytes()
                digest = content_hash(content)
                if _HASH.fullmatch(copy.stem) and copy.stem != digest:
                    report.errors.append(f"{copy}: content does not match its name")
                    ok = False
                    continue
                with self._tx() as conn:
                    scope = self._scope(conn, root)
                    self._put_blob(conn, content)
                    exists = conn.execute(
                        "SELECT 1 FROM revisions WHERE workspace_id = ? AND path = ? AND hash = ?",
                        (scope, relative, digest),
                    ).fetchone()
                    if not exists:
                        conn.execute(
                            "INSERT INTO revisions (workspace_id, path, hash, created_at, source) "
                            "VALUES (?, ?, ?, ?, 'legacy')",
                            (scope, relative, digest, copy.stat().st_mtime),
                        )
                if self.revision_content(root, relative, digest) != content:
                    report.errors.append(f"{copy}: verification failed")
                    ok = False
                    continue
                items += 1
        report.revisions += items
        return items, ok

    def _import_trash(self, root: Path, folder: Path, report: LegacyReport) -> tuple[int, bool]:
        items, ok = 0, True
        base = folder.parent  # location.json paths are relative to the editor's root
        for item in sorted(p for p in folder.iterdir() if p.is_dir() and not p.is_symlink()):
            try:
                original = json.loads((item / "location.json").read_text(encoding="utf-8"))["path"]
                target = (base / original).resolve()
                relative = target.relative_to(root).as_posix()
                payload = item / Path(original).name
                content = payload.read_bytes()
            except (OSError, ValueError, KeyError, TypeError) as exc:
                report.errors.append(f"{item}: {exc}")
                ok = False
                continue
            identifier = item.name if _TRASH_ID.fullmatch(item.name) else None
            existing = self.trash_get(root, identifier) if identifier else None
            if existing is None:
                identifier = self.trash_put(
                    root,
                    relative,
                    content,
                    mode=payload.stat().st_mode & 0o777,
                    identifier=identifier,
                    at=item.stat().st_mtime,
                )
                existing = self.trash_get(root, identifier)
            if not existing or existing["content"] != content or existing["path"] != relative:
                report.errors.append(f"{item}: verification failed")
                ok = False
                continue
            items += 1
        report.trash += items
        return items, ok

    def _import_ignored(self, root: Path, file: Path, report: LegacyReport) -> tuple[int, bool]:
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("not a JSON object")
        except (OSError, ValueError) as exc:
            report.errors.append(f"{file}: {exc}")
            return 0, False
        with self._tx() as conn:
            scope = self._scope(conn, root)
            for key, value in data.items():
                name = value.get("name", "") if isinstance(value, dict) else ""
                conn.execute(
                    "INSERT OR IGNORE INTO ignored_matches VALUES (?, ?, ?, ?)",
                    (scope, str(key), str(name)[:120], _now()),
                )
        ok = set(map(str, data)) <= set(self.ignored(root))
        if not ok:
            report.errors.append(f"{file}: verification failed")
        report.ignored += len(data)
        return len(data), ok

    def legacy_sources(self, root: Path) -> list[dict[str, Any]]:
        """Imported legacy sources still on disk, with whether they can be deleted safely."""
        root = Path(root).resolve()
        with self._tx(write=False) as conn:
            scope = self._scope(conn, root, create=False)
            rows = conn.execute(
                "SELECT source, kind, digest, items, verified FROM legacy_sources "
                "WHERE workspace_id = ? AND deleted_at IS NULL ORDER BY source",
                (scope,),
            ).fetchall()
        result = []
        for source, kind, digest, items, verified in rows:
            path = root / source
            if not path.exists():
                continue
            unchanged = _tree_digest(path) == digest
            result.append(
                {
                    "source": source,
                    "kind": kind,
                    "items": items,
                    "verified": bool(verified),
                    "unchanged": unchanged,
                    "deletable": bool(verified) and unchanged,
                }
            )
        return result

    def delete_legacy(self, root: Path, within: Path | None = None) -> list[str]:
        """Delete legacy sources that were imported, verified and not changed since.

        Only call this when the user asked for it. *within* limits deletion to one
        folder below *root*.
        """
        root = Path(root).resolve()
        deleted = []
        for entry in self.legacy_sources(root):
            path = root / entry["source"]
            if not entry["deletable"] or (within and not path.is_relative_to(within)):
                continue
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path)
            else:
                path.unlink()
            deleted.append(entry["source"])
            with self._tx() as conn:
                conn.execute(
                    "UPDATE legacy_sources SET deleted_at = ? WHERE source = ? AND workspace_id = "
                    "(SELECT id FROM workspaces WHERE path = ?)",
                    (_now(), entry["source"], str(root)),
                )
        return deleted


_instances: dict[Path, StateDB] = {}
_instances_lock = threading.Lock()


def get_db() -> StateDB:
    """The shared database for the current data folder (re-resolved on every call)."""
    path = db_path()
    with _instances_lock:
        if path not in _instances:
            _instances[path] = StateDB(path)
        return _instances[path]
