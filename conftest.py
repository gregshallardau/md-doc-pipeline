"""Fixtures shared by ``tests/`` and ``md-doc-web-editor/tests/``.

Kept at the repository root because both test folders are packages named
``tests``, so they cannot each define the same conftest module.
"""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _isolated_user_dirs(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch):
    """Never touch the real per-user data or cache folder (editor state database)."""
    monkeypatch.setenv("MD_DOC_DATA_DIR", str(tmp_path_factory.mktemp("md-doc-data")))
    monkeypatch.setenv("MD_DOC_CACHE_DIR", str(tmp_path_factory.mktemp("md-doc-cache")))
