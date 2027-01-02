"""Build hooks: plugin functions and commands that run before or after build stages.

A document's ``build_hooks`` config (cascading, entry by entry) names what runs at
each hook event::

    build_hooks:
      pre_build:
        stamp: true                         # the plugin hook named "stamp"
      after_write:
        copy:                               # a command hook
          run: cp "$MD_DOC_OUTPUT" /srv/share/
          shell: true
          required: true

Events, in the order they run for one document::

    pre_build → before_render → after_render →
      (per format) before_review … after_write → post_build

``config`` and ``lint`` take no hooks: hooks are read from the config, and lint runs
once per build, not per document.

- **Plugin hooks** (:class:`md_doc.plugins.BuildHook`) run only when the config names
  them, in plugin load order, and then **command hooks** run in cascade order (root
  first). ``name: false`` at a deeper level turns an inherited hook off.
- **What a hook may change** is fixed per event: ``pre_build`` and ``before_render``
  change the config and the source, ``after_html`` the HTML of a PDF or Word build.
  Every other hook only observes. Command hooks only observe, through ``MD_DOC_*``
  environment variables.
- **Failures:** a failing ``pre_build``/``before_*`` hook fails the document; a
  failing ``after_*``/``post_build`` hook is a warning unless it sets
  ``required: true``. Command hooks time out after 60 s; a non-zero exit fails.
- **Trust:** command hooks run arbitrary commands, so they run only in a *build*
  (never a preview) and only for a document under a workspace root trusted in the
  user's own settings file (:func:`user_settings_path`), or with
  ``md-doc build --allow-command-hooks``. Elsewhere they are skipped with a warning.
  Trust can never be granted from ``_meta.yml`` or frontmatter.

Each hook is reported as a build stage named ``hook:<event>`` (see
:mod:`md_doc.stages`), under the plugin's name or ``command``. A hook whose stage does
not run (turned off, or not part of the format) is reported as skipped.
"""

from __future__ import annotations

import logging
import os
import shlex
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Any

from . import stages

logger = logging.getLogger(__name__)

#: Stages that take ``before_``/``after_`` hooks (``render`` once per document, the
#: rest once per output format).
HOOK_STAGES: tuple[str, ...] = tuple(s for s in stages.STAGES if s not in ("config", "lint"))
_FORMAT_STAGES: tuple[str, ...] = tuple(s for s in HOOK_STAGES if s != "render")
_ORDER = {name: index for index, name in enumerate(stages.STAGES)}

#: Every hook event, in the order they run.
EVENTS: tuple[str, ...] = (
    "pre_build",
    *(f"{when}_{name}" for name in HOOK_STAGES for when in ("before", "after")),
    "post_build",
)

#: Why a stage has no hooks.
_NO_HOOKS = {
    "config": "hooks are read from the config, so use pre_build",
    "lint": "lint runs once per build, before any document; hooks run per document",
}

#: What each change point lets a plugin hook change; every other event only observes.
CHANGE_POINTS: dict[str, frozenset[str]] = {
    "pre_build": frozenset({"config", "source"}),
    "before_render": frozenset({"config", "source"}),
    "after_html": frozenset({"html"}),
}

#: Formats whose ``after_html`` HTML may be changed (slides only observe it).
HTML_FORMATS = frozenset({"pdf", "docx", "dotx"})

#: Seconds a command hook may run before it is stopped (``timeout:`` overrides).
DEFAULT_TIMEOUT = 60.0

#: The plugin name command hooks are reported under.
COMMAND = "command"

#: Environment variable naming the user settings file (default ``~/.config/md-doc/hooks.yml``).
SETTINGS_ENV = "MD_DOC_HOOKS_CONFIG"

#: Keys that grant trust: user-level only, an error in ``_meta.yml`` or frontmatter.
USER_ONLY_KEYS = frozenset({"trusted_workspaces", "allow_command_hooks"})

_ENTRY_KEYS = frozenset({"hook", "run", "shell", "timeout", "required"})


class HookConfigError(ValueError):
    """An invalid ``build_hooks`` value (an unknown event, hook or option)."""


def _is_before(event: str) -> bool:
    return event == "pre_build" or event.startswith("before_")


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class HookEntry:
    """One hook a document's config names at one event."""

    event: str
    name: str
    hook: str | None = None  # a plugin hook's name
    run: str | tuple[str, ...] | None = None  # a command
    shell: bool = False
    timeout: float = DEFAULT_TIMEOUT
    required: bool = False

    @property
    def is_command(self) -> bool:
        return self.run is not None

    @property
    def fails_document(self) -> bool:
        """Does a failure stop the document? (``before``/``pre`` hooks always do.)"""
        return _is_before(self.event) or self.required


def _event_problem(event: Any) -> str | None:
    name = str(event)
    if name in EVENTS:
        return None
    for when in ("before_", "after_"):
        if name.startswith(when) and name[len(when) :] in _NO_HOOKS:
            return f"'build_hooks' has no '{name}' event: {_NO_HOOKS[name[len(when):]]}"
    return f"'build_hooks' has unknown event '{name}'; events are {', '.join(EVENTS)}"


def _entry(event: str, name: str, value: Any) -> tuple[HookEntry | None, list[str]]:
    """Parse one entry (``None`` for ``false``) and what is wrong with it."""
    from .config import coerce_bool, is_boolish

    where = f"'build_hooks.{event}.{name}'"
    if value is True:
        return HookEntry(event, name, hook=name), []
    if value is False or value is None:
        return None, []
    if not isinstance(value, Mapping):
        return None, [
            f"{where} must be true (the plugin hook of that name), false (off) or a "
            "mapping with 'hook' or 'run'"
        ]
    problems = [
        f"{where} has unknown option '{key}'; options are {', '.join(sorted(_ENTRY_KEYS))}"
        for key in value
        if key not in _ENTRY_KEYS
    ]
    hook, run = value.get("hook"), value.get("run")
    if (hook is None) == (run is None):
        problems.append(f"{where} needs exactly one of 'hook' (a plugin hook) or 'run' (a command)")
    if hook is not None and not isinstance(hook, str):
        problems.append(f"{where}.hook must be a plugin hook name")
    command: str | tuple[str, ...] | None = None
    if run is not None:
        if isinstance(run, str) and run.strip():
            command = run
        elif isinstance(run, list) and run and all(isinstance(a, str) for a in run):
            command = tuple(run)
        else:
            problems.append(f"{where}.run must be a command line or a list of arguments")
    for flag in ("shell", "required"):
        if flag in value and not is_boolish(value[flag]):
            problems.append(f"{where}.{flag} must be true or false")
    shell = coerce_bool(value.get("shell"), False)
    if shell and hook is not None:
        problems.append(f"{where}.shell applies to command hooks ('run') only")
    if shell and isinstance(command, tuple):
        problems.append(f"{where}.shell needs 'run' as one command line, not a list")
    timeout = DEFAULT_TIMEOUT
    if "timeout" in value:
        raw = value["timeout"]
        if hook is not None:
            problems.append(f"{where}.timeout applies to command hooks ('run') only")
        elif isinstance(raw, bool) or not isinstance(raw, (int, float)) or raw <= 0:
            problems.append(f"{where}.timeout must be a number of seconds above 0")
        else:
            timeout = float(raw)
    if problems:
        return None, problems
    return (
        HookEntry(
            event,
            name,
            hook=hook,
            run=command,
            shell=shell,
            timeout=timeout,
            required=coerce_bool(value.get("required"), False),
        ),
        [],
    )


def config_problems(value: Any) -> list[str]:
    """What is wrong with a ``build_hooks`` value (empty when it is valid).

    Checks the shape only; whether a named plugin hook exists is checked by
    :func:`plugin_problems`, which needs the plugins.
    """
    return _parse(value)[1]


def _parse(value: Any) -> tuple[dict[str, list[HookEntry]], list[str]]:
    if value is None:
        return {}, []
    if not isinstance(value, Mapping):
        return {}, ["'build_hooks' must be a mapping of event name to hooks"]
    out: dict[str, list[HookEntry]] = {}
    problems: list[str] = []
    for event, hooks in value.items():
        problem = _event_problem(event)
        if problem:
            problems.append(problem)
            continue
        if hooks is None:
            continue
        if not isinstance(hooks, Mapping):
            problems.append(f"'build_hooks.{event}' must be a mapping of hook name to settings")
            continue
        for name, spec in hooks.items():
            entry, entry_problems = _entry(str(event), str(name), spec)
            problems.extend(entry_problems)
            if entry is not None:
                out.setdefault(str(event), []).append(entry)
    return out, problems


def plugin_problems(value: Any) -> list[str]:
    """Plugin hooks named in ``build_hooks`` that no plugin provides, or at the wrong event."""
    from .plugins import registry

    entries, _problems = _parse(value)
    table = registry().build_hooks
    problems: list[str] = []
    for event, hooks in entries.items():
        for entry in hooks:
            if entry.hook is None:
                continue
            found = table.get(entry.hook)
            if found is None:
                known = ", ".join(sorted(table)) or "none installed"
                problems.append(
                    f"'build_hooks.{event}.{entry.name}': no plugin provides the build hook "
                    f"'{entry.hook}' (plugin hooks: {known})"
                )
            elif found[1].events is not None and event not in found[1].events:
                problems.append(
                    f"'build_hooks.{event}.{entry.name}': the '{entry.hook}' hook of plugin "
                    f"'{found[0]}' runs only at {', '.join(sorted(found[1].events))}"
                )
    return problems


def user_only_problems(config: Mapping[str, Any]) -> list[str]:
    """Trust settings written in a project's config (they belong to the user only)."""
    return [
        f"'{key}' is a user-level setting: put it in {user_settings_path()} "
        "(or pass --allow-command-hooks); a workspace cannot trust itself"
        for key in sorted(USER_ONLY_KEYS)
        if key in config
    ]


def merge_levels(base: Any, override: Any) -> Any:
    """Combine two cascade levels of ``build_hooks``: per event, then per hook name.

    A deeper level adds hooks after its parent's, replaces a hook of the same name
    in place, and turns one off with ``name: false``. ``build_hooks: null`` drops
    everything inherited.
    """
    if override is None:
        return None
    if not isinstance(base, Mapping) or not isinstance(override, Mapping):
        return override
    merged: dict[Any, Any] = dict(base)
    for event, hooks in override.items():
        inherited = merged.get(event)
        if isinstance(inherited, Mapping) and isinstance(hooks, Mapping):
            merged[event] = {**inherited, **hooks}
        else:
            merged[event] = hooks
    return merged


# ---------------------------------------------------------------------------
# Trust (user level only)
# ---------------------------------------------------------------------------


def user_settings_path() -> Path:
    """The user's hook settings file: ``$MD_DOC_HOOKS_CONFIG`` or ``~/.config/md-doc/hooks.yml``."""
    explicit = os.environ.get(SETTINGS_ENV)
    if explicit:
        return Path(explicit).expanduser()
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base).expanduser() / "md-doc" / "hooks.yml"


def trusted_roots() -> list[Path]:
    """The workspace roots the user trusts to run command hooks (``trusted_workspaces``)."""
    import yaml

    path = user_settings_path()
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, yaml.YAMLError) as exc:
        logger.warning("Cannot read %s (%s); no workspace is trusted", path, exc)
        return []
    raw = data.get("trusted_workspaces") if isinstance(data, dict) else None
    if raw is None:
        return []
    items = raw if isinstance(raw, list) else [raw]
    roots: list[Path] = []
    for item in items:
        if isinstance(item, str) and item.strip():
            roots.append(Path(item).expanduser().resolve())
        else:
            logger.warning("%s: trusted_workspaces entries must be folder paths", path)
    return roots


def is_trusted(doc_path: Path) -> bool:
    """Is *doc_path* inside a workspace root the user trusts?"""
    resolved = Path(doc_path).resolve()
    return any(resolved.is_relative_to(root) for root in trusted_roots())


# ---------------------------------------------------------------------------
# Running hooks for one document
# ---------------------------------------------------------------------------


@dataclass
class HookRunner:
    """The hooks of one document's build, and where the build has got to.

    :func:`md_doc.cli._build_document` makes one per document (in the ``-j`` worker
    that builds it) and puts it on the stage run; :mod:`md_doc.stages` tells it when
    a format stage begins, so ``before_``/``after_`` hooks need no builder code
    beyond :func:`after_html`.
    """

    entries: dict[str, list[HookEntry]]
    doc_path: Path
    repo_root: Path
    mode: str = "build"
    options: Mapping[str, Any] = field(default_factory=dict)
    plugin_state: dict[str, dict[str, Any]] = field(default_factory=dict)
    allow_commands: bool = False
    #: ``("warn", text)`` lines for the build output (failed after-hooks, skipped commands).
    messages: list[tuple[str, str]] = field(default_factory=list)
    markdown: str | None = None
    config: Mapping[str, Any] = field(default_factory=dict)
    _fmt: str | None = None
    _entered: list[str] = field(default_factory=list)
    _done: set[str] = field(default_factory=set)
    _skipped: set[str] = field(default_factory=set)
    _trusted: bool | None = None
    _warned_untrusted: bool = False

    @classmethod
    def from_config(
        cls,
        config: Mapping[str, Any],
        *,
        doc_path: Path,
        repo_root: Path,
        mode: str = "build",
        options: Mapping[str, Any] | None = None,
        allow_commands: bool = False,
    ) -> HookRunner | None:
        """The runner for *config*'s ``build_hooks`` (``None`` when it names none).

        Raises :class:`HookConfigError` for an invalid value, an unknown plugin hook,
        or trust settings in the project's config.
        """
        problems = user_only_problems(config)
        value = config.get("build_hooks")
        entries, shape = _parse(value)
        problems += shape or plugin_problems(value)
        if problems:
            raise HookConfigError(problems[0])
        if not any(entries.values()):
            return None
        return cls(
            entries=_ordered(entries),
            doc_path=doc_path,
            repo_root=repo_root,
            mode=mode,
            options=dict(options or {}),
            allow_commands=allow_commands,
            config=config,
        )

    # -- document-wide events ----------------------------------------------

    def document_event(
        self,
        event: str,
        config: dict[str, Any],
        *,
        source: str | None = None,
        outputs: Sequence[Path] = (),
    ) -> str | None:
        """Run ``pre_build``, ``before_render``, ``after_render`` or ``post_build``.

        *config* is changed in place by hooks at a change point; returns the
        (possibly changed) source.
        """
        self.config = config
        values: dict[str, Any] = {"config": config, "source": source, "markdown": self.markdown}
        self._fire(event, values, outputs=tuple(outputs))
        return values.get("source")

    def skip_document_event(self, event: str, reason: str) -> None:
        for entry in self.entries.get(event, ()):
            stages.skipped(f"hook:{event}", plugin=self._plugin_of(entry), detail=reason)

    # -- format events ------------------------------------------------------

    def begin_format(self, fmt: str, config: Mapping[str, Any]) -> None:
        self._fmt, self.config = fmt, config
        self._entered, self._done, self._skipped = [], set(), set()

    def stage_begins(self, name: str) -> None:
        """Called by :mod:`md_doc.stages` as a format stage opens."""
        if name not in _FORMAT_STAGES or self._fmt is None:
            return
        self._after_before(name)
        if name not in self._entered:
            self._entered.append(name)
            self._fire(f"before_{name}", self._values())

    def stage_skipped(self, name: str) -> None:
        if name in _FORMAT_STAGES:
            self._skipped.add(name)

    def after_html(self, html: str) -> str:
        """Run ``after_html`` (and the ``after_`` hooks of the stages before it)."""
        self._after_before("html")
        if "html" in self._done or self._fmt is None:
            return html
        self._done.add("html")
        values = self._values(html=html)
        changes = CHANGE_POINTS["after_html"] if self._fmt in HTML_FORMATS else frozenset()
        self._fire("after_html", values, changes=changes)
        changed = values.get("html")
        return changed if isinstance(changed, str) else html

    def end_format(self, outputs: Sequence[Path] | None) -> None:
        """The format's builder returned (*outputs*) or failed (``None``)."""
        if self._fmt is None:
            return
        fmt = self._fmt
        if outputs is not None:
            for name in sorted(self._entered, key=_ORDER.__getitem__):
                if name not in self._done:
                    self._done.add(name)
                    self._fire(f"after_{name}", self._values(), outputs=tuple(outputs))
        for name in _FORMAT_STAGES:
            for when in ("before", "after"):
                fired = name in self._entered and (when == "before" or name in self._done)
                if fired:
                    continue
                if outputs is None:
                    reason = "the format failed"
                elif name in self._skipped:
                    reason = "stage skipped"
                elif name not in stages.FORMAT_STAGES.get(fmt, ()):
                    reason = f"{fmt} has no {name} stage"
                else:
                    reason = "stage did not run"
                self._skip_event(f"{when}_{name}", reason)
        self._fmt = None

    # -- internals ----------------------------------------------------------

    def _values(self, **extra: Any) -> dict[str, Any]:
        return {"config": self.config, "markdown": self.markdown, **extra}

    def _after_before(self, name: str) -> None:
        """Run ``after_`` hooks of entered stages that come before *name* in the pipeline."""
        for earlier in sorted(self._entered, key=_ORDER.__getitem__):
            if _ORDER[earlier] < _ORDER[name] and earlier not in self._done:
                self._done.add(earlier)
                self._fire(f"after_{earlier}", self._values())

    def _skip_event(self, event: str, reason: str) -> None:
        with stages.output_format(self._fmt):
            for entry in self.entries.get(event, ()):
                stages.skipped(f"hook:{event}", plugin=self._plugin_of(entry), detail=reason)

    def _plugin_of(self, entry: HookEntry) -> str:
        if entry.is_command:
            return COMMAND
        from .plugins import registry

        found = registry().build_hooks.get(entry.hook or "")
        return found[0] if found else entry.hook or ""

    def _fire(
        self,
        event: str,
        values: dict[str, Any],
        *,
        outputs: tuple[Path, ...] = (),
        changes: frozenset[str] | None = None,
    ) -> None:
        allowed = CHANGE_POINTS.get(event, frozenset()) if changes is None else changes
        for entry in self.entries.get(event, ()):
            if entry.is_command:
                self._run_command(entry, values, outputs)
            else:
                self._run_plugin(entry, values, outputs, allowed)

    @staticmethod
    def _stage_label(entry: HookEntry) -> str:
        return f"hook:{entry.event}"

    def _failed(self, entry: HookEntry, handle: stages.StageHandle, error: str) -> None:
        """End a failed hook's stage; raise when the failure stops the document."""
        from .plugins import HookError

        message = f"{entry.event} hook '{entry.name}' failed: {error}"
        if entry.fails_document:
            handle.end("failed", error)
            raise HookError(message)
        handle.warnings.append(message)
        handle.end("warning", error)
        self.messages.append(("warn", message))

    def _run_plugin(
        self,
        entry: HookEntry,
        values: dict[str, Any],
        outputs: tuple[Path, ...],
        allowed: frozenset[str],
    ) -> None:
        from .plugins import HookContext, registry

        found = registry().build_hooks.get(entry.hook or "")
        if found is None:  # pragma: no cover - checked by from_config
            return
        plugin, spec = found
        config = values.get("config") or {}
        ctx = HookContext(
            plugin=plugin,
            doc_path=self.doc_path,
            repo_root=self.repo_root,
            config=MappingProxyType(config) if isinstance(config, dict) else config,
            mode=self.mode,  # type: ignore[arg-type]
            options=dict(self.options),
            state=self.plugin_state.setdefault(plugin, {}),
            event=entry.event,
            stage=_stage_of(entry.event),
            fmt=self._fmt,
            outputs=outputs,
            changes=allowed,
            values=values,
        )
        handle = stages.begin(self._stage_label(entry), plugin=plugin, detail=entry.name)
        try:
            spec.run(ctx)
        except Exception as exc:
            self._failed(entry, handle, f"{type(exc).__name__}: {exc}")
            return
        handle.end()

    def _trusted_workspace(self) -> bool:
        if self._trusted is None:
            self._trusted = self.allow_commands or is_trusted(self.doc_path)
        return self._trusted

    def _run_command(
        self, entry: HookEntry, values: dict[str, Any], outputs: tuple[Path, ...]
    ) -> None:
        label = self._stage_label(entry)
        if self.mode != "build":
            stages.skipped(label, plugin=COMMAND, detail=f"{entry.name}: not run in {self.mode}")
            return
        if not self._trusted_workspace():
            if not self._warned_untrusted:  # one warning per document; the stages name each
                self._warned_untrusted = True
                self.messages.append(
                    (
                        "warn",
                        f"command hooks skipped (first: {entry.event} '{entry.name}'): this "
                        f"workspace is not trusted to run commands; add it to "
                        f"trusted_workspaces in {user_settings_path()}, or pass "
                        "--allow-command-hooks",
                    )
                )
            stages.skipped(label, plugin=COMMAND, detail=f"{entry.name}: workspace not trusted")
            return
        handle = stages.begin(label, plugin=COMMAND, detail=entry.name)
        env = {**os.environ, **self._environment(entry, values, outputs)}
        assert entry.run is not None
        args: str | list[str]
        if entry.shell:
            args = str(entry.run)
        elif isinstance(entry.run, tuple):
            args = list(entry.run)
        else:
            args = shlex.split(entry.run)
        try:
            done = subprocess.run(  # noqa: S603 - the user trusted this workspace
                args,
                shell=entry.shell,  # noqa: S602
                cwd=str(self.doc_path.parent),
                env=env,
                capture_output=True,
                text=True,
                timeout=entry.timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            self._failed(entry, handle, f"timed out after {entry.timeout:g}s")
            return
        except OSError as exc:
            self._failed(entry, handle, f"{type(exc).__name__}: {exc}")
            return
        for line in (done.stdout or "").splitlines():
            logger.debug("hook %s: %s", entry.name, line)
        if done.returncode != 0:
            tail = [line for line in (done.stderr or done.stdout or "").splitlines() if line]
            detail = f"; {tail[-1]}" if tail else ""
            self._failed(entry, handle, f"exit status {done.returncode}{detail}")
            return
        handle.end()

    def _environment(
        self, entry: HookEntry, values: Mapping[str, Any], outputs: tuple[Path, ...]
    ) -> dict[str, str]:
        config = values.get("config") or {}
        env = {
            "MD_DOC_HOOK": entry.name,
            "MD_DOC_EVENT": entry.event,
            "MD_DOC_STAGE": _stage_of(entry.event) or "",
            "MD_DOC_FORMAT": self._fmt or "",
            "MD_DOC_MODE": self.mode,
            "MD_DOC_DOCUMENT": str(self.doc_path),
            "MD_DOC_ROOT": str(self.repo_root),
            "MD_DOC_OUTPUT": str(outputs[0]) if outputs else "",
            "MD_DOC_OUTPUTS": os.pathsep.join(str(p) for p in outputs),
        }
        for key in ("title", "version"):
            value = config.get(key)
            env[f"MD_DOC_{key.upper()}"] = "" if value is None else str(value)
        return env


def _stage_of(event: str) -> str | None:
    if event in ("pre_build", "post_build"):
        return None
    return event.split("_", 1)[1]


def _ordered(entries: dict[str, list[HookEntry]]) -> dict[str, list[HookEntry]]:
    """Plugin hooks first, in plugin load order; then command hooks in cascade order."""
    from .plugins import registry

    reg = registry()
    load_order = {name: index for index, name in enumerate(reg.plugins)}

    def rank(item: tuple[int, HookEntry]) -> tuple[int, int, int]:
        index, entry = item
        if entry.is_command:
            return (1, 0, index)
        found = reg.build_hooks.get(entry.hook or "")
        return (0, load_order.get(found[0], len(load_order)) if found else 0, index)

    return {
        event: [entry for _i, entry in sorted(enumerate(hooks), key=rank)]
        for event, hooks in entries.items()
    }


def current() -> HookRunner | None:
    """The hook runner of the document being built, if any."""
    run_ = stages.current()
    runner = run_.hooks if run_ is not None else None
    return runner if isinstance(runner, HookRunner) else None


def after_html(html: str) -> str:
    """Builders call this with their final HTML; returns it, changed by ``after_html`` hooks."""
    runner = current()
    return runner.after_html(html) if runner is not None else html


__all__ = [
    "CHANGE_POINTS",
    "COMMAND",
    "DEFAULT_TIMEOUT",
    "EVENTS",
    "HOOK_STAGES",
    "HookConfigError",
    "HookEntry",
    "HookRunner",
    "SETTINGS_ENV",
    "USER_ONLY_KEYS",
    "after_html",
    "config_problems",
    "current",
    "is_trusted",
    "merge_levels",
    "plugin_problems",
    "trusted_roots",
    "user_only_problems",
    "user_settings_path",
]
