"""Resolve LLM settings from user config, the project cascade, env vars and CLI flags.

Precedence (later wins): built-in defaults < user file (``~/.config/md-doc/llm.yml``)
< project ``_meta.yml`` cascade and frontmatter < ``MD_DOC_LLM_*`` env vars < CLI flags.

*Connection* keys (provider, base URL, key variable) are honoured only from user-level
sources. A cloned workspace that sets ``llm_base_url`` could otherwise receive the
user's API key, or make a build launch a CLI agent; those keys are ignored with a warning.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import yaml

from md_doc.api import coerce_bool

logger = logging.getLogger(__name__)

PROVIDERS = ("openai", "anthropic", "claude-code", "codex")
HTTP_PROVIDERS = ("openai", "anthropic")
CLI_PROVIDERS = ("claude-code", "codex")

#: Keys that say *where* requests go and *which* secret they carry: user-level only.
CONNECTION_KEYS = frozenset({"llm_provider", "llm_base_url", "llm_api_key_env"})

#: Every ``llm*`` config key (documented in the handbook key index).
LLM_KEYS = frozenset(
    {
        "llm",
        "llm_provider",
        "llm_base_url",
        "llm_api_key_env",
        "llm_model",
        "llm_temperature",
        "llm_max_tokens",
        "llm_timeout",
        "llm_cache",
        "llm_agent_max_steps",
    }
)

DEFAULT_BASE_URLS = {
    "openai": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com",
}
DEFAULT_KEY_ENVS = {"openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}

#: Environment variable → config key.
ENV_VARS = {
    "MD_DOC_LLM": "llm",
    "MD_DOC_LLM_PROVIDER": "llm_provider",
    "MD_DOC_LLM_BASE_URL": "llm_base_url",
    "MD_DOC_LLM_API_KEY_ENV": "llm_api_key_env",
    "MD_DOC_LLM_MODEL": "llm_model",
    "MD_DOC_LLM_TEMPERATURE": "llm_temperature",
    "MD_DOC_LLM_MAX_TOKENS": "llm_max_tokens",
    "MD_DOC_LLM_TIMEOUT": "llm_timeout",
    "MD_DOC_LLM_CACHE": "llm_cache",
    "MD_DOC_LLM_AGENT_MAX_STEPS": "llm_agent_max_steps",
}

_warned: set[str] = set()


class LLMError(Exception):
    """Base class for LLM integration errors (shown to the user without a traceback)."""


class LLMConfigError(LLMError):
    """The settings are incomplete or invalid."""


class LLMDisabledError(LLMError):
    """The ``llm`` switch is off."""

    def __init__(self) -> None:
        super().__init__(
            "LLM integration is off. Turn it on with `llm: true` in "
            f"{user_config_path()} (or a _meta.yml / frontmatter), or set MD_DOC_LLM=1. "
            "See docs/handbook.md#llm."
        )


@dataclass(frozen=True)
class LLMSettings:
    enabled: bool = False
    provider: str = "openai"
    model: str | None = None
    base_url: str | None = None
    api_key_env: str | None = None
    temperature: float | None = None
    max_tokens: int = 8192
    timeout: int = 300
    cache: bool = True
    agent_max_steps: int = 30
    #: key → where its value came from (default | user | project | env | cli)
    sources: dict[str, str] = field(default_factory=dict, compare=False)

    @property
    def is_http(self) -> bool:
        return self.provider in HTTP_PROVIDERS

    def resolved_base_url(self) -> str | None:
        return (self.base_url or DEFAULT_BASE_URLS.get(self.provider) or "").rstrip("/") or None

    def resolved_key_env(self) -> str | None:
        return self.api_key_env or DEFAULT_KEY_ENVS.get(self.provider)

    def api_key(self) -> str | None:
        name = self.resolved_key_env()
        return os.environ.get(name) or None if name else None

    def label(self) -> str:
        return f"{self.provider}" + (f" · {self.model}" if self.model else "")

    def require_enabled(self) -> "LLMSettings":
        if not self.enabled:
            raise LLMDisabledError()
        return self


def user_config_path() -> Path:
    explicit = os.environ.get("MD_DOC_LLM_CONFIG")
    if explicit:
        return Path(explicit).expanduser()
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base).expanduser() / "md-doc" / "llm.yml"


def load_user_config() -> dict[str, Any]:
    path = user_config_path()
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, yaml.YAMLError) as exc:
        raise LLMConfigError(f"Cannot read {path}: {exc}") from exc
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise LLMConfigError(f"{path} must be a mapping of llm_* keys")
    return data


def _warn_once(message: str) -> None:
    if message not in _warned:
        _warned.add(message)
        logger.warning(message)


def _apply(
    values: dict[str, Any], layer: Mapping[str, Any], source: str, sources: dict[str, str]
) -> None:
    for key, value in layer.items():
        if key in LLM_KEYS and value is not None:
            values[key] = value
            sources[key] = source


def _to_int(key: str, value: Any, low: int, high: int) -> int:
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError):
        raise LLMConfigError(f"'{key}' must be a whole number, got {value!r}") from None
    if not low <= number <= high:
        raise LLMConfigError(f"'{key}' must be from {low} to {high}, got {number}")
    return number


def resolve_settings(
    project_config: Mapping[str, Any] | None = None,
    overrides: Mapping[str, Any] | None = None,
    *,
    user_config: Mapping[str, Any] | None = None,
    environ: Mapping[str, str] | None = None,
) -> LLMSettings:
    """Merge every source into one :class:`LLMSettings` (see the module docstring)."""
    env: Mapping[str, str] = os.environ if environ is None else environ
    values: dict[str, Any] = {}
    sources: dict[str, str] = {}

    _apply(values, load_user_config() if user_config is None else user_config, "user", sources)

    project = {k: v for k, v in (project_config or {}).items() if k in LLM_KEYS}
    for key in sorted(CONNECTION_KEYS & project.keys()):
        _warn_once(
            f"Ignoring '{key}' from project config: connection settings are only read from "
            f"{user_config_path()}, MD_DOC_LLM_* environment variables or CLI flags."
        )
        project.pop(key)
    _apply(values, project, "project", sources)

    _apply(values, {ENV_VARS[k]: v for k, v in env.items() if k in ENV_VARS}, "env", sources)
    _apply(values, {k: v for k, v in (overrides or {}).items() if v is not None}, "cli", sources)

    provider = str(values.get("llm_provider") or "openai").strip().lower()
    if provider in {"claude", "claude_code", "claudecode"}:
        provider = "claude-code"
    if provider not in PROVIDERS:
        raise LLMConfigError(f"Unknown llm_provider '{provider}'; expected one of {PROVIDERS}")

    temperature = values.get("llm_temperature")
    if temperature is not None:
        try:
            temperature = float(temperature)
        except (TypeError, ValueError):
            raise LLMConfigError(
                f"'llm_temperature' must be a number, got {temperature!r}"
            ) from None
        if not 0 <= temperature <= 2:
            raise LLMConfigError("'llm_temperature' must be from 0 to 2")

    model = values.get("llm_model")
    settings = LLMSettings(
        enabled=coerce_bool(values.get("llm"), False),
        provider=provider,
        model=str(model) if model else None,
        base_url=str(values["llm_base_url"]) if values.get("llm_base_url") else None,
        api_key_env=str(values["llm_api_key_env"]) if values.get("llm_api_key_env") else None,
        temperature=temperature,
        max_tokens=_to_int("llm_max_tokens", values.get("llm_max_tokens", 8192), 1, 1_000_000),
        timeout=_to_int("llm_timeout", values.get("llm_timeout", 300), 1, 86_400),
        cache=coerce_bool(values.get("llm_cache"), True),
        agent_max_steps=_to_int(
            "llm_agent_max_steps", values.get("llm_agent_max_steps", 30), 1, 1000
        ),
        sources=sources,
    )
    return settings


def with_overrides(settings: LLMSettings, **changes: Any) -> LLMSettings:
    return replace(settings, **changes)
