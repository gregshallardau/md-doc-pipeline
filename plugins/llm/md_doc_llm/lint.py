"""``md-doc lint`` rules of the llm plugin.

- ``<!-- ai: … -->`` options and prompts (the core checks the comment syntax);
- documents that use ``ai`` generation while the LLM is off and nothing is cached;
- secrets and connection settings in a project's config (they are user-level only).
"""

from __future__ import annotations

import re
from collections.abc import Iterable

import jinja2
from jinja2 import nodes
from md_doc.api import LintContext, LintMessage, find_directives

from .generate import cache_entries, directive_problems
from .settings import CONNECTION_KEYS, LLMError, resolve_settings, user_config_path

_CALLS_AI_RE = re.compile(r"(\{\{|\{%)[^}]*?\bai\s*\(", re.DOTALL)


def _calls_ai(body: str) -> bool:
    """Whether Jinja would call ``ai(…)`` in *body* (not inside ``{% raw %}``)."""
    if not _CALLS_AI_RE.search(body):
        return False
    try:
        tree = jinja2.Environment().parse(body)
    except jinja2.TemplateSyntaxError:
        return True  # the core reports the syntax error; assume the call is real
    return any(
        isinstance(call.node, nodes.Name) and call.node.name == "ai"
        for call in tree.find_all(nodes.Call)
    )


def _is_secret(key: object) -> bool:
    return isinstance(key, str) and (key == "api_key" or key.endswith("_api_key"))


def config_rule(ctx: LintContext) -> Iterable[LintMessage]:
    """API keys written in config, and connection keys a project cannot set."""
    own = set(ctx.frontmatter)
    for key in sorted(k for k in ctx.config if _is_secret(k)):
        where = "frontmatter" if key in own else "a _meta.yml above this document"
        yield LintMessage(
            "error",
            f"'{key}' in {where} looks like a secret — never store API keys in config. Put "
            "the key in an environment variable and name it with llm_api_key_env in "
            f"{user_config_path()}.",
        )
    for key in sorted(CONNECTION_KEYS & set(ctx.config)):
        where = "frontmatter" if key in own else "a _meta.yml above this document"
        yield LintMessage(
            "warning",
            f"'{key}' in {where} is ignored: connection settings are read only from "
            f"{user_config_path()} or MD_DOC_LLM_* environment variables "
            "(docs/handbook.md#llm-setup).",
        )


def directive_rule(ctx: LintContext) -> Iterable[LintMessage]:
    """Bad ``ai`` options or prompts, and ``ai`` parts that will render empty."""
    calls, _syntax = find_directives(
        ctx.body, "ai", block=True, first_line=ctx.body_start_line
    )  # the core reports syntax problems itself
    for call in calls:
        for problem in directive_problems(call):
            if "{{" in call.argument or "{%" in call.argument:
                break  # Jinja fills the prompt in at render time
            yield LintMessage("error", problem, call.line)
    if not calls and not _calls_ai(ctx.body):
        return
    try:
        enabled = resolve_settings(ctx.config).enabled
    except LLMError as exc:
        yield LintMessage("error", f"LLM settings: {exc}")
        return
    if enabled:
        return
    try:
        rel = ctx.doc_path.resolve().relative_to(ctx.repo_root.resolve()).as_posix()
    except ValueError:
        rel = str(ctx.doc_path)
    if not any(entry.get("doc") == rel for _path, entry in cache_entries(ctx.repo_root)):
        yield LintMessage(
            "warning",
            "uses ai generation but the LLM is off and nothing is cached for this document "
            "— those parts will render empty (block directives keep their text). Set "
            "`llm: true` or build where the cache is available.",
        )


RULES = (config_rule, directive_rule)
