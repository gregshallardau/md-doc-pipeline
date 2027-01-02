"""The llm plugin's lines in ``md-doc doctor``: where settings come from, never a request."""

from __future__ import annotations

import shutil
from pathlib import Path

from md_doc.api import DoctorReport, load_config

from .settings import LLMError, resolve_settings, user_config_path


def doctor(report: DoctorReport) -> None:
    """Report the LLM settings for the current folder (informational; never fails)."""
    from . import handbook

    report.section("LLM", "optional")
    cfg = user_config_path()
    report.info(f"user config {cfg}" + ("" if cfg.exists() else " (not present)"))
    if not handbook.available():
        report.warn(f"handbook not found (set ${handbook.HANDBOOK_ENV}); the agent reads it")
    try:
        cwd = Path.cwd()
        settings = resolve_settings(load_config(cwd) if cwd.exists() else {})
    except LLMError as exc:
        report.warn(str(exc))
        return
    if not settings.enabled:
        report.info("off — set `llm: true` to enable (docs/handbook.md#llm)")
        return
    report.ok(f"on: {settings.label()}")
    if settings.is_http:
        if not settings.model:
            report.warn("llm_model is not set: name the model to use")
        env = settings.resolved_key_env()
        state = "set" if settings.api_key() else "not set"
        line = f"endpoint {settings.resolved_base_url()} · ${env} {state}"
        if settings.api_key() or settings.provider == "openai":
            report.ok(line)  # an OpenAI-compatible server may need no key
        else:
            report.warn(line)
    else:
        exe = "claude" if settings.provider == "claude-code" else "codex"
        found = shutil.which(exe)
        if found:
            report.ok(f"`{exe}` at {found}")
        else:
            report.warn(f"`{exe}` not found on PATH")
    report.info("run `md-doc ai ping` to test the connection")
