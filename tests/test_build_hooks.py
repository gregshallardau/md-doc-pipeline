"""Build hooks (md_doc.hooks): build_hooks config, plugin hooks, command hooks and trust."""

from __future__ import annotations

import importlib.metadata
import json
import logging
import sys
import types
import zipfile
from importlib.metadata import EntryPoint
from pathlib import Path

import pytest
from click.testing import CliRunner

from md_doc import api, hooks, plugins, stages
from md_doc.cli import _build_document, main
from md_doc.config import load_config
from md_doc.config_schema import validate_config

GROUP = plugins.ENTRY_POINT_GROUP
SEEN: list[api.HookContext] = []


@pytest.fixture(autouse=True)
def _fresh(monkeypatch, tmp_path_factory):
    monkeypatch.setattr(logging.getLogger("md_doc"), "propagate", True)
    # No user trust file unless a test writes one.
    settings = tmp_path_factory.mktemp("user") / "hooks.yml"
    monkeypatch.setenv(hooks.SETTINGS_ENV, str(settings))
    plugins.reset()
    SEEN.clear()
    yield
    plugins.reset()


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    (tmp_path / ".git").mkdir()
    return tmp_path


def _install(monkeypatch, **objects) -> None:
    """Make each ``name=object`` an entry point in the md_doc.plugins group (and only those)."""
    module = types.ModuleType("fake_md_doc_hook_plugins")
    eps = []
    for name, obj in objects.items():
        setattr(module, name, obj)
        eps.append(EntryPoint(name=name, value=f"fake_md_doc_hook_plugins:{name}", group=GROUP))
    monkeypatch.setitem(sys.modules, "fake_md_doc_hook_plugins", module)
    real = importlib.metadata.entry_points

    def entry_points(*, group=None, **kw):
        if group != GROUP:
            return real(group=group, **kw)
        return [ep for ep in eps if ep.group == group]

    monkeypatch.setattr("importlib.metadata.entry_points", entry_points)
    plugins.reset()


def record(ctx: api.HookContext) -> None:
    SEEN.append(ctx)


def stamp(ctx: api.HookContext) -> None:
    SEEN.append(ctx)
    ctx.set_config("version", "9.9")
    assert ctx.source is not None
    ctx.set_source(ctx.source.replace("Some", "Stamped"))
    ctx.state["stamped"] = True


def shout_html(ctx: api.HookContext) -> None:
    SEEN.append(ctx)
    assert ctx.html is not None
    ctx.set_html(ctx.html.replace("</body>", "<p>ADDED BY HOOK</p></body>"))


def change_config_late(ctx: api.HookContext) -> None:
    ctx.set_config("title", "late")


def boom(ctx: api.HookContext) -> None:
    raise RuntimeError("boom")


def _plugin(name: str = "tools", **extra) -> api.Plugin:
    build_hooks = {
        "record": record,
        "stamp": api.BuildHook(run=stamp, events=frozenset({"pre_build", "before_render"})),
        "shout-html": shout_html,
        "late": change_config_late,
        "boom": boom,
    }
    build_hooks.update(extra)
    return api.Plugin(name=name, build_hooks=build_hooks)


def _doc(repo: Path, hooks_yaml: str, name: str = "doc.md", extra: str = "") -> Path:
    doc = repo / name
    doc.parent.mkdir(parents=True, exist_ok=True)
    doc.write_text(
        f"---\ntitle: Test\n{extra}build_hooks:\n{hooks_yaml}---\n\n# Test\n\n"
        "Some text, version {{ version }}.\n",
        encoding="utf-8",
    )
    return doc


def _build(repo: Path, doc: Path, fmt: str = "docx", **kw) -> dict:
    kw.setdefault("force", True)
    return _build_document(
        doc,
        root=repo,
        cascade_root=repo,
        output=None,
        theme=None,
        fmt=fmt,
        strict=False,
        verbose=False,
        **kw,
    )


def _docx_text(path: Path) -> str:
    with zipfile.ZipFile(path) as zf:
        return zf.read("word/document.xml").decode()


def _hook_rows(result: dict) -> list[stages.StageSummary]:
    return [r for r in stages.summarize(result["stages"]) if r.stage.startswith("hook:")]


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------


def test_events_cover_every_hookable_stage_in_order() -> None:
    assert hooks.EVENTS[0] == "pre_build" and hooks.EVENTS[-1] == "post_build"
    assert "before_render" in hooks.EVENTS and "after_write" in hooks.EVENTS
    assert not any(e.endswith(("_config", "_lint")) for e in hooks.EVENTS)
    assert api.HOOK_EVENTS == hooks.EVENTS


@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("nope", "must be a mapping of event name"),
        ({"before_lunch": {"x": True}}, "unknown event 'before_lunch'"),
        ({"before_lint": {"x": True}}, "lint runs once per build"),
        ({"after_config": {"x": True}}, "hooks are read from the config"),
        ({"pre_build": ["x"]}, "must be a mapping of hook name"),
        ({"pre_build": {"x": "echo hi"}}, "must be true (the plugin hook"),
        ({"pre_build": {"x": {"run": "a", "hook": "b"}}}, "exactly one of"),
        ({"pre_build": {"x": {}}}, "exactly one of"),
        ({"pre_build": {"x": {"run": ""}}}, "must be a command line"),
        ({"pre_build": {"x": {"run": "a", "timeout": 0}}}, "number of seconds above 0"),
        ({"pre_build": {"x": {"run": "a", "required": "maybe"}}}, "must be true or false"),
        ({"pre_build": {"x": {"run": "a", "colour": "red"}}}, "unknown option 'colour'"),
        ({"pre_build": {"x": {"hook": "a", "shell": True}}}, "command hooks ('run') only"),
        ({"pre_build": {"x": {"run": ["a", "b"], "shell": True}}}, "one command line"),
    ],
)
def test_invalid_build_hooks_are_reported(value, message: str) -> None:
    problems = hooks.config_problems(value)
    assert problems and any(message in p for p in problems), problems
    assert any(message in m for sev, m in validate_config({"build_hooks": value}) if sev == "error")


def test_valid_build_hooks_pass(monkeypatch) -> None:
    _install(monkeypatch, tools=_plugin())
    value = {
        "pre_build": {"stamp": True, "off": False},
        "after_write": {"copy": {"run": ["cp", "a", "b"], "required": True, "timeout": 5}},
        "post_build": {"note": {"run": "echo $MD_DOC_OUTPUTS", "shell": True}},
    }
    assert hooks.config_problems(value) == []
    assert validate_config({"build_hooks": value}) == []


def test_unknown_or_misplaced_plugin_hooks_are_errors(monkeypatch) -> None:
    _install(monkeypatch, tools=_plugin())
    problems = hooks.plugin_problems({"pre_build": {"spell": True}})
    assert "no plugin provides the build hook 'spell'" in problems[0]
    assert "plugin hooks: boom, late, record, shout-html, stamp" in problems[0]
    problems = hooks.plugin_problems({"after_write": {"stamp": True}})
    assert "runs only at before_render, pre_build" in problems[0]


@pytest.mark.parametrize("key", sorted(hooks.USER_ONLY_KEYS))
def test_trust_in_project_config_is_an_error(repo: Path, key: str) -> None:
    issues = validate_config({key: True})
    assert issues and issues[0][0] == "error" and "user-level setting" in issues[0][1]
    doc = _doc(repo, "  post_build:\n    x: {run: 'true'}\n", extra=f"{key}: true\n")
    result = _build(repo, doc)
    assert result["errored"]
    assert "user-level setting" in result["events"][-1][1]


def test_cascade_merges_per_event_and_name_and_false_turns_off(repo: Path) -> None:
    (repo / "_meta.yml").write_text(
        "build_hooks:\n  pre_build:\n    a: {run: 'echo a'}\n    b: {run: 'echo b'}\n"
        "  post_build:\n    done: {run: 'echo done'}\n"
    )
    (repo / "sub").mkdir()
    (repo / "sub" / "_meta.yml").write_text(
        "build_hooks:\n  pre_build:\n    a: false\n    c: {run: 'echo c'}\n"
    )
    doc = repo / "sub" / "doc.md"
    doc.write_text("# Doc\n")
    value = load_config(doc, repo_root=repo)["build_hooks"]
    assert list(value["pre_build"]) == ["a", "b", "c"]  # a keeps its place, switched off
    assert value["pre_build"]["a"] is False
    assert "done" in value["post_build"]  # another event is not replaced
    runner = hooks.HookRunner.from_config({"build_hooks": value}, doc_path=doc, repo_root=repo)
    assert runner is not None
    assert [e.name for e in runner.entries["pre_build"]] == ["b", "c"]


def test_null_drops_inherited_hooks(repo: Path) -> None:
    (repo / "_meta.yml").write_text("build_hooks:\n  pre_build:\n    a: {run: 'echo a'}\n")
    doc = repo / "doc.md"
    doc.write_text("---\nbuild_hooks: null\n---\n# Doc\n")
    assert load_config(doc, repo_root=repo)["build_hooks"] is None


# ---------------------------------------------------------------------------
# Plugin hooks
# ---------------------------------------------------------------------------


def test_plugin_hooks_run_only_when_config_names_them(repo: Path, monkeypatch) -> None:
    _install(monkeypatch, tools=_plugin())
    doc = repo / "doc.md"
    doc.write_text("# Doc\n\nText.\n")
    result = _build(repo, doc)
    assert not result["errored"] and SEEN == []
    assert _hook_rows(result) == []


def test_every_event_runs_in_pipeline_order(repo: Path, monkeypatch) -> None:
    _install(monkeypatch, tools=_plugin())
    yaml = "".join(f"  {event}:\n    record: true\n" for event in hooks.EVENTS)
    doc = _doc(repo, yaml)
    result = _build(repo, doc, fmt="docx")
    assert not result["errored"], result["events"]
    seen = [ctx.event for ctx in SEEN]
    expected = [e for e in hooks.EVENTS if "diagrams" not in e]  # no fences in the document
    assert seen == expected
    # Document-wide events have no format; format events say which.
    assert {ctx.fmt for ctx in SEEN if ctx.event in ("pre_build", "post_build")} == {None}
    assert {ctx.fmt for ctx in SEEN if ctx.event == "after_layout"} == {"docx"}
    assert all(ctx.mode == "build" and ctx.allow_side_effects for ctx in SEEN)
    # Outputs: after_write gets its file, post_build all files, others none.
    out = repo / "doc.docx"
    by_event = {ctx.event: ctx for ctx in SEEN}
    assert by_event["after_write"].outputs == (out,)
    assert by_event["post_build"].outputs == (out,)
    assert by_event["after_layout"].outputs == ()
    assert by_event["after_render"].markdown and "Some text" in by_event["after_render"].markdown
    # Each hook is a hook:<event> stage under the plugin's name.
    rows = _hook_rows(result)
    assert {r.plugin for r in rows} == {"tools"}
    assert {(r.fmt, r.stage) for r in rows} >= {
        (None, "hook:pre_build"),
        ("docx", "hook:after_write"),
    }
    # The diagrams hooks did not run: reported as skipped.
    skipped = {r.stage for r in rows if r.status == "skipped"}
    assert skipped == {"hook:before_diagrams", "hook:after_diagrams"}


def test_pdf_runs_layout_finish_and_write_hooks(repo: Path, monkeypatch) -> None:
    _install(monkeypatch, tools=_plugin())
    yaml = "".join(
        f"  {event}:\n    record: true\n"
        for event in ("after_html", "before_layout", "after_finish", "after_write")
    )
    doc = _doc(repo, yaml)
    result = _build(repo, doc, fmt="pdf")
    assert not result["errored"], result["events"]
    assert [ctx.event for ctx in SEEN] == [
        "after_html",
        "before_layout",
        "after_finish",
        "after_write",
    ]
    assert "<html" in (SEEN[0].html or "")
    assert SEEN[-1].outputs == (repo / "doc.pdf",)


def test_pre_build_changes_config_and_source(repo: Path, monkeypatch) -> None:
    _install(monkeypatch, tools=_plugin())
    doc = _doc(
        repo,
        "  pre_build:\n    stamp: true\n  post_build:\n    record: true\n",
        extra="version: '1.0'\n",
    )
    original = doc.read_text()
    result = _build(repo, doc)
    assert not result["errored"], result["events"]
    text = _docx_text(repo / "doc.docx")
    assert "Stamped text, version 9.9." in text
    assert doc.read_text() == original  # the file on disk is untouched
    post = SEEN[-1]
    assert post.event == "post_build" and post.config["version"] == "9.9"
    assert post.state == {"stamped": True}  # shared by the plugin's hooks


def test_hook_config_change_does_not_make_the_document_stale(repo: Path, monkeypatch) -> None:
    _install(monkeypatch, tools=_plugin())
    doc = _doc(repo, "  pre_build:\n    stamp: true\n")
    assert _build(repo, doc)["built"] == 1
    SEEN.clear()
    again = _build(repo, doc, force=False)
    assert again["built"] == 0 and again["skipped"] == 1
    assert SEEN == []  # up-to-date documents run no hooks
    assert _hook_rows(again) == []


def test_after_html_changes_word_html(repo: Path, monkeypatch) -> None:
    _install(monkeypatch, tools=_plugin())

    def add_para(ctx: api.HookContext) -> None:
        ctx.set_html((ctx.html or "") + "<p>ADDED BY HOOK</p>")

    _install(monkeypatch, tools=_plugin(add=add_para))
    doc = _doc(repo, "  after_html:\n    add: true\n")
    result = _build(repo, doc, fmt="docx")
    assert not result["errored"], result["events"]
    assert "ADDED BY HOOK" in _docx_text(repo / "doc.docx")


def test_after_html_changes_the_pdf_page(repo: Path, monkeypatch) -> None:
    _install(monkeypatch, tools=_plugin())
    seen_pages: list[str] = []

    def keep(ctx: api.HookContext) -> None:
        seen_pages.append(ctx.html or "")

    _install(monkeypatch, tools=_plugin(keep=keep))
    doc = _doc(repo, "  after_html:\n    shout-html: true\n    keep: true\n")
    result = _build(repo, doc, fmt="pdf")
    assert not result["errored"], result["events"]
    assert "ADDED BY HOOK" in seen_pages[0]  # the next hook sees the change


def test_slides_html_is_observe_only(repo: Path, monkeypatch) -> None:
    _install(monkeypatch, tools=_plugin())
    doc = _doc(repo, "  after_html:\n    shout-html: true\n")
    result = _build(repo, doc, fmt="pptx")
    assert not result["errored"], result["events"]
    warnings = [text for level, text in result["events"] if level == "warn"]
    assert any("cannot change the html" in w for w in warnings), warnings


def test_observing_hooks_cannot_change_config(repo: Path, monkeypatch) -> None:
    _install(monkeypatch, tools=_plugin())
    doc = _doc(repo, "  after_render:\n    late: true\n")
    result = _build(repo, doc)
    assert not result["errored"]  # an after hook failing is a warning
    (warning,) = [text for level, text in result["events"] if level == "warn"]
    assert "after_render hook 'late' failed" in warning
    assert "cannot change the config (it may change: nothing)" in warning
    (row,) = _hook_rows(result)
    assert row.status == "warning"


def test_required_after_hook_failure_fails_the_document(repo: Path, monkeypatch) -> None:
    _install(monkeypatch, tools=_plugin())
    doc = _doc(repo, "  after_write:\n    boom: {hook: boom, required: true}\n")
    result = _build(repo, doc)
    assert result["errored"]
    assert "after_write hook 'boom' failed: RuntimeError: boom" in result["events"][-1][1]
    # No up-to-date record: the next build runs the hook again.
    assert not (repo / ".doc.docx.md-doc-state").exists()


@pytest.mark.parametrize("event", ["pre_build", "before_render", "before_layout"])
def test_before_hook_failure_fails_the_document(repo: Path, monkeypatch, event: str) -> None:
    _install(monkeypatch, tools=_plugin())
    doc = _doc(repo, f"  {event}:\n    boom: true\n  post_build:\n    record: true\n")
    result = _build(repo, doc)
    assert result["errored"]
    assert any(f"{event} hook 'boom' failed" in text for _l, text in result["events"])
    assert not (repo / "doc.docx").exists() or event == "before_layout"
    assert SEEN == []  # post_build does not run for a failed document
    failed = [r for r in _hook_rows(result) if r.status == "failed"]
    assert [r.stage for r in failed] == [f"hook:{event}"]


def test_plugin_hooks_run_in_load_order_then_commands(repo: Path, monkeypatch) -> None:
    order: list[str] = []
    first = api.Plugin(name="alpha", build_hooks={"a": lambda ctx: order.append("alpha")})
    second = api.Plugin(name="beta", build_hooks={"b": lambda ctx: order.append("beta")})
    _install(monkeypatch, alpha=first, beta=second)
    log = repo / "log.txt"
    command = [sys.executable, "-c", f"open({str(log)!r}, 'a').write('cmd')"]
    (repo / "_meta.yml").write_text(
        "build_hooks:\n  pre_build:\n    cmd: {run: " + json.dumps(command) + "}\n    b: true\n"
    )
    doc = repo / "doc.md"
    doc.write_text("---\nbuild_hooks:\n  pre_build:\n    a: true\n---\n# Doc\n")
    runner = hooks.HookRunner.from_config(
        load_config(doc, repo_root=repo), doc_path=doc, repo_root=repo
    )
    assert runner is not None
    # Cascade order is cmd, b, a; plugin hooks go first, in load order (alpha, beta).
    assert [e.name for e in runner.entries["pre_build"]] == ["a", "b", "cmd"]
    result = _build(repo, doc, allow_command_hooks=True)
    assert not result["errored"], result["events"]
    assert order == ["alpha", "beta"] and log.read_text() == "cmd"


def test_plugin_hooks_run_in_previews_and_see_the_mode(repo: Path, monkeypatch) -> None:
    _install(monkeypatch, tools=_plugin())
    doc = _doc(repo, "  pre_build:\n    record: true\n")
    result = _build(repo, doc, render_mode="preview")
    assert not result["errored"]
    assert SEEN[0].mode == "preview" and not SEEN[0].allow_side_effects


def test_skipped_and_missing_stages_report_their_hooks_skipped(repo: Path, monkeypatch) -> None:
    _install(monkeypatch, tools=_plugin())
    doc = _doc(repo, "  before_finish:\n    record: true\n")
    result = _build(repo, doc, fmt="pptx")
    assert not result["errored"] and SEEN == []
    (row,) = _hook_rows(result)
    assert (row.stage, row.status) == ("hook:before_finish", "skipped")
    (event,) = [e for e in result["stages"] if e["stage"] == "hook:before_finish"]
    assert event["detail"] == "pptx has no finish stage"


def test_a_skipped_diagrams_stage_skips_its_hooks(repo: Path, monkeypatch) -> None:
    calls: list[str] = []
    fence = api.Plugin(
        name="boxes",
        fences={"boxes": lambda source, ctx: None},
        build_hooks={"record": lambda ctx: calls.append(ctx.event)},
    )
    _install(monkeypatch, boxes=fence)
    doc = repo / "doc.md"
    doc.write_text(
        "---\nbuild_hooks:\n  before_diagrams:\n    record: true\n---\n"
        "# Doc\n\n```boxes\nA\n```\n"
    )
    ran = _build(repo, doc)
    assert calls == ["before_diagrams"]
    calls.clear()
    result = _build(repo, doc, skip=frozenset({"diagrams"}))
    assert not ran["errored"] and not result["errored"] and calls == []
    (event,) = [e for e in result["stages"] if e["stage"] == "hook:before_diagrams"]
    assert (event["status"], event["detail"]) == ("skipped", "stage skipped")


# ---------------------------------------------------------------------------
# Command hooks
# ---------------------------------------------------------------------------


def _env_dump(target: Path) -> str:
    script = (
        "import json, os; "
        f"json.dump({{k: v for k, v in os.environ.items() if k.startswith('MD_DOC_')}}, "
        f"open({str(target)!r}, 'w'))"
    )
    return json.dumps([sys.executable, "-c", script])


def test_command_hooks_are_skipped_in_an_untrusted_workspace(repo: Path) -> None:
    dump = repo / "env.json"
    doc = _doc(repo, f"  after_write:\n    dump: {{run: {_env_dump(dump)}}}\n")
    result = _build(repo, doc)
    assert not result["errored"] and not dump.exists()
    (warning,) = [text for level, text in result["events"] if level == "warn"]
    assert "command hooks skipped (first: after_write 'dump')" in warning
    assert "--allow-command-hooks" in warning
    (row,) = _hook_rows(result)
    assert (row.plugin, row.status) == ("command", "skipped")


def test_allow_command_hooks_runs_them_with_md_doc_variables(repo: Path) -> None:
    dump = repo / "env.json"
    doc = _doc(repo, f"  after_write:\n    dump: {{run: {_env_dump(dump)}}}\n")
    result = _build(repo, doc, allow_command_hooks=True)
    assert not result["errored"], result["events"]
    env = json.loads(dump.read_text())
    assert env["MD_DOC_HOOK"] == "dump"
    assert env["MD_DOC_EVENT"] == "after_write" and env["MD_DOC_STAGE"] == "write"
    assert env["MD_DOC_FORMAT"] == "docx" and env["MD_DOC_MODE"] == "build"
    assert env["MD_DOC_DOCUMENT"] == str(doc) and env["MD_DOC_ROOT"] == str(repo)
    assert env["MD_DOC_OUTPUT"] == str(repo / "doc.docx") == env["MD_DOC_OUTPUTS"]
    assert env["MD_DOC_TITLE"] == "Test"
    (row,) = _hook_rows(result)
    assert (row.plugin, row.status) == ("command", "ok")


def test_user_trusted_workspace_runs_command_hooks(repo: Path, monkeypatch, tmp_path) -> None:
    settings = tmp_path.parent / f"{tmp_path.name}-hooks.yml"
    settings.write_text(f"trusted_workspaces:\n  - {repo}\n")
    monkeypatch.setenv(hooks.SETTINGS_ENV, str(settings))
    dump = repo / "env.json"
    doc = _doc(repo, f"  pre_build:\n    dump: {{run: {_env_dump(dump)}}}\n")
    result = _build(repo, doc)
    assert not result["errored"], result["events"]
    assert json.loads(dump.read_text())["MD_DOC_EVENT"] == "pre_build"
    assert hooks.is_trusted(doc) and not hooks.is_trusted(tmp_path.parent)


def test_command_hooks_never_run_outside_a_build(repo: Path) -> None:
    dump = repo / "env.json"
    doc = _doc(repo, f"  pre_build:\n    dump: {{run: {_env_dump(dump)}}}\n")
    result = _build(repo, doc, render_mode="preview", allow_command_hooks=True)
    assert not result["errored"] and not dump.exists()
    assert [level for level, _t in result["events"]] == ["wrote"]  # no warning
    (event,) = [e for e in result["stages"] if e["stage"] == "hook:pre_build"]
    assert event["status"] == "skipped" and "not run in preview" in event["detail"]


def test_command_working_directory_and_shell(repo: Path) -> None:
    (repo / "sub").mkdir()
    doc = _doc(
        repo,
        "  post_build:\n    where: {run: 'pwd > where.txt && echo $MD_DOC_EVENT >> where.txt', "
        "shell: true}\n",
        name="sub/doc.md",
    )
    result = _build(repo, doc, allow_command_hooks=True)
    assert not result["errored"], result["events"]
    lines = (repo / "sub" / "where.txt").read_text().split()
    assert Path(lines[0]).resolve() == (repo / "sub").resolve() and lines[1] == "post_build"


def test_without_shell_the_command_is_split_not_interpreted(repo: Path) -> None:
    doc = _doc(repo, "  post_build:\n    echo: {run: 'echo $HOME > out.txt'}\n")
    result = _build(repo, doc, allow_command_hooks=True)
    assert not result["errored"], result["events"]
    assert not (repo / "out.txt").exists()  # '>' was an argument to echo


@pytest.mark.parametrize(
    ("spec", "error"),
    [
        (
            "{run: " + json.dumps([sys.executable, "-c", "import sys; sys.exit(3)"]) + "}",
            "exit status 3",
        ),
        (
            "{run: "
            + json.dumps(
                [sys.executable, "-c", "import sys; print('bad', file=sys.stderr); sys.exit(1)"]
            )
            + "}",
            "exit status 1; bad",
        ),
        (
            "{run: "
            + json.dumps([sys.executable, "-c", "import time; time.sleep(10)"])
            + ", timeout: 0.3}",
            "timed out after 0.3s",
        ),
        ("{run: no-such-command-md-doc}", "FileNotFoundError"),
    ],
)
def test_command_failures(repo: Path, spec: str, error: str) -> None:
    before = _doc(repo, f"  before_render:\n    c: {spec}\n", name="before.md")
    result = _build(repo, before, allow_command_hooks=True)
    assert result["errored"]
    assert any(f"before_render hook 'c' failed: {error}" in t for _l, t in result["events"])

    after = _doc(repo, f"  after_write:\n    c: {spec}\n", name="after.md")
    result = _build(repo, after, allow_command_hooks=True)
    assert not result["errored"]
    assert any(level == "warn" and error in text for level, text in result["events"])


def test_default_timeout_is_sixty_seconds() -> None:
    (entry,) = hooks._parse({"pre_build": {"x": {"run": "true"}}})[0]["pre_build"]
    assert entry.timeout == hooks.DEFAULT_TIMEOUT == 60.0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def test_cli_allow_command_hooks_in_parallel_workers(repo: Path) -> None:
    for name in ("a", "b"):
        script = json.dumps(
            [
                sys.executable,
                "-c",
                f"open('{name}.ran', 'w').write(__import__('os').getpid().__str__())",
            ]
        )
        _doc(repo, f"  post_build:\n    mark: {{run: {script}}}\n", name=f"{name}.md")
    runner = CliRunner()
    result = runner.invoke(
        main,
        ["build", str(repo), "-f", "docx", "--no-lint", "-j", "2", "--stages"],
    )
    assert result.exit_code == 0, result.output
    assert not (repo / "a.ran").exists()
    assert "command hooks skipped (first: post_build 'mark')" in result.output
    assert "hook:post_build [command]" in result.output
    result = runner.invoke(
        main,
        [
            "build",
            str(repo),
            "-f",
            "docx",
            "--no-lint",
            "-j",
            "2",
            "--force",
            "--allow-command-hooks",
        ],
    )
    assert result.exit_code == 0, result.output
    assert (repo / "a.ran").exists() and (repo / "b.ran").exists()


def test_lint_reports_hook_problems(repo: Path, monkeypatch) -> None:
    _install(monkeypatch, tools=_plugin())
    doc = _doc(repo, "  pre_build:\n    spell: true\n", extra="trusted_workspaces: [.]\n")
    result = CliRunner().invoke(main, ["lint", str(doc)])
    assert result.exit_code != 0
    assert "no plugin provides the build hook 'spell'" in result.output
    assert "'trusted_workspaces' is a user-level setting" in result.output


def test_doctor_lists_plugin_hooks(monkeypatch) -> None:
    _install(monkeypatch, tools=_plugin())
    result = CliRunner().invoke(main, ["doctor"])
    assert "hook record" in result.output and "hook stamp" in result.output


def test_hook_state_is_shared_with_the_plugins_jinja_functions(repo: Path, monkeypatch) -> None:
    def remember(ctx: api.HookContext) -> None:
        ctx.state["from_hook"] = "hello"

    def said(ctx: api.DocumentContext) -> str:
        return str(ctx.state.get("from_hook", "nothing"))

    _install(
        monkeypatch,
        tools=api.Plugin(
            name="tools", build_hooks={"remember": remember}, jinja_globals={"said": said}
        ),
    )
    doc = repo / "doc.md"
    doc.write_text(
        "---\nbuild_hooks:\n  pre_build:\n    remember: true\n---\n# Doc\n\n{{ said() }}\n"
    )
    result = _build(repo, doc)
    assert not result["errored"], result["events"]
    assert "hello" in _docx_text(repo / "doc.docx")


def test_diagram_hooks_run_inside_html(repo: Path, monkeypatch) -> None:
    calls: list[str] = []
    fence = api.Plugin(
        name="boxes",
        fences={"boxes": lambda source, ctx: None},
        build_hooks={"record": lambda ctx: calls.append(ctx.event)},
    )
    _install(monkeypatch, boxes=fence)
    events = ("before_html", "before_diagrams", "after_diagrams", "after_html", "before_layout")
    yaml = "".join(f"  {event}:\n    record: true\n" for event in events)
    doc = repo / "doc.md"
    doc.write_text(f"---\nbuild_hooks:\n{yaml}---\n# Doc\n\n```boxes\nA\n```\n\n```boxes\nB\n```\n")
    result = _build(repo, doc, fmt="pdf")
    assert not result["errored"], result["events"]
    assert calls == list(events)  # once each, though diagrams and html open twice


def test_stage_view_puts_hooks_beside_their_stage(repo: Path, monkeypatch) -> None:
    _install(monkeypatch, tools=_plugin())
    yaml = "".join(
        f"  {event}:\n    record: true\n"
        for event in ("post_build", "after_write", "before_review", "after_render", "pre_build")
    )
    result = _build(repo, _doc(repo, yaml))
    labels = [(r.fmt, r.stage) for r in stages.summarize(result["stages"])]
    assert labels.index((None, "config")) < labels.index((None, "hook:pre_build"))
    assert labels.index((None, "hook:pre_build")) < labels.index((None, "render"))
    assert labels.index((None, "render")) < labels.index((None, "hook:after_render"))
    assert labels.index(("docx", "hook:before_review")) < labels.index(("docx", "review"))
    assert labels.index(("docx", "write")) < labels.index(("docx", "hook:after_write"))
    assert labels[-1] == (None, "hook:post_build")
