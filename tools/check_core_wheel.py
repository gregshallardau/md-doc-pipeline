"""Fail if the core wheel's metadata names a plugin distribution.

Plugins are uv workspace members under ``plugins/`` and are installed from a
repository checkout with ``uv sync``; they are not published. A released core
wheel that listed one (as a dependency or in an extra) could not be installed
outside the repository, so CI builds the wheel and runs::

    uv build --wheel --out-dir dist
    python tools/check_core_wheel.py dist/md_doc_pipeline-*.whl
"""

from __future__ import annotations

import re
import sys
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _normalise(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def plugin_distributions(root: Path = ROOT) -> set[str]:
    """Names of every Python plugin under ``plugins/`` (each has a pyproject.toml)."""
    names = set()
    for pyproject in sorted(root.glob("plugins/*/pyproject.toml")):
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        names.add(_normalise(data["project"]["name"]))
    return names


def requirements(wheel: Path) -> list[str]:
    """The ``Requires-Dist`` lines of a wheel's METADATA."""
    with zipfile.ZipFile(wheel) as zf:
        meta = next(n for n in zf.namelist() if n.endswith(".dist-info/METADATA"))
        text = zf.read(meta).decode("utf-8")
    return [
        line.split(":", 1)[1].strip()
        for line in text.splitlines()
        if line.startswith("Requires-Dist:")
    ]


def offending(wheel: Path, root: Path = ROOT) -> list[str]:
    """``Requires-Dist`` entries of *wheel* that name a plugin distribution."""
    plugins = plugin_distributions(root)
    bad = []
    for req in requirements(wheel):
        m = re.match(r"[A-Za-z0-9][A-Za-z0-9._-]*", req)
        if m and _normalise(m.group(0)) in plugins:
            bad.append(req)
    return bad


def main(argv: list[str]) -> int:
    if not argv:
        print("usage: check_core_wheel.py WHEEL...", file=sys.stderr)
        return 2
    failed = False
    for arg in argv:
        bad = offending(Path(arg))
        if bad:
            failed = True
            print(f"{arg}: lists plugin distributions: {bad}", file=sys.stderr)
        else:
            print(f"{arg}: core only ({len(requirements(Path(arg)))} requirements, no plugins)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
