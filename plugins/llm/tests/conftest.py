"""Fixtures for the llm plugin tests. Every test runs with an empty LLM user config,
no ``MD_DOC_LLM_*`` or API key variables, and no real network access."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

# The tests import the fakes as a plain module (pytest runs with --import-mode=importlib).
sys.path.insert(0, str(Path(__file__).resolve().parent))

from llm_helpers import MockServer  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_llm_env(tmp_path_factory, monkeypatch):
    """Point the user settings file at an empty temp path and clear MD_DOC_LLM_* vars."""
    for name in list(os.environ):
        if name.startswith("MD_DOC_LLM") or name in {"OPENAI_API_KEY", "ANTHROPIC_API_KEY"}:
            monkeypatch.delenv(name, raising=False)
    from md_doc_llm import settings as llm_settings

    llm_settings._warned.clear()  # warnings are once per process; each test starts fresh
    cfg = tmp_path_factory.mktemp("llmcfg") / "llm.yml"
    monkeypatch.setenv("MD_DOC_LLM_CONFIG", str(cfg))
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    # Never touch the real per-user editor data or cache folders.
    monkeypatch.setenv("MD_DOC_DATA_DIR", str(tmp_path_factory.mktemp("md-doc-data")))
    monkeypatch.setenv("MD_DOC_CACHE_DIR", str(tmp_path_factory.mktemp("md-doc-cache")))
    return cfg


@pytest.fixture(autouse=True)
def no_real_providers(monkeypatch):
    """A test that forgets to fake the model fails instead of reaching the network."""
    import urllib.request

    real = urllib.request.urlopen

    def local_only(req, *args, **kwargs):
        url = req.full_url if hasattr(req, "full_url") else str(req)
        if not url.startswith(("http://127.0.0.1", "http://localhost")):
            raise AssertionError(f"test tried to reach {url}")
        return real(req, *args, **kwargs)

    monkeypatch.setattr(urllib.request, "urlopen", local_only)


@pytest.fixture()
def llm_repo(tmp_path):
    (tmp_path / ".git").mkdir()
    return tmp_path


@pytest.fixture()
def mock_server():
    srv = MockServer()
    yield srv
    srv.close()
