"""Provider adapters behind one small interface.

Messages use a neutral shape, converted per provider::

    {"role": "user", "content": "…"}
    {"role": "assistant", "content": "…", "tool_calls": [ToolCall, …]}
    {"role": "tool", "tool_call_id": "…", "name": "…", "content": "…"}

HTTP goes through :mod:`urllib` (honours ``HTTPS_PROXY`` / ``SSL_CERT_FILE``), so the
integration adds no dependency.
"""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from .settings import LLMConfigError, LLMError, LLMSettings

logger = logging.getLogger(__name__)

Message = dict[str, Any]


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]


@dataclass
class Reply:
    text: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: dict[str, Any] = field(default_factory=dict)


class LLMRequestError(LLMError):
    """The endpoint refused or failed the request."""


class Provider(Protocol):
    settings: LLMSettings
    supports_tools: bool

    def complete(
        self, system: str, messages: list[Message], tools: list[Tool] | None = None
    ) -> Reply: ...


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------

_RETRY_STATUS = {408, 409, 429, 500, 502, 503, 504, 529}


def _post_json(
    url: str,
    body: dict[str, Any],
    headers: dict[str, str],
    *,
    timeout: int,
    key_env: str | None,
    retries: int = 3,
) -> dict[str, Any]:
    data = json.dumps(body).encode("utf-8")
    delay = 1.0
    for attempt in range(retries + 1):
        req = urllib.request.Request(
            url, data=data, method="POST", headers={"Content-Type": "application/json", **headers}
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                result: dict[str, Any] = json.loads(resp.read().decode("utf-8"))
                return result
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:600]
            if exc.code in _RETRY_STATUS and attempt < retries:
                wait = delay
                retry_after = exc.headers.get("retry-after") if exc.headers else None
                if retry_after and retry_after.strip().isdigit():
                    wait = min(float(retry_after), 60.0)
                logger.info("HTTP %s from %s; retrying in %.0fs", exc.code, url, wait)
                time.sleep(wait)
                delay *= 2
                continue
            if exc.code in (401, 403):
                hint = f" Check the key in ${key_env}." if key_env else ""
                raise LLMRequestError(f"{url} refused the request (HTTP {exc.code}).{hint}")
            raise LLMRequestError(f"{url} returned HTTP {exc.code}: {detail}") from None
        except urllib.error.URLError as exc:
            if attempt < retries and isinstance(exc.reason, TimeoutError):
                time.sleep(delay)
                delay *= 2
                continue
            raise LLMRequestError(
                f"Cannot reach {url}: {exc.reason}. Is the endpoint running, and is "
                "llm_base_url right?"
            ) from None
        except TimeoutError:
            if attempt < retries:
                continue
            raise LLMRequestError(f"{url} timed out after {timeout}s (llm_timeout)") from None
        except json.JSONDecodeError as exc:
            raise LLMRequestError(f"{url} did not return JSON: {exc}") from None
    raise LLMRequestError(f"{url}: giving up after {retries + 1} attempts")


def _require_model(settings: LLMSettings) -> None:
    """HTTP providers need a model id: md-doc does not pick one for you."""
    if not settings.model:
        raise LLMConfigError(
            f"Set llm_model for the {settings.provider} provider "
            "(e.g. in ~/.config/md-doc/llm.yml)."
        )


class OpenAICompatible:
    """``POST {base_url}/chat/completions`` — OpenAI and every server that copies it."""

    supports_tools = True

    def __init__(self, settings: LLMSettings) -> None:
        _require_model(settings)
        self.settings = settings

    def _messages(self, system: str, messages: list[Message]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = [{"role": "system", "content": system}] if system else []
        for m in messages:
            if m["role"] == "assistant" and m.get("tool_calls"):
                out.append(
                    {
                        "role": "assistant",
                        "content": m.get("content") or None,
                        "tool_calls": [
                            {
                                "id": c.id,
                                "type": "function",
                                "function": {"name": c.name, "arguments": json.dumps(c.arguments)},
                            }
                            for c in m["tool_calls"]
                        ],
                    }
                )
            elif m["role"] == "tool":
                out.append(
                    {"role": "tool", "tool_call_id": m["tool_call_id"], "content": m["content"]}
                )
            else:
                out.append({"role": m["role"], "content": m["content"]})
        return out

    def complete(
        self, system: str, messages: list[Message], tools: list[Tool] | None = None
    ) -> Reply:
        s = self.settings
        body: dict[str, Any] = {
            "model": s.model,
            "messages": self._messages(system, messages),
            "max_tokens": s.max_tokens,
        }
        if s.temperature is not None:
            body["temperature"] = s.temperature
        if tools:
            body["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": t.description,
                        "parameters": t.parameters,
                    },
                }
                for t in tools
            ]
        headers = {}
        key = s.api_key()
        if key:
            headers["Authorization"] = f"Bearer {key}"
        url = f"{s.resolved_base_url()}/chat/completions"
        data = _post_json(url, body, headers, timeout=s.timeout, key_env=s.resolved_key_env())
        try:
            msg = data["choices"][0]["message"]
        except (KeyError, IndexError, TypeError):
            raise LLMRequestError(f"Unexpected response from {url}: {str(data)[:300]}") from None
        calls = []
        for c in msg.get("tool_calls") or []:
            fn = c.get("function", {})
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {"_raw": fn.get("arguments")}
            calls.append(ToolCall(c.get("id") or fn.get("name", ""), fn.get("name", ""), args))
        return Reply(msg.get("content") or "", calls, data.get("usage") or {})


class Anthropic:
    """``POST {base_url}/v1/messages`` — the Anthropic Messages API."""

    supports_tools = True
    API_VERSION = "2023-06-01"

    def __init__(self, settings: LLMSettings) -> None:
        if not settings.api_key() and not settings.base_url:
            raise LLMConfigError(
                f"Set ${settings.resolved_key_env()} to your Anthropic API key "
                "(or llm_api_key_env to the variable that holds it)."
            )
        _require_model(settings)
        self.settings = settings

    @staticmethod
    def _messages(messages: list[Message]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for m in messages:
            if m["role"] == "tool":
                block = {
                    "type": "tool_result",
                    "tool_use_id": m["tool_call_id"],
                    "content": m["content"],
                }
                if out and out[-1]["role"] == "user" and isinstance(out[-1]["content"], list):
                    out[-1]["content"].append(block)
                else:
                    out.append({"role": "user", "content": [block]})
            elif m["role"] == "assistant" and m.get("tool_calls"):
                blocks: list[dict[str, Any]] = []
                if m.get("content"):
                    blocks.append({"type": "text", "text": m["content"]})
                blocks.extend(
                    {"type": "tool_use", "id": c.id, "name": c.name, "input": c.arguments}
                    for c in m["tool_calls"]
                )
                out.append({"role": "assistant", "content": blocks})
            else:
                out.append({"role": m["role"], "content": m["content"]})
        return out

    def complete(
        self, system: str, messages: list[Message], tools: list[Tool] | None = None
    ) -> Reply:
        s = self.settings
        body: dict[str, Any] = {
            "model": s.model,
            "max_tokens": s.max_tokens,
            "messages": self._messages(messages),
        }
        if system:
            body["system"] = system
        if s.temperature is not None:
            body["temperature"] = s.temperature
        if tools:
            body["tools"] = [
                {"name": t.name, "description": t.description, "input_schema": t.parameters}
                for t in tools
            ]
        headers = {"anthropic-version": self.API_VERSION}
        key = s.api_key()
        if key:
            headers["x-api-key"] = key
        base = s.resolved_base_url() or ""
        url = f"{base}/messages" if base.endswith("/v1") else f"{base}/v1/messages"
        data = _post_json(url, body, headers, timeout=s.timeout, key_env=s.resolved_key_env())
        text: list[str] = []
        calls: list[ToolCall] = []
        for block in data.get("content") or []:
            if block.get("type") == "text":
                text.append(block.get("text", ""))
            elif block.get("type") == "tool_use":
                calls.append(ToolCall(block["id"], block["name"], block.get("input") or {}))
        if not text and not calls and data.get("type") == "error":
            raise LLMRequestError(f"{url}: {data.get('error')}")
        return Reply("".join(text), calls, data.get("usage") or {})


# ---------------------------------------------------------------------------
# Command-line agents (use the person's own Claude Code / Codex login)
# ---------------------------------------------------------------------------


def _flatten(messages: list[Message]) -> str:
    """CLI agents take one prompt: fold a conversation into text."""
    if len(messages) == 1:
        return str(messages[0]["content"])
    parts = []
    for m in messages:
        who = {"user": "User", "assistant": "Assistant"}.get(m["role"], m["role"].title())
        parts.append(f"{who}:\n{m['content']}")
    return "\n\n".join(parts)


def _require_binary(name: str, provider: str) -> str:
    path = shutil.which(name)
    if not path:
        raise LLMConfigError(
            f"llm_provider is '{provider}' but `{name}` is not on PATH. Install it and log in."
        )
    return path


class ClaudeCodeCLI:
    """``claude -p`` with every tool disabled, for plain completions."""

    supports_tools = False
    binary = "claude"

    def __init__(self, settings: LLMSettings) -> None:
        self.settings = settings
        self.path = _require_binary(self.binary, settings.provider)

    def command(self, system: str) -> list[str]:
        cmd = [self.path, "-p", "--output-format", "json", "--tools", ""]
        if system:
            cmd += ["--system-prompt", system]
        if self.settings.model:
            cmd += ["--model", self.settings.model]
        return cmd

    def complete(
        self, system: str, messages: list[Message], tools: list[Tool] | None = None
    ) -> Reply:
        proc = _run(self.command(system), _flatten(messages), self.settings.timeout)
        try:
            data = json.loads(proc.stdout)
        except json.JSONDecodeError:
            return Reply(proc.stdout.strip())
        if isinstance(data, list):  # some versions print the whole event list
            data = next((d for d in reversed(data) if d.get("type") == "result"), {})
        if data.get("is_error"):
            raise LLMRequestError(f"claude: {data.get('result') or data}")
        return Reply(str(data.get("result", "")).strip(), [], data.get("usage") or {})


class CodexCLI:
    """``codex exec`` in a read-only sandbox, for plain completions."""

    supports_tools = False
    binary = "codex"

    def __init__(self, settings: LLMSettings) -> None:
        self.settings = settings
        self.path = _require_binary(self.binary, settings.provider)

    def complete(
        self, system: str, messages: list[Message], tools: list[Tool] | None = None
    ) -> Reply:
        prompt = _flatten(messages)
        if system:
            prompt = f"{system}\n\n---\n\n{prompt}"
        with tempfile.TemporaryDirectory() as tmp:
            last = Path(tmp) / "last.txt"
            cmd = [
                self.path,
                "exec",
                "--sandbox",
                "read-only",
                "--skip-git-repo-check",
                "--cd",
                tmp,
                "--output-last-message",
                str(last),
            ]
            if self.settings.model:
                cmd += ["--model", self.settings.model]
            cmd.append("-")  # prompt on stdin
            proc = _run(cmd, prompt, self.settings.timeout)
            text = last.read_text(encoding="utf-8") if last.exists() else proc.stdout
        return Reply(text.strip())


def _run(cmd: list[str], stdin: str, timeout: int) -> subprocess.CompletedProcess[str]:
    try:
        proc = subprocess.run(
            cmd, input=stdin, capture_output=True, text=True, timeout=timeout, check=False
        )
    except subprocess.TimeoutExpired:
        raise LLMRequestError(f"`{Path(cmd[0]).name}` timed out after {timeout}s") from None
    if proc.returncode != 0:
        raise LLMRequestError(
            f"`{Path(cmd[0]).name}` exited {proc.returncode}: "
            f"{(proc.stderr or proc.stdout).strip()[:600]}"
        )
    return proc


def get_provider(settings: LLMSettings) -> Provider:
    """Return the adapter for *settings* (the ``llm`` switch is checked by callers)."""
    if settings.provider == "openai":
        return OpenAICompatible(settings)
    if settings.provider == "anthropic":
        return Anthropic(settings)
    if settings.provider == "claude-code":
        return ClaudeCodeCLI(settings)
    return CodexCLI(settings)
