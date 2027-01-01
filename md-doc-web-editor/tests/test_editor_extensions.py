"""Editor extensions from md-doc plugins: routes, static scripts and styles, previews.

The demo plugin in ``tests/demo_plugin`` is registered directly (no entry point); the
browser side (panel, command, tokens) is covered by ``tests/browser/plugins.cjs``.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from md_doc import api, plugins
from md_doc_web_editor import create_app

DEMO = Path(__file__).parent / "demo_plugin"


@pytest.fixture()
def demo(monkeypatch):
    monkeypatch.syspath_prepend(str(DEMO))
    sys.modules.pop("md_doc_demo_editor", None)
    import md_doc_demo_editor

    plugins.reset()
    plugins.registry().add(md_doc_demo_editor.plugin)
    yield md_doc_demo_editor.plugin
    plugins.reset()


@pytest.fixture()
def workspace(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / "doc.md").write_text("# Title\n\nOne two three.\n")
    (tmp_path / "secret.txt").write_text("outside")
    inner = tmp_path / "docs"
    inner.mkdir()
    (inner / "a.md").write_text("alpha beta\n")
    return inner


def _token(client: TestClient) -> dict[str, str]:
    return {"X-Editor-Token": client.get("/api/capabilities").json()["session"]}


def test_plugins_are_listed_with_their_scripts_and_routes(demo, workspace):
    client = TestClient(create_app(workspace))
    # Installed plugins with editor extensions of their own (llm) are listed too.
    listing = [p for p in client.get("/api/plugins").json()["plugins"] if p["name"] == "demo"]
    assert listing == [
        {
            "name": "demo",
            "routes": "/api/plugins/demo",
            "scripts": ["/static/plugins/demo/demo.js"],
            "styles": ["/static/plugins/demo/demo.css"],
            "error": None,
        }
    ]
    script = client.get("/static/plugins/demo/demo.js")
    assert script.status_code == 200
    assert script.headers["content-type"].split(";")[0] == "text/javascript"
    assert "MdDocEditor.plugin" in script.text
    assert client.get("/static/plugins/demo/../__init__.py").status_code == 404
    assert client.get("/static/editor.js").status_code == 200  # the core mount still works


def test_plugin_routes_need_the_session_token_on_every_method(demo, workspace):
    client = TestClient(create_app(workspace))
    assert client.get("/api/plugins/demo/words?path=a.md").status_code == 403
    headers = _token(client)
    ok = client.get("/api/plugins/demo/words?path=a.md", headers=headers)
    assert ok.json() == {"plugin": "demo", "path": "a.md", "words": 2}
    assert client.get("/api/plugins/demo/words?path=../doc.md", headers=headers).status_code == 400
    assert client.get("/api/plugins/demo/words", headers={"X-Editor-Token": "x"}).status_code == 403
    posted = client.post("/api/plugins/demo/echo", json={"text": "hi"}, headers=headers)
    assert posted.json() == {"echo": "hi", "workspace": "docs", "prefix": "/api/plugins/demo"}
    cross = client.post(
        "/api/plugins/demo/echo",
        json={"text": "hi"},
        headers={**headers, "Sec-Fetch-Site": "cross-site"},
    )
    assert cross.status_code == 403
    assert client.post("/api/plugins/demo/echo", json={"text": "hi"}).status_code == 403


def test_a_broken_plugin_is_listed_and_the_editor_keeps_working(workspace):
    def routes(ctx):
        raise RuntimeError("no fastapi router")

    plugins.reset()
    plugins.registry().add(
        api.Plugin(
            name="broken",
            editor=api.EditorExtension(routes=routes, scripts=("x.js",)),
        )
    )
    plugins.registry().add(
        api.Plugin(
            name="nofiles",
            editor=api.EditorExtension(static_dir=DEMO, scripts=("missing.js",)),
        )
    )
    try:
        client = TestClient(create_app(workspace))
        listing = {p["name"]: p for p in client.get("/api/plugins").json()["plugins"]}
        assert listing["broken"]["error"] == "routes failed: RuntimeError: no fastapi router"
        assert listing["nofiles"]["error"] is None and listing["nofiles"]["scripts"] == []
        assert client.get("/api/tree").status_code == 200
    finally:
        plugins.reset()


def test_no_plugins_gives_an_empty_listing(workspace, monkeypatch):
    monkeypatch.setenv(plugins.DISABLE_ENV, "mermaid,swatches,charts,llm")
    plugins.reset()
    try:
        client = TestClient(create_app(workspace))
        assert client.get("/api/plugins").json() == {"plugins": []}
    finally:
        plugins.reset()


def test_preview_snapshots_include_plugin_preview_files(demo, tmp_path):
    from md_doc_web_editor.snapshots import make_snapshot

    project = tmp_path / "project"
    (project / ".git").mkdir(parents=True)
    (project / "doc.md").write_text("# Doc\n")
    cache = project / ".demo-cache"
    cache.mkdir()
    (cache / "one.json").write_text('{"response": "cached"}')
    (cache / "skip.txt").write_text("not matched")
    snapshot, _ = make_snapshot(project, tmp_path / "snap", {})
    assert (snapshot / ".demo-cache" / "one.json").read_text() == '{"response": "cached"}'
    assert not (snapshot / ".demo-cache" / "skip.txt").exists()


def test_routes_can_snapshot_the_project_with_unsaved_buffers(workspace, tmp_path_factory):
    from fastapi import APIRouter

    seen: list[api.EditorContext] = []

    def routes(ctx):
        seen.append(ctx)
        return APIRouter()

    plugins.reset()
    plugins.registry().add(api.Plugin(name="snap", editor=api.EditorExtension(routes=routes)))
    try:
        TestClient(create_app(workspace))
        (ctx,) = seen
        assert ctx.snapshot is not None
        destination = tmp_path_factory.mktemp("snap") / "project"
        root = ctx.snapshot(destination, {"a.md": "unsaved text\n"})
        assert root == destination
        assert (root / "docs" / "a.md").read_text() == "unsaved text\n"
        assert (root / "doc.md").read_text().startswith("# Title")
        assert (workspace / "a.md").read_text() == "alpha beta\n"  # disk untouched
    finally:
        plugins.reset()
