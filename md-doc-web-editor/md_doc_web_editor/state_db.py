"""The editor's view of the per-user state database (:mod:`md_doc.editor_state`).

History, trash and dismissed shared-content matches are keyed by *scope*: the
project root of the file (``_find_repo_root``), so a document keeps one history
whether the editor was opened at the workspace or at a folder inside it. UI state
is keyed by the folder the editor was opened at.

Nothing here writes into a workspace. Files that older editors left there
(``.editor-history/``, ``.editor-trash/``, ``.editor-ignored-matches.json``) are
imported once per process and still read as a fallback for one release; they are
deleted by :func:`ensure_migrated` once verified (and by
``/api/state/legacy/delete`` for any leftovers).
"""

from __future__ import annotations

import logging
import os
import re
import shutil
import threading
from pathlib import Path
from typing import Any, Callable

from fastapi import HTTPException
from pydantic import BaseModel, Field

from md_doc import editor_state
from md_doc.config import _find_repo_root
from md_doc.editor_state import LEGACY_IGNORED, LEGACY_TRASH, get_db

logger = logging.getLogger(__name__)

_migrated: set[tuple[Path, Path]] = set()
_migrate_lock = threading.Lock()


def scope_of(path: Path) -> tuple[Path, str]:
    """The scope root for *path* and *path* relative to it (POSIX)."""
    path = Path(path)
    base = path if path.is_dir() else path.parent
    root = _find_repo_root(base)
    for candidate in (path.resolve(), Path(os.path.abspath(path))):
        if candidate.is_relative_to(root):
            return root, candidate.relative_to(root).as_posix()
    base = base.resolve()
    return base, "." if path.is_dir() else path.name


def ensure_migrated(root: Path) -> None:
    """Import legacy workspace state under *root* once per process, then clean it up.

    This is the first-run cleanup pass: every old ``.editor-*`` file the import copied
    and read back successfully, and that has not changed since, is deleted so the
    workspace holds only content. Anything that failed verification stays on disk and
    remains readable through the fallback.
    """
    db = get_db()
    scope = scope_of(root)[0]
    key = (db.path, scope)
    with _migrate_lock:
        if key in _migrated:
            return
        _migrated.add(key)
    try:
        report = db.import_legacy(scope)
        if report.errors:
            logger.warning("Editor state import from %s: %s", scope, "; ".join(report.errors))
        removed = db.delete_legacy(scope)
        if removed:
            logger.info("Removed old editor state from %s: %s", scope, ", ".join(removed))
    except Exception as exc:  # noqa: BLE001 - old files stay readable as a fallback
        logger.warning("Could not import editor state from %s: %s", scope, exc)


def preserve_revision(path: Path, content: bytes) -> None:
    """Record *content* as a revision of *path* in the state database."""
    root, relative = scope_of(path)
    get_db().add_revision(root, relative, content)


def ignored(workspace: Path) -> dict[str, Any]:
    """Dismissed matches for *workspace*, including a legacy file changed since import."""
    db = get_db()
    root = scope_of(workspace)[0]
    legacy = Path(workspace) / LEGACY_IGNORED
    if legacy.is_file():
        relative = scope_of(legacy)[1]
        recorded = {s["source"]: s for s in db.legacy_sources(root)}
        if relative not in recorded or not recorded[relative]["unchanged"]:
            db.import_legacy(root, only=[legacy])
    return db.ignored(root)


def set_ignored(workspace: Path, key: str, value: bool, name: str = "") -> None:
    get_db().set_ignored(scope_of(workspace)[0], key, value, name)


def entry_scope(path: Path) -> tuple[Path, str]:
    """Like :func:`scope_of`, but a folder is placed by its parent.

    A folder that holds its own ``.git`` or ``pyproject.toml`` would otherwise be its
    own scope, and its trash item or history could not be found from the workspace.
    """
    path = Path(os.path.abspath(path))
    root, parent = scope_of(path.parent)
    return root, path.name if parent == "." else f"{parent}/{path.name}"


def rename(source: Path, destination: Path) -> None:
    """Move a file's history with it, or the history of every file in a folder."""
    old_root, old = entry_scope(source)
    new_root, new = entry_scope(destination)
    if old_root == new_root:
        get_db().rename_path(old_root, old, new)


# A trashed folder is stored whole, so it can only be as large as a preview snapshot.
MAX_FOLDER_TRASH_BYTES = 128 * 1024 * 1024


def folder_archive(folder: Path) -> bytes:
    """Everything in *folder* (hidden files and empty folders too) as a ZIP.

    Each entry keeps its permission bits. A folder holding links is refused, because a
    restore could not put them back as they were.
    """
    import io
    import zipfile

    buffer = io.BytesIO()
    total = 0
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
        for directory, dirs, files in os.walk(folder, followlinks=False):
            base = Path(directory)
            for name in sorted(dirs + files):
                item = base / name
                if item.is_symlink():
                    raise HTTPException(
                        400, "This folder contains links, so it cannot be moved to trash"
                    )
                relative = item.relative_to(folder).as_posix()
                stat = item.stat()
                if item.is_dir():
                    info = zipfile.ZipInfo(relative + "/")
                    info.external_attr = ((stat.st_mode & 0o777) << 16) | 0x10
                    archive.writestr(info, b"")
                    continue
                total += stat.st_size
                if total > MAX_FOLDER_TRASH_BYTES:
                    raise HTTPException(
                        413, "This folder is larger than 128 MiB, too large for the editor trash"
                    )
                info = zipfile.ZipInfo(relative)
                info.external_attr = (stat.st_mode & 0o777) << 16
                archive.writestr(info, item.read_bytes())
    return buffer.getvalue()


def extract_folder(content: bytes, destination: Path, mode: int | None) -> None:
    """Recreate a trashed folder at *destination*, which must not exist yet.

    The folder is built under a hidden temporary name beside *destination* and renamed
    into place, so the tree never shows a half-restored folder.
    """
    import io
    import tempfile
    import zipfile

    staging = Path(tempfile.mkdtemp(prefix=".editor-restore-", dir=destination.parent))
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            for info in archive.infolist():
                target = (staging / info.filename).resolve()
                if (
                    info.filename.startswith("/")
                    or ".." in Path(info.filename).parts
                    or not target.is_relative_to(staging.resolve())
                ):
                    raise HTTPException(400, "Trash item is damaged")
                permissions = (info.external_attr >> 16) & 0o777
                if info.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(archive.read(info))
                if permissions:
                    os.chmod(target, permissions)
        os.chmod(staging, mode if mode else 0o755)
        staging.rename(destination)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise


def trash(workspace: Path, source: Path) -> str:
    """Move *source* (a file or a folder) into the database trash and return the item id."""
    mode = source.stat().st_mode & 0o777
    if source.is_dir():
        root, relative = entry_scope(source)
        identifier = get_db().trash_put(
            root, relative, folder_archive(source), mode=mode, kind="folder"
        )
        shutil.rmtree(source)
        return identifier
    root, relative = scope_of(source)
    identifier = get_db().trash_put(root, relative, source.read_bytes(), mode=mode)
    source.unlink()
    return identifier


class UiStateRequest(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)
    # Who sent the write and when, in that browser's own increasing order (#134). A
    # browser's writes can arrive out of order; the server keeps the newest per key.
    client: str = Field(default="", max_length=100)
    seq: int = 0


# The most clients whose write sequences are remembered (oldest forgotten first).
_UI_CLIENTS = 200


def install_state(app, workspace: Path, write_lock, locate: Callable[[str], Path]) -> None:
    """History, trash, UI state and migration endpoints for one editor root.

    *locate* turns an API path into a file (same rules as ``/api/file``). Trash paths
    are relative to *workspace*, like ``/api/files/action``.
    """
    workspace = Path(workspace).resolve()
    ensure_migrated(workspace)

    def check(path: str) -> Path:
        try:
            return locate(path)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

    # ── UI state: the seam for client-side loadUiState / saveUiState ─────────

    # client -> key -> the newest sequence applied (or superseded) for that key. Kept in
    # memory: it only has to order writes that are in flight at the same time.
    ui_seqs: dict[str, dict[str, int]] = {}
    ui_lock = threading.Lock()

    @app.get("/api/ui-state")
    def get_ui_state(client: str = ""):
        with ui_lock:
            values = get_db().ui_state(workspace)
            if not client:
                return {"values": values}
            # Lets the browser tell which of its journaled writes have landed.
            return {"values": values, "seqs": dict(ui_seqs.get(client, {}))}

    @app.put("/api/ui-state")
    def put_ui_state(req: UiStateRequest):
        if len(req.values) > 200 or any(len(key) > 200 for key in req.values):
            raise HTTPException(400, "Too many or too long UI state keys")
        import json

        if len(json.dumps(req.values)) > 2 * 1024 * 1024:
            raise HTTPException(413, "UI state is too large")
        with ui_lock:
            values = req.values
            if req.client:
                seen = ui_seqs.pop(req.client, {})
                ui_seqs[req.client] = seen
                while len(ui_seqs) > _UI_CLIENTS:
                    ui_seqs.pop(next(iter(ui_seqs)))
                # A write that arrives after a newer one from the same browser is stale.
                values = {k: v for k, v in values.items() if req.seq >= seen.get(k, req.seq)}
                for k in values:
                    seen[k] = req.seq
            get_db().set_ui_state(workspace, values)
        return {"ok": True, "stale": sorted(set(req.values) - set(values))}

    # ── History ─────────────────────────────────────────────────────────────

    @app.get("/api/history")
    def history(path: str):
        full = check(path)
        root, relative = scope_of(full)
        items = [
            {k: r[k] for k in ("hash", "created_at", "size", "source")}
            for r in get_db().revisions(root, relative)
        ]
        known = {item["hash"] for item in items}
        for legacy in editor_state.legacy_history(full):  # fallback for one release
            if legacy["hash"] not in known:
                items.append(
                    {
                        "hash": legacy["hash"],
                        "created_at": legacy["created_at"],
                        "size": legacy["size"],
                        "source": "legacy",
                    }
                )
        items.sort(key=lambda item: item["created_at"], reverse=True)
        return {"path": path, "revisions": items}

    @app.get("/api/history/revision")
    def history_revision(path: str, hash: str):
        if not re.fullmatch(r"[0-9a-f]{64}", hash):
            raise HTTPException(400, "Unknown revision")
        full = check(path)
        root, relative = scope_of(full)
        content = get_db().revision_content(root, relative, hash)
        if content is None:
            legacy = next((r for r in editor_state.legacy_history(full) if r["hash"] == hash), None)
            if legacy is None:
                raise HTTPException(404, "Revision not found")
            content = legacy["file"].read_bytes()
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise HTTPException(415, "Revision is not UTF-8 text") from exc
        return {"path": path, "hash": hash, "content": text}

    # ── Trash ───────────────────────────────────────────────────────────────

    @app.get("/api/trash")
    def trash_list():
        root = scope_of(workspace)[0]
        items = []
        for item in get_db().trash_items(root):
            original = root / item["path"]
            if original.is_relative_to(workspace):
                relative = original.relative_to(workspace).as_posix()
                items.append({**item, "path": relative, "legacy": False})
        known = {item["id"] for item in items}
        legacy = workspace / LEGACY_TRASH
        if legacy.is_dir() and not legacy.is_symlink():
            import json

            for folder in sorted(legacy.iterdir()):
                if folder.name in known or not re.fullmatch(r"[a-f0-9]{24}", folder.name):
                    continue
                try:
                    path = json.loads((folder / "location.json").read_text())["path"]
                except (OSError, ValueError, KeyError, TypeError):
                    continue
                items.append(
                    {
                        "id": folder.name,
                        "path": path,
                        "deleted_at": folder.stat().st_mtime,
                        "size": None,
                        "kind": "file",
                        "legacy": True,
                    }
                )
        return {"items": items}

    # ── Migration from workspace files ──────────────────────────────────────

    @app.get("/api/state/legacy")
    def legacy_sources():
        root = scope_of(workspace)[0]
        return {
            "database": str(get_db().path),
            "sources": [
                s
                for s in get_db().legacy_sources(root)
                if (root / s["source"]).is_relative_to(workspace)
            ],
        }

    @app.post("/api/state/legacy/delete")
    def legacy_delete():
        root = scope_of(workspace)[0]
        with write_lock:
            # Import anything new first so deletion never loses a copy.
            get_db().import_legacy(root)
            deleted = get_db().delete_legacy(root, within=workspace)
        return {"deleted": deleted}


def restore_from_trash(workspace: Path, identifier: str, resolve: Callable[[str], Path]) -> Path:
    """Put trash item *identifier* back where it came from; returns the restored path."""
    db = get_db()
    root = scope_of(workspace)[0]
    item = db.trash_get(root, identifier)
    if item is not None:
        original = root / item["path"]
        if not original.resolve().is_relative_to(Path(workspace).resolve()):
            raise HTTPException(400, "Trash item belongs to another workspace")
        if original.exists():
            raise HTTPException(409, "Original filename is occupied")
        if not original.parent.is_dir():
            original.parent.mkdir(parents=True)
        if item["kind"] == "folder":
            extract_folder(item["content"], original, item["mode"])
        else:
            from .snapshots import atomic_write_bytes

            atomic_write_bytes(original, item["content"], item["mode"])
        db.trash_delete(identifier)
        return original
    # Fallback for one release: an item an older editor put in .editor-trash.
    import json

    folder = Path(workspace) / LEGACY_TRASH / identifier
    if not folder.is_dir() or folder.is_symlink():
        raise HTTPException(404, "Trash item missing")
    original = resolve(json.loads((folder / "location.json").read_text())["path"])
    if original.exists():
        raise HTTPException(409, "Original filename is occupied")
    (folder / original.name).rename(original)
    shutil.rmtree(folder)
    return original
