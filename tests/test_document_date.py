"""Default document date: when the content last changed, not today (#95)."""

from __future__ import annotations

import datetime
import os
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest

from md_doc import document_date as dd
from md_doc.config import document_date, load_config

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")

TODAY = datetime.date.today()


@pytest.fixture(autouse=True)
def _isolated(monkeypatch):
    monkeypatch.delenv("SOURCE_DATE_EPOCH", raising=False)
    dd.clear_cache()
    yield
    dd.clear_cache()


def _git(repo: Path, *args: str, when: str | None = None) -> str:
    env = dict(os.environ)
    if when:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = f"{when}T12:00:00+00:00"
    return subprocess.run(
        ["git", *args], cwd=repo, env=env, check=True, capture_output=True, text=True
    ).stdout


def _commit(repo: Path, when: str, message: str = "change") -> None:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message, when=when)


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q", "-b", "master")
    _git(root, "config", "user.name", "Test Author")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "commit.gpgsign", "false")
    _write(root / "_meta.yml", "client: Acme\ncover_bar_color: '#ff0000'\n")
    _write(root / "templates" / "outer.md", 'Outer\n\n{% include "inner.md" %}\n')
    _write(root / "templates" / "inner.md", "Inner text\n")
    _write(
        root / "docs" / "report.md",
        '---\ntitle: Report\n---\n# Report for {{ client }}\n\n{% include "outer.md" %}\n',
    )
    _commit(root, "2026-03-01", "initial")
    return root


def _date(doc: Path, root: Path) -> dd.DocumentDate:
    return document_date(doc, load_config(doc, repo_root=root), repo_root=root)


def test_committed_and_unchanged_uses_commit_date(repo):
    result = _date(repo / "docs" / "report.md", repo)
    assert result.date == datetime.date(2026, 3, 1)
    assert result.text == "1 March 2026"
    assert result.rule == "git"


def test_included_template_committed_later(repo):
    _write(repo / "templates" / "outer.md", 'Outer v2\n\n{% include "inner.md" %}\n')
    _commit(repo, "2026-04-02")
    assert _date(repo / "docs" / "report.md", repo).date == datetime.date(2026, 4, 2)


def test_nested_include_changed(repo):
    _write(repo / "templates" / "inner.md", "Inner text, revised\n")
    _commit(repo, "2026-05-03")
    assert _date(repo / "docs" / "report.md", repo).date == datetime.date(2026, 5, 3)


def test_template_not_included_does_not_count(repo):
    _write(repo / "templates" / "other.md", "Unrelated\n")
    _commit(repo, "2026-05-03")
    assert _date(repo / "docs" / "report.md", repo).date == datetime.date(2026, 3, 1)


def test_used_meta_key_changed(repo):
    _write(repo / "_meta.yml", "client: Globex\ncover_bar_color: '#ff0000'\n")
    _commit(repo, "2026-06-04")
    assert _date(repo / "docs" / "report.md", repo).date == datetime.date(2026, 6, 4)


def test_unused_meta_key_changed_does_not_redate(repo):
    _write(repo / "_meta.yml", "client: Acme\ncover_bar_color: '#00ff00'\n")
    _commit(repo, "2026-06-04")
    assert _date(repo / "docs" / "report.md", repo).date == datetime.date(2026, 3, 1)


def test_key_moved_between_levels_with_same_value_does_not_redate(repo):
    _write(repo / "_meta.yml", "cover_bar_color: '#ff0000'\n")
    _write(repo / "docs" / "_meta.yml", "client: Acme\n")
    _commit(repo, "2026-06-04", "move client down")
    _write(repo / "_meta.yml", "client: Acme\ncover_bar_color: '#ff0000'\n")
    _commit(repo, "2026-07-05", "define at root too")
    (repo / "docs" / "_meta.yml").unlink()
    _commit(repo, "2026-08-06", "drop the folder copy")
    assert _date(repo / "docs" / "report.md", repo).date == datetime.date(2026, 3, 1)


def test_key_value_change_is_dated_by_the_commit_that_changed_it(repo):
    _write(repo / "_meta.yml", "client: Globex\ncover_bar_color: '#ff0000'\n")
    _commit(repo, "2026-06-04")
    _write(repo / "_meta.yml", "client: Globex\ncover_bar_color: '#0000ff'\n")
    _commit(repo, "2026-07-05")
    assert _date(repo / "docs" / "report.md", repo).date == datetime.date(2026, 6, 4)


def test_frontmatter_styling_change_does_not_redate_but_used_key_does(repo):
    doc = repo / "docs" / "report.md"
    _write(doc, doc.read_text().replace("title: Report", "title: Report\ncover_page: true"))
    _commit(repo, "2026-06-04")
    assert _date(doc, repo).date == datetime.date(2026, 3, 1)
    _write(doc, doc.read_text().replace("cover_page: true", "cover_page: true\nclient: Initech"))
    _commit(repo, "2026-07-05")
    assert _date(doc, repo).date == datetime.date(2026, 7, 5)


def test_key_used_by_output_filename_counts(repo):
    _write(repo / "docs" / "_meta.yml", 'output_filename: "{{ product }}-report"\nproduct: A\n')
    _commit(repo, "2026-04-02")
    _write(repo / "docs" / "_meta.yml", 'output_filename: "{{ product }}-report"\nproduct: B\n')
    _commit(repo, "2026-05-03")
    assert _date(repo / "docs" / "report.md", repo).date == datetime.date(2026, 5, 3)


def test_modified_document_is_dated_today(repo):
    doc = repo / "docs" / "report.md"
    _write(doc, doc.read_text() + "\nA new paragraph.\n")
    result = _date(doc, repo)
    assert result.date == TODAY
    assert result.rule == "today"


def test_uncommitted_used_key_is_dated_today(repo):
    _write(repo / "_meta.yml", "client: Globex\ncover_bar_color: '#ff0000'\n")
    assert _date(repo / "docs" / "report.md", repo).date == TODAY


def test_untracked_document_uses_mtime(repo):
    doc = _write(repo / "docs" / "draft.md", "# Draft\n")
    stamp = datetime.datetime(2026, 2, 14, 12).timestamp()
    os.utime(doc, (stamp, stamp))
    assert _date(doc, repo).date == datetime.date(2026, 2, 14)


def test_explicit_date_wins(repo, monkeypatch):
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    doc = repo / "docs" / "report.md"
    config = {**load_config(doc, repo_root=repo), "date": "April 2026"}
    result = document_date(doc, config, repo_root=repo)
    assert result.text == "April 2026"
    assert result.rule == "explicit"
    iso = document_date(doc, {**config, "date": "2025-12-01"}, repo_root=repo)
    assert (iso.text, iso.iso) == ("2025-12-01", "2025-12-01")


def test_source_date_epoch_wins_over_git(repo, monkeypatch):
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1767225600")  # 2026-01-01 UTC
    result = _date(repo / "docs" / "report.md", repo)
    assert result.date == datetime.date(2026, 1, 1)
    assert result.rule == "source_date_epoch"


def test_no_git_uses_mtime(tmp_path):
    root = tmp_path / "plain"
    _write(root / "pyproject.toml", "")
    _write(root / "_meta.yml", "client: Acme\n")
    _write(root / "templates" / "part.md", "Part\n")
    doc = _write(root / "doc.md", '# {{ client }}\n\n{% include "part.md" %}\n')
    for path, day in ((doc, 10), (root / "templates" / "part.md", 12), (root / "_meta.yml", 11)):
        stamp = datetime.datetime(2026, 1, day, 12).timestamp()
        os.utime(path, (stamp, stamp))
    result = _date(doc, root)
    assert result.date == datetime.date(2026, 1, 12)
    assert result.rule == "mtime"


def test_shallow_clone_falls_back_to_mtime(repo, tmp_path):
    _write(repo / "docs" / "other.md", "# Other\n")
    _commit(repo, "2026-04-02")
    clone = tmp_path / "clone"
    subprocess.run(
        ["git", "clone", "-q", "--depth", "1", repo.as_uri(), str(clone)],
        check=True,
        capture_output=True,
    )
    doc = clone / "docs" / "report.md"
    stamp = datetime.datetime(2026, 2, 20, 12).timestamp()
    for path in [doc, clone / "_meta.yml", *(clone / "templates").iterdir()]:
        os.utime(path, (stamp, stamp))
    # Unchanged since before the clone's one commit: its real date is unknown.
    assert _date(doc, clone).date == datetime.date(2026, 2, 20)


def test_render_trace_records_templates_and_names(repo):
    from md_doc.renderer import RenderTrace, render

    trace = RenderTrace()
    render(repo / "docs" / "report.md", repo_root=repo, trace=trace)
    assert [p.name for p in trace.templates] == ["outer.md", "inner.md"]
    assert "client" in trace.names
    assert "cover_bar_color" not in trace.names


def test_pinned_date_used_for_copies(repo):
    doc = repo / "docs" / "report.md"
    dd.pin_document_date(doc, datetime.date(2025, 5, 5))
    try:
        assert _date(doc, repo).date == datetime.date(2025, 5, 5)
    finally:
        dd.pin_document_date(doc, None)
    assert _date(doc, repo).date == datetime.date(2026, 3, 1)


def test_pdf_and_docx_show_the_same_date(repo, monkeypatch):
    pytest.importorskip("weasyprint")
    from md_doc.builders import pdf as pdf_builder
    from md_doc.builders.docx import build as build_docx
    from md_doc.renderer import render

    doc = repo / "docs" / "report.md"
    _write(repo / "templates" / "inner.md", "Inner text, revised\n")
    _commit(repo, "2026-05-03")
    config = {**load_config(doc, repo_root=repo), "cover_page": True}
    rendered = render(doc, repo_root=repo)

    captured: dict[str, str] = {}

    def capture(markup, base_url, output, options):
        captured["html"] = markup
        Path(output).write_bytes(b"%PDF-1.7\n")

    monkeypatch.setattr(pdf_builder, "_write_pdf", capture)
    pdf_builder.build(rendered, config, repo / "out" / "report.pdf", doc_path=doc, repo_root=repo)
    build_docx(rendered, config, repo / "out" / "report.docx", doc_path=doc, repo_root=repo)

    assert "3 May 2026" in captured["html"]
    assert 'content="2026-05-03"' in captured["html"]  # PDF metadata creation date
    with zipfile.ZipFile(repo / "out" / "report.docx") as archive:
        xml = "".join(
            archive.read(name).decode("utf-8")
            for name in archive.namelist()
            if name.endswith(".xml")
        )
    assert "3 May 2026" in xml
    assert dd.format_date(TODAY) not in xml + captured["html"]
