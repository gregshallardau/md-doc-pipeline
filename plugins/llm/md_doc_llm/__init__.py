"""md-doc plugin: LLM-assisted authoring (off unless ``llm: true``).

What it adds, all through :mod:`md_doc.api`:

- **commands** -- ``md-doc ai ping|agent|draft|review|fix|ask|cache`` (:mod:`.cli`);
- **build option** -- ``--ai-refresh`` on ``build`` and ``export`` (forces a rebuild);
- **Jinja function** ``{{ ai("…") }}`` and **directive** ``<!-- ai: … -->`` (with a
  ``<!-- /ai -->`` block form), generated in ``build`` mode and read from the
  committable cache ``.md-doc/ai-cache/`` otherwise (:mod:`.generate`);
- **config keys** -- ``llm*`` settings and ``brief``, the text every request carries;
- **lint rules** and **doctor** lines;
- **editor** -- the AI assistant panel, inline actions and directive status
  (:mod:`.editor` routes, ``static/assistant.js``).

Modules:

- :mod:`.settings` -- resolve the endpoint and switch from user config, project, env, CLI.
- :mod:`.providers` -- OpenAI-compatible, Anthropic, Claude Code and Codex adapters.
- :mod:`.agent` -- the sandboxed authoring agent; :mod:`.handbook` and :mod:`.prompts`.

This module only builds the :class:`~md_doc.api.Plugin`; everything else is imported when
a document, command or the editor first uses it. See ``docs/handbook.md#llm``.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

from md_doc.api import (
    API_VERSION,
    BuildOption,
    ConfigKey,
    Directive,
    DirectiveCall,
    DocumentContext,
    DoctorReport,
    EditorContext,
    EditorExtension,
    LintContext,
    LintMessage,
    Plugin,
)

__version__ = "0.4.0"

PROVIDERS = frozenset({"openai", "anthropic", "claude-code", "codex"})


def _commands() -> Any:
    from .cli import ai

    return ai


def _ai(ctx: DocumentContext, prompt: Any = "", context: Any = "") -> str:
    from .generate import jinja_ai

    return jinja_ai(ctx, prompt, context)


def _expand(call: DirectiveCall, ctx: DocumentContext) -> str | None:
    from .generate import expand_directive

    return expand_directive(call, ctx)


def _lint_config(ctx: LintContext) -> Iterable[LintMessage]:
    from .lint import config_rule

    return config_rule(ctx)


def _lint_directives(ctx: LintContext) -> Iterable[LintMessage]:
    from .lint import directive_rule

    return directive_rule(ctx)


def _doctor(report: DoctorReport) -> None:
    from .doctor import doctor

    doctor(report)


def _routes(ctx: EditorContext) -> Any:
    from .editor import routes

    return routes(ctx)


plugin = Plugin(
    name="llm",
    api=API_VERSION,
    version=__version__,
    description="LLM-assisted authoring: md-doc ai, <!-- ai: --> generation, editor assistant",
    config_keys=(
        ConfigKey("llm", type="bool", doc="Turn the LLM integration on (default false)"),
        ConfigKey(
            "llm_provider",
            type="enum",
            choices=PROVIDERS,
            doc="openai, anthropic, claude-code or codex (user-level only)",
        ),
        ConfigKey("llm_base_url", type="str", doc="Endpoint URL (user-level only)"),
        ConfigKey(
            "llm_api_key_env",
            type="str",
            doc="Name of the variable holding the API key (user-level only)",
        ),
        ConfigKey("llm_model", type="str", doc="Model id"),
        ConfigKey("llm_temperature", type="float", range=(0, 2), doc="Sampling temperature"),
        ConfigKey("llm_max_tokens", type="int", range=(1, 1_000_000), doc="Longest reply"),
        ConfigKey("llm_timeout", type="int", range=(1, 86_400), doc="Seconds per request"),
        ConfigKey("llm_cache", type="bool", doc="Save build-time generations (default true)"),
        ConfigKey("llm_agent_max_steps", type="int", range=(1, 1000), doc="Most agent tool rounds"),
        ConfigKey(
            "brief",
            type="str",
            doc="What the documents are for (audience, tone, house rules); sent to the model",
        ),
    ),
    lint=(_lint_config, _lint_directives),
    commands={"ai": _commands},
    build_options=(
        BuildOption(
            "--ai-refresh",
            help=(
                "Regenerate every <!-- ai: … --> directive and {{ ai() }} call instead of "
                "using cached results (needs llm: true). Implies --force."
            ),
            forces_rebuild=True,
        ),
    ),
    jinja_globals={"ai": _ai},
    directives={
        "ai": Directive(_expand, block=True, doc="Text the model writes at build time (cached)")
    },
    doctor=_doctor,
    editor=EditorExtension(
        routes=_routes,
        static_dir=Path(__file__).parent / "static",
        scripts=("assistant.js",),
        styles=("assistant.css",),
        preview_files=(".md-doc/ai-cache/*.json",),
    ),
)

__all__ = ["plugin"]
