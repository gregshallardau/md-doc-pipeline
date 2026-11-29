"""Optional LLM integration (off unless ``llm: true``).

- :mod:`.settings` — resolve the endpoint and switch from user config, project, env, CLI.
- :mod:`.providers` — OpenAI-compatible, Anthropic, Claude Code and Codex adapters.
- :mod:`.agent` — the authoring agent behind ``md-doc ai``.
- :mod:`.generate` — build-time ``<!-- ai: … -->`` directives and their cache.

See ``docs/handbook.md#llm``.
"""

from .settings import (
    LLMConfigError,
    LLMDisabledError,
    LLMError,
    LLMSettings,
    resolve_settings,
    user_config_path,
)

__all__ = [
    "LLMConfigError",
    "LLMDisabledError",
    "LLMError",
    "LLMSettings",
    "resolve_settings",
    "user_config_path",
]
