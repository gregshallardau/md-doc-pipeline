"""Editor state in the per-user SQLite database: APIs, migration and a clean workspace."""

from __future__ import annotations

import hashlib
import json
import subprocess
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from md_doc.editor_state import DAY, content_hash, get_db
from md_doc_web_editor.server import create_app
from md_doc_web_editor.snapshots import revision

ABOUT = (
    "## About Blueshift\n\n"
    "Blueshift is a consultancy helping teams ship documents faster, with\n"
    "templates, themes and automated builds across every format.\n"
)


@pytest.fixture
def project(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "_meta.yml").write_text("author: State Test\n")
    docs = tmp_path / "docs"
    docs.mkdir()
    for name in ("a", "b"):
        (docs / f"{name}.md").write_text(f"# {name}\n\n{ABOUT}\nEnd {name}.\n")
    return tmp_path


def tree(root: Path) -> dict[str, str]:
    """Every file below *root* (outside .git) with a content hash."""
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file() and ".git" not in p.relative_to(root).parts
    }


def save(client, path, content):
    current = client.get("/api/file", params={"path": path}).json()["revision"]
    response = client.put("/api/file", json={"path": path, "content": content, "revision": current})
    assert response.status_code == 200, response.text


def test_ui_state_api_round_trip(project):
    with TestClient(create_app(project)) as client:
        assert client.get("/api/ui-state").json() == {"values": {}}
        values = {"layout": {"layout": "stacked", "navWidth": 300}, "previewDelay": 3000}
        assert client.put("/api/ui-state", json={"values": values}).status_code == 200
        client.put("/api/ui-state", json={"values": {"previewDelay": None, "panels": [1, 2]}})
        assert client.get("/api/ui-state").json()["values"] == {
            "layout": {"layout": "stacked", "navWidth": 300},
            "panels": [1, 2],
        }
        too_many = {f"k{i}": i for i in range(201)}
        assert client.put("/api/ui-state", json={"values": too_many}).status_code == 400
        huge = {"big": "x" * (2 * 1024 * 1024 + 1)}
        assert client.put("/api/ui-state", json={"values": huge}).status_code == 413
    # Scoped to the folder the editor was opened at; survives a restart.
    with TestClient(create_app(project)) as client:
        assert client.get("/api/ui-state").json()["values"]["panels"] == [1, 2]
    with TestClient(create_app(project / "docs")) as client:
        assert client.get("/api/ui-state").json()["values"] == {}


def test_ui_state_keeps_the_newest_write_from_each_browser(project):
    """A browser's writes can arrive out of order; an older one must not win (#134)."""
    with TestClient(create_app(project)) as client:

        def put(values, who, seq):
            body = {"values": values, "client": who, "seq": seq}
            return client.put("/api/ui-state", json=body).json()

        assert put({"layout": "reset", "delay": 1}, "a", 20) == {"ok": True, "stale": []}
        # Sent earlier, landed later: its layout is stale, its new key still applies.
        assert put({"layout": "stacked", "theme": "dark"}, "a", 10)["stale"] == ["layout"]
        # The same write again (a resend from the journal) is accepted.
        assert put({"layout": "reset"}, "a", 20)["stale"] == []
        # Another browser's write is ordered by arrival, as before.
        assert put({"layout": "other"}, "b", 5)["stale"] == []
        # Writes without a client keep the old last-write-wins behaviour.
        assert client.put("/api/ui-state", json={"values": {"delay": 2}}).json()["stale"] == []
        assert client.get("/api/ui-state").json() == {
            "values": {"layout": "other", "delay": 2, "theme": "dark"}
        }
        # The browser learns which of its writes landed, to clear its journal.
        state = client.get("/api/ui-state", params={"client": "a"}).json()
        assert state["seqs"] == {"layout": 20, "delay": 20, "theme": 10}
        assert client.get("/api/ui-state", params={"client": "new"}).json()["seqs"] == {}


def test_history_api_follows_renames_and_rejects_bad_hashes(project):
    with TestClient(create_app(project / "docs")) as client:
        save(client, "a.md", "# a\n\nv2\n")
        save(client, "a.md", "# a\n\nv3\n")
        listed = client.get("/api/history", params={"path": "a.md"}).json()["revisions"]
        assert len(listed) == 3  # original + two saves
        moved = client.post(
            "/api/files/action", json={"action": "rename", "path": "a.md", "destination": "c.md"}
        )
        assert moved.status_code == 200
        assert client.get("/api/history", params={"path": "a.md"}).json()["revisions"] == []
        listed = client.get("/api/history", params={"path": "c.md"}).json()["revisions"]
        assert len(listed) == 3
        latest = client.get(
            "/api/history/revision", params={"path": "c.md", "hash": listed[0]["hash"]}
        ).json()
        assert latest["content"] == "# a\n\nv3\n"
        bad = client.get("/api/history/revision", params={"path": "c.md", "hash": "../x"})
        assert bad.status_code == 400
        missing = client.get("/api/history/revision", params={"path": "c.md", "hash": "0" * 64})
        assert missing.status_code == 404
    # The same file has one history whether the editor opens the project or the folder.
    with TestClient(create_app(project)) as client:
        assert len(client.get("/api/history?path=docs/c.md").json()["revisions"]) == 3


def test_trash_list_restore_and_purge_never_touch_the_workspace(project):
    with TestClient(create_app(project / "docs")) as client:
        original = (project / "docs/b.md").read_bytes()
        result = client.post("/api/files/action", json={"action": "trash", "path": "b.md"}).json()
        assert not (project / "docs/b.md").exists()
        assert not list(project.rglob(".editor-trash"))
        [item] = client.get("/api/trash").json()["items"]
        assert item["path"] == "b.md" and item["id"] == result["restore"]
        (project / "docs/b.md").write_text("occupied")
        occupied = client.post(
            "/api/files/action",
            json={"action": "restore", "path": "b.md", "destination": item["id"]},
        )
        assert occupied.status_code == 409
        (project / "docs/b.md").unlink()
        restored = client.post(
            "/api/files/action",
            json={"action": "restore", "path": "b.md", "destination": item["id"]},
        )
        assert restored.status_code == 200
        assert (project / "docs/b.md").read_bytes() == original
        assert client.get("/api/trash").json()["items"] == []
        gone = client.post(
            "/api/files/action",
            json={"action": "restore", "path": "b.md", "destination": item["id"]},
        )
        assert gone.status_code == 404


def test_folder_trash_restores_every_file_folder_and_mode(project):
    docs = project / "docs"
    (docs / "clients/acme/empty").mkdir(parents=True)
    (docs / "clients/acme/brief.md").write_text("# Brief\n")
    (docs / "clients/_meta.yml").write_text("product: Clients\n")
    (docs / "clients/.hidden").write_text("kept too\n")
    (docs / "clients/logo.png").write_bytes(bytes(range(256)))
    (docs / "clients/run.sh").write_text("#!/bin/sh\n")
    (docs / "clients/run.sh").chmod(0o750)
    before = tree(docs / "clients")
    with TestClient(create_app(docs)) as client:
        result = client.post("/api/files/action", json={"action": "trash", "path": "clients"})
        assert result.status_code == 200, result.text
        assert not (docs / "clients").exists()
        assert not [p.name for p in docs.iterdir() if p.name.startswith(".editor")]
        [item] = client.get("/api/trash").json()["items"]
        assert item == {**item, "path": "clients", "kind": "folder", "id": result.json()["restore"]}
        (docs / "clients").mkdir()
        occupied = client.post(
            "/api/files/action",
            json={"action": "restore", "path": "clients", "destination": item["id"]},
        )
        assert occupied.status_code == 409
        (docs / "clients").rmdir()
        restored = client.post(
            "/api/files/action",
            json={"action": "restore", "path": "clients", "destination": item["id"]},
        )
        assert restored.status_code == 200, restored.text
        assert tree(docs / "clients") == before
        assert (docs / "clients/acme/empty").is_dir()
        assert (docs / "clients/run.sh").stat().st_mode & 0o777 == 0o750
        assert not [p.name for p in docs.iterdir() if p.name.startswith(".editor-restore")]
        assert client.get("/api/trash").json()["items"] == []


def test_folder_trash_refuses_links_and_keeps_the_folder(project):
    docs = project / "docs"
    (docs / "linked").mkdir()
    (docs / "linked/a.md").symlink_to(docs / "a.md")
    (docs / "pointer").symlink_to(docs / "linked")
    with TestClient(create_app(docs)) as client:
        inner = client.post("/api/files/action", json={"action": "trash", "path": "linked"})
        assert inner.status_code == 400 and "links" in inner.json()["detail"]
        assert (docs / "linked/a.md").is_symlink()
        link = client.post("/api/files/action", json={"action": "trash", "path": "pointer"})
        assert link.status_code == 400
        assert (docs / "linked").is_dir() and (docs / "pointer").is_symlink()
        missing = client.post("/api/files/action", json={"action": "trash", "path": "nope"})
        assert missing.status_code == 404
        assert client.get("/api/trash").json()["items"] == []


def test_folder_rename_moves_the_history_of_the_files_inside(project):
    docs = project / "docs"
    (docs / "clients").mkdir()
    (docs / "clients/brief.md").write_text("# Brief\n")
    with TestClient(create_app(docs)) as client:
        save(client, "clients/brief.md", "# Brief\n\nv2\n")
        moved = client.post(
            "/api/files/action",
            json={"action": "rename", "path": "clients", "destination": "customers"},
        )
        assert moved.json() == {"ok": True, "path": "customers"}
        assert (docs / "customers/brief.md").read_text() == "# Brief\n\nv2\n"
        listed = client.get("/api/history", params={"path": "customers/brief.md"}).json()
        assert len(listed["revisions"]) == 2
        assert client.get("/api/history?path=clients/brief.md").json()["revisions"] == []


def _write_legacy(docs: Path) -> None:
    history = docs / ".editor-history" / "a.md"
    history.mkdir(parents=True)
    (history / (revision(b"# legacy a\n") + ".txt")).write_bytes(b"# legacy a\n")
    trash = docs / ".editor-trash" / ("c" * 24)
    trash.mkdir(parents=True)
    (trash / "old.md").write_bytes(b"# old\n")
    (trash / "location.json").write_text(json.dumps({"path": "old.md"}))


def test_first_run_imports_then_cleans_up_old_files(project):
    docs = project / "docs"
    _write_legacy(docs)
    with TestClient(create_app(docs)) as client:
        # Imported, verified and cleaned up at start-up.
        assert not list(docs.rglob(".editor-*"))
        assert client.get("/api/state/legacy").json()["sources"] == []
        listed = client.get("/api/history?path=a.md").json()["revisions"]
        assert [r["source"] for r in listed] == ["legacy"]
        assert client.get("/api/trash").json()["items"][0]["legacy"] is False
        # Legacy files are invisible to Git actions too.
        status = client.get("/api/git/status").json()
        assert not any(".editor-" in f["path"] for f in status["files"])
        staged = client.post(
            "/api/git/action", json={"action": "stage", "path": ".editor-trash/" + "c" * 24}
        )
        assert staged.status_code == 400
        restored = client.post(
            "/api/files/action",
            json={"action": "restore", "path": "old.md", "destination": "c" * 24},
        )
        assert restored.status_code == 200
        assert (docs / "old.md").read_bytes() == b"# old\n"
        content = client.get(
            "/api/history/revision", params={"path": "a.md", "hash": revision(b"# legacy a\n")}
        ).json()["content"]
        assert content == "# legacy a\n"


def test_fallback_reads_legacy_files_written_after_start(project):
    """Old locations still work for one release (e.g. an older editor on a shared drive)."""
    docs = project / "docs"
    with TestClient(create_app(docs)) as client:
        _write_legacy(docs)
        listed = client.get("/api/history?path=a.md").json()["revisions"]
        assert listed[0]["source"] == "legacy"
        content = client.get(
            "/api/history/revision", params={"path": "a.md", "hash": revision(b"# legacy a\n")}
        ).json()["content"]
        assert content == "# legacy a\n"
        [item] = client.get("/api/trash").json()["items"]
        assert item["legacy"] is True and item["path"] == "old.md"
        restored = client.post(
            "/api/files/action",
            json={"action": "restore", "path": "old.md", "destination": item["id"]},
        )
        assert restored.status_code == 200
        assert (docs / "old.md").read_bytes() == b"# old\n"
        assert not (docs / ".editor-trash" / ("c" * 24)).exists()


def test_ignored_matches_in_database_with_legacy_fallback(project):
    with TestClient(create_app(project)) as client:
        [group] = client.get("/api/refactor/scan").json()["groups"]
        # An older editor hid this match in the workspace file.
        (project / ".editor-ignored-matches.json").write_text(
            json.dumps({group["key"]: {"name": "About"}})
        )
        assert client.get("/api/refactor/scan").json()["groups"][0]["ignored"] is True
        client.post("/api/refactor/ignore", json={"key": group["key"], "ignored": False})
        assert client.get("/api/refactor/scan").json()["groups"][0]["ignored"] is False
        client.post("/api/refactor/ignore", json={"key": group["key"], "ignored": True})
        assert group["key"] in get_db().ignored(project)
        # The editor never rewrites the old file.
        assert json.loads((project / ".editor-ignored-matches.json").read_text()) == {
            group["key"]: {"name": "About"}
        }


def test_state_maintenance_runs_from_the_sweeper(project):
    db = get_db()
    # Both old revisions inside one epoch-aligned week (the pruner's weekly bucket), well
    # past the daily window: "400 and 401 days ago" straddled a week boundary one day in
    # seven (#152).
    week = 7 * DAY
    start = (time.time() - 400 * DAY) // week * week
    db.add_revision(project, "docs/a.md", b"old", at=start + 2 * DAY)
    db.add_revision(project, "docs/a.md", b"older", at=start + DAY)
    db.add_revision(project, "docs/a.md", b"new")
    assert db.prune_due()
    with TestClient(create_app(project)):
        deadline = time.monotonic() + 10
        while db.prune_due() and time.monotonic() < deadline:
            time.sleep(0.05)
    assert not db.prune_due()
    assert len(db.revisions(project, "docs/a.md")) == 2  # one weekly bucket + newest


def test_preview_scratch_lives_in_the_user_cache(project):
    from md_doc.editor_state import cache_dir

    app = create_app(project)
    assert app.state.build_root.is_relative_to(cache_dir())
    assert not app.state.build_root.is_relative_to(project)


def test_a_normal_editing_session_writes_nothing_else_into_the_workspace(project):
    """Only content files change: no history, trash, ignore list or scratch files."""
    docs = project / "docs"
    before = tree(project)
    with TestClient(create_app(project)) as client:
        client.get("/api/tree")
        save(client, "docs/a.md", "# a\n\nEdited once.\n\n" + ABOUT)
        save(client, "docs/a.md", "# a\n\nEdited twice.\n\n" + ABOUT)
        client.get("/api/history?path=docs/a.md")
        client.put("/api/ui-state", json={"values": {"layout": {"layout": "split"}}})
        [group] = client.get("/api/refactor/scan").json()["groups"]
        client.post("/api/refactor/ignore", json={"key": group["key"], "ignored": True})
        client.post("/api/refactor/ignore", json={"key": group["key"], "ignored": False})
        trashed = client.post(
            "/api/files/action", json={"action": "trash", "path": "docs/b.md"}
        ).json()
        client.post(
            "/api/files/action",
            json={"action": "restore", "path": "docs/b.md", "destination": trashed["restore"]},
        )
        client.post(
            "/api/files/action",
            json={"action": "rename", "path": "docs/b.md", "destination": "docs/b2.md"},
        )
        assert client.post("/api/lint", json={"path": "docs/a.md"}).status_code == 200
        job = client.post("/api/preview/jobs", json={"path": "docs/a.md"}).json()
        deadline = time.monotonic() + 60
        while job["state"] in {"queued", "running"}:
            assert time.monotonic() < deadline, job
            time.sleep(0.05)
            job = client.get("/api/jobs/" + job["id"]).json()
        assert job["state"] == "succeeded", job
        assert client.get(job["artifact"]["url"]).content.startswith(b"%PDF")
    after = tree(project)
    expected = dict(before)
    expected["docs/a.md"] = content_hash(("# a\n\nEdited twice.\n\n" + ABOUT).encode())
    expected["docs/b2.md"] = expected.pop("docs/b.md")
    assert after == expected
    assert not [p for p in docs.rglob(".*")]


def test_first_run_cleanup_keeps_sources_that_do_not_verify(project, monkeypatch):
    docs = project / "docs"
    _write_legacy(docs)
    # A history file whose name does not match its content cannot be verified.
    (docs / ".editor-history" / "a.md" / ("f" * 64 + ".txt")).write_bytes(b"tampered\n")
    with TestClient(create_app(docs)):
        assert (docs / ".editor-history").is_dir()
