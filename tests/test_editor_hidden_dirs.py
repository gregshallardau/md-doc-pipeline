"""The web editor's hidden folders are never part of a workspace.

The editor keeps recovery copies in ``.editor-history/<file name>/`` — so
saving ``_meta.yml`` creates a *directory* called ``.editor-history/_meta.yml``
— and moves deleted files to ``.editor-trash/``. Lint used to read that
directory as config and abort the build ("Is a directory"); build would also
have rebuilt documents sitting in the trash.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from click.testing import CliRunner

from md_doc.cli import _discover_markdown, main
from md_doc.config import load_config
from md_doc.discovery import walk_files
from md_doc.linter import lint_directory


@pytest.fixture()
def workspace(tmp_path: Path) -> Path:
    (tmp_path / ".git").mkdir()
    ws = tmp_path / "workspace" / "client"
    (ws / "documents").mkdir(parents=True)
    (ws / "_meta.yml").write_text("author: Fixture\nlang: en\n")
    (ws / "documents" / "proposal.md").write_text("---\ntitle: Proposal\n---\n# Proposal\n")
    history = ws / ".editor-history"
    (history / "_meta.yml").mkdir(parents=True)
    (history / "_meta.yml" / "0123abcd.txt").write_text("author: Old\n")
    (ws / "documents" / ".editor-history" / "proposal.md").mkdir(parents=True)
    (ws / "documents" / ".editor-history" / "proposal.md" / "4567ef.txt").write_text("# Old\n")
    trash = ws / ".editor-trash" / "documents"
    trash.mkdir(parents=True)
    (trash / "deleted.md").write_text("# Deleted\n")
    (trash / "_meta.yml").write_text("author: [unclosed\n")  # would fail lint if read
    return ws


def test_discovery_skips_editor_folders(workspace):
    assert [p.name for p in _discover_markdown(workspace)] == ["proposal.md"]
    metas = walk_files(workspace, "_meta.yml")
    assert metas == [workspace / "_meta.yml"]


def test_lint_ignores_editor_folders(workspace):
    assert lint_directory(workspace) == {}


def test_lint_command_succeeds(workspace):
    result = CliRunner().invoke(main, ["lint", str(workspace)])
    assert result.exit_code == 0, result.output
    assert "Is a directory" not in result.output


def test_config_ignores_meta_directory(workspace):
    # A directory named _meta.yml (as the editor creates) is not config.
    doc_dir = workspace / ".editor-history"
    assert load_config(doc_dir / "_meta.yml" / "0123abcd.txt")["author"] == "Fixture"


def test_root_inside_hidden_folder_still_works(tmp_path):
    root = tmp_path / ".vault" / "notes"
    root.mkdir(parents=True)
    (root / "a.md").write_text("# A\n")
    assert walk_files(root, "*.md") == [root / "a.md"]
