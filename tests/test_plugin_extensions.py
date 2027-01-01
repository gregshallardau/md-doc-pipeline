"""Plugin extension points: CLI commands, build options, Jinja globals, directives, doctor.

A small test plugin (``notes``) is injected as an entry point, so these tests pass with
or without the first-party plugins installed. The editor extension point is tested in
``md-doc-web-editor/tests/test_editor_extensions.py`` and ``tests/browser/plugins.cjs``.
"""

from __future__ import annotations

import importlib.metadata
import logging
import sys
import types
from importlib.metadata import EntryPoint
from pathlib import Path

import click
import pytest
from click.testing import CliRunner

from md_doc import api, plugins
from md_doc.cli import main
from md_doc.linter import lint_file
from md_doc.renderer import render

GROUP = plugins.ENTRY_POINT_GROUP
CALLS: list[tuple[str, str, dict]] = []  # (what, mode, options) per plugin call


@pytest.fixture(autouse=True)
def _fresh_registry(monkeypatch):
    monkeypatch.setattr(logging.getLogger("md_doc"), "propagate", True)
    plugins.reset()
    CALLS.clear()
    from md_doc.plugins import cli as plugin_cli

    plugin_cli._warned.clear()
    yield
    plugins.reset()


def _install(monkeypatch, **objects):
    """Make each ``name=object`` an entry point in the md_doc.plugins group (and only those)."""
    module = types.ModuleType("fake_md_doc_ext_plugins")
    eps = []
    for name, obj in objects.items():
        setattr(module, name, obj)
        eps.append(EntryPoint(name=name, value=f"fake_md_doc_ext_plugins:{name}", group=GROUP))
    monkeypatch.setitem(sys.modules, "fake_md_doc_ext_plugins", module)

    real = importlib.metadata.entry_points

    def entry_points(*, group=None, **kw):
        if group != GROUP:  # Markdown finds its extensions through entry points too
            return real(group=group, **kw)
        return [ep for ep in eps if ep.group == group]

    monkeypatch.setattr("importlib.metadata.entry_points", entry_points)
    plugins.reset()


# ---------------------------------------------------------------------------
# The test plugin
# ---------------------------------------------------------------------------


def shout(ctx: api.DocumentContext, text: str = "") -> str:
    CALLS.append(("shout", ctx.mode, dict(ctx.options)))
    ctx.state.setdefault("shouted", []).append(text)
    return str(text).upper()


def todo(call: api.DirectiveCall, ctx: api.DocumentContext) -> str | None:
    CALLS.append(("todo", ctx.mode, dict(ctx.options)))
    ctx.state.setdefault("todos", []).append(call)
    if call.argument == "keep":
        return None
    owner = call.options.get("owner", "nobody")
    where = "online" if ctx.allow_side_effects else "cached"
    return f"**TODO ({owner}, {where}):** {call.argument}"


def broken_directive(call: api.DirectiveCall, ctx: api.DocumentContext) -> str:
    raise RuntimeError("model unreachable")


@click.group("notes")
def notes_group() -> None:
    """Notes commands from the notes plugin."""


@notes_group.command("hello")
@click.argument("name", default="world")
def notes_hello(name: str) -> None:
    """Say hello."""
    click.echo(f"hello {name} from notes")


def doctor_hook(report: api.DoctorReport) -> None:
    report.ok("notes engine ready")
    report.section("Notes service", "optional")
    report.warn("NOTES_KEY not set")
    report.info("settings in ~/.config/notes.yml")


NOTES = api.Plugin(
    name="notes",
    version="1.0",
    commands={"notes": notes_group},
    build_options=(
        api.BuildOption("--notes-refresh", help="Regenerate notes.", forces_rebuild=True),
        api.BuildOption("--notes-tone", is_flag=False, choices=("plain", "formal"), export=False),
    ),
    jinja_globals={"shout": shout},
    directives={"todo": api.Directive(todo, block=True), "fail": api.Directive(broken_directive)},
    doctor=doctor_hook,
)


def _doc(tmp_path: Path, body: str, meta: str = "", name: str = "doc.md") -> Path:
    (tmp_path / ".git").mkdir(exist_ok=True)
    if meta:
        (tmp_path / "_meta.yml").write_text(meta)
    doc = tmp_path / name
    doc.write_text(body)
    return doc


# ---------------------------------------------------------------------------
# Jinja globals
# ---------------------------------------------------------------------------


def test_jinja_global_gets_the_document_context(monkeypatch, tmp_path):
    _install(monkeypatch, notes=NOTES)
    doc = _doc(tmp_path, "# T\n\n{{ shout('hi') }} and {{ shout(title) }}\n", "title: deck\n")
    state: dict = {}
    out = render(doc, mode="build", options={"notes_refresh": True}, plugin_state=state)
    assert "HI and DECK" in out
    assert CALLS == [("shout", "build", {"notes_refresh": True})] * 2
    assert state == {"notes": {"shouted": ["hi", "deck"]}}  # one context per plugin per render


def test_render_defaults_to_preview_mode_and_api_passes_mode(monkeypatch, tmp_path):
    _install(monkeypatch, notes=NOTES)
    doc = _doc(tmp_path, "{{ shout('x') }}\n")
    render(doc)
    api.render_document(doc)
    api.render_document(doc, mode="build", options={"notes_tone": "formal"})
    assert [(mode, opts) for _w, mode, opts in CALLS] == [
        ("preview", {}),
        ("preview", {}),
        ("build", {"notes_tone": "formal"}),
    ]
    with pytest.raises(ValueError, match="render mode"):
        render(doc, mode="publish")


def test_config_key_with_the_same_name_keeps_its_value(monkeypatch, tmp_path):
    _install(monkeypatch, notes=NOTES)
    doc = _doc(tmp_path, "{{ shout }}\n", "shout: from config\n")
    assert render(doc).strip() == "from config"
    assert CALLS == []


def test_unused_plugin_code_never_runs(monkeypatch, tmp_path):
    _install(monkeypatch, notes=NOTES)
    doc = _doc(tmp_path, "# Plain\n\n<!-- a comment: not a directive -->\n")
    state: dict = {}
    render(doc, mode="build", plugin_state=state)
    assert CALLS == [] and state == {}


def test_jinja_global_works_in_included_fragments_and_macros(monkeypatch, tmp_path):
    _install(monkeypatch, notes=NOTES)
    (tmp_path / "templates").mkdir()
    (tmp_path / "templates" / "part.md").write_text("{{ shout('part') }}\n")
    (tmp_path / "templates" / "macros.md").write_text(
        "{% macro loud(x) %}{{ shout(x) }}{% endmacro %}\n"
    )
    doc = _doc(
        tmp_path,
        '{% include "part.md" %}\n{% from "macros.md" import loud %}{{ loud("m") }}\n',
    )
    out = render(doc)
    assert "PART" in out and "M" in out


# ---------------------------------------------------------------------------
# Directives
# ---------------------------------------------------------------------------


def test_directive_single_block_options_and_code_fences(monkeypatch, tmp_path):
    _install(monkeypatch, notes=NOTES)
    body = (
        "# Intro\n\nOpening text.\n\n"
        "## Plan\n\n"
        "<!-- todo owner=sam: write the plan -->\n\n"
        "<!-- todo: keep -->\nDraft paragraph kept.\n<!-- /todo -->\n\n"
        "<!-- todo: keep -->\n\n"
        "```text\n<!-- todo: not me -->\n```\n"
    )
    doc = _doc(tmp_path, body)
    state: dict = {}
    out = render(doc, mode="build", plugin_state=state)
    assert "**TODO (sam, online):** write the plan" in out
    assert "Draft paragraph kept." in out and "<!-- /todo -->" not in out
    assert "<!-- todo: not me -->" in out  # fenced code is left alone
    assert "<!-- todo: keep -->" not in out  # a single directive returning None is dropped
    first, block, single = state["notes"]["todos"]
    assert first.options == {"owner": "sam"} and first.body is None
    assert first.line == 7
    assert first.section.startswith("## Plan") and "Intro" not in first.section
    assert "<!-- todo owner=sam" not in first.document and "Opening text." in first.document
    assert block.body == "Draft paragraph kept."
    assert single.body is None


def test_directive_sees_jinja_output_and_preview_mode(monkeypatch, tmp_path):
    _install(monkeypatch, notes=NOTES)
    doc = _doc(tmp_path, "<!-- todo owner={{ who }}: call {{ who }} -->\n", "who: ana\n")
    assert "**TODO (ana, cached):** call ana" in render(doc)


def test_malformed_and_failing_directives_raise_directive_error(monkeypatch, tmp_path):
    _install(monkeypatch, notes=NOTES)
    with pytest.raises(api.DirectiveError, match="malformed todo directive"):
        render(_doc(tmp_path, "<!-- todo just words -->\n"))
    with pytest.raises(api.DirectiveError, match="unclosed"):
        render(_doc(tmp_path, "<!-- todo: open\n\nnever closed\n"))
    with pytest.raises(api.DirectiveError, match="without an opening"):
        render(_doc(tmp_path, "text\n<!-- /todo -->\n"))
    with pytest.raises(api.DirectiveError, match="plugin 'notes'.*model unreachable"):
        render(_doc(tmp_path, "# A\n\n<!-- fail: now -->\n"))


def test_find_directives_for_lint_rules():
    body = "x\n<!-- todo a=1: one -->\n<!-- todo: two -->\nbody\n<!-- /todo -->\n<!-- todo"
    calls, problems = api.find_directives(body, "todo", block=True, first_line=10)
    assert [(c.argument, c.line, c.body) for c in calls] == [("one", 11, None), ("two", 12, "body")]
    assert problems == [(15, "unclosed `<!-- todo` comment")]


def test_reserved_and_duplicate_names_are_refused(monkeypatch, caplog):
    other = api.Plugin(
        name="other",
        commands={"notes": notes_group},
        build_options=(api.BuildOption("--notes-refresh"),),
        jinja_globals={"shout": shout, "range": shout},
        directives={
            "todo": api.Directive(todo),
            "pagebreak": api.Directive(todo),
            "Bad Name": api.Directive(todo),
        },
    )
    _install(monkeypatch, notes=NOTES, other=other)  # entry points load in name order
    with caplog.at_level(logging.WARNING, logger="md_doc.plugins"):
        reg = plugins.registry()
    assert reg.commands["notes"][0] == "notes"
    assert reg.build_options["notes_refresh"][0] == "notes"
    assert reg.jinja_globals["shout"][0] == "notes" and "range" not in reg.jinja_globals
    assert reg.directives["todo"][0] == "notes"
    assert "pagebreak" not in reg.directives and "Bad Name" not in reg.directives
    for text in ("command 'notes'", "Jinja's 'range'", "'pagebreak'", "already has it"):
        assert text in caplog.text


# ---------------------------------------------------------------------------
# CLI commands
# ---------------------------------------------------------------------------


def test_plugin_command_is_mounted_and_listed(monkeypatch):
    _install(monkeypatch, notes=NOTES)
    runner = CliRunner()
    result = runner.invoke(main, ["notes", "hello", "sam"])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "hello sam from notes"
    assert "notes" in runner.invoke(main, ["--help"]).output


def test_command_factory_is_loaded_only_when_used(monkeypatch):
    loaded = []

    def factory():
        loaded.append(1)
        return notes_group

    _install(monkeypatch, lazy=api.Plugin(name="lazy", commands={"notes": factory}))
    runner = CliRunner()
    assert runner.invoke(main, ["workspaces"]).exit_code == 0
    assert loaded == []
    assert runner.invoke(main, ["notes", "hello"]).output.strip() == "hello world from notes"
    assert loaded == [1]


def test_core_command_wins_over_a_plugin_command(monkeypatch):
    from md_doc.plugins import cli as plugin_cli

    warnings: list[str] = []
    monkeypatch.setattr(plugin_cli.logger, "warning", lambda msg, *a: warnings.append(msg % a))

    @click.command("build")
    def fake_build() -> None:
        click.echo("plugin build")

    def broken():
        raise ImportError("missing dependency")

    _install(
        monkeypatch,
        clash=api.Plugin(name="clash", commands={"build": fake_build, "broken": broken}),
    )
    runner = CliRunner()
    help_text = runner.invoke(main, ["--help"]).output
    result = runner.invoke(main, ["build", "--help"])
    failed = runner.invoke(main, ["broken"])
    assert "Build all Markdown documents" in result.output and "plugin build" not in help_text
    assert failed.exit_code != 0
    assert warnings == [
        "Plugin 'clash' cannot add the command 'build': md-doc has a command of that name",
        "Plugin 'clash': the 'broken' command failed to load: missing dependency",
    ]
    doctor = runner.invoke(main, ["doctor"], env={"MD_DOC_NO_COLOR": "1"})
    assert "command 'build' refused" in doctor.output


# ---------------------------------------------------------------------------
# Build options
# ---------------------------------------------------------------------------


def test_build_option_reaches_the_plugin_and_forces_a_rebuild(monkeypatch, tmp_path):
    _install(monkeypatch, notes=NOTES)
    doc = _doc(tmp_path, "---\noutputs: [docx]\n---\n# T\n\n{{ shout('x') }}\n")
    runner = CliRunner()
    help_text = runner.invoke(main, ["build", "--help"]).output
    assert "--notes-refresh" in help_text and "Regenerate notes." in help_text
    first = runner.invoke(main, ["build", str(doc), "--no-lint", "--notes-tone", "formal"])
    assert first.exit_code == 0, first.output
    assert CALLS == [("shout", "build", {"notes_refresh": False, "notes_tone": "formal"})]
    CALLS.clear()
    assert "up to date" in runner.invoke(main, ["build", str(doc), "--no-lint"]).output
    assert CALLS == []
    again = runner.invoke(main, ["build", str(doc), "--no-lint", "--notes-refresh"])
    assert again.exit_code == 0 and "up to date" not in again.output
    assert CALLS == [("shout", "build", {"notes_refresh": True, "notes_tone": None})]


def test_plugin_calls_are_reported_in_the_render_stage(monkeypatch, tmp_path):
    from md_doc import stages

    _install(monkeypatch, notes=NOTES)
    doc = _doc(
        tmp_path,
        "# T\n\n{{ shout('x') }}\n\n<!-- todo: one -->\n\n<!-- fail: boom -->\n",
    )
    with stages.run(doc="doc.md") as run, pytest.raises(api.DirectiveError):
        render(doc, repo_root=tmp_path)
    ends = [(e.stage, e.plugin, e.detail, e.status) for e in run.events if e.kind == "end"]
    assert ends == [
        ("render", "notes", "shout()", "ok"),
        ("render", "notes", "<!-- todo -->", "ok"),
        ("render", "notes", "<!-- fail -->", "failed"),
    ]
    rows = stages.summarize(e for e in run.events if e.kind == "end")
    # One row per plugin, like fences under ``diagrams``; the worst status wins.
    assert [(r.stage, r.plugin, r.count, r.status) for r in rows] == [
        ("render", "notes", 3, "failed")
    ]
    shown = CliRunner().invoke(main, ["build", str(doc), "--no-lint", "--stages"]).output
    assert "render [notes]" in shown


def test_build_option_reaches_parallel_workers(monkeypatch, tmp_path):
    seen = tmp_path / "seen.txt"

    def record(ctx: api.DocumentContext) -> str:
        with seen.open("a") as fh:
            fh.write(f"{ctx.mode} {ctx.option('notes_refresh')}\n")
        return ""

    # Workers are forked from this process, so they see the injected plugin.
    _install(
        monkeypatch,
        rec=api.Plugin(
            name="rec",
            build_options=(api.BuildOption("--notes-refresh"),),
            jinja_globals={"record": record},
        ),
    )
    for name in ("a.md", "b.md"):
        _doc(tmp_path, "---\noutputs: [docx]\n---\n{{ record() }}\n", name=name)
    result = CliRunner().invoke(
        main, ["build", str(tmp_path), "--no-lint", "-j", "2", "--notes-refresh"]
    )
    assert result.exit_code == 0, result.output
    assert seen.read_text().splitlines() == ["build True", "build True"]


def test_build_option_clashing_with_a_core_option_is_refused(monkeypatch):
    from md_doc.plugins import cli as plugin_cli

    warnings: list[str] = []
    # `md-doc build` sets up md_doc logging itself, so read the warning at the source.
    monkeypatch.setattr(plugin_cli.logger, "warning", lambda msg, *a: warnings.append(msg % a))
    _install(monkeypatch, bad=api.Plugin(name="bad", build_options=(api.BuildOption("--force"),)))
    result = CliRunner().invoke(main, ["build", "--help"])
    assert result.exit_code == 0
    assert result.output.count("--force") == 1
    assert warnings == ["Plugin 'bad' cannot add --force: md-doc build has that option"]


def test_export_takes_build_options_marked_for_export(monkeypatch, tmp_path):
    _install(monkeypatch, notes=NOTES)
    runner = CliRunner()
    help_text = runner.invoke(main, ["export", "--help"]).output
    assert "--notes-refresh" in help_text and "--notes-tone" not in help_text
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / ".git").mkdir()
    (vault / "n.md").write_text("---\nexport: true\nexport_format: docx\n---\n{{ shout('e') }}\n")
    result = runner.invoke(main, ["export", str(vault), "--notes-refresh"])
    assert result.exit_code == 0, result.output
    assert CALLS == [("shout", "build", {"notes_refresh": True})]


# ---------------------------------------------------------------------------
# Lint and doctor
# ---------------------------------------------------------------------------


def test_lint_knows_plugin_globals_and_checks_directive_syntax(monkeypatch, tmp_path):
    _install(monkeypatch, notes=NOTES)
    doc = _doc(
        tmp_path,
        "# T\n\n{{ shout('x') }}\n\n<!-- todo broken words -->\n\n"
        "<!-- todo owner={{ who }}: filled in by Jinja first -->\n",
        "who: ana\n",
    )
    messages = [issue.message for issue in lint_file(doc)]
    assert not any("shout" in m for m in messages)
    assert [m for m in messages if "todo" in m] == [
        "line 5: malformed todo directive; expected `<!-- todo: … -->` "
        "(options as key=value before the colon)"
    ]
    assert CALLS == []  # lint never runs plugin code


def test_lint_render_uses_lint_mode(monkeypatch, tmp_path):
    _install(monkeypatch, notes=NOTES)
    doc = _doc(tmp_path, "# T\n\n<!-- todo: check -->\n")
    result = CliRunner().invoke(main, ["lint", str(tmp_path), "--render"])
    assert result.exit_code == 0, result.output
    assert [mode for _w, mode, _o in CALLS] == ["lint"]
    assert doc.exists()


def test_doctor_prints_plugin_lines_and_sections(monkeypatch):
    def broken(report: api.DoctorReport) -> None:
        raise RuntimeError("no settings")

    _install(monkeypatch, notes=NOTES, zz=api.Plugin(name="zz", doctor=broken))
    result = CliRunner().invoke(main, ["doctor"], env={"MD_DOC_NO_COLOR": "1"})
    out = result.output
    assert "notes  v1.0 — md-doc notes; --notes-refresh, --notes-tone; shout(); " in out
    assert "<!-- fail: -->, <!-- todo: -->" in out
    assert "✓ notes engine ready" in out
    assert "doctor check failed: RuntimeError: no settings" in out
    section = out.index("Notes service (optional)")
    assert out.index("! NOTES_KEY not set") > section > out.index("zz")
    assert result.exit_code == 0 or "Some required checks failed" in out


# ---------------------------------------------------------------------------
# Python API helpers plugins call (md_doc.api.build_document, extract_markdown)
# ---------------------------------------------------------------------------


def test_api_build_document_builds_in_build_mode_with_options(monkeypatch, tmp_path):
    _install(monkeypatch, notes=NOTES)
    doc = _doc(tmp_path, "# T\n\n{{ shout('hi') }}\n", meta="outputs: [docx]\n")
    result = api.build_document(doc, repo_root=tmp_path, options={"notes_refresh": True})
    assert result["errored"] is False
    assert any(level == "wrote" for level, _text in result["events"])
    assert (tmp_path / "doc.docx").is_file()
    assert CALLS == [("shout", "build", {"notes_refresh": True})]
    # force=True: an up-to-date document is built again
    assert api.build_document(doc, fmt="docx")["errored"] is False
    assert len(CALLS) == 2


def test_api_build_document_reports_errors(monkeypatch, tmp_path):
    _install(monkeypatch, notes=NOTES)
    doc = _doc(tmp_path, "# T\n\n<!-- fail: x -->\n", meta="outputs: [docx]\n")
    result = api.build_document(doc, repo_root=tmp_path)
    assert result["errored"] is True
    assert any("model unreachable" in text for level, text in result["events"])


def test_api_extract_markdown(tmp_path):
    from docx import Document

    path = tmp_path / "in.docx"
    word = Document()
    word.add_heading("Quarterly", level=1)
    word.add_paragraph("Revenue rose.")
    word.save(str(path))
    text = api.extract_markdown(path)
    assert "Quarterly" in text and "Revenue rose." in text
