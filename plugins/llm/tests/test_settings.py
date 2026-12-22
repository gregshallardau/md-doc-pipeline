"""LLM settings resolution, the security rule, config keys, lint rules and the brief."""

from __future__ import annotations

import logging

import pytest

from md_doc import api
from md_doc_llm.prompts import brief_of
from md_doc_llm.settings import (
    LLMConfigError,
    LLMDisabledError,
    resolve_settings,
    with_overrides,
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
        monkeypatch.setattr(logging.getLogger("md_doc_llm"), "propagate", True)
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
        assert s.model is None  # no built-in model: the user names one
        assert with_overrides(s, model="other").model == "other"

    def test_provider_aliases_and_label(self):
        s = resolve_settings({}, {"llm_provider": "Claude"})
        assert s.provider == "claude-code" and not s.is_http
        assert s.label() == "claude-code"

    def test_key_read_from_named_variable(self, monkeypatch, isolated_llm_env):
        isolated_llm_env.write_text("llm_api_key_env: MY_GATEWAY\n")
        monkeypatch.setenv("MY_GATEWAY", "sekrit")
        assert resolve_settings({}).api_key() == "sekrit"

    @pytest.mark.parametrize(
        "override, message",
        [
            ({"llm_provider": "bogus"}, "Unknown llm_provider"),
            ({"llm_temperature": 5}, "llm_temperature"),
            ({"llm_temperature": "warm"}, "must be a number"),
            ({"llm_max_tokens": "lots"}, "whole number"),
            ({"llm_timeout": 0}, "from 1 to"),
        ],
    )
    def test_invalid_values(self, override, message):
        with pytest.raises(LLMConfigError, match=message):
            resolve_settings({}, override)

    def test_bad_user_file(self, isolated_llm_env):
        isolated_llm_env.write_text("- not a mapping\n")
        with pytest.raises(LLMConfigError, match="mapping"):
            resolve_settings({})
        isolated_llm_env.write_text("llm: [unclosed\n")
        with pytest.raises(LLMConfigError, match="Cannot read"):
            resolve_settings({})
        isolated_llm_env.write_text("")
        assert resolve_settings({}).enabled is False

    def test_xdg_config_home(self, monkeypatch, tmp_path):
        from md_doc_llm.settings import user_config_path

        monkeypatch.delenv("MD_DOC_LLM_CONFIG")
        monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
        assert user_config_path() == tmp_path / "md-doc" / "llm.yml"


def _lint(llm_repo, text, meta=None):
    if meta is not None:
        (llm_repo / "_meta.yml").write_text(meta)
    doc = llm_repo / "d.md"
    doc.write_text(text)
    # Accessibility advice (no `lang`) is not what these tests are about.
    return [i for i in api.lint_file(doc, repo_root=llm_repo) if i.category != "accessibility"]


class TestConfigKeys:
    def test_values_are_type_checked(self, llm_repo):
        clean = _lint(llm_repo, "---\nllm: true\nllm_model: m\nllm_cache: false\n---\n# T\n")
        assert clean == []
        messages = " ".join(
            i.message
            for i in _lint(llm_repo, "---\nllm_temperature: 9\nllm_agent_max_steps: 0\n---\n# T\n")
        )
        assert "'llm_temperature' must be from 0 to 2" in messages
        assert "'llm_agent_max_steps' must be from 1 to 1000" in messages

    def test_secrets_are_errors(self, llm_repo):
        issues = _lint(llm_repo, "---\nopenai_api_key: sk-1\n---\n# T\n", meta="api_key: x\n")
        secret = [i for i in issues if "looks like a secret" in i.message]
        assert [i.severity for i in secret] == ["error", "error"]
        assert "a _meta.yml above" in secret[0].message and "frontmatter" in secret[1].message

    def test_connection_keys_warn(self, llm_repo):
        (issue,) = _lint(llm_repo, "---\nllm_base_url: http://x\n---\n# T\n")
        assert issue.severity == "warning" and "is ignored" in issue.message


class TestBrief:
    """Briefs are the `brief` config key: frontmatter or _meta.yml, deepest wins."""

    def _tree(self, llm_repo):
        (llm_repo / "_meta.yml").write_text("brief: Acme. UK English.\n")
        sub = llm_repo / "clients" / "storm"
        sub.mkdir(parents=True)
        (sub / "_meta.yml").write_text("brief: |\n  Formal; the CFO reads it.\n")
        (sub / "doc.md").write_text("# Doc\n")
        (llm_repo / "clients" / "other.md").write_text("# Other\n")
        return sub

    def test_cascade_deepest_wins(self, llm_repo):
        sub = self._tree(llm_repo)
        assert brief_of(api.load_config(sub / "doc.md", llm_repo)) == "Formal; the CFO reads it."
        assert brief_of(api.load_config(llm_repo / "clients/other.md", llm_repo)) == (
            "Acme. UK English."
        )
        (sub / "doc.md").write_text("---\nbrief: Just this one.\n---\n# Doc\n")
        assert brief_of(api.load_config(sub / "doc.md", llm_repo)) == "Just this one."

    def test_brief_values(self):
        assert brief_of({}) == ""
        assert brief_of({"brief": None}) == ""
        assert brief_of({"brief": ["One.", "Two."]}) == "One.\nTwo."
        assert brief_of({"brief": "  Text \n"}) == "Text"

    def test_brief_must_be_text(self, llm_repo):
        (issue,) = _lint(llm_repo, "---\nbrief: {a: 1}\n---\n# T\n")
        assert issue.severity == "error" and "'brief' must be text" in issue.message
