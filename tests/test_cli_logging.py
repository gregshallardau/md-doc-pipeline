"""Tests for global logging flags and build timing output."""

from __future__ import annotations

import logging

import pytest
from click.testing import CliRunner

from md_doc import cli
from md_doc.cli import main


@pytest.fixture()
def repo(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / "doc.md").write_text(
        "---\ntitle: T\noutputs: [pdf]\n---\n# T\nBody.\n", encoding="utf-8"
    )
    return tmp_path


def test_build_reports_timing_and_count(repo):
    r = CliRunner().invoke(main, ["build", str(repo), "--force"], env={"MD_DOC_NO_COLOR": "1"})
    assert r.exit_code == 0, r.output
    assert "1 built" in r.output
    assert "s)" in r.output  # elapsed time suffix, e.g. "(1 built, 0.7s)"


def _levels_during_build(monkeypatch) -> list[int]:
    """Record the ``md_doc`` logger's level while each document builds."""
    seen: list[int] = []
    real = cli._build_document

    def probe(*args, **kwargs):
        seen.append(logging.getLogger("md_doc").level)
        return real(*args, **kwargs)

    monkeypatch.setattr(cli, "_build_document", probe)
    return seen


def test_debug_flag_sets_logger_to_debug(repo, monkeypatch):
    seen = _levels_during_build(monkeypatch)
    r = CliRunner().invoke(
        main, ["--debug", "build", str(repo), "--force"], env={"MD_DOC_NO_COLOR": "1"}
    )
    assert r.exit_code == 0, r.output
    assert seen == [logging.DEBUG]


def test_quiet_flag_sets_logger_to_error(repo, monkeypatch):
    seen = _levels_during_build(monkeypatch)
    r = CliRunner().invoke(
        main, ["--quiet", "build", str(repo), "--force"], env={"MD_DOC_NO_COLOR": "1"}
    )
    assert r.exit_code == 0, r.output
    assert seen == [logging.ERROR]


@pytest.mark.parametrize("flags", [[], ["--debug"], ["--quiet"]])
def test_a_run_leaves_the_logger_as_it_found_it(repo, flags):
    # In-process callers (CliRunner, the web editor) must not inherit the CLI's
    # handler, level or propagate=False, or their own log capture goes quiet (#138).
    pkg_logger = logging.getLogger("md_doc")
    before = pkg_logger.level, list(pkg_logger.handlers), pkg_logger.propagate
    r = CliRunner().invoke(main, [*flags, "build", str(repo), "--force"])
    assert r.exit_code == 0, r.output
    assert (pkg_logger.level, list(pkg_logger.handlers), pkg_logger.propagate) == before


def test_caplog_sees_md_doc_warnings_after_a_cli_run(repo, caplog):
    assert CliRunner().invoke(main, ["build", str(repo), "--force"]).exit_code == 0
    with caplog.at_level(logging.WARNING, logger="md_doc.probe"):
        logging.getLogger("md_doc.probe").warning("still captured")
    assert "still captured" in caplog.text
