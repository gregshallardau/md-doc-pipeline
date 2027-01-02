"""The Plugins menu's server side (#102): ``/api/plugin-manager`` over ``md-doc plugins``.

``md-doc plugins`` itself is stubbed (``_md_doc``), so nothing is installed; its own
behaviour is covered by ``tests/test_plugin_manage.py``. The browser side is
``tests/browser/plugin-manager.cjs``.
"""

from __future__ import annotations

import json
import subprocess

import pytest
from fastapi.testclient import TestClient

from md_doc_web_editor import create_app, plugin_manager
from md_doc_web_editor.plugin_manager import PluginManager

LISTING = {
    "checkout": "/repo",
    "can_install": True,
    "problem": None,
    "components": [
        {"name": "mermaid", "kind": "plugin", "plugin": "mermaid", "state": "installed",
         "status": "loaded", "editor": False},
        {"name": "llm", "kind": "plugin", "plugin": "llm", "state": "missing",
         "status": "absent", "editor": False},
        {"name": "editor", "kind": "feature", "plugin": None, "state": "installed"},
    ],
    "other": [],
}  # fmt: skip


@pytest.fixture()
def workspace(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / "doc.md").write_text("# Title\n")
    return tmp_path


@pytest.fixture()
def md_doc_calls(monkeypatch):
    """Stub ``python -m md_doc …``; ``responses`` maps the subcommand to (code, stdout)."""

    class Calls(list):
        responses: dict[str, tuple[int, str]] = {}

    calls = Calls()
    responses = calls.responses = {}

    def fake(args, timeout):
        calls.append(args)
        code, out = responses.get(args[1], (0, ""))
        if args[:2] == ["plugins", "list"]:
            out = json.dumps(LISTING)
        return subprocess.CompletedProcess(args, code, out, "")

    monkeypatch.setattr(plugin_manager, "_md_doc", fake)
    return calls


def client(workspace, manager):
    app = create_app(workspace, plugin_manager=manager)
    return app, TestClient(app)


def token(c):
    return {"x-editor-token": c.get("/api/capabilities").json()["session"]}


def test_for_host_allows_only_loopback_unless_asked():
    assert PluginManager.for_host("127.0.0.1").allowed
    assert PluginManager.for_host("::1").allowed
    assert PluginManager.for_host("localhost").allowed
    exposed = PluginManager.for_host("0.0.0.0")
    assert not exposed.allowed and "0.0.0.0" in exposed.reason
    assert "--allow-plugin-install" in exposed.reason
    assert PluginManager.for_host("0.0.0.0", allow=True).allowed
    assert not PluginManager().allowed and PluginManager().reason


def test_listing_adds_permission_and_restart(workspace, md_doc_calls):
    manager = PluginManager(True)
    manager.mounted = set()  # whatever editor plugins this environment has
    _, c = client(workspace, manager)
    with c:
        data = c.get("/api/plugin-manager").json()
    assert md_doc_calls == [["plugins", "list", "--json"]]
    assert data["allowed"] is True and data["reason"] == ""
    assert [e["name"] for e in data["components"]] == ["mermaid", "llm", "editor"]
    assert data["restart"] == []


def test_install_runs_md_doc_plugins_and_restarts_previews(workspace, md_doc_calls, monkeypatch):
    app, c = client(workspace, PluginManager(True))
    restarted, refreshed = [], []

    async def restart():
        restarted.append(True)

    from md_doc.plugins import manage

    monkeypatch.setattr(manage, "refresh", lambda: refreshed.append(True))
    md_doc_calls.responses["install"] = (0, "Install: llm\n✓ Done.\n")
    with c:
        monkeypatch.setattr(app.state.studio, "restart_sessions", restart)
        response = c.post(
            "/api/plugin-manager", json={"action": "install", "name": "llm"}, headers=token(c)
        )
    assert response.status_code == 200, response.text
    assert ["plugins", "install", "llm"] in md_doc_calls
    assert md_doc_calls[-1] == ["plugins", "list", "--json"]  # the fresh listing
    body = response.json()
    assert "✓ Done." in body["log"] and body["components"]
    assert restarted and refreshed


def test_change_needs_token_permission_and_a_valid_request(workspace, md_doc_calls):
    _, c = client(workspace, PluginManager(True))
    with c:
        change = {"action": "install", "name": "llm"}
        assert c.post("/api/plugin-manager", json=change).status_code == 403
        headers = token(c)
        bad = c.post(
            "/api/plugin-manager", json={"action": "upgrade", "name": "llm"}, headers=headers
        )
        assert bad.status_code == 400
        self_remove = c.post(
            "/api/plugin-manager", json={"action": "remove", "name": "editor"}, headers=headers
        )
        assert self_remove.status_code == 400 and "cannot remove itself" in self_remove.text
    assert not any(call[0:2] == ["plugins", "install"] for call in md_doc_calls)

    _, c = client(workspace, PluginManager.for_host("0.0.0.0"))
    with c:
        refused = c.post("/api/plugin-manager", json=change, headers=token(c))
        assert refused.status_code == 403 and "listens on 0.0.0.0" in refused.text
        assert c.get("/api/plugin-manager").json()["allowed"] is False


def test_failed_change_reports_the_last_line(workspace, md_doc_calls):
    md_doc_calls.responses["install"] = (1, "Resolving…\nError: uv sync failed (exit code 2)\n")
    _, c = client(workspace, PluginManager(True))
    with c:
        response = c.post(
            "/api/plugin-manager", json={"action": "install", "name": "llm"}, headers=token(c)
        )
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["message"] == "Error: uv sync failed (exit code 2)"
    assert "Resolving" in detail["log"]


def test_restart_needed():
    manager = PluginManager(True)
    manager.mounted = {"llm"}
    listing = {
        "components": [
            {"name": "llm", "plugin": "llm", "status": "absent"},  # removed: panels linger
            {"name": "demo", "plugin": "demo", "status": "loaded", "editor": True},  # new
            {"name": "mermaid", "plugin": "mermaid", "status": "loaded", "editor": False},
        ],
        "other": [],
    }
    assert manager.restart_needed(listing) == ["demo", "llm"]


def test_workspace_apps_share_the_manager(tmp_path, md_doc_calls, monkeypatch):
    project = tmp_path
    (project / ".git").mkdir()
    (project / "workspace" / "acme").mkdir(parents=True)
    (project / "workspace" / "acme" / "doc.md").write_text("# A\n")
    manager = PluginManager(True)
    app = create_app(project=project, plugin_manager=manager)
    with TestClient(app) as c:
        data = c.get("/api/plugin-manager?workspace=acme").json()
        assert data["allowed"] is True
    assert len(manager.apps) == 2  # the project app and the acme workspace app


def test_restart_sessions_closes_every_preview_worker(tmp_path):
    import asyncio

    from md_doc_web_editor.studio import Studio

    studio = Studio(tmp_path, tmp_path / "builds", {})
    closed = []

    class Session:
        async def close(self):
            closed.append(self)

    studio.sessions = {"a": Session(), "b": Session()}
    asyncio.run(studio.restart_sessions())
    assert len(closed) == 2 and studio.sessions == {}


def test_md_doc_edit_passes_the_host_rule(tmp_path, monkeypatch):
    from md_doc_web_editor import cli

    made = []
    monkeypatch.setattr(cli.uvicorn, "run", lambda app, **kwargs: None)
    monkeypatch.setattr(
        cli, "create_app", lambda *a, **kw: made.append(kw["plugin_manager"]) or object()
    )
    assert cli.main(["serve", str(tmp_path), "--no-browser"]) == 0
    assert cli.main(["serve", str(tmp_path), "--no-browser", "--host", "0.0.0.0"]) == 0
    assert (
        cli.main(
            ["serve", str(tmp_path), "--no-browser", "--host", "0.0.0.0", "--allow-plugin-install"]
        )
        == 0
    )
    assert [m.allowed for m in made] == [True, False, True]
