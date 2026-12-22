"""Isolated, bounded filesystem snapshots shared by inspection and output jobs.

Preserving the project-relative tree lets the existing pipeline resolve metadata,
includes, imports and assets without a second implementation of its cascade.
"""

from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path

from md_doc.config import _find_repo_root

TEXT_SUFFIXES = {".md", ".css", ".yml", ".yaml", ".html", ".jinja", ".j2", ".txt", ".csv"}
ASSET_SUFFIXES = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".svg",
    ".webp",
    ".ico",
    ".ttf",
    ".otf",
    ".woff",
    ".woff2",
    ".pptx",
    ".potx",
}
EXCLUDED = {
    "node_modules",
    "__pycache__",
    "dist",
    "build",
    "Exports",
    "md-doc-web-editor",
    "filament-md-doc",
}
MAX_SNAPSHOT_BYTES = 128 * 1024 * 1024
MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_FILES = 10000


def revision(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def safe_path(workspace: Path, relative: str) -> Path:
    path = (workspace / relative).resolve()
    if Path(relative).is_absolute() or not path.is_relative_to(workspace):
        raise ValueError("Path escapes workspace")
    return path


def author_path(workspace: Path, relative: str) -> Path:
    """Project dependency handles allow editing inherited themes and fragments."""
    if not relative.startswith("project:"):
        return safe_path(workspace, relative)
    root = _find_repo_root(workspace)
    handle = relative.removeprefix("project:")
    path = safe_path(root, handle)
    if any(part.startswith(".") for part in Path(handle).parts):
        raise ValueError("Hidden project dependencies cannot be edited")
    if not (
        path.name in {"_meta.yml", "_merge_fields.yml"}
        or path.suffix == ".css"
        or path.suffix.lower() in {".md", ".html", ".jinja", ".j2", ".txt"}
    ):
        raise ValueError("Only inherited metadata, themes and template fragments can be edited")
    return path


def project_files(root: Path, directories: bool = False):
    """Follow project-local links while bounding traversal and excluding hidden inputs.

    With ``directories``, each folder walked (the root included) is yielded before its
    contents, so callers can watch folder modification times as well as files.
    """
    root = root.resolve()

    def walk(directory, ancestors):
        resolved = directory.resolve()
        if not resolved.is_relative_to(root) or resolved in ancestors:
            return
        if directories:
            yield directory
        for path in sorted(directory.iterdir()):
            if path.name.startswith(".") or path.name in EXCLUDED:
                continue
            if not path.resolve().is_relative_to(root):
                continue
            if path.is_dir():
                yield from walk(path, ancestors | {resolved})
            elif path.is_file() and path.suffix.lower() in TEXT_SUFFIXES | ASSET_SUFFIXES:
                yield path

    yield from walk(root, frozenset())


def make_snapshot(workspace: Path, destination: Path, buffers: dict[str, str]) -> tuple[Path, str]:
    root = _find_repo_root(workspace)
    # No project marker: selected workspace is still the minimum context.
    if not workspace.is_relative_to(root):
        root = workspace
    if destination.resolve().is_relative_to(root):
        raise ValueError("Snapshot storage must be outside the source project")
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "pyproject.toml").write_text("# Editor snapshot project boundary\n")
    fingerprint = hashlib.sha256()
    size = 0
    count = 0
    for source in project_files(root):
        count += 1
        if count > MAX_FILES:
            raise ValueError("Project exceeds 10,000 snapshot inputs; select a smaller project")
        raw = source.read_bytes()
        original = raw
        size += len(raw)
        if len(raw) > MAX_FILE_BYTES or size > MAX_SNAPSHOT_BYTES:
            raise ValueError("Project exceeds the 128 MiB snapshot or 20 MiB file limit")
        rel = source.relative_to(root)
        target = destination / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.suffix.lower() in TEXT_SUFFIXES:
            # Absolute project-local references must resolve inside the snapshot.
            raw = raw.replace(str(root).encode(), str(destination).encode())
        target.write_bytes(raw)
        fingerprint.update(str(rel).encode() + original)
    # Files plugins need in previews (EditorExtension.preview_files), e.g. a result
    # cache in a hidden folder that project_files() leaves out.
    from .extensions import preview_patterns

    for pattern in preview_patterns():
        try:
            matches = sorted(root.glob(pattern))
        except (ValueError, NotImplementedError):  # absolute or malformed pattern
            continue
        for source in matches:
            if source.is_symlink() or not source.is_file():
                continue
            if not source.resolve().is_relative_to(root.resolve()):
                continue
            rel = source.relative_to(root)
            target = destination / rel
            if target.exists():
                continue
            raw = source.read_bytes()
            size += len(raw)
            count += 1
            if count > MAX_FILES:
                raise ValueError("Project exceeds 10,000 snapshot inputs; select a smaller project")
            if len(raw) > MAX_FILE_BYTES or size > MAX_SNAPSHOT_BYTES:
                raise ValueError("Project exceeds the 128 MiB snapshot or 20 MiB file limit")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            fingerprint.update(str(rel).encode() + raw)
    for relative, content in sorted(buffers.items()):
        source = author_path(workspace, relative)
        if source.suffix.lower() not in TEXT_SUFFIXES:
            raise ValueError("Only text authoring buffers can be previewed")
        raw = content.encode()
        size += len(raw)
        if len(raw) > MAX_FILE_BYTES or size > MAX_SNAPSHOT_BYTES:
            raise ValueError("Buffer snapshot is too large")
        # Keep the visible link path: materialised snapshot directories retain API names.
        logical = (
            (root / relative.removeprefix("project:"))
            if relative.startswith("project:")
            else workspace / relative
        )
        target = destination / logical.relative_to(root)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw.replace(str(root).encode(), str(destination).encode()))
        fingerprint.update(relative.encode() + raw)
    return destination / workspace.relative_to(root), fingerprint.hexdigest()


def atomic_write(path: Path, content: str) -> None:
    atomic_write_bytes(path, content.encode("utf-8"))


def atomic_write_bytes(path: Path, content: bytes, mode: int | None = None) -> None:
    import tempfile

    descriptor, name = tempfile.mkstemp(prefix=".editor-save-", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        if path.exists():
            shutil.copymode(path, temporary)
        elif mode is not None:
            os.chmod(temporary, mode)
        os.replace(temporary, path)
        if os.name == "posix":
            directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
    finally:
        temporary.unlink(missing_ok=True)


def preserve_revision(path: Path, content: bytes) -> None:
    """Keep a content-addressed recovery copy of *path* in the editor state database.

    Copies live in the per-user database (``md_doc.editor_state``), never in the
    workspace. A failure raises, so callers must preserve before replacing a source.
    """
    from .state_db import preserve_revision as record

    record(path, content)
