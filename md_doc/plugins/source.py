"""Plugin Jinja globals and comment directives, applied while a document renders.

:func:`md_doc.renderer.render` calls :func:`install_globals` before Jinja runs and
:func:`expand` on the Jinja output, before Markdown. Both are cheap when no plugin
registers anything, and neither calls plugin code until a document uses it: a Jinja
global is a proxy until the template calls it, and a directive is only expanded when
its ``<!-- name`` appears outside fenced code. Each call is timed as a ``render``
build stage (:mod:`md_doc.stages`) named after the plugin, as fences are under
``diagrams``.

Directive syntax, each comment on lines of its own::

    <!-- name: argument -->
    <!-- name key=value other=value: argument -->
    <!-- name: argument -->      (a block, when the directive allows it)
    text the plugin receives as ``body``
    <!-- /name -->

A block runs to the next ``<!-- /name -->`` that comes before another ``<!-- name``;
without one, the comment is a single directive.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from .. import stages
from . import (
    Directive,
    DirectiveCall,
    DocumentContext,
    JinjaFunction,
    RenderMode,
    registry,
)

_FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_HEADING_RE = re.compile(r"^(#{1,6})\s")
_BLANK_MARKER_RE = re.compile(r"[ \t]*<!-- md-doc-blank -->[ \t]*\n?")
_OPTION_RE = r"[A-Za-z_][\w-]*=[^\s:]+"


class DirectiveError(ValueError):
    """A directive is malformed, or the plugin that expands it failed."""


def _code_mask(lines: list[str]) -> list[bool]:
    """True for each line inside a fenced code block (fence lines included)."""
    mask: list[bool] = []
    fence: str | None = None
    for line in lines:
        m = _FENCE_RE.match(line)
        if fence:
            mask.append(True)
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
        elif m:
            fence = m.group(1)
            mask.append(True)
        else:
            mask.append(False)
    return mask


def _clean(text: str) -> str:
    return _BLANK_MARKER_RE.sub("", text).strip("\n")


def _section_of(lines: list[str], code: list[bool], at: int) -> str:
    """The heading section containing line *at* (heading to the next same-or-higher one)."""
    start, level = 0, 7
    for i in range(at, -1, -1):
        m = None if code[i] else _HEADING_RE.match(lines[i])
        if m:
            start, level = i, len(m.group(1))
            break
    end = len(lines)
    for i in range(at + 1, len(lines)):
        m = None if code[i] else _HEADING_RE.match(lines[i])
        if m and len(m.group(1)) <= level:
            end = i
            break
    return "\n".join(lines[start:end])


@dataclass
class _Found:
    call: DirectiveCall
    start: int  # line index of the opening comment
    body_start: int  # line index after the opening comment
    end: int  # line index after the directive


@dataclass
class _Patterns:
    open: re.Pattern[str]
    full: re.Pattern[str]
    close: re.Pattern[str]


_PATTERNS: dict[str, _Patterns] = {}


def _patterns(name: str) -> _Patterns:
    found = _PATTERNS.get(name)
    if found is None:
        quoted = re.escape(name)
        found = _Patterns(
            open=re.compile(rf"^\s*<!--\s*{quoted}(?=[\s:]|-->|$)"),
            full=re.compile(
                rf"^\s*<!--\s*{quoted}((?:\s+{_OPTION_RE})*)\s*(?::(.*?))?-->\s*$",
                re.DOTALL,
            ),
            close=re.compile(rf"^\s*<!--\s*/{quoted}\s*-->\s*$"),
        )
        _PATTERNS[name] = found
    return found


def _parse(
    text: str, name: str, *, block: bool, first_line: int = 1
) -> tuple[list[_Found], list[tuple[int, str]]]:
    lines = text.split("\n")
    code = _code_mask(lines)
    pats = _patterns(name)
    found: list[_Found] = []
    problems: list[tuple[int, str]] = []
    i = 0
    while i < len(lines):
        if code[i]:
            i += 1
            continue
        if block and pats.close.match(lines[i]):
            problems.append((i + first_line, f"`<!-- /{name} -->` without an opening comment"))
            i += 1
            continue
        if not pats.open.match(lines[i]):
            i += 1
            continue
        j = i
        while j < len(lines) and "-->" not in lines[j]:
            j += 1
        if j >= len(lines):
            problems.append((i + first_line, f"unclosed `<!-- {name}` comment"))
            break
        m = pats.full.match("\n".join(lines[i : j + 1]))
        if not m:
            problems.append(
                (
                    i + first_line,
                    f"malformed {name} directive; expected `<!-- {name}: … -->` "
                    "(options as key=value before the colon)",
                )
            )
            i = j + 1
            continue
        options = dict(opt.split("=", 1) for opt in m.group(1).split())
        argument = " ".join((m.group(2) or "").split())
        body: str | None = None
        end = j + 1
        if block:
            for k in range(j + 1, len(lines)):
                if code[k]:
                    continue
                if pats.open.match(lines[k]):
                    break
                if pats.close.match(lines[k]):
                    body = "\n".join(lines[j + 1 : k])
                    end = k + 1
                    break
        call = DirectiveCall(
            name=name,
            argument=argument,
            options=options,
            body=body,
            line=i + first_line,
            document="",
            section="",
        )
        found.append(_Found(call, i, j + 1, end))
        i = end
    return found, problems


def find_directives(
    text: str, name: str, *, block: bool = False, first_line: int = 1
) -> tuple[list[DirectiveCall], list[tuple[int, str]]]:
    """``(calls, problems)`` for the ``<!-- name: … -->`` directives in Markdown *text*.

    For lint rules: *first_line* is the file line of *text*'s first line, so each
    call's ``line`` and each ``(line, message)`` problem point into the file. The
    calls' ``document`` and ``section`` are filled in as at render time.
    """
    found, problems = _parse(text, name, block=block, first_line=first_line)
    return _complete(text.split("\n"), found), problems


def _complete(lines: list[str], found: list[_Found]) -> list[DirectiveCall]:
    """Each parsed call with its ``document`` and ``section`` text filled in."""
    code = _code_mask(lines)
    singles = {i for f in found if f.call.body is None for i in range(f.start, f.end)}
    document = _clean("\n".join(ln for i, ln in enumerate(lines) if i not in singles)).strip()
    return [
        replace(
            item.call,
            body=None if item.call.body is None else _clean(item.call.body),
            document=document,
            section=_clean(_section_of(lines, code, item.start)).strip(),
        )
        for item in found
    ]


# ---------------------------------------------------------------------------
# Render-time plumbing
# ---------------------------------------------------------------------------


@dataclass
class Session:
    """One render's plugin contexts: one :class:`DocumentContext` per plugin used."""

    doc_path: Path
    repo_root: Path
    config: Mapping[str, Any]
    mode: RenderMode
    options: Mapping[str, Any]
    state_sink: dict[str, dict[str, Any]] | None = None
    contexts: dict[str, DocumentContext] = field(default_factory=dict)

    def context(self, plugin: str) -> DocumentContext:
        ctx = self.contexts.get(plugin)
        if ctx is None:
            # A state the caller already holds for the plugin (its build hooks') is
            # shared, so a hook and a Jinja function see the same scratch dict.
            state = self.state_sink.setdefault(plugin, {}) if self.state_sink is not None else {}
            ctx = DocumentContext(
                plugin=plugin,
                doc_path=self.doc_path,
                repo_root=self.repo_root,
                config=self.config,
                mode=self.mode,
                options=dict(self.options),
                state=state,
            )
            self.contexts[plugin] = ctx
        return ctx


class _PluginGlobal:
    """A plugin's Jinja function, bound to the render's context on first call."""

    def __init__(self, plugin: str, name: str, function: JinjaFunction, session: Session):
        self._plugin = plugin
        self._name = name
        self._function = function
        self._session = session

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        # Reported in the build's ``render`` stage under the plugin's name.
        with stages.stage("render", plugin=self._plugin, detail=f"{self._name}()"):
            return self._function(self._session.context(self._plugin), *args, **kwargs)

    def __repr__(self) -> str:  # what {{ ai }} prints without a call
        return f"<md-doc function {self._name}() from plugin {self._plugin}>"


def install_globals(env_globals: dict[str, Any], context: dict[str, Any], session: Session) -> None:
    """Add each plugin Jinja global that no config key of the same name shadows."""
    for name, (plugin, function) in registry().jinja_globals.items():
        if name in context:  # a config key with the same name keeps its value
            continue
        proxy = _PluginGlobal(plugin, name, function, session)
        env_globals[name] = proxy
        context[name] = proxy


def _mentions(text: str, names: list[str]) -> bool:
    if "<!--" not in text:
        return False
    alternatives = "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
    return re.search(rf"<!--\s*/?(?:{alternatives})(?=[\s:]|-->|$)", text) is not None


def expand(text: str, session: Session) -> str:
    """Expand every registered directive in rendered Markdown *text*."""
    directives = registry().directives
    if not directives or not _mentions(text, list(directives)):
        return text
    for name, (plugin, directive) in directives.items():
        if _mentions(text, [name]):
            text = _expand_one(text, name, plugin, directive, session)
    return text


def _expand_one(text: str, name: str, plugin: str, directive: Directive, session: Session) -> str:
    found, problems = _parse(text, name, block=directive.block)
    if problems:
        line, message = problems[0]
        raise DirectiveError(f"line {line} of the rendered document: {message}")
    if not found:
        return text
    lines = text.split("\n")
    ctx = session.context(plugin)
    out: list[str] = []
    cursor = 0
    for item, call in zip(found, _complete(lines, found)):
        out.extend(lines[cursor : item.start])
        try:
            with stages.stage("render", plugin=plugin, detail=f"<!-- {name} -->"):
                result = directive.expand(call, ctx)
        except DirectiveError:
            raise
        except Exception as exc:
            raise DirectiveError(
                f"<!-- {name} --> on line {call.line} of the rendered document "
                f"(plugin {plugin!r}): {type(exc).__name__}: {exc}"
            ) from exc
        if result is None:
            if item.call.body is not None:
                out.extend(lines[item.body_start : item.end - 1])  # keep the block's text
        else:
            out.append(str(result))
        cursor = item.end
    out.extend(lines[cursor:])
    return "\n".join(out)


def directive_problems(body: str, first_line: int) -> list[tuple[int, str]]:
    """Syntax problems in *body* for every registered directive (``md-doc lint``)."""
    directives = registry().directives
    if not directives or not _mentions(body, list(directives)):
        return []
    lines = body.split("\n")
    problems: list[tuple[int, str]] = []
    for name, (_plugin, directive) in directives.items():
        if not _mentions(body, [name]):
            continue
        _found, found_problems = _parse(body, name, block=directive.block, first_line=first_line)
        for line, message in found_problems:
            # Jinja in the comment is filled in before expansion: judge it at render time.
            text = lines[line - first_line]
            if "{{" not in text and "{%" not in text:
                problems.append((line, message))
    return sorted(problems)


__all__ = [
    "DirectiveError",
    "Session",
    "directive_problems",
    "expand",
    "find_directives",
    "install_globals",
]
