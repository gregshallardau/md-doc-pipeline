"""The core/plugin boundary, checked from source so it holds with no plugin installed.

CI also runs the import-linter contracts in ``pyproject.toml`` (``lint-imports``).
"""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _imports(path: Path) -> list[tuple[int, str]]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend((node.lineno, alias.name) for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found.extend((node.lineno, f"{node.module}.{alias.name}") for alias in node.names)
    return found


def _plugin_packages() -> set[str]:
    return {
        init.parent.name
        for init in ROOT.glob("plugins/*/*/__init__.py")
        if init.parent.parent.joinpath("pyproject.toml").exists()
    }


def test_core_never_imports_a_plugin() -> None:
    packages = _plugin_packages() | {"plugins"}
    bad = [
        f"{path.relative_to(ROOT)}:{line} imports {name}"
        for path in sorted((ROOT / "md_doc").rglob("*.py"))
        for line, name in _imports(path)
        if name.split(".")[0] in packages or name.startswith("md_doc_")
    ]
    assert not bad, bad


def test_plugins_import_only_the_public_api() -> None:
    bad = [
        f"{path.relative_to(ROOT)}:{line} imports {name}"
        for path in sorted(ROOT.glob("plugins/*/**/*.py"))
        for line, name in _imports(path)
        if (name == "md_doc" or name.startswith("md_doc."))
        and not (name == "md_doc.api" or name.startswith("md_doc.api."))
    ]
    assert not bad, bad


def test_import_linter_contract_covers_every_core_module() -> None:
    """The 'plugins import only md_doc.api' contract lists every other core module."""
    import tomllib

    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    contracts = config["tool"]["importlinter"]["contracts"]
    api_only = next(c for c in contracts if c["name"] == "Plugins import only md_doc.api")
    core = {
        f"md_doc.{p.stem if p.is_file() else p.name}"
        for p in (ROOT / "md_doc").iterdir()
        if (p.suffix == ".py" and p.stem not in {"__init__", "__main__", "api"})
        or (p.is_dir() and (p / "__init__.py").exists())
    }
    assert set(api_only["forbidden_modules"]) == core
    assert sorted(api_only["source_modules"]) == sorted(_plugin_packages())
    core_only = next(c for c in contracts if c["name"] == "Core never imports a plugin")
    assert sorted(core_only["forbidden_modules"]) == sorted(_plugin_packages())
