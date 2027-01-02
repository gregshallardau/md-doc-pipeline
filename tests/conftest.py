"""Shared pytest options for the md-doc test suite."""

from __future__ import annotations

import pytest


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--update-golden",
        action="store_true",
        default=False,
        help=(
            "Rewrite the approved golden outputs in tests/golden/approved/ from the "
            "current build instead of comparing against them (review the git diff)."
        ),
    )
