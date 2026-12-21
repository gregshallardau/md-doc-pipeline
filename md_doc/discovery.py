"""Shared file discovery for build, lint, register and export.

One walk so every command agrees on what is part of a workspace. Hidden
directories (any name starting with ``.`` below the root, e.g. the
``.editor-history/`` and ``.editor-trash/`` folders that web editors before the
state database wrote) and tooling directories are never entered, and only
regular files are returned — those old editors kept a file's history in a
*directory* named after the file, so a ``.editor-history/_meta.yml/`` directory
must not be read as config. The editor now keeps its state outside the
workspace (:mod:`md_doc.editor_state`); the old names stay skipped while it
reads them as a fallback.
"""

from __future__ import annotations

import fnmatch
import os
from pathlib import Path

# Tooling / dependency directories (non-hidden ones; hidden ones are skipped anyway).
SKIP_DIRS = frozenset(
    {
        "venv",
        "node_modules",
        "__pycache__",
        "site-packages",
        "dist",
        "build",
    }
)


def skipped_dir(name: str) -> bool:
    """True for a directory name discovery never enters."""
    return name.startswith(".") or name in SKIP_DIRS


def walk_files(root: Path, pattern: str = "*") -> list[Path]:
    """Sorted regular files under *root* whose name matches *pattern*.

    *root* itself may live under a hidden or tooling directory; only the
    directories below it are filtered.
    """
    root = Path(root)
    if root.is_file():
        return [root] if fnmatch.fnmatch(root.name, pattern) else []
    found: list[Path] = []
    for directory, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not skipped_dir(d))
        base = Path(directory)
        for name in files:
            if fnmatch.fnmatch(name, pattern) and (base / name).is_file():
                found.append(base / name)
    return sorted(found)
