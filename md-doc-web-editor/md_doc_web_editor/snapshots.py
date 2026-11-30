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


def project_files(root: Path):
    """Follow project-local links while bounding traversal and excluding hidden inputs."""
    root = root.resolve()

    def walk(directory, ancestors):
        resolved = directory.resolve()
        if not resolved.is_relative_to(root) or resolved in ancestors:
            return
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
    # Build-time AI results (content-addressed, hidden folder) so previews show them.
    cache = root / ".md-doc" / "ai-cache"
    if cache.is_dir() and not cache.is_symlink():
        for entry in sorted(cache.glob("*.json")):
            if not entry.is_file() or entry.is_symlink():
                continue
            raw = entry.read_bytes()
            size += len(raw)
            if len(raw) > MAX_FILE_BYTES or size > MAX_SNAPSHOT_BYTES:
                raise ValueError("Project exceeds the 128 MiB snapshot or 20 MiB file limit")
            target = destination / ".md-doc" / "ai-cache" / entry.name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            fingerprint.update(b".md-doc/ai-cache/" + entry.name.encode() + raw)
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
    import tempfile

    descriptor, name = tempfile.mkstemp(prefix=".editor-save-", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        if path.exists():
            shutil.copymode(path, temporary)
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
    """Keep content-addressed recovery copies beside the edited source directory.

    Hidden history is excluded from builds, previews and Git actions. It is not
    temporary build storage and is never removed by the editor's cleanup jobs.
    """
    folder = path.parent / ".editor-history" / path.name
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    target = folder / (revision(content) + ".txt")
    if not target.exists():
        atomic_write(target, content.decode("utf-8"))
