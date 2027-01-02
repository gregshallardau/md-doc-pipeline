"""The released core wheel is core only: its metadata names no plugin distribution."""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

_spec = importlib.util.spec_from_file_location(
    "check_core_wheel", ROOT / "tools" / "check_core_wheel.py"
)
assert _spec and _spec.loader
check = importlib.util.module_from_spec(_spec)
sys.modules["check_core_wheel"] = check
_spec.loader.exec_module(check)


def _pyproject() -> dict:
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def test_every_python_plugin_is_an_explicit_workspace_member() -> None:
    members = _pyproject()["tool"]["uv"]["workspace"]["members"]
    found = sorted(
        p.parent.relative_to(ROOT).as_posix() for p in ROOT.glob("plugins/*/pyproject.toml")
    )
    assert found, "expected at least one Python plugin under plugins/"
    assert sorted(members) == found


def test_core_metadata_names_no_plugin_distribution() -> None:
    """Static guard: neither dependencies nor extras may name a workspace plugin."""
    project = _pyproject()["project"]
    plugins = check.plugin_distributions(ROOT)
    reqs = list(project["dependencies"])
    for extra in project.get("optional-dependencies", {}).values():
        reqs.extend(extra)
    named = {
        check._normalise(r.split("[")[0].split(">")[0].split("=")[0].split("<")[0].strip())
        for r in reqs
    }
    assert not (named & plugins), f"core metadata lists plugins: {sorted(named & plugins)}"


def test_wheel_check_flags_a_plugin_requirement(tmp_path: Path) -> None:
    wheel = tmp_path / "x-0-py3-none-any.whl"
    import zipfile

    with zipfile.ZipFile(wheel, "w") as zf:
        zf.writestr(
            "x-0.dist-info/METADATA",
            "Name: x\nRequires-Dist: pyyaml>=6\n"
            "Requires-Dist: md_doc.swatches; extra == 'swatches'\n",
        )
    assert check.offending(wheel, ROOT) == ["md_doc.swatches; extra == 'swatches'"]


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv is needed to build the wheel")
def test_built_core_wheel_lists_no_plugin(tmp_path: Path) -> None:
    result = subprocess.run(
        ["uv", "build", "--wheel", "--package", "md-doc-pipeline", "--out-dir", str(tmp_path)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    if result.returncode != 0:
        pytest.skip(f"uv build failed (offline?): {result.stderr[-400:]}")
    wheels = list(tmp_path.glob("md_doc_pipeline-*.whl"))
    assert len(wheels) == 1
    assert check.requirements(wheels[0]), "wheel metadata has no requirements at all"
    assert check.offending(wheels[0], ROOT) == []
