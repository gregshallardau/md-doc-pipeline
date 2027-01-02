"""Install and remove plugins and optional features in a repository checkout.

The engine behind ``md-doc plugins``, ``md-doc setup`` and the browser editor's
Plugins menu. It keeps no state of its own: what is installed is read from the
Python environment, and installing or removing is one ``uv sync`` with the
dependency groups and extras the environment already has, plus or minus the ones
asked for.

What can be installed is read from the checkout, never from a list in code:

- each Python plugin under ``plugins/`` (the ``[tool.uv.workspace] members`` of the
  root ``pyproject.toml``) describes itself in its own ``pyproject.toml``: the
  ``project.description``, the entry-point name it registers, and an optional
  ``[tool.md-doc.setup]`` table (``installs``: what it adds and needs; ``extras``:
  root extras installed with it). Its dependency group is the root group that names
  its distribution;
- the other optional features (the browser editor, the charts engine, sync
  backends) are ``[tool.md-doc.setup.<name>]`` tables in the root ``pyproject.toml``
  (``summary``, ``installs``, ``groups``, ``extras`` and, for a built-in plugin's
  engine, ``plugin``).

Plugins are not published (see ``plugins/ARCHITECTURE.md``), so installing needs a
checkout, ``uv`` and a virtual environment; :func:`install_problem` says what is
missing.
"""

from __future__ import annotations

import importlib
import os
import re
import shutil
import site
import subprocess
import sys
import sysconfig
import tomllib
from collections.abc import Callable, Iterable, Sequence, Set
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

#: The distribution name of the core package, which marks a checkout's root.
CORE_DISTRIBUTION = "md-doc-pipeline"

State = Literal["installed", "partial", "missing"]

_NAME_RE = re.compile(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[([^\]]*)\])?")
_EXTRA_MARKER_RE = re.compile(r"""extra\s*==\s*['"]([^'"]+)['"]""")


def normalize(name: str) -> str:
    """PEP 503 name: lowercase, runs of ``-``, ``_`` and ``.`` become one ``-``."""
    return re.sub(r"[-_.]+", "-", name).lower()


@dataclass(frozen=True)
class Component:
    """One thing ``md-doc setup`` offers: a plugin or an optional feature."""

    name: str
    summary: str
    installs: str = ""
    groups: tuple[str, ...] = ()
    extras: tuple[str, ...] = ()
    #: The registry name of the plugin it is or powers (``None`` for a feature).
    plugin: str | None = None
    #: In the default ``uv sync`` (every group it needs is a default group).
    default: bool = False
    #: The plugin's folder under ``plugins/``, for a workspace member.
    path: Path | None = None

    @property
    def kind(self) -> str:
        return "plugin" if self.plugin else "feature"


@dataclass
class Checkout:
    """A repository checkout: its root and what its ``pyproject.toml`` declares."""

    root: Path
    groups: dict[str, list[str]]  # group -> requirement strings, include-groups expanded
    aggregates: set[str]  # groups made only of other groups (``plugins``)
    extras: dict[str, list[str]]
    default_groups: set[str]  # expanded
    components: list[Component] = field(default_factory=list)
    #: The core's own dependencies: always present, so they say nothing about an
    #: extra such as ``markitdown[xlsx]`` being installed.
    core: set[str] = field(default_factory=set)

    def component(self, name: str) -> Component | None:
        return next((c for c in self.components if c.name == name), None)


# ---------------------------------------------------------------------------
# Reading the checkout
# ---------------------------------------------------------------------------


def _read_toml(path: Path) -> dict[str, Any]:
    with path.open("rb") as handle:
        return tomllib.load(handle)


def find_checkout(start: Path | None = None) -> Path | None:
    """The root of the checkout md-doc runs from (or the one holding *start*).

    Without *start* it is the folder above the ``md_doc`` package, which is a
    checkout only for an editable install (``uv sync`` in a clone); an installed
    wheel has none.
    """
    if start is None:
        import md_doc

        start = Path(md_doc.__file__).resolve().parent.parent
    for folder in (start, *start.parents):
        pyproject = folder / "pyproject.toml"
        if not pyproject.is_file():
            continue
        try:
            data = _read_toml(pyproject)
        except (OSError, tomllib.TOMLDecodeError):
            continue
        if data.get("project", {}).get("name") == CORE_DISTRIBUTION:
            return folder
    return None


def _expand_groups(raw: dict[str, list[Any]]) -> tuple[dict[str, list[str]], set[str]]:
    expanded: dict[str, list[str]] = {}
    aggregates: set[str] = set()

    def expand(name: str, seen: tuple[str, ...]) -> list[str]:
        if name in expanded:
            return expanded[name]
        items: list[str] = []
        for item in raw.get(name, []):
            if isinstance(item, dict) and "include-group" in item:
                included = str(item["include-group"])
                if included not in seen:
                    items.extend(expand(included, (*seen, included)))
            elif isinstance(item, str):
                items.append(item)
        expanded[name] = items
        return items

    for name, items in raw.items():
        expand(name, (name,))
        if items and all(isinstance(item, dict) for item in items):
            aggregates.add(name)
    return expanded, aggregates


def _expand_default(default: Iterable[str], raw: dict[str, list[Any]]) -> set[str]:
    found: set[str] = set()
    todo = list(default)
    while todo:
        name = todo.pop()
        if name in found:
            continue
        found.add(name)
        for item in raw.get(name, []):
            if isinstance(item, dict) and "include-group" in item:
                todo.append(str(item["include-group"]))
    return found


def _requirement_name(requirement: str) -> str:
    match = _NAME_RE.match(requirement)
    return normalize(match.group(1)) if match else ""


def _plugin_summary(description: str) -> str:
    return re.sub(r"^md-doc plugin:\s*", "", description.strip())


def load_checkout(root: Path) -> Checkout:
    """Read the components *root*'s ``pyproject.toml`` files declare."""
    data = _read_toml(root / "pyproject.toml")
    raw_groups = data.get("dependency-groups", {})
    groups, aggregates = _expand_groups(raw_groups)
    extras = {
        name: [str(r) for r in reqs]
        for name, reqs in data.get("project", {}).get("optional-dependencies", {}).items()
    }
    uv = data.get("tool", {}).get("uv", {})
    default_groups = _expand_default(uv.get("default-groups", ["dev"]), raw_groups)
    checkout = Checkout(root, groups, aggregates, extras, default_groups)
    checkout.core = {
        _requirement_name(str(r)) for r in data.get("project", {}).get("dependencies", [])
    }

    def is_default(names: Sequence[str]) -> bool:
        return bool(names) and all(name in default_groups for name in names)

    components: list[Component] = []
    for member in uv.get("workspace", {}).get("members", []):
        for folder in sorted(root.glob(member)):
            pyproject = folder / "pyproject.toml"
            if not pyproject.is_file():
                continue
            meta = _read_toml(pyproject)
            project = meta.get("project", {})
            distribution = normalize(str(project.get("name", "")))
            entry = project.get("entry-points", {}).get("md_doc.plugins", {})
            plugin = next(iter(entry), None)
            if not distribution or plugin is None:
                continue
            own = [
                name
                for name, reqs in groups.items()
                if name not in aggregates and [_requirement_name(r) for r in reqs] == [distribution]
            ]
            setup = meta.get("tool", {}).get("md-doc", {}).get("setup", {})
            components.append(
                Component(
                    name=plugin,
                    summary=_plugin_summary(str(project.get("description", ""))),
                    installs=str(setup.get("installs", "")),
                    groups=tuple(own[:1]),
                    extras=tuple(setup.get("extras", ())),
                    plugin=plugin,
                    default=is_default(own[:1]),
                    path=folder,
                )
            )
    features = data.get("tool", {}).get("md-doc", {}).get("setup", {})
    for name, spec in features.items():
        if not isinstance(spec, dict):
            continue
        feature_groups = tuple(str(g) for g in spec.get("groups", ()))
        components.append(
            Component(
                name=str(name),
                summary=str(spec.get("summary", "")),
                installs=str(spec.get("installs", "")),
                groups=feature_groups,
                extras=tuple(str(e) for e in spec.get("extras", ())),
                plugin=spec.get("plugin"),
                default=is_default(feature_groups),
            )
        )
    # Plugins first, then features; each alphabetically.
    checkout.components = sorted(components, key=lambda c: (c.plugin is None, c.name))
    return checkout


# ---------------------------------------------------------------------------
# What is installed
# ---------------------------------------------------------------------------


def _is_installed(distribution: str) -> bool:
    from importlib.metadata import PackageNotFoundError, distribution as find

    try:
        find(distribution)
    except PackageNotFoundError:
        return False
    return True


def _extra_requirements(distribution: str, extra: str) -> list[str]:
    """Names of what ``distribution[extra]`` adds (empty when it is not installed)."""
    from importlib.metadata import PackageNotFoundError, requires

    try:
        found = requires(distribution) or []
    except PackageNotFoundError:
        return []
    names: list[str] = []
    for requirement in found:
        _, _, marker = requirement.partition(";")
        match = _EXTRA_MARKER_RE.search(marker)
        if match and normalize(match.group(1)) == normalize(extra):
            names.append(_requirement_name(requirement))
    return names


def requirement_distributions(requirement: str) -> list[str]:
    """The distributions that must be present for *requirement* to be satisfied."""
    requirement = requirement.split(";", 1)[0]
    match = _NAME_RE.match(requirement)
    if not match:
        return []
    name = normalize(match.group(1))
    found = [name]
    for extra in (match.group(2) or "").split(","):
        if extra.strip():
            found.extend(_extra_requirements(name, extra.strip()))
    return found


Probe = Callable[[str], bool]


def _satisfied(
    requirements: Iterable[str], probe: Probe, ignore: Set[str] = frozenset()
) -> tuple[int, int]:
    """``(present, total)`` distributions behind *requirements*, *ignore* left out."""
    names = {name for req in requirements for name in requirement_distributions(req)} - ignore
    return sum(1 for name in names if probe(name)), len(names)


def component_state(checkout: Checkout, component: Component, probe: Probe | None = None) -> State:
    """Whether everything *component* installs is present in this environment."""
    probe = probe or _is_installed
    requirements = [r for g in component.groups for r in checkout.groups.get(g, [])]
    requirements += [r for e in component.extras for r in checkout.extras.get(e, [])]
    present, total = _satisfied(requirements, probe, checkout.core)
    if total == 0 or present == total:
        return "installed"
    return "partial" if present else "missing"


def current_selection(checkout: Checkout, probe: Probe | None = None) -> tuple[set[str], set[str]]:
    """The groups and extras this environment has in full (aggregate groups left out)."""
    probe = probe or _is_installed

    def full(requirements: list[str]) -> bool:
        present, total = _satisfied(requirements, probe, checkout.core)
        return total > 0 and present == total

    groups = {
        name
        for name, reqs in checkout.groups.items()
        if name not in checkout.aggregates and full(reqs)
    }
    extras = {name for name, reqs in checkout.extras.items() if full(reqs)}
    return groups, extras


# ---------------------------------------------------------------------------
# Planning and running a change
# ---------------------------------------------------------------------------


@dataclass
class Plan:
    """One ``uv sync`` that adds and removes components."""

    add: list[Component]
    remove: list[Component]
    groups: list[str]
    extras: list[str]
    command: list[str]
    env: dict[str, str]
    cwd: Path

    @property
    def empty(self) -> bool:
        return not self.add and not self.remove

    def display(self) -> str:
        """The command as a person would type it (the uv path shortened to ``uv``)."""
        import shlex

        return shlex.join(["uv", *self.command[1:]])


def find_uv() -> str | None:
    """The ``uv`` to run: ``$UV`` (set by ``uv run``), else ``uv`` on ``PATH``."""
    candidate = os.environ.get("UV")
    if candidate and Path(candidate).is_file():
        return candidate
    return shutil.which("uv")


def in_virtualenv() -> bool:
    return sys.prefix != sys.base_prefix


def install_problem(checkout_root: Path | None) -> str | None:
    """Why installing cannot work here, or ``None`` when it can."""
    if checkout_root is None:
        return (
            "md-doc is not running from a repository checkout. Plugins are installed from "
            "a clone with uv: git clone https://github.com/gregshallardau/md-doc-pipeline, "
            "then run ./init.sh (init.bat on Windows) or uv run md-doc setup in it."
        )
    if find_uv() is None:
        return (
            "uv was not found. Install it (https://docs.astral.sh/uv/) or run ./init.sh, "
            "which installs it."
        )
    if not in_virtualenv():
        return (
            "md-doc is not running in a virtual environment. Run it from the checkout's "
            "environment: uv run md-doc …"
        )
    return None


class ManageError(Exception):
    """A request ``md-doc plugins`` cannot carry out (unknown name, nothing to do …)."""


def resolve(checkout: Checkout, names: Iterable[str]) -> list[Component]:
    """The components for *names*, or :class:`ManageError` naming the unknown ones."""
    wanted = [n.strip() for n in names if n.strip()]
    unknown = [n for n in wanted if checkout.component(n) is None]
    if unknown:
        known = ", ".join(c.name for c in checkout.components)
        raise ManageError(f"unknown plugin or feature: {', '.join(unknown)} (known: {known})")
    found: list[Component] = []
    for name in wanted:
        component = checkout.component(name)
        if component is not None and component not in found:
            found.append(component)
    return found


def plan(
    checkout: Checkout,
    add: Iterable[Component] = (),
    remove: Iterable[Component] = (),
    *,
    probe: Probe | None = None,
    uv: str | None = None,
) -> Plan:
    """The ``uv sync`` that keeps what this environment has, plus *add*, minus *remove*.

    Only components whose state would change are kept. With nothing to remove the
    sync is ``--inexact`` (it never uninstalls anything); a removal needs an exact
    sync, which also drops packages installed by hand outside ``uv sync``.
    """
    probe = probe or _is_installed
    add = [c for c in add if component_state(checkout, c, probe) != "installed"]
    remove = [c for c in remove if component_state(checkout, c, probe) != "missing"]
    clash = {c.name for c in add} & {c.name for c in remove}
    if clash:
        raise ManageError(f"cannot install and remove {', '.join(sorted(clash))} at once")
    groups, extras = current_selection(checkout, probe)
    for component in add:
        groups.update(component.groups)
        extras.update(component.extras)
    for component in remove:
        groups.difference_update(component.groups)
        extras.difference_update(component.extras)
    command = [uv or find_uv() or "uv", "sync", "--no-default-groups"]
    command += [arg for group in sorted(groups) for arg in ("--group", group)]
    command += [arg for extra in sorted(extras) for arg in ("--extra", extra)]
    if not remove:
        command.append("--inexact")
    env = dict(os.environ)
    # Sync the environment md-doc is running in, wherever it is.
    env["UV_PROJECT_ENVIRONMENT"] = sys.prefix
    return Plan(add, remove, sorted(groups), sorted(extras), command, env, checkout.root)


def run(plan: Plan, *, echo: Callable[[str], None] | None = None) -> int:
    """Run *plan*'s ``uv sync``, passing each output line to *echo*; its exit code."""
    process = subprocess.Popen(
        plan.command,
        cwd=plan.cwd,
        env=plan.env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    assert process.stdout is not None
    for line in process.stdout:
        if echo is not None:
            echo(line.rstrip("\n"))
    return process.wait()


def refresh() -> None:
    """Let this process see what was just installed or removed.

    New editable installs add ``.pth`` files, which Python reads only at start-up;
    the registry is rebuilt on its next use. Code already imported stays loaded, so
    a long-running process (the browser editor) may still need a restart for some
    changes.
    """
    for key in ("purelib", "platlib"):
        path = sysconfig.get_paths().get(key)
        if path and Path(path).is_dir():
            site.addsitedir(path)
    importlib.invalidate_caches()
    from . import reset

    reset()


# ---------------------------------------------------------------------------
# Listing
# ---------------------------------------------------------------------------


def describe(checkout: Checkout | None, probe: Probe | None = None) -> dict[str, Any]:
    """Everything ``md-doc plugins list --json`` reports (also used by the editor).

    Each component has its install ``state`` and, for a plugin, its ``status`` in
    this process's registry (``loaded``, ``failed``, ``disabled`` or ``absent``),
    whether it adds an ``editor`` extension, and the load error if any. Plugins that
    are installed but not part of the checkout are listed under ``other``.
    """
    from . import registry

    reg = registry()
    problem = install_problem(checkout.root if checkout else None)

    def plugin_status(name: str | None) -> dict[str, Any]:
        if name is None:
            return {}
        if name in reg.plugins:
            plugin = reg.plugins[name]
            return {
                "status": "loaded",
                "version": plugin.version,
                "editor": plugin.editor is not None,
            }
        if name in reg.failed:
            return {"status": "failed", "error": reg.failed[name], "editor": False}
        if name in reg.disabled:
            return {"status": "disabled", "editor": False}
        return {"status": "absent", "editor": False}

    components: list[dict[str, Any]] = []
    known: set[str] = set()
    for component in checkout.components if checkout else []:
        assert checkout is not None
        if component.plugin:
            known.add(component.plugin)
        components.append(
            {
                "name": component.name,
                "kind": component.kind,
                "summary": component.summary,
                "installs": component.installs,
                "groups": list(component.groups),
                "extras": list(component.extras),
                "default": component.default,
                "state": component_state(checkout, component, probe),
                "plugin": component.plugin,
                **plugin_status(component.plugin),
            }
        )
    other = [
        {
            "name": name,
            "builtin": reg.is_builtin(name),
            "description": plugin.description,
            **plugin_status(name),
        }
        for name, plugin in sorted(reg.plugins.items())
        if name not in known
    ]
    other += [
        {"name": name, "builtin": False, "description": "", **plugin_status(name)}
        for name in sorted({*reg.failed, *reg.disabled} - known)
    ]
    return {
        "checkout": str(checkout.root) if checkout else None,
        "environment": sys.prefix,
        "uv": find_uv(),
        "can_install": problem is None,
        "problem": problem,
        "components": components,
        "other": other,
    }


__all__ = [
    "Checkout",
    "Component",
    "ManageError",
    "Plan",
    "component_state",
    "current_selection",
    "describe",
    "find_checkout",
    "find_uv",
    "install_problem",
    "load_checkout",
    "plan",
    "refresh",
    "requirement_distributions",
    "resolve",
    "run",
]
