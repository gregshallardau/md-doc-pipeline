"""The Plugins menu: list, install and remove plugins through ``md-doc plugins``.

* ``GET /api/plugin-manager`` runs ``md-doc plugins list --json`` in a fresh
  process (so it sees the environment as it is now) and adds whether this editor
  may install (``allowed``, ``reason``) and which plugins need an editor restart
  (``restart``).
* ``POST /api/plugin-manager`` with ``{"action": "install" | "remove", "name": …}``
  runs ``md-doc plugins install|remove NAME``, then restarts the preview workers so
  the next preview loads the change, and returns the new listing and the log.

Installing runs a package manager, so it is allowed only when the editor listens on
a loopback address (``127.0.0.1``, ``::1``, ``localhost``) or was started with
``--allow-plugin-install``; every POST needs the editor session token. The listing
never keeps its own list: it is what ``md-doc plugins`` reads from the checkout.

Routes, scripts and styles of a plugin's editor extension are mounted when the
editor starts, so a newly installed one appears after a restart of ``md-doc-edit``
(it is listed in ``restart``); previews, lint and exports use it at once.
"""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})
LIST_TIMEOUT = 60
CHANGE_TIMEOUT = 900


class PluginManager:
    """Shared by the editor app and its per-workspace apps (one per process)."""

    def __init__(self, allowed: bool = False, reason: str = "") -> None:
        self.allowed = allowed
        self.reason = "" if allowed else (reason or "Installing plugins is off for this editor.")
        self.apps: list[FastAPI] = []
        #: Editor extensions mounted at start-up (``None`` until the first app is built).
        self.mounted: set[str] | None = None
        self._lock: asyncio.Lock | None = None

    @classmethod
    def for_host(cls, host: str, allow: bool = False) -> PluginManager:
        """Allowed on a loopback address, or anywhere with ``--allow-plugin-install``."""
        if allow or host in LOOPBACK_HOSTS:
            return cls(True)
        return cls(
            False,
            f"Installing plugins is off because the editor listens on {host}, not only on "
            "this computer. Install with md-doc plugins install NAME in a terminal, or "
            "restart the editor on 127.0.0.1 (or with --allow-plugin-install).",
        )

    @property
    def lock(self) -> asyncio.Lock:
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    def attach(self, app: FastAPI, extensions: list[dict[str, Any]]) -> None:
        self.apps.append(app)
        if self.mounted is None:
            self.mounted = {e["name"] for e in extensions if not e.get("error")}

    def restart_needed(self, listing: dict[str, Any]) -> list[str]:
        """Plugins whose editor panels differ from what this editor mounted."""
        mounted = self.mounted or set()
        entries = [*listing.get("components", []), *listing.get("other", [])]
        names: set[str] = set()
        for entry in entries:
            name = entry.get("plugin") or entry.get("name")
            loaded = entry.get("status") == "loaded"
            if (loaded and entry.get("editor") and name not in mounted) or (
                name in mounted and not loaded
            ):
                names.add(str(name))
        return sorted(names)

    async def restart_workers(self) -> None:
        """Stop every preview worker; the next preview starts a fresh one."""
        for app in self.apps:
            studio = getattr(app.state, "studio", None)
            if studio is not None:
                await studio.restart_sessions()


def _md_doc(args: list[str], timeout: int) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "md_doc", *args],
        capture_output=True,
        text=True,
        errors="replace",
        timeout=timeout,
        stdin=subprocess.DEVNULL,
    )


class PluginChange(BaseModel):
    action: str
    name: str


def install_plugin_manager(app: FastAPI, manager: PluginManager) -> None:
    """Add the Plugins menu's routes to *app*."""

    async def listing() -> dict[str, Any]:
        try:
            proc = await asyncio.to_thread(_md_doc, ["plugins", "list", "--json"], LIST_TIMEOUT)
            data = json.loads(proc.stdout)
        except (subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
            raise HTTPException(500, f"md-doc plugins list failed: {exc}") from exc
        data["allowed"] = manager.allowed
        data["reason"] = manager.reason
        data["restart"] = manager.restart_needed(data)
        return data

    @app.get("/api/plugin-manager")
    async def plugin_listing() -> dict[str, Any]:
        return await listing()

    @app.post("/api/plugin-manager")
    async def plugin_change(change: PluginChange, request: Request) -> dict[str, Any]:
        studio = getattr(app.state, "studio", None)
        if studio is None or request.headers.get("x-editor-token") != studio.token:
            raise HTTPException(403, "Editor session expired; reload the page")
        if not manager.allowed:
            raise HTTPException(403, manager.reason)
        if change.action not in {"install", "remove"}:
            raise HTTPException(400, "action must be install or remove")
        if change.action == "remove" and change.name == "editor":
            raise HTTPException(400, "The editor cannot remove itself; use md-doc plugins remove")
        if manager.lock.locked():
            raise HTTPException(409, "Another plugin change is still running")
        async with manager.lock:
            try:
                proc = await asyncio.to_thread(
                    _md_doc, ["plugins", change.action, change.name], CHANGE_TIMEOUT
                )
            except subprocess.TimeoutExpired as exc:
                raise HTTPException(504, "md-doc plugins took too long") from exc
            log = (proc.stdout + proc.stderr).strip()
            if proc.returncode != 0:
                lines = [line for line in log.splitlines() if line.strip()]
                raise HTTPException(
                    422, {"message": lines[-1] if lines else "md-doc plugins failed", "log": log}
                )
            from md_doc.plugins import manage

            manage.refresh()
            await manager.restart_workers()
        return {**await listing(), "log": log}
