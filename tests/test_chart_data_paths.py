"""Chart data files must stay inside the project (issue #87)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from md_doc import charts
from md_doc.linter import lint_file

BAR = "data: {{url: {url!r}}}\nmark: bar\nencoding: {{x: {{field: m}}, y: {{field: v}}}}"


@pytest.fixture()
def project(tmp_path: Path) -> Path:
    """A project root (``.git`` marker) with a document folder, plus data outside it."""
    root = tmp_path / "project"
    (root / ".git").mkdir(parents=True)
    (root / "docs" / "data").mkdir(parents=True)
    (root / "docs" / "data" / "sales.csv").write_text("m,v\nJan,1\n", encoding="utf-8")
    (root / "shared.csv").write_text("m,v\nFeb,2\n", encoding="utf-8")
    (tmp_path / "secret.csv").write_text("m,v\nkey,42\n", encoding="utf-8")
    return root


def _prepare(url: str, base_dir: Path) -> dict:
    return charts.prepare_spec(BAR.format(url=url), base_dir=base_dir)


def test_nested_relative_path_is_read(project):
    spec = _prepare("data/sales.csv", project / "docs")
    assert spec["data"] == {"values": [{"m": "Jan", "v": 1}]}


def test_parent_path_inside_the_project_is_read(project):
    spec = _prepare("../shared.csv", project / "docs")
    assert spec["data"]["values"] == [{"m": "Feb", "v": 2}]


def test_dotdot_escape_is_refused(project):
    with pytest.raises(charts.ChartError, match="outside the project"):
        _prepare("../../secret.csv", project / "docs")


def test_absolute_path_outside_is_refused(project):
    outside = project.parent / "secret.csv"
    with pytest.raises(charts.ChartError, match="outside the project"):
        _prepare(str(outside), project / "docs")


def test_absolute_path_inside_is_read(project):
    spec = _prepare(str(project / "shared.csv"), project / "docs")
    assert spec["data"]["values"] == [{"m": "Feb", "v": 2}]


def test_symlink_pointing_outside_is_refused(project):
    link = project / "docs" / "data" / "link.csv"
    try:
        os.symlink(project.parent / "secret.csv", link)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks not supported")
    with pytest.raises(charts.ChartError, match="outside the project"):
        _prepare("data/link.csv", project / "docs")


def test_symlink_inside_the_project_is_read(project):
    link = project / "docs" / "link.csv"
    try:
        os.symlink(project / "shared.csv", link)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks not supported")
    assert _prepare("link.csv", project / "docs")["data"]["values"] == [{"m": "Feb", "v": 2}]


def test_nested_vega_datasets_are_confined(project):
    source = "data:\n  - {name: t, url: ../../secret.csv}\nmarks: []"
    with pytest.raises(charts.ChartError, match="outside the project"):
        charts.prepare_spec(source, base_dir=project / "docs")


def test_explicit_root_is_honoured(project):
    with pytest.raises(charts.ChartError, match="outside the project"):
        charts.resolve_data_path("../shared.csv", project / "docs", root=project / "docs")


def test_local_data_urls_skips_remote_and_bundled(project):
    spec = charts.parse_spec(
        "data:\n"
        "  - {name: a, url: a.csv}\n"
        "  - {name: b, url: 'https://example.com/b.json'}\n"
        "  - {name: c, url: 'vega-datasets:us-10m'}\n"
        "  - {name: d, values: [{url: not-a-dataset.csv}]}\n"
    )
    assert charts.local_data_urls(spec, project) == ["a.csv"]


def _doc(project: Path, url: str, fence: str = "```", lang: str = "chart") -> Path:
    doc = project / "docs" / "report.md"
    doc.write_text(
        f"---\ntitle: R\n---\n\n# R\n\n{fence}{lang}\n{BAR.format(url=url)}\n{fence}\n",
        encoding="utf-8",
    )
    return doc


def _chart_issues(doc: Path, root: Path) -> list:
    return [i for i in lint_file(doc, repo_root=root) if "chart data" in i.message]


@pytest.mark.parametrize("url", ["../../secret.csv", "{outside}"])
def test_lint_flags_paths_leaving_the_project(project, url):
    url = url.format(outside=project.parent / "secret.csv")
    issues = _chart_issues(_doc(project, url), project)
    assert len(issues) == 1 and issues[0].severity == "error"
    assert "outside the project" in issues[0].message


@pytest.mark.parametrize("lang", ["vega-lite", "vega"])
def test_lint_checks_every_chart_fence_language(project, lang):
    assert _chart_issues(_doc(project, "../../secret.csv", "~~~", lang), project)


def test_lint_accepts_paths_inside_the_project(project):
    assert not _chart_issues(_doc(project, "data/sales.csv"), project)
    assert not _chart_issues(_doc(project, "../shared.csv"), project)
    assert not _chart_issues(_doc(project, "vega-datasets:world-110m"), project)


def test_lint_ignores_unparseable_chart_specs(project):
    doc = project / "docs" / "bad.md"
    doc.write_text("# B\n\n```chart\n[unclosed\n```\n", encoding="utf-8")
    assert not _chart_issues(doc, project)
