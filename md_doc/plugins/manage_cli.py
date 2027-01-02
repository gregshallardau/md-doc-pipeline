"""``md-doc plugins`` and ``md-doc setup``: the command line over :mod:`.manage`.

``md-doc plugins`` lists, installs and removes plugins and optional features one
name at a time; ``md-doc setup`` shows them all as a checklist (or takes
``--with``/``--without``/``--all``), applies the choice in one ``uv sync`` and
finishes with ``md-doc doctor``. Both only run ``uv sync`` in the checkout md-doc
runs from; nothing else keeps a record of the choice.
"""

from __future__ import annotations

import json
import subprocess
import sys
from typing import Any

import click

from . import manage


def _style() -> Any:
    from .. import cli

    return cli


def _checkout() -> manage.Checkout | None:
    root = manage.find_checkout()
    return manage.load_checkout(root) if root else None


def _require_checkout() -> manage.Checkout:
    checkout = _checkout()
    problem = manage.install_problem(checkout.root if checkout else None)
    if problem or checkout is None:
        raise click.ClickException(problem or "no checkout")
    return checkout


_STATE_NOTE = {"installed": "installed", "partial": "partly installed", "missing": ""}


def _echo_component(entry: dict[str, Any], number: int | None = None, mark: str = "") -> None:
    s = _style()
    state = entry["state"]
    if not mark:
        mark = {
            "installed": s._ok("✓"),
            "partial": s._warn("~"),
            "missing": s._dim("·"),
        }[state]
        if entry.get("status") == "failed":
            mark = s._err("✗")
    prefix = f"{number:>3}. " if number is not None else "  "
    notes = [_STATE_NOTE[state]] if number is not None and state != "missing" else []
    if entry.get("default"):
        notes.append("default")
    if entry.get("status") == "disabled":
        notes.append("disabled by MD_DOC_PLUGINS_DISABLE")
    note = f"  {s._dim('(' + ', '.join(n for n in notes if n) + ')')}" if any(notes) else ""
    click.echo(f"{prefix}{mark} {s._bold(entry['name'].ljust(9))} {entry['summary']}{note}")
    indent = " " * (len(prefix) + 2)
    if entry.get("installs"):
        click.echo(f"{indent}{s._dim('installs: ' + entry['installs'])}")
    if entry.get("status") == "failed":
        click.echo(f"{indent}{s._err('failed to load: ' + str(entry.get('error', '')))}")


def _echo_listing(data: dict[str, Any], *, numbered: bool = False) -> list[dict[str, Any]]:
    """Print the components (plugins, then features); returns them in the printed order."""
    s = _style()
    ordered: list[dict[str, Any]] = []
    for kind, title in (("plugin", "Plugins"), ("feature", "Optional features")):
        entries = [e for e in data["components"] if e["kind"] == kind]
        if not entries:
            continue
        click.echo(s._bold(title))
        for entry in entries:
            ordered.append(entry)
            _echo_component(entry, len(ordered) if numbered else None)
        click.echo("")
    if data["other"]:
        click.echo(s._bold("Other plugins") + s._dim(" (not part of this checkout)"))
        for entry in data["other"]:
            origin = "built in" if entry.get("builtin") else entry.get("status", "")
            description = entry.get("description") or entry.get("error") or ""
            click.echo(f"  {s._ok('✓')} {s._bold(entry['name'])}  {s._dim(origin)}  {description}")
        click.echo("")
    return ordered


def _apply(
    checkout: manage.Checkout,
    add: list[manage.Component],
    remove: list[manage.Component],
    *,
    dry_run: bool,
    confirm: bool = False,
) -> bool:
    """Plan and run one ``uv sync``; ``True`` when something changed (or would)."""
    s = _style()
    change = manage.plan(checkout, add, remove)
    if change.empty:
        if add:
            click.echo("Already installed: " + ", ".join(c.name for c in add))
        if remove:
            click.echo("Not installed: " + ", ".join(c.name for c in remove))
        click.echo("Nothing to change.")
        return False
    if change.add:
        click.echo("Install: " + ", ".join(c.name for c in change.add))
    if change.remove:
        click.echo("Remove:  " + ", ".join(c.name for c in change.remove))
        click.echo(s._dim("  (an exact sync: packages installed by hand outside uv sync go too)"))
    click.echo(s._dim("$ " + change.display()))
    if dry_run:
        click.echo(s._dim("Dry run: nothing was changed."))
        return True
    if confirm and not click.confirm("Apply these changes?", default=True):
        click.echo("Nothing changed.")
        return False
    code = manage.run(change, echo=lambda line: click.echo("  " + s._dim(line)))
    if code != 0:
        raise click.ClickException(f"uv sync failed (exit code {code}); nothing else was changed")
    manage.refresh()
    click.echo(s._ok("✓ Done.") + " A running md-doc-edit uses it in new previews; restart it")
    click.echo("  to load a plugin's editor panels.")
    return True


# ---------------------------------------------------------------------------
# md-doc plugins
# ---------------------------------------------------------------------------


@click.group("plugins")
def plugins_cmd() -> None:
    """List, install and remove plugins and optional features.

    Plugins live under plugins/ in the repository and are installed from a checkout
    with uv: each install or remove is one ``uv sync`` that keeps the groups and
    extras this environment already has. ``md-doc setup`` does the same as a
    checklist.
    """


@plugins_cmd.command("list")
@click.option("--json", "as_json", is_flag=True, default=False, help="Print JSON (for tools).")
def plugins_list(as_json: bool) -> None:
    """Every plugin and optional feature, with what it installs and whether it is."""
    data = manage.describe(_checkout())
    if as_json:
        click.echo(json.dumps(data, indent=2))
        return
    _echo_listing(data)
    s = _style()
    if data["problem"]:
        click.echo(s._dim(data["problem"]))
    else:
        click.echo(s._dim("Install with: md-doc plugins install NAME  ·  or: md-doc setup"))


@plugins_cmd.command("status")
def plugins_status() -> None:
    """Where installs go and which plugins loaded (the doctor's Plugins list)."""
    s = _style()
    checkout = manage.find_checkout()
    problem = manage.install_problem(checkout)
    click.echo(s._bold("Installing plugins"))
    click.echo(f"  checkout     {checkout or s._dim('none')}")
    click.echo(f"  environment  {sys.prefix}")
    click.echo(f"  uv           {manage.find_uv() or s._dim('not found')}")
    if problem:
        click.echo(f"  {s._warn('!')} {problem}")
    else:
        click.echo(f"  {s._ok('✓')} md-doc plugins install / remove and md-doc setup work here")
    s._doctor_plugins()


@plugins_cmd.command("install")
@click.argument("names", nargs=-1, required=True)
@click.option("--dry-run", is_flag=True, default=False, help="Print the uv command only.")
def plugins_install(names: tuple[str, ...], dry_run: bool) -> None:
    """Install plugins or features by name (see md-doc plugins list)."""
    checkout = _require_checkout()
    try:
        _apply(checkout, manage.resolve(checkout, names), [], dry_run=dry_run)
    except manage.ManageError as exc:
        raise click.ClickException(str(exc)) from None


@plugins_cmd.command("remove")
@click.argument("names", nargs=-1, required=True)
@click.option("--dry-run", is_flag=True, default=False, help="Print the uv command only.")
def plugins_remove(names: tuple[str, ...], dry_run: bool) -> None:
    """Remove plugins or features by name."""
    checkout = _require_checkout()
    try:
        _apply(checkout, [], manage.resolve(checkout, names), dry_run=dry_run)
    except manage.ManageError as exc:
        raise click.ClickException(str(exc)) from None


# ---------------------------------------------------------------------------
# md-doc setup
# ---------------------------------------------------------------------------


def _is_terminal() -> bool:
    return sys.stdin.isatty()


def _split(values: tuple[str, ...]) -> list[str]:
    return [part.strip() for value in values for part in value.split(",") if part.strip()]


def _checklist(data: dict[str, Any]) -> set[str] | None:
    """Ask which components to have; ``None`` when the person quits."""
    s = _style()
    selected = {e["name"] for e in data["components"] if e["state"] == "installed"}
    while True:
        s_mark = {True: s._ok("[x]"), False: "[ ]"}
        ordered: list[dict[str, Any]] = []
        for kind, title in (("plugin", "Plugins"), ("feature", "Optional features")):
            entries = [e for e in data["components"] if e["kind"] == kind]
            if entries:
                click.echo(s._bold(title))
            for entry in entries:
                ordered.append(entry)
                _echo_component(entry, len(ordered), s_mark[entry["name"] in selected])
            click.echo("")
        answer = click.prompt(
            "Numbers to switch on or off (e.g. 3 5), a = all, n = none, Enter = apply, q = quit",
            default="",
            show_default=False,
        ).strip()
        if not answer:
            return selected
        if answer.lower() == "q":
            return None
        if answer.lower() == "a":
            selected = {e["name"] for e in ordered}
            continue
        if answer.lower() == "n":
            selected = set()
            continue
        try:
            numbers = [int(part) for part in answer.replace(",", " ").split()]
        except ValueError:
            click.echo(s._warn(f"Not a number: {answer}"))
            continue
        bad = [n for n in numbers if not 1 <= n <= len(ordered)]
        if bad:
            click.echo(s._warn(f"No item {', '.join(map(str, bad))}"))
            continue
        for number in numbers:
            selected ^= {ordered[number - 1]["name"]}


@click.command("setup")
@click.option(
    "--with",
    "with_",
    multiple=True,
    metavar="NAMES",
    help="Install these (comma-separated) without asking.",
)
@click.option("--without", multiple=True, metavar="NAMES", help="Remove these (comma-separated).")
@click.option("--all", "all_", is_flag=True, default=False, help="Install everything offered.")
@click.option("--dry-run", is_flag=True, default=False, help="Print the uv command only.")
@click.option("--yes", "-y", is_flag=True, default=False, help="Do not ask before installing.")
@click.option("--no-doctor", is_flag=True, default=False, help="Skip md-doc doctor at the end.")
def setup_cmd(
    with_: tuple[str, ...],
    without: tuple[str, ...],
    all_: bool,
    dry_run: bool,
    yes: bool,
    no_doctor: bool,
) -> None:
    """Choose plugins and optional features, install them, then run md-doc doctor.

    Shows a checklist of everything the checkout offers, with what each item
    installs, and applies the choice in one ``uv sync``. Run it again to add or
    remove items. ``--with``, ``--without`` and ``--all`` skip the checklist (for
    scripts and CI).
    """
    s = _style()
    checkout = _checkout()
    data = manage.describe(checkout)
    click.echo(s._bold("md-doc setup"))
    if checkout is None or data["problem"]:
        click.echo(f"{s._warn('!')} {data['problem']}\n")
        _echo_listing(data)
        if with_ or without or all_:
            raise click.ClickException("cannot install here (see above)")
        _doctor(no_doctor)
        return
    click.echo(s._dim(f"checkout {checkout.root}  ·  environment {sys.prefix}") + "\n")
    scripted = bool(with_ or without or all_)
    try:
        if scripted:
            add = checkout.components if all_ else manage.resolve(checkout, _split(with_))
            remove = manage.resolve(checkout, _split(without))
        elif not _is_terminal():
            _echo_listing(data)
            click.echo(
                s._dim("Not a terminal: pass --with NAMES, --without NAMES or --all to change.")
            )
            _doctor(no_doctor)
            return
        else:
            chosen = _checklist(data)
            if chosen is None:
                click.echo("Nothing changed.")
                return
            add = [c for c in checkout.components if c.name in chosen]
            state = {e["name"]: e["state"] for e in data["components"]}
            remove = [
                c
                for c in checkout.components
                if c.name not in chosen and state.get(c.name) == "installed"
            ]
        _apply(checkout, add, remove, dry_run=dry_run, confirm=not (scripted or yes))
    except manage.ManageError as exc:
        raise click.ClickException(str(exc)) from None
    if not dry_run:
        _doctor(no_doctor)


def _doctor(skip: bool) -> None:
    """Run ``md-doc doctor`` in a fresh process, so it sees what was just installed."""
    if skip:
        return
    click.echo("")
    code = subprocess.call([sys.executable, "-m", "md_doc", "doctor"])
    if code:
        sys.exit(code)


__all__ = ["plugins_cmd", "setup_cmd"]
