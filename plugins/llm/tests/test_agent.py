"""The authoring agent: sandboxed tools, the loop, CLI delegation and the `md-doc ai` commands."""

from __future__ import annotations

import subprocess
import sys

import json
import os
import stat

import pytest
from click.testing import CliRunner

from md_doc_llm.cli import ai

from md_doc_llm.agent import (
    AgentError,
    AgentOptions,
    ToolBox,
    cli_agent_command,
    run_tool_loop,
)
from md_doc_llm.providers import Reply
from md_doc_llm.settings import resolve_settings

from llm_helpers import ScriptedProvider, call, openai_text


@pytest.fixture()
def project(llm_repo):
    (llm_repo / "_meta.yml").write_text(
        "author: Acme\nlang: en\nbrief: 'Acme brief: UK English.'\n"
    )
    acme = llm_repo / "acme"
    acme.mkdir()
    (acme / "notes.txt").write_text("Revenue up 12%.\n")
    (llm_repo / "other").mkdir()
    (llm_repo / "other" / "x.md").write_text("# X\n")
    return llm_repo


def _box(llm_repo, write="acme", **kw):
    return ToolBox(AgentOptions(read_root=llm_repo, write_root=llm_repo / write, yes=True, **kw))


class TestSandbox:
    def test_reads_anywhere_in_project(self, project):
        box = _box(project)
        assert "Revenue" in box.call("read_file", {"path": "acme/notes.txt"})
        assert box.call("read_file", {"path": "other/x.md"}) == "# X\n"
        assert "acme/notes.txt" in box.call("list_files", {"path": "."})

    @pytest.mark.parametrize(
        "path", ["../outside.md", "/etc/passwd", ".git/config", ".env", "acme/.env.local"]
    )
    def test_refuses_escapes(self, project, path):
        assert box_err(_box(project).call("read_file", {"path": path}))

    def test_writes_only_in_target_and_text_files(self, project):
        box = _box(project)
        assert box_err(box.call("write_file", {"path": "other/y.md", "content": "x"}))
        assert box_err(box.call("write_file", {"path": "acme/run.sh", "content": "x"}))
        assert box_err(box.call("write_file", {"path": "acme/.hidden/a.md", "content": "x"}))
        assert "written" in box.call("write_file", {"path": "acme/a.md", "content": "# A\n"})
        assert (project / "acme/a.md").read_text() == "# A\n"

    def test_edit_file_needs_unique_match(self, project):
        box = _box(project)
        (project / "acme/a.md").write_text("one two two\n")
        assert "2 times" in box.call(
            "edit_file", {"path": "acme/a.md", "old_text": "two", "new_text": "x"}
        )
        box.call("edit_file", {"path": "acme/a.md", "old_text": "one", "new_text": "1"})
        assert (project / "acme/a.md").read_text() == "1 two two\n"

    def test_dry_run_and_decline(self, project):
        shown: list[str] = []
        box = _box(project, dry_run=True, echo=shown.append)
        result = box.call("write_file", {"path": "acme/a.md", "content": "# A\n"})
        assert "dry run" in result and not (project / "acme/a.md").exists()
        assert "+# A" in shown[0]
        box = ToolBox(
            AgentOptions(project, project / "acme", echo=lambda _t: None, confirm=lambda _q: "n")
        )
        assert "declined" in box.call("write_file", {"path": "acme/a.md", "content": "x"})
        assert not (project / "acme/a.md").exists()

    def test_confirm_all(self, project):
        answers = iter(["a"])
        opts = AgentOptions(
            project, project / "acme", echo=lambda _t: None, confirm=lambda _q: next(answers)
        )
        box = ToolBox(opts)
        box.call("write_file", {"path": "acme/a.md", "content": "1"})
        box.call("write_file", {"path": "acme/b.md", "content": "2"})  # no second prompt
        assert len(opts.written) == 2

    def test_read_only_has_no_write_tools(self, project):
        box = _box(project, read_only=True)
        names = {t.name for t in box.tools()}
        assert {"write_file", "edit_file", "build"}.isdisjoint(names)
        assert "unknown tool" in box.call("write_file", {"path": "acme/a.md", "content": "x"})

    def test_info_tools(self, project):
        box = _box(project)
        assert "Acme brief" in box.call("brief", {"path": "acme"})
        (project / "other" / "_meta.yml").write_text("brief: null\n")
        assert box.call("brief", {"path": "other/x.md"}) == "(no brief)"
        assert box.call("fields", {"path": "acme"}) == "(no merge fields)"
        (project / "_merge_fields.yml").write_text("client: The client\n")
        assert json.loads(box.call("fields", {"path": "acme"})) == {"client": "The client"}
        assert json.loads(box.call("config", {"path": "acme"}))["author"] == "Acme"
        assert "Slides" in box.call("handbook", {"section": "slides"})
        assert box_err(box.call("handbook", {"section": "nope"}))
        assert box.call("lint", {"path": "other/x.md"}) == "clean: no issues"

    def test_build_tool(self, project):
        box = _box(project)
        (project / "acme/d.md").write_text("---\noutputs: [docx]\n---\n# D\n\nHello.\n")
        result = box.call("build", {"path": "acme/d.md"})
        assert result.startswith("build ok") and (project / "acme/d.docx").exists()


def box_err(result: str) -> bool:
    return result.startswith("error:")


class TestLoop:
    def test_runs_tools_until_answer(self, project):
        provider = ScriptedProvider(
            [
                call("read_file", path="acme/notes.txt"),
                call("write_file", path="acme/report.md", content="# Report\n\nRevenue up 12%.\n"),
                call("lint", path="acme/report.md"),
                "Wrote acme/report.md; lint is clean.",
            ]
        )
        text, messages = run_tool_loop(
            provider, "sys", "draft it", _box(project), max_steps=10, echo=lambda _t: None
        )
        assert text.startswith("Wrote")
        assert (project / "acme/report.md").exists()
        tool_results = [m["content"] for m in messages if m["role"] == "tool"]
        assert tool_results[0] == "Revenue up 12%.\n" and tool_results[2] == "clean: no issues"
        assert {t.name for t in provider.calls[0]["tools"]} >= {"read_file", "write_file"}

    def test_step_cap(self, project):
        provider = ScriptedProvider([call("list_files")] * 5)
        with pytest.raises(AgentError, match="stopped after 3 steps"):
            run_tool_loop(provider, "", "x", _box(project), max_steps=3, echo=lambda _t: None)


class TestDelegation:
    def _opts(self, project, **kw):
        return AgentOptions(read_root=project, write_root=project / "acme", **kw)

    def test_claude_command(self, project, tmp_path, monkeypatch):
        _fake(tmp_path, monkeypatch, "claude")
        s = resolve_settings({}, {"llm": True, "llm_provider": "claude-code"})
        cmd, stdin = cli_agent_command(s, "SYS", self._opts(project), interactive=False, task="T")
        assert cmd[1] == "-p" and stdin == "T"
        allowed = cmd[cmd.index("--allowedTools") + 1]
        assert "Write" in allowed and "Bash(md-doc:*)" in allowed and "Bash(*)" not in allowed
        assert cmd[cmd.index("--permission-mode") + 1] == "acceptEdits"
        assert str(project) in cmd  # --add-dir for the cascade above the target

        cmd, _ = cli_agent_command(s, "SYS", self._opts(project, read_only=True), interactive=True)
        assert "-p" not in cmd and "--permission-mode" not in cmd
        assert "Write" not in cmd[cmd.index("--allowedTools") + 1]

    def test_codex_command(self, project, tmp_path, monkeypatch):
        _fake(tmp_path, monkeypatch, "codex")
        s = resolve_settings({}, {"llm": True, "llm_provider": "codex"})
        cmd, stdin = cli_agent_command(s, "SYS", self._opts(project), interactive=False, task="T")
        assert cmd[1] == "exec" and "workspace-write" in cmd and cmd[-1] == "-"
        assert stdin.startswith("SYS") and stdin.endswith("T")
        cmd, _ = cli_agent_command(s, "SYS", self._opts(project, dry_run=True), interactive=False)
        assert "read-only" in cmd


def _fake(tmp_path, monkeypatch, name, body="import sys\nsys.exit(0)\n"):
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    exe = bindir / name
    exe.write_text("#!/usr/bin/env python3\n" + body)
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{bindir}{os.pathsep}{os.environ['PATH']}")


class TestCommands:
    def test_disabled(self, project):
        result = CliRunner().invoke(ai, ["ask", str(project), "what?"])
        assert result.exit_code != 0 and "llm: true" in result.output

    def test_ping(self, project, mock_server, isolated_llm_env):
        isolated_llm_env.write_text(
            f"llm: true\nllm_provider: openai\nllm_base_url: {mock_server.url}/v1\nllm_model: m\n"
        )
        mock_server.responses.append((200, openai_text("pong")))
        result = CliRunner().invoke(ai, ["ping", str(project)])
        assert result.exit_code == 0, result.output
        assert "'pong'" in result.output and f"{mock_server.url}/v1" in result.output

    def test_review_with_tool_loop(self, project, monkeypatch, isolated_llm_env):
        isolated_llm_env.write_text("llm: true\nllm_model: m\n")
        doc = project / "acme" / "letter.md"
        doc.write_text("# Letter\n\nWe recieved it.\n")
        provider = ScriptedProvider(
            [
                call("read_file", path="acme/letter.md"),
                call(
                    "edit_file",
                    path="acme/letter.md",
                    old_text="recieved",
                    new_text="{~~recieved~>received~~}",
                ),
                call("lint", path="acme/letter.md"),
                "One spelling fix.",
            ]
        )
        monkeypatch.setattr("md_doc_llm.providers.get_provider", lambda s: provider)
        result = CliRunner().invoke(ai, ["review", str(doc), "--yes"])
        assert result.exit_code == 0, result.output
        assert "{~~recieved~>received~~}" in doc.read_text()
        assert "One spelling fix." in result.output
        task = provider.calls[0]["messages"][0]["content"]
        assert "CriticMarkup" in task and "acme/letter.md" in task
        system = provider.calls[0]["system"]
        assert "## Brief\n\nAcme brief" in system and "Handbook contents" in system

    def test_draft_reads_outside_source(self, project, tmp_path, monkeypatch, isolated_llm_env):
        isolated_llm_env.write_text("llm: true\nllm_model: m\n")
        outside = tmp_path.parent / f"{tmp_path.name}-notes.txt"
        outside.write_text("Secret sauce: 42.\n")
        provider = ScriptedProvider(
            [call("write_file", path="acme/out.md", content="# 42\n"), "ok"]
        )
        monkeypatch.setattr("md_doc_llm.providers.get_provider", lambda s: provider)
        result = CliRunner().invoke(
            ai,
            ["draft", str(outside), "-o", str(project / "acme/out.md"), "--as", "deck", "-y"],
        )
        assert result.exit_code == 0, result.output
        task = provider.calls[0]["messages"][0]["content"]
        assert "Secret sauce: 42." in task and "slide deck" in task
        assert (project / "acme/out.md").read_text() == "# 42\n"

    def test_ask_is_read_only(self, project, monkeypatch, isolated_llm_env):
        isolated_llm_env.write_text("llm: true\nllm_model: m\n")
        provider = ScriptedProvider([Reply("12%.")])
        monkeypatch.setattr("md_doc_llm.providers.get_provider", lambda s: provider)
        result = CliRunner().invoke(ai, ["ask", str(project / "acme"), "Growth?"])
        assert result.exit_code == 0 and "12%." in result.output
        assert "write_file" not in {t.name for t in provider.calls[0]["tools"]}

    def test_doctor_reports_llm(self, isolated_llm_env, tmp_path):
        cmd = [sys.executable, "-m", "md_doc", "doctor"]
        result = subprocess.run(cmd, capture_output=True, text=True, cwd=tmp_path, check=False)
        assert "LLM (optional)" in result.stdout and "off" in result.stdout


class TestHooks:
    """Hooks the web editor uses: structured events, cancellation, captured CLI output."""

    def test_events_and_stop(self, project):
        from md_doc_llm.agent import AgentCancelled

        events: list[dict] = []
        provider = ScriptedProvider([call("lint", path="other/x.md"), "Clean."])
        run_tool_loop(
            provider,
            "",
            "x",
            _box(project),
            max_steps=5,
            echo=lambda _t: None,
            on_event=events.append,
        )
        assert [e["type"] for e in events] == ["tool", "done"]
        assert events[0]["name"] == "lint" and events[0]["path"] == "other/x.md"
        assert events[0]["result"] == "clean: no issues"

        with pytest.raises(AgentCancelled):
            run_tool_loop(
                ScriptedProvider([call("list_files")] * 3),
                "",
                "x",
                _box(project),
                max_steps=5,
                echo=lambda _t: None,
                should_stop=lambda: True,
            )

    def test_tool_error_event(self, project):
        events: list[dict] = []
        run_tool_loop(
            ScriptedProvider([call("read_file", path="/etc/passwd"), "ok"]),
            "",
            "x",
            _box(project),
            max_steps=5,
            echo=lambda _t: None,
            on_event=events.append,
        )
        assert events[0]["type"] == "tool_error"

    def test_cli_capture(self, project, tmp_path, monkeypatch):
        from md_doc_llm.agent import run_cli_agent

        _fake(
            tmp_path,
            monkeypatch,
            "claude",
            "import sys\nprint('edited', sys.stdin.read().strip())\n",
        )
        s = resolve_settings({}, {"llm": True, "llm_provider": "claude-code"})
        seen = []
        code, out = run_cli_agent(
            s,
            "SYS",
            "do it",
            AgentOptions(read_root=project, write_root=project / "acme"),
            capture=True,
            on_process=seen.append,
        )
        assert code == 0 and out.strip() == "edited do it" and len(seen) == 1


def test_inline_prompts():
    from md_doc_llm.prompts import inline_task

    system, message = inline_task("custom", "Text", "use {{ var }} here")
    assert "use {{ var }} here" in message and "<passage>\nText\n</passage>" in message
    assert "{~~old~>new~~}" in inline_task("proofread", "x")[1]
    assert "explain" in inline_task("explain", "x")[0].lower()
    with pytest.raises(ValueError):
        inline_task("rewrite", "x")
    with pytest.raises(ValueError):
        inline_task("nope", "x")
