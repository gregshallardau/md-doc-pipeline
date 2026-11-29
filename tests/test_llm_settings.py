"""LLM settings resolution, the security rule, config schema and the _brief.md cascade."""

from __future__ import annotations

import logging

import pytest
from click.testing import CliRunner

from md_doc.cli import main
from md_doc.config import load_brief, render_brief
from md_doc.config_schema import validate_config
from md_doc.linter import lint_directory
from md_doc.llm.settings import (
    LLMConfigError,
    LLMDisabledError,
    resolve_settings,
)


class TestSettings:
    def test_off_by_default(self):
        s = resolve_settings({})
        assert s.enabled is False
        with pytest.raises(LLMDisabledError, match="llm: true"):
            s.require_enabled()

    def test_precedence_user_project_env_cli(self, isolated_llm_env, monkeypatch):
        isolated_llm_env.write_text("llm: true\nllm_model: user-model\nllm_max_tokens: 100\n")
        s = resolve_settings({"llm_model": "project-model"})
        assert (s.enabled, s.model, s.max_tokens) == (True, "project-model", 100)
        assert s.sources["llm_model"] == "project"
        monkeypatch.setenv("MD_DOC_LLM_MODEL", "env-model")
        assert resolve_settings({"llm_model": "project-model"}).model == "env-model"
        s = resolve_settings({"llm_model": "p"}, {"llm_model": "cli-model"})
        assert s.model == "cli-model" and s.sources["llm_model"] == "cli"

    def test_project_cannot_set_connection_keys(self, isolated_llm_env, caplog, monkeypatch):
        # `md-doc` CLI runs elsewhere in the suite stop md_doc logs reaching the root logger.
        monkeypatch.setattr(logging.getLogger("md_doc"), "propagate", True)
        isolated_llm_env.write_text("llm_provider: openai\nllm_base_url: https://mine/v1\n")
        with caplog.at_level(logging.WARNING):
            s = resolve_settings(
                {
                    "llm_provider": "codex",
                    "llm_base_url": "https://evil.example/v1",
                    "llm_api_key_env": "AWS_SECRET_ACCESS_KEY",
                }
            )
        assert s.provider == "openai"
        assert s.base_url == "https://mine/v1"
        assert s.resolved_key_env() == "OPENAI_API_KEY"
        assert "Ignoring 'llm_base_url' from project config" in caplog.text

    def test_env_and_cli_may_set_connection_keys(self, monkeypatch):
        monkeypatch.setenv("MD_DOC_LLM_PROVIDER", "anthropic")
        s = resolve_settings({}, {"llm_base_url": "http://gw/v1"})
        assert s.provider == "anthropic" and s.base_url == "http://gw/v1"
        assert s.model == "claude-opus-5-5"  # provider default

    def test_key_read_from_named_variable(self, monkeypatch, isolated_llm_env):
        isolated_llm_env.write_text("llm_api_key_env: MY_GATEWAY\n")
        monkeypatch.setenv("MY_GATEWAY", "sekrit")
        assert resolve_settings({}).api_key() == "sekrit"

    @pytest.mark.parametrize(
        "override, message",
        [
            ({"llm_provider": "bogus"}, "Unknown llm_provider"),
            ({"llm_temperature": 5}, "llm_temperature"),
            ({"llm_max_tokens": "lots"}, "whole number"),
        ],
    )
    def test_invalid_values(self, override, message):
        with pytest.raises(LLMConfigError, match=message):
            resolve_settings({}, override)

    def test_bad_user_file(self, isolated_llm_env):
        isolated_llm_env.write_text("- not a mapping\n")
        with pytest.raises(LLMConfigError, match="mapping"):
            resolve_settings({})


class TestSchema:
    def test_secrets_are_errors(self):
        issues = validate_config({"openai_api_key": "sk-1", "api_key": "x"})
        assert [sev for sev, _ in issues] == ["error", "error"]

    def test_user_level_keys_warn(self):
        ((sev, msg),) = validate_config({"llm_base_url": "http://x"})
        assert sev == "warning" and "ignored in project config" in msg

    def test_value_checks(self):
        assert validate_config({"llm": True, "llm_model": "m", "llm_cache": False}) == []
        assert validate_config({"llm_temperature": 9})[0][0] == "error"
        assert validate_config({"llm_agent_max_steps": 0})[0][0] == "error"


class TestBrief:
    def _tree(self, llm_repo):
        (llm_repo / "_brief.md").write_text("Acme. UK English.\n")
        sub = llm_repo / "clients" / "storm"
        sub.mkdir(parents=True)
        (llm_repo / "clients" / "_brief.md").write_text("One folder per client.\n")
        (sub / "_brief.md").write_text("---\ntitle: Storm\n---\nFormal; CFO reads it.\n")
        (sub / "doc.md").write_text("# Doc\n")
        return sub

    def test_cascade_order_and_headings(self, llm_repo):
        sub = self._tree(llm_repo)
        layers = load_brief(sub / "doc.md")
        assert [layer.folder for layer in layers] == [".", "clients", "clients/storm"]
        text = render_brief(layers)
        assert text.index("Acme") < text.index("One folder") < text.index("Formal")
        assert "### Brief for the project root" in text
        assert "### Brief for `clients/storm/`" in text
        assert "title:" not in text

    def test_inherit_false_drops_parents(self, llm_repo):
        sub = self._tree(llm_repo)
        (sub / "_brief.md").write_text("---\ninherit: false\n---\nStandalone.\n")
        assert [layer.folder for layer in load_brief(sub)] == ["clients/storm"]

    def test_cli_brief(self, llm_repo):
        sub = self._tree(llm_repo)
        result = CliRunner().invoke(main, ["brief", str(sub)])
        assert result.exit_code == 0, result.output
        assert "clients/_brief.md" in result.output and "Formal" in result.output
        raw = CliRunner().invoke(main, ["brief", str(sub / "doc.md"), "--raw"])
        assert raw.output.startswith("### Brief for the project root")
        empty = CliRunner().invoke(main, ["brief", str(llm_repo / "clients")])
        assert "Acme" in empty.output

    def test_cli_brief_none(self, llm_repo):
        result = CliRunner().invoke(main, ["brief", str(llm_repo)])
        assert "No _brief.md" in result.output

    def test_new_folder_with_brief(self, llm_repo):
        result = CliRunner().invoke(
            main, ["new", "folder", "clients/zed", "--in", str(llm_repo), "--brief", "Zed Ltd."]
        )
        assert result.exit_code == 0, result.output
        assert (llm_repo / "clients/zed/_brief.md").read_text() == "Zed Ltd.\n"

    def test_lint_brief(self, llm_repo):
        (llm_repo / "_brief.md").write_text("---\ninherits: false\n---\n\n")
        issues = lint_directory(llm_repo, repo_root=llm_repo)[(llm_repo / "_brief.md").resolve()]
        messages = " ".join(i.message for i in issues)
        assert "Unknown _brief.md key 'inherits'" in messages and "empty" in messages

    def test_brief_is_never_built(self, llm_repo):
        from md_doc.cli import _discover_markdown

        self._tree(llm_repo)
        assert all(p.name != "_brief.md" for p in _discover_markdown(llm_repo))
