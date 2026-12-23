"""Editor extensions from installed md-doc plugins (``Plugin.editor``).

For each plugin with an :class:`md_doc.api.EditorExtension`:

* ``routes(ctx)`` returns a FastAPI ``APIRouter``, mounted at ``/api/plugins/<name>``.
  The server's middleware requires the editor session token on every request to
  those routes, whatever the method (core routes need it only for writes), and
  refuses cross-site requests.
* ``static_dir`` is served at ``/static/plugins/<name>/``; ``scripts`` and ``styles``
  are loaded by the editor page (``static/plugin-host.js``), which gives them
  ``window.MdDocEditor``.
* ``preview_files`` are copied into preview snapshots (``snapshots.make_snapshot``).

``GET /api/plugins`` lists what was loaded. A plugin whose routes fail to build is
listed with its error and left out; the editor keeps working.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from fastapi import FastAPI

logger = logging.getLogger(__name__)

ROUTE_PREFIX = "/api/plugins"
STATIC_PREFIX = "/static/plugins"
_NAME_RE = re.compile(r"[a-z][a-z0-9_-]*")


def plugin_route(path: str) -> bool:
    """Is *path* one of a plugin's routes (they all need the session token)?"""
    return path.startswith(ROUTE_PREFIX + "/")


def _assets(static: Path | None, names: Any, name: str, kind: str) -> list[str]:
    urls: list[str] = []
    for item in names or ():
        if static is None:
            logger.warning("Editor plugin %r lists %s but has no static_dir", name, kind)
            break
        target = (static / str(item)).resolve()
        if not target.is_relative_to(static) or not target.is_file():
            logger.warning("Editor plugin %r: %s file %r not found", name, kind, item)
            continue
        urls.append(f"{STATIC_PREFIX}/{name}/{target.relative_to(static).as_posix()}")
    return urls


def install_extensions(
    app: FastAPI,
    workspace: Path,
    project_root: Path,
    write_lock: Any,
    resolve: Callable[[str], Path],
) -> list[dict[str, Any]]:
    """Mount every plugin's routes and static files on *app*; returns the listing.

    Call before the editor's own ``/static`` mount, which would otherwise shadow
    ``/static/plugins/…``.
    """
    from md_doc.plugins import EditorContext, registry

    from .static_assets import EditorStaticFiles

    def snapshot(destination: Path, buffers: Mapping[str, str]) -> Path:
        """Copy the project (unsaved *buffers* included) into *destination*, its root."""
        from .snapshots import make_snapshot

        make_snapshot(workspace, Path(destination), dict(buffers))
        return Path(destination)

    def safe_resolve(path: str) -> Path:
        try:
            return resolve(path)
        except Exception as exc:  # the editor's resolver raises HTTPException
            raise ValueError(getattr(exc, "detail", None) or str(exc)) from None

    listing: list[dict[str, Any]] = []
    for name, extension in sorted(registry().editor.items()):
        entry: dict[str, Any] = {
            "name": name,
            "routes": None,
            "scripts": [],
            "styles": [],
            "error": None,
        }
        listing.append(entry)
        if not _NAME_RE.fullmatch(name):
            entry["error"] = "plugin name is not a lowercase word"
            logger.warning("Editor plugin %r skipped: %s", name, entry["error"])
            continue
        prefix = f"{ROUTE_PREFIX}/{name}"
        if extension.routes is not None:
            ctx = EditorContext(
                plugin=name,
                workspace=workspace,
                project_root=project_root,
                prefix=prefix,
                resolve=safe_resolve,
                write_lock=write_lock,
                snapshot=snapshot,
            )
            try:
                router = extension.routes(ctx)
                app.include_router(router, prefix=prefix)
            except Exception as exc:  # a broken plugin must not stop the editor
                entry["error"] = f"routes failed: {type(exc).__name__}: {exc}"
                logger.warning("Editor plugin %r: %s", name, entry["error"])
                continue
            entry["routes"] = prefix
        static: Path | None = None
        if extension.static_dir is not None:
            static = Path(extension.static_dir).resolve()
            if static.is_dir():
                app.mount(
                    f"{STATIC_PREFIX}/{name}",
                    EditorStaticFiles(directory=str(static)),
                    name=f"plugin-static-{name}",
                )
            else:
                logger.warning("Editor plugin %r: static_dir %s is not a folder", name, static)
                static = None
        entry["scripts"] = _assets(static, extension.scripts, name, "script")
        entry["styles"] = _assets(static, extension.styles, name, "style")

    @app.get(ROUTE_PREFIX)
    def list_plugins() -> dict[str, Any]:
        return {"plugins": listing}

    return listing


def preview_patterns() -> list[str]:
    """Glob patterns (relative to the project root) every plugin wants in previews."""
    from md_doc.plugins import registry

    return [
        str(pattern)
        for _name, extension in sorted(registry().editor.items())
        for pattern in extension.preview_files
    ]
