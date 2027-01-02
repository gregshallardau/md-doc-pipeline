"""Plugin commands and build options on the ``md-doc`` command line.

:class:`PluginGroup` is the ``md-doc`` group: it answers core commands first and
looks a plugin up only for a name the core does not have, so ``md-doc build`` never
imports a plugin's command module. A plugin command whose name is a core command,
or that another plugin registered first, is refused with a warning.

:class:`PluginOptionsCommand` adds each plugin's :class:`~md_doc.plugins.BuildOption`
to ``build`` and ``export``. The values are taken out of Click's keyword arguments
(the command functions never see them) and read back with :func:`option_values`.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import click

from . import BuildOption, registry

logger = logging.getLogger(__name__)

_META_KEY = "md_doc.plugin_options"
_warned: set[tuple[str, str]] = set()


def _warn_once(kind: str, name: str, message: str, *args: Any) -> None:
    if (kind, name) not in _warned:
        _warned.add((kind, name))
        logger.warning(message, *args)


def plugin_commands(core: Mapping[str, click.Command]) -> dict[str, tuple[str, Any]]:
    """``{name: (plugin, command or factory)}`` for plugin commands the core does not have."""
    found: dict[str, tuple[str, Any]] = {}
    for name, (plugin, command) in registry().commands.items():
        if name in core:
            _warn_once(
                "command",
                name,
                "Plugin %r cannot add the command %r: md-doc has a command of that name",
                plugin,
                name,
            )
            continue
        found[name] = (plugin, command)
    return found


def refused_commands(core: Mapping[str, click.Command]) -> list[tuple[str, str]]:
    """``(plugin, name)`` for plugin commands refused because the core has the name."""
    return sorted((p, n) for n, (p, _c) in registry().commands.items() if n in core)


def _load(plugin: str, name: str, command: Any) -> click.Command | None:
    try:
        loaded = command if isinstance(command, click.Command) else command()
    except Exception as exc:  # a broken plugin must not break the CLI
        _warn_once("load", name, "Plugin %r: the %r command failed to load: %s", plugin, name, exc)
        return None
    if not isinstance(loaded, click.Command):
        _warn_once("load", name, "Plugin %r: the %r command is not a Click command", plugin, name)
        return None
    return loaded


class PluginGroup(click.Group):
    """The ``md-doc`` group: core commands, then the plugins' commands."""

    def list_commands(self, ctx: click.Context) -> list[str]:
        return sorted(self.commands) + sorted(plugin_commands(self.commands))

    def get_command(self, ctx: click.Context, cmd_name: str) -> click.Command | None:
        core = self.commands.get(cmd_name)
        if core is not None:
            return core
        found = plugin_commands(self.commands).get(cmd_name)
        return _load(found[0], cmd_name, found[1]) if found else None


# ---------------------------------------------------------------------------
# Build options
# ---------------------------------------------------------------------------


def _click_option(option: BuildOption) -> click.Option:
    kwargs: dict[str, Any] = {"help": option.help or None}
    if option.is_flag:
        kwargs.update(is_flag=True, default=bool(option.default))
    else:
        kwargs["default"] = option.default
        if option.choices:
            kwargs["type"] = click.Choice(list(option.choices), case_sensitive=False)
        if option.metavar:
            kwargs["metavar"] = option.metavar
    return click.Option([option.flag, option.name], **kwargs)


def plugin_options(command: str, taken: list[click.Parameter]) -> list[tuple[str, click.Option]]:
    """``(plugin, click option)`` for the plugin build options *command* accepts."""
    names = {p.name for p in taken}
    flags = {flag for p in taken for flag in (*p.opts, *p.secondary_opts)}
    found: list[tuple[str, click.Option]] = []
    for name, (plugin, option) in registry().build_options.items():
        if command == "export" and not option.export:
            continue
        if not option.flag.startswith("--") or len(option.flag) < 3:
            _warn_once("option", name, "Plugin %r: %r is not a --long option", plugin, option.flag)
            continue
        if name in names or option.flag in flags:
            _warn_once(
                "option",
                name,
                "Plugin %r cannot add %s: md-doc %s has that option",
                plugin,
                option.flag,
                command,
            )
            continue
        found.append((plugin, _click_option(option)))
    return found


class PluginOptionsCommand(click.Command):
    """``build`` / ``export``: the core options plus every plugin's build options."""

    def get_params(self, ctx: click.Context) -> list[click.Parameter]:
        params = super().get_params(ctx)
        extra: list[click.Parameter] = []
        for _plugin, option in plugin_options(self.name or "", params):
            option._md_doc_plugin = True  # type: ignore[attr-defined]
            extra.append(option)
        # Click's --help option stays last.
        return params[:-1] + extra + params[-1:] if params else extra

    def invoke(self, ctx: click.Context) -> Any:
        plugin_names = {p.name for p in self.get_params(ctx) if getattr(p, "_md_doc_plugin", False)}
        ctx.meta[_META_KEY] = {
            name: ctx.params.pop(name) for name in list(ctx.params) if name in plugin_names
        }
        return super().invoke(ctx)


def option_values() -> dict[str, Any]:
    """The plugin build option values of the running ``build``/``export`` command."""
    ctx = click.get_current_context(silent=True)
    return dict(ctx.meta.get(_META_KEY, {})) if ctx is not None else {}


def forces_rebuild(values: Mapping[str, Any]) -> bool:
    """True when a given option with ``forces_rebuild`` is set (e.g. ``--ai-refresh``)."""
    options = registry().build_options
    return any(
        bool(value) and name in options and options[name][1].forces_rebuild
        for name, value in values.items()
    )


__all__ = [
    "PluginGroup",
    "PluginOptionsCommand",
    "forces_rebuild",
    "option_values",
    "plugin_commands",
    "plugin_options",
    "refused_commands",
]
