"""Shared fixtures. Every test runs with an empty LLM user config and no MD_DOC_LLM_* vars."""

from __future__ import annotations

import pytest

from .llm_helpers import MockServer


@pytest.fixture(autouse=True)
def isolated_llm_env(tmp_path_factory, monkeypatch):
    """Point the user settings file at an empty temp path and clear MD_DOC_LLM_* vars."""
    import os

    for name in list(os.environ):
        if name.startswith("MD_DOC_LLM") or name in {"OPENAI_API_KEY", "ANTHROPIC_API_KEY"}:
            monkeypatch.delenv(name, raising=False)
    from md_doc.llm import settings as llm_settings

    llm_settings._warned.clear()  # warnings are once per process; each test starts fresh
    cfg = tmp_path_factory.mktemp("llmcfg") / "llm.yml"
    monkeypatch.setenv("MD_DOC_LLM_CONFIG", str(cfg))
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    return cfg


@pytest.fixture()
def repo(tmp_path):
    (tmp_path / ".git").mkdir()
    return tmp_path


@pytest.fixture()
def llm_repo(tmp_path):
    (tmp_path / ".git").mkdir()
    return tmp_path


@pytest.fixture()
def mock_server():
    srv = MockServer()
    yield srv
    srv.close()
