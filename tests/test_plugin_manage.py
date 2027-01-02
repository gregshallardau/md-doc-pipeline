"""``md-doc plugins`` and ``md-doc setup`` (#102): the catalogue, the install state and
the one ``uv sync`` each change runs.

A fake checkout in ``tmp_path`` stands in for the repository and a fake ``uv`` (``$UV``)
records its arguments, so nothing is installed. What counts as installed is a set the
tests control (``installed`` fixture).
"""

from __future__ import annotations

import json
import stat
import sys
from pathlib import Path

import pytest
from click.testing import CliRunner

from md_doc.cli import main
from md_doc.plugins import manage, manage_cli

ROOT = Path(__file__).resolve().parent.parent

PYPROJECT = """\
[project]
name = "md-doc-pipeline"
dependencies = ["markitdown[pdf]>=0.1", "click>=8"]

[project.optional-dependencies]
s3 = ["boto3>=1.34"]
pics = ["cairosvg>=2.7"]

[dependency-groups]
dev = ["pytest>=8"]
editor = ["md-doc-web-editor", "httpx>=0.27"]
foo = ["md-doc-foo"]
bar = ["md-doc-bar"]
plugins = [{ include-group = "foo" }]

[tool.uv]
default-groups = ["dev", "editor", "plugins"]

[tool.uv.workspace]
members = ["plugins/foo", "plugins/bar", "plugins/notaplugin"]

[tool.md-doc.setup.editor]
summary = "Browser editor"
installs = "about 10 MB"
groups = ["editor"]

[tool.md-doc.setup.s3]
summary = "S3 sync"
extras = ["s3"]
"""

PLUGIN = """\
[project]
name = "{dist}"
description = "md-doc plugin: {summary}"

[project.entry-points."md_doc.plugins"]
{name} = "md_doc_{name}:plugin"
{setup}
"""


@pytest.fixture()
def checkout(tmp_path: Path) -> Path:
    (tmp_path / "pyproject.toml").write_text(PYPROJECT)
    for name, summary, setup in (
        ("foo", "Foo diagrams", '[tool.md-doc.setup]\ninstalls = "pure Python"\nextras = ["pics"]'),
        ("bar", "Bar charts", ""),
    ):
        folder = tmp_path / "plugins" / name
        folder.mkdir(parents=True)
        (folder / "pyproject.toml").write_text(
            PLUGIN.format(dist=f"md-doc-{name}", summary=summary, name=name, setup=setup)
        )
    other = tmp_path / "plugins" / "notaplugin"
    other.mkdir()
    (other / "pyproject.toml").write_text('[project]\nname = "helper"\n')
    return tmp_path


@pytest.fixture()
def installed(monkeypatch: pytest.MonkeyPatch) -> set[str]:
    present: set[str] = {"pytest", "md-doc-web-editor", "httpx"}
    monkeypatch.setattr(manage, "_is_installed", lambda name: name in present)
    return present


@pytest.fixture()
def fake_uv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A ``uv`` that writes its arguments and UV_PROJECT_ENVIRONMENT to ``uv-calls.json``."""
    log = tmp_path / "uv-calls.json"
    script = tmp_path / "bin" / "uv"
    script.parent.mkdir()
    script.write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        f"path = {str(log)!r}\n"
        "calls = json.load(open(path)) if os.path.exists(path) else []\n"
        "calls.append({'args': sys.argv[1:], 'env': os.environ.get('UV_PROJECT_ENVIRONMENT'),"
        " 'cwd': os.getcwd()})\n"
        "json.dump(calls, open(path, 'w'))\n"
        "print('Resolved 3 packages')\n"
        "sys.exit(int(os.environ.get('FAKE_UV_EXIT', '0')))\n"
    )
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("UV", str(script))
    return log


def calls(log: Path) -> list[dict]:
    return json.loads(log.read_text()) if log.exists() else []


# ---------------------------------------------------------------------------
# Reading the checkout
# ---------------------------------------------------------------------------


def test_catalogue_comes_from_the_pyproject_files(checkout: Path) -> None:
    found = manage.load_checkout(checkout)
    by_name = {c.name: c for c in found.components}
    # Plugins first (alphabetical), then features; a member with no entry point is skipped.
    assert [c.name for c in found.components] == ["bar", "foo", "editor", "s3"]
    foo = by_name["foo"]
    assert foo.kind == "plugin" and foo.plugin == "foo"
    assert foo.summary == "Foo diagrams"  # "md-doc plugin: " prefix dropped
    assert foo.groups == ("foo",) and foo.extras == ("pics",)
    assert foo.installs == "pure Python"
    assert foo.default  # foo is in the default `plugins` group
    assert not by_name["bar"].default
    assert by_name["editor"].kind == "feature" and by_name["editor"].default
    assert by_name["s3"].extras == ("s3",) and not by_name["s3"].default
    assert found.aggregates == {"plugins"}
    assert found.groups["plugins"] == ["md-doc-foo"]


def test_the_real_checkout_offers_every_plugin_and_feature() -> None:
    found = manage.load_checkout(ROOT)
    names = {c.name for c in found.components}
    assert {"mermaid", "swatches", "llm", "charts", "editor", "s3", "azure", "xlsx"} <= names
    mermaid = found.component("mermaid")
    assert mermaid is not None and mermaid.default and mermaid.groups == ("mermaid",)
    llm = found.component("llm")
    assert llm is not None and not llm.default and llm.groups == ("llm",)
    charts = found.component("charts")
    assert charts is not None and charts.plugin == "charts" and charts.extras == ("charts",)
    for component in found.components:
        assert component.summary and component.installs, component.name
        for group in component.groups:
            assert group in found.groups
        for extra in component.extras:
            assert extra in found.extras


def test_find_checkout(checkout: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    assert manage.find_checkout(checkout / "plugins" / "foo") == checkout
    assert manage.find_checkout(tmp_path_factory.mktemp("elsewhere")) is None
    # md-doc itself runs from this checkout (an editable install).
    assert manage.find_checkout() == ROOT


# ---------------------------------------------------------------------------
# What is installed
# ---------------------------------------------------------------------------


def test_component_state(checkout: Path, installed: set[str]) -> None:
    found = manage.load_checkout(checkout)
    foo = found.component("foo")
    assert foo is not None
    assert manage.component_state(found, foo) == "missing"
    installed.add("md-doc-foo")
    assert manage.component_state(found, foo) == "partial"  # cairosvg (pics) missing
    installed.add("cairosvg")
    assert manage.component_state(found, foo) == "installed"
    editor = found.component("editor")
    assert editor is not None and manage.component_state(found, editor) == "installed"


def test_current_selection_skips_aggregates_and_core_dependencies(
    checkout: Path, installed: set[str]
) -> None:
    found = manage.load_checkout(checkout)
    installed.update({"md-doc-foo", "markitdown"})
    groups, extras = manage.current_selection(found)
    assert groups == {"dev", "editor", "foo"}  # not `plugins`, which only includes foo
    assert extras == set()


def test_requirement_distributions_follow_an_installed_extra() -> None:
    names = manage.requirement_distributions("markitdown[pdf] >= 0.1 ; python_version >= '3'")
    assert names[0] == "markitdown"
    assert len(names) > 1  # the distributions markitdown's pdf extra adds
    assert manage.requirement_distributions("Md_Doc.Foo>=1") == ["md-doc-foo"]


# ---------------------------------------------------------------------------
# Planning
# ---------------------------------------------------------------------------


def test_install_keeps_what_is_there_and_never_uninstalls(
    checkout: Path, installed: set[str], fake_uv: Path
) -> None:
    found = manage.load_checkout(checkout)
    change = manage.plan(found, manage.resolve(found, ["foo", "s3"]))
    assert [c.name for c in change.add] == ["foo", "s3"]
    assert change.command[1:] == [
        "sync",
        "--no-default-groups",
        *("--group", "dev", "--group", "editor", "--group", "foo"),
        *("--extra", "pics", "--extra", "s3"),
        "--inexact",
    ]
    assert change.env["UV_PROJECT_ENVIRONMENT"] == sys.prefix
    assert change.cwd == checkout
    assert change.display().startswith("uv sync --no-default-groups")


def test_remove_is_an_exact_sync_without_the_component(checkout: Path, installed: set[str]) -> None:
    installed.update({"md-doc-foo", "cairosvg", "md-doc-bar"})
    found = manage.load_checkout(checkout)
    change = manage.plan(found, remove=manage.resolve(found, ["foo"]))
    assert "--inexact" not in change.command
    assert change.groups == ["bar", "dev", "editor"]
    assert change.extras == []


def test_plan_drops_what_needs_no_change(checkout: Path, installed: set[str]) -> None:
    found = manage.load_checkout(checkout)
    change = manage.plan(found, manage.resolve(found, ["editor"]), manage.resolve(found, ["bar"]))
    assert change.empty


def test_unknown_names_and_clashes(checkout: Path, installed: set[str]) -> None:
    found = manage.load_checkout(checkout)
    with pytest.raises(manage.ManageError, match="unknown plugin or feature: nope"):
        manage.resolve(found, ["foo", "nope"])
    installed.add("md-doc-foo")  # partial: both an install and a removal would change it
    foo = manage.resolve(found, ["foo"])
    with pytest.raises(manage.ManageError, match="cannot install and remove foo"):
        manage.plan(found, foo, foo)


def test_install_problem(checkout: Path, monkeypatch: pytest.MonkeyPatch, fake_uv: Path) -> None:
    assert "not running from a repository checkout" in str(manage.install_problem(None))
    monkeypatch.setattr(sys, "base_prefix", sys.prefix)
    assert "not running in a virtual environment" in str(manage.install_problem(checkout))
    monkeypatch.undo()
    monkeypatch.delenv("UV", raising=False)
    monkeypatch.setenv("PATH", str(checkout))
    assert "uv was not found" in str(manage.install_problem(checkout))


def test_run_streams_output_and_returns_the_exit_code(
    checkout: Path, installed: set[str], fake_uv: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    found = manage.load_checkout(checkout)
    change = manage.plan(found, manage.resolve(found, ["s3"]))
    lines: list[str] = []
    assert manage.run(change, echo=lines.append) == 0
    assert lines == ["Resolved 3 packages"]
    recorded = calls(fake_uv)[0]
    assert recorded["args"] == change.command[1:]
    assert recorded["env"] == sys.prefix
    assert Path(recorded["cwd"]) == checkout
    monkeypatch.setenv("FAKE_UV_EXIT", "2")
    change = manage.plan(found, manage.resolve(found, ["s3"]))
    assert manage.run(change) == 2


def test_describe_reports_registry_status(checkout: Path, installed: set[str]) -> None:
    data = manage.describe(manage.load_checkout(checkout))
    assert data["checkout"] == str(checkout)
    assert data["environment"] == sys.prefix
    foo = next(e for e in data["components"] if e["name"] == "foo")
    assert foo["state"] == "missing" and foo["status"] == "absent" and foo["default"]
    # Plugins the registry has that this (fake) checkout does not offer: charts is built in.
    other = {e["name"]: e for e in data["other"]}
    assert other["charts"]["builtin"] and other["charts"]["status"] == "loaded"
    assert manage.describe(None)["components"] == []


# ---------------------------------------------------------------------------
# md-doc plugins
# ---------------------------------------------------------------------------


@pytest.fixture()
def cli_checkout(checkout: Path, installed: set[str], monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(manage, "find_checkout", lambda start=None: checkout)
    monkeypatch.setattr(manage, "refresh", lambda: None)
    return checkout


def test_plugins_list(cli_checkout: Path) -> None:
    result = CliRunner().invoke(main, ["plugins", "list"])
    assert result.exit_code == 0, result.output
    assert "Plugins" in result.output and "Optional features" in result.output
    assert "foo" in result.output and "Foo diagrams" in result.output
    assert "installs: pure Python" in result.output
    assert "md-doc plugins install NAME" in result.output
    data = json.loads(CliRunner().invoke(main, ["plugins", "list", "--json"]).output)
    assert {e["name"] for e in data["components"]} == {"foo", "bar", "editor", "s3"}
    assert data["can_install"] is (manage.install_problem(cli_checkout) is None)


def test_plugins_install_and_remove_run_uv(
    cli_checkout: Path, installed: set[str], fake_uv: Path
) -> None:
    result = CliRunner().invoke(main, ["plugins", "install", "bar"])
    assert result.exit_code == 0, result.output
    assert "Install: bar" in result.output and "✓ Done." in result.output
    assert calls(fake_uv)[-1]["args"][-3:] == ["--group", "editor", "--inexact"]
    assert "--group" in calls(fake_uv)[-1]["args"] and "bar" in calls(fake_uv)[-1]["args"]
    installed.add("md-doc-bar")
    result = CliRunner().invoke(main, ["plugins", "remove", "bar"])
    assert result.exit_code == 0, result.output
    assert "Remove:  bar" in result.output and "exact sync" in result.output
    assert "bar" not in calls(fake_uv)[-1]["args"]
    assert len(calls(fake_uv)) == 2


def test_plugins_install_dry_run_and_errors(
    cli_checkout: Path, fake_uv: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    result = CliRunner().invoke(main, ["plugins", "install", "s3", "--dry-run"])
    assert result.exit_code == 0, result.output
    assert "$ uv sync --no-default-groups" in result.output and "Dry run" in result.output
    assert not calls(fake_uv)
    result = CliRunner().invoke(main, ["plugins", "install", "editor"])
    assert "Already installed: editor" in result.output and not calls(fake_uv)
    result = CliRunner().invoke(main, ["plugins", "install", "nope"])
    assert result.exit_code != 0 and "unknown plugin or feature: nope" in result.output
    monkeypatch.setenv("FAKE_UV_EXIT", "1")
    result = CliRunner().invoke(main, ["plugins", "install", "s3"])
    assert result.exit_code != 0 and "uv sync failed (exit code 1)" in result.output


def test_plugins_install_outside_a_checkout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(manage, "find_checkout", lambda start=None: None)
    result = CliRunner().invoke(main, ["plugins", "install", "mermaid"])
    assert result.exit_code != 0
    assert "not running from a repository checkout" in result.output
    assert "git clone" in result.output


def test_plugins_status(cli_checkout: Path, fake_uv: Path) -> None:
    result = CliRunner().invoke(main, ["plugins", "status"])
    assert result.exit_code == 0, result.output
    assert f"checkout     {cli_checkout}" in result.output
    assert "md-doc plugins install / remove and md-doc setup work here" in result.output
    assert "Plugins (md-doc plugin API" in result.output  # the doctor's list


# ---------------------------------------------------------------------------
# md-doc setup
# ---------------------------------------------------------------------------


@pytest.fixture()
def doctor_runs(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    runs: list[list[str]] = []
    monkeypatch.setattr(manage_cli.subprocess, "call", lambda cmd: runs.append(cmd) or 0)
    return runs


def test_setup_with_and_without(
    cli_checkout: Path, installed: set[str], fake_uv: Path, doctor_runs: list
) -> None:
    installed.add("md-doc-bar")
    result = CliRunner().invoke(main, ["setup", "--with", "foo,s3", "--without", "bar"])
    assert result.exit_code == 0, result.output
    args = calls(fake_uv)[-1]["args"]
    assert "foo" in args and "s3" in args and "pics" in args and "bar" not in args
    assert "--inexact" not in args  # a removal makes it an exact sync
    assert doctor_runs == [[sys.executable, "-m", "md_doc", "doctor"]]


def test_setup_all_dry_run_skips_doctor(
    cli_checkout: Path, fake_uv: Path, doctor_runs: list
) -> None:
    result = CliRunner().invoke(main, ["setup", "--all", "--dry-run"])
    assert result.exit_code == 0, result.output
    assert "Install: bar, foo, s3" in result.output
    assert not calls(fake_uv) and not doctor_runs


def test_setup_not_a_terminal_only_lists(
    cli_checkout: Path, fake_uv: Path, doctor_runs: list
) -> None:
    result = CliRunner().invoke(main, ["setup", "--no-doctor"])
    assert result.exit_code == 0, result.output
    assert "Not a terminal" in result.output and "Foo diagrams" in result.output
    assert not calls(fake_uv) and not doctor_runs


def test_setup_checklist(
    cli_checkout: Path,
    installed: set[str],
    fake_uv: Path,
    doctor_runs: list,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(manage_cli, "_is_terminal", lambda: True)
    # Items: 1 bar, 2 foo, 3 editor (installed), 4 s3. Switch on foo, off editor; a typo
    # and an out-of-range number are reported and ignored; Enter applies; y confirms.
    result = CliRunner().invoke(main, ["setup"], input="x\n9\n2 3\n\ny\n")
    assert result.exit_code == 0, result.output
    assert "Not a number: x" in result.output and "No item 9" in result.output
    assert "[x]" in result.output and "[ ]" in result.output
    assert "Install: foo" in result.output and "Remove:  editor" in result.output
    args = calls(fake_uv)[-1]["args"]
    assert "foo" in args and "editor" not in args
    assert doctor_runs


def test_setup_checklist_quit_and_decline(
    cli_checkout: Path, fake_uv: Path, doctor_runs: list, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(manage_cli, "_is_terminal", lambda: True)
    result = CliRunner().invoke(main, ["setup"], input="q\n")
    assert result.exit_code == 0 and "Nothing changed." in result.output
    result = CliRunner().invoke(main, ["setup", "--no-doctor"], input="a\n\nn\n")
    assert "Install: bar, foo, s3" in result.output and "Nothing changed." in result.output
    result = CliRunner().invoke(main, ["setup", "--no-doctor"], input="n\n\nn\n")
    assert "Remove:  editor" in result.output  # "none" switches the installed editor off
    assert not calls(fake_uv) and not doctor_runs


def test_setup_outside_a_checkout(monkeypatch: pytest.MonkeyPatch, doctor_runs: list) -> None:
    monkeypatch.setattr(manage, "find_checkout", lambda start=None: None)
    result = CliRunner().invoke(main, ["setup", "--with", "mermaid"])
    assert result.exit_code != 0 and "cannot install here" in result.output
    result = CliRunner().invoke(main, ["setup"])
    assert result.exit_code == 0 and "not running from a repository checkout" in result.output
    assert doctor_runs  # still checks the environment


def test_setup_propagates_a_failing_doctor(
    cli_checkout: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(manage_cli.subprocess, "call", lambda cmd: 1)
    result = CliRunner().invoke(main, ["setup"])
    assert result.exit_code == 1


def test_refresh_resets_the_registry(monkeypatch: pytest.MonkeyPatch) -> None:
    from md_doc import plugins

    first = plugins.registry()
    manage.refresh()
    assert plugins.registry() is not first
