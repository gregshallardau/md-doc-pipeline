"""Build stages and their event stream (md_doc.stages, md-doc build --stages/--skip)."""

from __future__ import annotations

import logging
import zipfile
from pathlib import Path

import pytest
from click.testing import CliRunner

from md_doc import api, stages
from md_doc.cli import _build_document, main
from md_doc.config import load_config
from md_doc.config_schema import validate_config

MERMAID = "```mermaid\ngraph TD\n  A --> B\n```\n"


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    (tmp_path / ".git").mkdir()
    return tmp_path


def _doc(repo: Path, name: str = "doc.md", frontmatter: str = "", body: str = "") -> Path:
    doc = repo / name
    doc.parent.mkdir(parents=True, exist_ok=True)
    doc.write_text(
        f"---\ntitle: Test\n{frontmatter}---\n\n# Test\n\nSome {{++new++}} text.\n\n{body}",
        encoding="utf-8",
    )
    return doc


def _build(repo: Path, doc: Path, fmt: str, **kw) -> dict:
    return _build_document(
        doc,
        root=repo,
        cascade_root=repo,
        output=None,
        theme=None,
        fmt=fmt,
        strict=False,
        force=True,
        verbose=False,
        **kw,
    )


def _rows(result: dict, fmt: str | None) -> list[stages.StageSummary]:
    return [row for row in stages.summarize(result["stages"]) if row.fmt == fmt]


# ---------------------------------------------------------------------------
# The stream itself
# ---------------------------------------------------------------------------


def test_stage_emits_start_and_end_with_duration_and_status() -> None:
    with stages.run(doc="d.md") as run:
        with stages.stage("render"):
            pass
        handle = stages.begin("html")
        handle.warnings.append("odd table")
        handle.end()
        handle.end()  # a second end is ignored
    kinds = [(e.kind, e.stage) for e in run.events]
    assert kinds == [("start", "render"), ("end", "render"), ("start", "html"), ("end", "html")]
    render_end, html_end = run.events[1], run.events[3]
    assert render_end.status == "ok" and render_end.duration >= 0
    assert render_end.doc == "d.md" and render_end.plugin == stages.CORE
    assert html_end.status == "warning" and html_end.warnings == ("odd table",)


def test_logged_warnings_are_attached_to_the_open_stage() -> None:
    with stages.run() as run:
        with stages.stage("diagrams", plugin="mermaid"):
            logging.getLogger("md_doc.mermaid").warning("could not read %s", "A-->")
    end = run.events[-1]
    assert end.status == "warning"
    assert end.warnings == ("could not read A-->",)


def test_exception_marks_the_stage_failed() -> None:
    with stages.run() as run:
        with pytest.raises(RuntimeError):
            with stages.stage("layout"):
                raise RuntimeError("boom")
    assert run.events[-1].status == "failed"
    assert run.events[-1].error == "RuntimeError: boom"


def test_fail_open_closes_stages_left_open() -> None:
    with stages.run() as run:
        stages.begin("html")
        stages.fail_open(ValueError("bad"))
    assert [(e.stage, e.status) for e in run.events if e.kind == "end"] == [("html", "failed")]
    assert not run.open


def test_subscribers_see_every_event_and_can_unsubscribe() -> None:
    seen: list[api.StageEvent] = []
    unsubscribe = api.subscribe_stages(seen.append)
    try:
        with stages.stage("render"):
            pass
    finally:
        unsubscribe()
    with stages.stage("render"):
        pass
    assert [e.kind for e in seen] == ["start", "end"]
    assert api.STAGES == stages.STAGES


def test_a_failing_subscriber_does_not_break_the_build() -> None:
    def bad(_event: stages.StageEvent) -> None:
        raise RuntimeError("listener bug")

    unsubscribe = stages.subscribe(bad)
    try:
        with stages.run() as run:
            with stages.stage("render"):
                pass
    finally:
        unsubscribe()
    assert run.events[-1].status == "ok"


def test_events_round_trip_through_dicts() -> None:
    event = stages.StageEvent("end", "html", warnings=("w",), status="warning", duration=0.5)
    assert stages.StageEvent.from_dict(event.to_dict()) == event


def test_summarize_adds_spans_and_keeps_pipeline_order() -> None:
    events = [
        stages.StageEvent("end", "html", fmt="pdf", duration=0.25, status="ok"),
        stages.StageEvent("end", "diagrams", "mermaid", fmt="pdf", duration=0.5, status="ok"),
        stages.StageEvent("end", "html", fmt="pdf", duration=0.25, status="warning"),
        stages.StageEvent("end", "render", duration=0.1, status="ok"),
        stages.StageEvent("start", "layout", fmt="pdf"),
    ]
    rows = stages.summarize(events)
    assert [(r.fmt, r.stage, r.plugin) for r in rows] == [
        (None, "render", "core"),
        ("pdf", "diagrams", "mermaid"),
        ("pdf", "html", "core"),
    ]
    html = rows[2]
    assert html.duration == pytest.approx(0.5) and html.status == "warning" and html.count == 2


# ---------------------------------------------------------------------------
# Skips and the build_stages key
# ---------------------------------------------------------------------------


def test_check_skips_accepts_optional_stages() -> None:
    assert stages.check_skips(["lint", "Diagrams"]) == {"lint", "diagrams"}


@pytest.mark.parametrize("name", ["html", "write", "render", "config"])
def test_check_skips_refuses_required_stages(name: str) -> None:
    with pytest.raises(stages.StageError, match="needed to produce the output"):
        stages.check_skips([name])


def test_check_skips_refuses_unknown_stages() -> None:
    with pytest.raises(stages.StageError, match="unknown stage"):
        stages.check_skips(["publish"])


def test_build_stages_validation() -> None:
    assert validate_config({"build_stages": {"lint": False, "diagrams": "off"}}) == []
    messages = [m for _s, m in validate_config({"build_stages": {"html": False}})]
    assert any("cannot be false" in m for m in messages)
    messages = [m for _s, m in validate_config({"build_stages": {"spellcheck": False}})]
    assert any("unknown stage" in m for m in messages)
    messages = [m for _s, m in validate_config({"build_stages": ["lint"]})]
    assert any("must be a mapping" in m for m in messages)
    # Turning a required stage on is harmless.
    assert validate_config({"build_stages": {"html": True}}) == []


def test_build_stages_cascades_entry_by_entry(repo: Path) -> None:
    (repo / "_meta.yml").write_text("build_stages:\n  lint: false\n")
    (repo / "drafts").mkdir()
    (repo / "drafts" / "_meta.yml").write_text("build_stages:\n  diagrams: false\n")
    doc = _doc(repo, "drafts/doc.md", frontmatter="build_stages:\n  lint: true\n")
    config = load_config(doc, repo_root=repo)
    assert config["build_stages"] == {"lint": True, "diagrams": False}
    assert stages.config_skips(config) == {"diagrams"}
    sibling = _doc(repo, "drafts/other.md")
    assert stages.config_skips(load_config(sibling, repo_root=repo)) == {"lint", "diagrams"}


# ---------------------------------------------------------------------------
# Real builds
# ---------------------------------------------------------------------------


def _assert_in_order(rows: list[stages.StageSummary], fmt: str) -> None:
    names = [row.stage for row in rows]
    expected = [name for name in stages.FORMAT_STAGES[fmt] if name in names]
    assert names == expected
    assert all(row.duration >= 0 for row in rows)


def test_pdf_build_reports_every_stage_in_order(repo: Path) -> None:
    pytest.importorskip("weasyprint")
    pytest.importorskip("md_doc_mermaid", reason="needs the mermaid plugin")
    doc = _doc(repo, body=MERMAID)
    result = _build(repo, doc, "pdf")
    assert not result["errored"], result["events"]
    assert [r.stage for r in _rows(result, None)] == ["config", "render"]
    rows = _rows(result, "pdf")
    _assert_in_order(rows, "pdf")
    assert {r.stage for r in rows} == set(stages.FORMAT_STAGES["pdf"])
    diagrams = [r for r in rows if r.stage == "diagrams"]
    assert [(r.plugin, r.status) for r in diagrams] == [("mermaid", "ok")]
    assert all(r.status == "ok" for r in rows if r.stage != "diagrams")
    assert result["seconds"] >= sum(r.duration for r in rows)


def test_docx_and_pptx_stage_mapping(repo: Path) -> None:
    pytest.importorskip("docx")
    pytest.importorskip("pptx")
    doc = _doc(repo, frontmatter="outputs: [docx, pptx]\n")
    result = _build(repo, doc, "all")
    assert not result["errored"], result["events"]
    docx_rows = _rows(result, "docx")
    _assert_in_order(docx_rows, "docx")
    assert [r.stage for r in docx_rows] == [
        "review",
        "directives",
        "html",
        "layout",
        "finish",
        "write",
    ]
    pptx_rows = _rows(result, "pptx")
    _assert_in_order(pptx_rows, "pptx")
    assert "finish" not in [r.stage for r in pptx_rows]
    assert pptx_rows[-1].stage == "write"


def test_skip_diagrams_leaves_fences_as_code(repo: Path) -> None:
    pytest.importorskip("docx")
    pytest.importorskip("md_doc_mermaid", reason="needs the mermaid plugin")
    pytest.importorskip("cairosvg")
    doc = _doc(repo, frontmatter="outputs: [docx]\n", body=MERMAID)

    drawn = _build(repo, doc, "docx")
    with zipfile.ZipFile(repo / "doc.docx") as z:
        assert any(n.startswith("word/media/") for n in z.namelist())
    assert [r.status for r in _rows(drawn, "docx") if r.stage == "diagrams"] == ["ok"]

    skipped = _build(repo, doc, "docx", skip=frozenset({"diagrams"}))
    with zipfile.ZipFile(repo / "doc.docx") as z:
        assert not any(n.startswith("word/media/") for n in z.namelist())
    rows = [r for r in _rows(skipped, "docx") if r.stage == "diagrams"]
    assert [(r.plugin, r.status) for r in rows] == [("core", "skipped")]


def test_build_stages_config_skips_diagrams(repo: Path) -> None:
    pytest.importorskip("docx")
    doc = _doc(
        repo, frontmatter="outputs: [docx]\nbuild_stages:\n  diagrams: false\n", body=MERMAID
    )
    result = _build(repo, doc, "docx")
    assert [r.status for r in _rows(result, "docx") if r.stage == "diagrams"] == ["skipped"]


def test_required_stage_in_config_stops_the_document(repo: Path) -> None:
    doc = _doc(repo, frontmatter="build_stages:\n  write: false\n")
    result = _build(repo, doc, "pdf")
    assert result["errored"]
    assert any("cannot be false" in text for _level, text in result["events"])
    assert [(r.stage, r.status) for r in _rows(result, None)] == [("config", "failed")]


def test_failed_builder_marks_the_open_stage_failed(repo: Path, monkeypatch) -> None:
    pytest.importorskip("docx")
    import md_doc.builders.docx as docx_builder

    def broken(*_a, **_kw):
        raise RuntimeError("walker broke")

    monkeypatch.setattr(docx_builder, "normalize_document", broken)
    doc = _doc(repo, frontmatter="outputs: [docx]\n")
    result = _build(repo, doc, "docx")
    assert result["errored"]
    finish = [r for r in _rows(result, "docx") if r.stage == "finish"]
    assert finish and finish[0].status == "failed" and "walker broke" in (finish[0].error or "")


def test_up_to_date_document_reports_only_config(repo: Path) -> None:
    pytest.importorskip("weasyprint")
    doc = _doc(repo)
    _build(repo, doc, "pdf")
    again = _build_document(
        doc,
        root=repo,
        cascade_root=repo,
        output=None,
        theme=None,
        fmt="pdf",
        strict=False,
        force=False,
        verbose=False,
    )
    assert again["skipped"] == 1
    assert [r.stage for r in stages.summarize(again["stages"])] == ["config"]


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def test_cli_refuses_to_skip_a_required_stage(repo: Path) -> None:
    _doc(repo)
    result = CliRunner().invoke(main, ["build", str(repo), "--skip", "html"])
    assert result.exit_code == 2
    assert "'html' stage is needed to produce the output" in result.output
    assert "diagrams, lint" in result.output


def test_cli_rejects_an_unknown_stage(repo: Path) -> None:
    result = CliRunner().invoke(main, ["build", str(repo), "--skip", "publish"])
    assert result.exit_code == 2


def test_cli_stages_view(repo: Path) -> None:
    pytest.importorskip("weasyprint")
    _doc(repo, body=MERMAID)
    result = CliRunner().invoke(
        main, ["build", str(repo), "--stages", "--skip", "diagrams", "--force"]
    )
    assert result.exit_code == 0, result.output
    out = result.output
    for label in ("lint", "config", "render", "pdf/review", "pdf/html", "pdf/layout", "pdf/write"):
        assert f" {label} " in out, label
    assert "– pdf/diagrams" in out and "skipped" in out
    assert out.index("pdf/review") < out.index("pdf/diagrams") < out.index("pdf/html")


def test_no_lint_is_skip_lint(repo: Path) -> None:
    pytest.importorskip("weasyprint")
    _doc(repo)
    result = CliRunner().invoke(main, ["build", str(repo), "--no-lint", "--stages"])
    assert result.exit_code == 0, result.output
    assert "– lint" in result.output


def test_build_stages_turns_off_lint_for_a_folder(repo: Path) -> None:
    pytest.importorskip("weasyprint")
    (repo / "_meta.yml").write_text("title: Doc\n")
    bad = repo / "drafts"
    bad.mkdir()
    (bad / "_meta.yml").write_text("build_stages:\n  lint: false\n")
    (bad / "doc.md").write_text('---\ntitle: T\n---\n\n{% include "missing.md" %}\n')
    result = CliRunner().invoke(main, ["build", str(repo)])
    # The include still fails at render time, but not in the pre-flight lint.
    assert "Lint errors" not in result.output
    assert "render failed" in result.output


def test_lint_errors_mark_the_lint_stage_failed(repo: Path) -> None:
    (repo / "doc.md").write_text('---\ntitle: T\n---\n\n{% include "missing.md" %}\n')
    seen: list[stages.StageEvent] = []
    unsubscribe = stages.subscribe(seen.append)
    try:
        result = CliRunner().invoke(main, ["build", str(repo)])
    finally:
        unsubscribe()
    assert result.exit_code == 1
    lint_end = [e for e in seen if e.stage == "lint" and e.kind == "end"]
    assert lint_end and lint_end[0].status == "failed"


def test_debug_timing_comes_from_the_stream(repo: Path) -> None:
    pytest.importorskip("weasyprint")
    _doc(repo)
    logger = logging.getLogger("md_doc")
    saved = logger.level, list(logger.handlers), logger.propagate
    # An earlier CLI run's handler writes to that run's (closed) stream.
    logger.handlers[:] = [h for h in logger.handlers if not getattr(h, "_md_doc", False)]
    try:
        result = CliRunner().invoke(main, ["--debug", "build", str(repo), "--force"])
    finally:
        logger.setLevel(saved[0])
        logger.handlers[:] = saved[1]
        logger.propagate = saved[2]
    assert result.exit_code == 0, result.output
    assert "doc.md → 1 built in" in result.output
    assert "pdf/layout" in result.output
