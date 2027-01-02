"""The llm plugin as md-doc sees it: entry point, extension points, doctor, and md-doc
without the plugin."""

from __future__ import annotations

import os
import stat
import subprocess
import sys
from importlib.metadata import entry_points


from md_doc import api

import md_doc_llm


def test_registered_through_the_entry_point():
    eps = {ep.name: ep.value for ep in entry_points(group="md_doc.plugins")}
    assert eps["llm"] == "md_doc_llm:plugin"
    plugin = md_doc_llm.plugin
    assert plugin.name == "llm" and plugin.api == api.API_VERSION
    assert set(plugin.commands) == {"ai"}
    assert set(plugin.jinja_globals) == {"ai"} and set(plugin.directives) == {"ai"}
    assert plugin.directives["ai"].block is True
    (option,) = plugin.build_options
    assert option.flag == "--ai-refresh" and option.forces_rebuild
    keys = {k.name for k in plugin.config_keys}
    assert {"llm", "llm_provider", "llm_model", "brief"} <= keys
    assert plugin.editor is not None and ".md-doc/ai-cache/*.json" in plugin.editor.preview_files


def md_doc(*args, cwd=None, env=None):
    """Run the md-doc CLI in a fresh process (plugins load from their entry points)."""
    cmd = [sys.executable, "-m", "md_doc", *args]
    run_env = {**os.environ, **(env or {})}
    return subprocess.run(cmd, capture_output=True, text=True, cwd=cwd, env=run_env, check=False)


def test_ai_refresh_is_on_build_and_export():
    for command in ("build", "export"):
        assert "--ai-refresh" in md_doc(command, "--help").stdout
    assert "draft" in md_doc("ai", "--help").stdout


class TestDoctor:
    def _doctor(self):
        lines: list[str] = []
        report = api.DoctorReport(lambda kind, text, note: lines.append(f"{kind} {text} {note}"))
        md_doc_llm.plugin.doctor(report)
        return lines

    def _text(self, lines):
        return "\n".join(lines)

    def test_off(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        text = self._text(self._doctor())
        assert "LLM" in text and "not present" in text and "off" in text

    def test_http_on(self, tmp_path, monkeypatch, isolated_llm_env):
        monkeypatch.chdir(tmp_path)
        isolated_llm_env.write_text("llm: true\nllm_provider: anthropic\n")
        text = self._text(self._doctor())
        assert "on: anthropic" in text and "$ANTHROPIC_API_KEY not set" in text
        assert "llm_model is not set" in text
        monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
        assert "$ANTHROPIC_API_KEY set" in self._text(self._doctor())

    def test_cli_provider(self, tmp_path, monkeypatch, isolated_llm_env):
        monkeypatch.chdir(tmp_path)
        isolated_llm_env.write_text("llm: true\nllm_provider: codex\n")
        monkeypatch.setenv("PATH", str(tmp_path))
        assert "`codex` not found" in self._text(self._doctor())
        exe = tmp_path / "codex"
        exe.write_text("#!/bin/sh\n")
        exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
        assert f"`codex` at {exe}" in self._text(self._doctor())

    def test_bad_settings_and_missing_handbook(self, tmp_path, monkeypatch, isolated_llm_env):
        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr("md_doc_llm.handbook.available", lambda: False)
        isolated_llm_env.write_text("llm_provider: bogus\n")
        text = self._text(self._doctor())
        assert "handbook not found" in text and "Unknown llm_provider" in text

    def test_md_doc_doctor_shows_the_section(self, tmp_path):
        output = md_doc("doctor", cwd=tmp_path).stdout
        assert "LLM (optional)" in output
        assert "md-doc ai" in output  # the Plugins list names its command


class TestWithoutThePlugin:
    """md-doc behaves exactly as before when the llm plugin is not installed."""

    OFF = {"MD_DOC_PLUGINS_DISABLE": "llm"}

    def test_directive_is_a_plain_comment(self, llm_repo):
        doc = llm_repo / "d.md"
        doc.write_text("# T\n\n<!-- ai: Summarise -->\n\nText.\n")
        script = (
            "import sys; from md_doc import api; "
            "print(api.render_document(sys.argv[1], repo_root=sys.argv[2], mode='build'))"
        )
        result = subprocess.run(
            [sys.executable, "-c", script, str(doc), str(llm_repo)],
            capture_output=True,
            text=True,
            env={**os.environ, **self.OFF},
            check=False,
        )
        assert result.returncode == 0, result.stderr
        assert "<!-- ai: Summarise -->" in result.stdout

    def test_no_command_option_or_keys(self, llm_repo):
        assert "No such command" in md_doc("ai", "--help", env=self.OFF).stderr
        assert "--ai-refresh" not in md_doc("build", "--help", env=self.OFF).stdout
        # the plugin's keys are ordinary unvalidated values again
        doc = llm_repo / "d.md"
        doc.write_text("---\nlang: en\nbrief: {a: 1}\nllm: maybe\n---\n# T\n")
        assert md_doc("lint", str(doc), env=self.OFF).returncode == 0
        assert md_doc("lint", str(doc)).returncode != 0
