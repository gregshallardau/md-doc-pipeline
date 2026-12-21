"""The per-user editor state database (md_doc.editor_state) and its CLI."""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import threading
from pathlib import Path

import pytest
from click.testing import CliRunner

from md_doc import editor_state
from md_doc.cli import main
from md_doc.editor_state import DAY, StateDB, StateDBError, content_hash

NOW = 1_800_000_000.0  # a fixed "now" for retention tests


@pytest.fixture
def db(tmp_path_factory) -> StateDB:
    return StateDB(tmp_path_factory.mktemp("state") / "state.sqlite3")


@pytest.fixture
def project(tmp_path) -> Path:
    (tmp_path / ".git").mkdir()
    return tmp_path


def test_paths_follow_env_and_platformdirs(monkeypatch, tmp_path):
    monkeypatch.setenv("MD_DOC_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("MD_DOC_CACHE_DIR", str(tmp_path / "cache"))
    assert editor_state.db_path() == tmp_path / "data" / "editor-state.sqlite3"
    assert editor_state.cache_dir() == tmp_path / "cache"
    assert editor_state.get_db().path == editor_state.db_path()
    monkeypatch.delenv("MD_DOC_DATA_DIR")
    monkeypatch.delenv("MD_DOC_CACHE_DIR")
    import platformdirs

    assert editor_state.data_dir() == Path(platformdirs.user_data_dir("md-doc", appauthor=False))
    assert editor_state.cache_dir() == Path(platformdirs.user_cache_dir("md-doc", appauthor=False))


def test_schema_wal_and_version(db):
    db.set_meta("probe", "1")
    conn = sqlite3.connect(db.path)
    assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    assert conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0] == 1
    if os.name == "posix":
        assert db.path.stat().st_mode & 0o777 == 0o600
    conn.execute("INSERT INTO schema_version VALUES (99, 0)")
    conn.commit()
    conn.close()
    with pytest.raises(StateDBError, match="newer md-doc"):
        StateDB(db.path).get_meta("probe")


def test_revisions_round_trip_dedupe_and_compression(db, project):
    text = ("Repeated paragraph of text.\n" * 400).encode()
    db.add_revision(project, "doc.md", b"one", at=1)
    db.add_revision(project, "doc.md", b"one", at=2)  # consecutive duplicate: skipped
    db.add_revision(project, "doc.md", text, at=3)
    db.add_revision(project, "doc.md", b"one", at=4)  # back to an earlier version: kept
    db.add_revision(project, "other.md", text, at=5)  # same content, another file
    listed = db.revisions(project, "doc.md")
    assert [r["created_at"] for r in listed] == [4, 3, 1]
    assert db.revision_content(project, "doc.md", content_hash(text)) == text
    assert db.revision_content(project, "doc.md", content_hash(b"missing")) is None
    assert db.revision_content(project / "elsewhere", "doc.md", content_hash(text)) is None
    with sqlite3.connect(db.path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM blobs").fetchone()[0] == 2  # stored once
        stored = conn.execute(
            "SELECT LENGTH(data), size FROM blobs WHERE hash = ?", (content_hash(text),)
        ).fetchone()
    assert stored[0] < stored[1] / 10  # zlib-compressed
    db.rename_path(project, "doc.md", "renamed.md")
    assert db.revisions(project, "doc.md") == []
    assert len(db.revisions(project, "renamed.md")) == 3


def test_retention_keeps_recent_daily_then_weekly(db, project):
    ages = [0.1, 1, 2, 6.5]  # all kept (< 7 days)
    ages += [10.1, 10.2, 10.3, 20.5]  # daily: one of the three on day 10 survives
    ages += [60.1, 60.2, 61, 200]  # weekly
    for index, age in enumerate(ages):
        db.add_revision(project, "doc.md", f"v{index}".encode(), at=NOW - age * DAY)
    db.add_revision(project, "lonely.md", b"only", at=NOW - 500 * DAY)
    db.trash_put(project, "old.md", b"old", at=NOW - 31 * DAY)
    db.trash_put(project, "new.md", b"new", at=NOW - 1 * DAY)
    stats = db.prune(now=NOW)
    left = sorted(round((NOW - r["created_at"]) / DAY, 1) for r in db.revisions(project, "doc.md"))
    assert left[:4] == [0.1, 1, 2, 6.5]
    assert len([a for a in left if 10 <= a < 11]) == 1
    assert 20.5 in left and 200 in left
    days_60 = [a for a in left if 60 <= a <= 61]
    assert 1 <= len(days_60) <= 2  # 60.1/60.2/61 share at most two weeks
    assert stats["revisions"] == len(ages) - len(left)
    assert len(db.revisions(project, "lonely.md")) == 1  # newest of a file always stays
    assert [i["path"] for i in db.trash_items(project)] == ["new.md"]
    assert stats["trash"] == 1 and stats["blobs"] >= 1
    assert not db.prune_due()
    db.vacuum()


def test_trash_put_get_delete(db, project):
    identifier = db.trash_put(project, "docs/a.md", b"# A\n", mode=0o640)
    assert len(identifier) == 24
    [item] = db.trash_items(project)
    assert item["path"] == "docs/a.md" and item["size"] == 4
    got = db.trash_get(project, identifier)
    assert got["content"] == b"# A\n" and got["mode"] == 0o640
    assert db.trash_get(project / "other", identifier) is None
    db.trash_delete(identifier)
    assert db.trash_items(project) == []


def test_ignored_and_ui_state(db, project):
    db.set_ignored(project, "abcdef0123456789", True, "About us")
    assert db.ignored(project) == {"abcdef0123456789": {"name": "About us"}}
    db.set_ignored(project, "abcdef0123456789", False)
    assert db.ignored(project) == {}
    db.set_ui_state(project, {"layout": {"layout": "split"}, "auto": False})
    db.set_ui_state(project, {"auto": None, "previewDelay": 3000})
    assert db.ui_state(project) == {"layout": {"layout": "split"}, "previewDelay": 3000}
    assert db.ui_state(project / "elsewhere") == {}


def _legacy_tree(project: Path) -> dict[str, bytes]:
    """Files exactly as an older editor wrote them."""
    docs = project / "docs"
    docs.mkdir()
    (docs / "doc.md").write_text("# Now\n")
    versions = {"old": b"# Old\n", "older": b"# Older\r\n"}
    history = docs / ".editor-history" / "doc.md"
    history.mkdir(parents=True)
    for index, content in enumerate(versions.values()):
        copy = history / (content_hash(content) + ".txt")
        copy.write_bytes(content)
        os.utime(copy, (NOW + index, NOW + index))
    trash = docs / ".editor-trash" / ("a" * 24)
    trash.mkdir(parents=True)
    (trash / "gone.md").write_bytes(b"# Gone\n")
    (trash / "location.json").write_text(json.dumps({"path": "gone.md"}))
    (docs / ".editor-ignored-matches.json").write_text(
        json.dumps({"0123456789abcdef": {"name": "Blurb"}})
    )
    return versions


def test_import_legacy_verifies_and_never_deletes(db, project):
    versions = _legacy_tree(project)
    report = db.import_legacy(project)
    assert (report.revisions, report.trash, report.ignored) == (2, 1, 1)
    assert report.verified and not report.errors
    assert {s["kind"] for s in report.sources} == {"history", "trash", "ignored"}
    for content in versions.values():
        assert db.revision_content(project, "docs/doc.md", content_hash(content)) == content
    assert db.trash_get(project, "a" * 24)["path"] == "docs/gone.md"
    assert "0123456789abcdef" in db.ignored(project)
    # Nothing was removed, and a second import adds nothing.
    assert (project / "docs/.editor-history").is_dir()
    assert (project / "docs/.editor-trash").is_dir()
    assert (project / "docs/.editor-ignored-matches.json").is_file()
    db.import_legacy(project)
    assert len(db.revisions(project, "docs/doc.md")) == 2
    assert len(db.trash_items(project)) == 1
    assert all(s["deletable"] for s in db.legacy_sources(project))


def test_delete_legacy_only_verified_and_unchanged(db, project):
    _legacy_tree(project)
    # A copy whose name does not match its content cannot be verified.
    broken = project / "notes" / ".editor-history" / "n.md"
    broken.mkdir(parents=True)
    (broken / ("0" * 64 + ".txt")).write_text("mismatch")
    report = db.import_legacy(project)
    assert not report.verified and "does not match" in report.errors[0]
    # Changed after the import: no longer safe to delete.
    (project / "docs/.editor-ignored-matches.json").write_text("{}")
    deleted = db.delete_legacy(project, within=project / "docs")
    assert sorted(deleted) == ["docs/.editor-history", "docs/.editor-trash"]
    assert (project / "docs/.editor-ignored-matches.json").exists()
    assert broken.exists()
    assert not (project / "docs/.editor-history").exists()
    assert db.revisions(project, "docs/doc.md")  # the copies live on in the database


def test_import_reports_unreadable_sources(db, project):
    (project / ".editor-ignored-matches.json").write_text("[1, 2]")
    item = project / ".editor-trash" / ("b" * 24)
    item.mkdir(parents=True)
    (item / "location.json").write_text("not json")
    report = db.import_legacy(project)
    assert len(report.errors) == 2 and not report.verified


def test_legacy_history_fallback_reader(project):
    (project / "doc.md").write_text("x")
    folder = project / ".editor-history" / "doc.md"
    folder.mkdir(parents=True)
    (folder / (content_hash(b"a") + ".txt")).write_bytes(b"a")
    (folder / "notes.txt").write_text("ignored: not a hash")
    [item] = editor_state.legacy_history(project / "doc.md")
    assert item["hash"] == content_hash(b"a") and item["file"].read_bytes() == b"a"
    assert editor_state.legacy_history(project / "missing.md") == []


_WRITER = """
import sys
from pathlib import Path
from md_doc.editor_state import StateDB
db = StateDB(Path(sys.argv[1]))
for i in range(40):
    db.add_revision(Path(sys.argv[2]), "doc-" + sys.argv[3] + ".md", f"{sys.argv[3]}-{i}".encode())
    db.set_ui_state(Path(sys.argv[2]), {"writer-" + sys.argv[3]: i})
"""


def test_concurrent_writers_processes_and_threads(db, project):
    db.set_meta("init", "1")  # create the schema first, like a running editor
    processes = [
        subprocess.Popen([sys.executable, "-c", _WRITER, str(db.path), str(project), str(n)])
        for n in range(4)
    ]
    errors: list[BaseException] = []

    def thread_writer(n: int) -> None:
        try:
            for i in range(40):
                db.add_revision(project, f"thread-{n}.md", f"{n}-{i}".encode())
                db.trash_put(project, f"t{n}-{i}.md", b"x")
                db.revisions(project, f"thread-{n}.md")
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=thread_writer, args=(n,)) for n in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert [p.wait(timeout=120) for p in processes] == [0, 0, 0, 0]
    assert not errors
    for n in range(4):
        assert len(db.revisions(project, f"doc-{n}.md")) == 40
        assert len(db.revisions(project, f"thread-{n}.md")) == 40
    assert len(db.trash_items(project)) == 160
    assert db.ui_state(project) == {f"writer-{n}": 39 for n in range(4)}


# ── CLI ──────────────────────────────────────────────────────────────────────


def _run(*args: str, **kwargs):
    return CliRunner().invoke(main, list(args), env={"MD_DOC_NO_COLOR": "1"}, **kwargs)


def test_doctor_reports_database_location_and_size():
    result = _run("doctor")
    assert "Editor state" in result.output
    assert str(editor_state.db_path()) in result.output
    assert "not created yet" in result.output
    editor_state.get_db().set_meta("x", "y")
    result = _run("doctor")
    assert "not created yet" not in result.output
    assert " KB)" in result.output or " B)" in result.output
    assert str(editor_state.cache_dir()) in result.output


def test_cli_info_prune_and_history(project):
    assert "not created yet" in _run("editor-state", "info").output
    assert "Nothing to prune" in _run("editor-state", "prune").output
    doc = project / "doc.md"
    doc.write_text("# Now\n")
    db = editor_state.get_db()
    db.add_revision(project, "doc.md", b"# First\n", at=NOW - 100 * DAY)
    db.add_revision(project, "doc.md", b"# Second\n", at=NOW - 99.9 * DAY)
    db.add_revision(project, "doc.md", b"# Now\n")
    info = _run("editor-state", "info").output
    assert "3 revisions of 1 files" in info and str(project) in info
    listing = _run("editor-state", "history", str(doc)).output
    assert len(listing.splitlines()) == 3
    printed = _run(
        "editor-state", "history", str(doc), "--revision", content_hash(b"# First\n")[:8]
    )
    assert printed.output == "# First\n"
    assert _run("editor-state", "history", str(doc), "--revision", "zz").exit_code == 2
    pruned = _run("editor-state", "prune", "--trash-days", "5")
    assert pruned.exit_code == 0 and "Removed 1 revisions" in pruned.output
    assert _run("editor-state", "prune", "--no-vacuum").exit_code == 0
    assert "No saved revisions" in _run("editor-state", "history", str(project / "x.md")).output


def test_cli_migrate_asks_before_deleting(project):
    _legacy_tree(project)
    result = _run("editor-state", "migrate", str(project))
    assert "Imported 2 revisions, 1 trash items and 1 hidden matches" in result.output
    assert "--delete-old" in result.output
    assert (project / "docs/.editor-history").exists()
    result = _run("editor-state", "migrate", str(project), "--delete-old", input="n\n")
    assert "Kept the old files" in result.output
    assert (project / "docs/.editor-history").exists()
    result = _run("editor-state", "migrate", str(project), "--delete-old", "--yes")
    assert "deleted docs/.editor-history" in result.output
    assert not list(project.rglob(".editor-*"))
    assert "No old editor state files" in _run("editor-state", "migrate", str(project)).output
