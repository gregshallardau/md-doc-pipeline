"""Provider adapters against a local mock server and fake CLI binaries (no network)."""

from __future__ import annotations

import json
import os
import stat

import pytest

from md_doc_llm.providers import (
    Anthropic,
    ClaudeCodeCLI,
    CodexCLI,
    LLMRequestError,
    OpenAICompatible,
    Tool,
    ToolCall,
)
from md_doc_llm.settings import LLMConfigError, resolve_settings

from llm_helpers import openai_text

TOOL = Tool("lint", "Lint a path", {"type": "object", "properties": {"path": {"type": "string"}}})


def _settings(**kw):
    return resolve_settings({}, {"llm": True, **kw})


class TestOpenAI:
    def test_text_and_auth(self, mock_server, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
        mock_server.responses.append((200, openai_text("pong")))
        p = OpenAICompatible(_settings(llm_base_url=mock_server.url + "/v1", llm_model="m"))
        reply = p.complete("sys", [{"role": "user", "content": "ping"}])
        assert reply.text == "pong"
        req = mock_server.requests[0]
        assert req["path"] == "/v1/chat/completions"
        assert {k.lower(): v for k, v in req["headers"].items()}[
            "authorization"
        ] == "Bearer sk-test"
        assert req["body"]["messages"][0] == {"role": "system", "content": "sys"}
        assert req["body"]["model"] == "m"

    def test_tool_calls_round_trip(self, mock_server):
        mock_server.responses.append(
            (
                200,
                {
                    "choices": [
                        {
                            "message": {
                                "content": None,
                                "tool_calls": [
                                    {
                                        "id": "c1",
                                        "type": "function",
                                        "function": {
                                            "name": "lint",
                                            "arguments": '{"path": "a.md"}',
                                        },
                                    }
                                ],
                            }
                        }
                    ]
                },
            )
        )
        p = OpenAICompatible(_settings(llm_base_url=mock_server.url, llm_model="m"))
        reply = p.complete("", [{"role": "user", "content": "x"}], [TOOL])
        assert reply.tool_calls[0].name == "lint" and reply.tool_calls[0].arguments == {
            "path": "a.md"
        }
        assert mock_server.requests[0]["body"]["tools"][0]["function"]["name"] == "lint"
        sent_headers = {k.lower() for k in mock_server.requests[0]["headers"]}
        assert "authorization" not in sent_headers  # no key: none sent

        mock_server.responses.append((200, openai_text("done")))
        history = [
            {"role": "user", "content": "x"},
            {"role": "assistant", "content": "", "tool_calls": reply.tool_calls},
            {"role": "tool", "tool_call_id": "c1", "name": "lint", "content": "clean"},
        ]
        p.complete("", history, [TOOL])
        sent = mock_server.requests[1]["body"]["messages"]
        assert sent[1]["tool_calls"][0]["function"]["arguments"] == '{"path": "a.md"}'
        assert sent[2] == {"role": "tool", "tool_call_id": "c1", "content": "clean"}

    def test_retries_429(self, mock_server, monkeypatch):
        monkeypatch.setattr("md_doc_llm.providers.time.sleep", lambda _s: None)
        mock_server.responses += [(429, {"error": "slow down"}), (200, openai_text("ok"))]
        p = OpenAICompatible(_settings(llm_base_url=mock_server.url, llm_model="m"))
        assert p.complete("", [{"role": "user", "content": "x"}]).text == "ok"
        assert len(mock_server.requests) == 2

    def test_401_names_the_variable(self, mock_server):
        mock_server.responses.append((401, {"error": "bad key"}))
        p = OpenAICompatible(_settings(llm_base_url=mock_server.url, llm_model="m"))
        with pytest.raises(LLMRequestError, match=r"\$OPENAI_API_KEY"):
            p.complete("", [{"role": "user", "content": "x"}])

    def test_unreachable(self):
        p = OpenAICompatible(_settings(llm_base_url="http://127.0.0.1:9", llm_model="m"))
        with pytest.raises(LLMRequestError, match="Cannot reach"):
            p.complete("", [{"role": "user", "content": "x"}])

    def test_model_required(self):
        with pytest.raises(LLMConfigError, match="llm_model"):
            OpenAICompatible(_settings())


class TestAnthropic:
    def test_messages_and_tools(self, mock_server, monkeypatch):
        monkeypatch.setenv("ANTHROPIC_API_KEY", "ak")
        mock_server.responses.append(
            (
                200,
                {
                    "content": [
                        {"type": "text", "text": "Checking."},
                        {"type": "tool_use", "id": "t1", "name": "lint", "input": {"path": "."}},
                    ],
                    "usage": {"input_tokens": 3},
                },
            )
        )
        p = Anthropic(
            _settings(llm_provider="anthropic", llm_base_url=mock_server.url, llm_model="m")
        )
        history = [
            {"role": "user", "content": "go"},
            {"role": "assistant", "content": "", "tool_calls": [ToolCall("a", "lint", {})]},
            {"role": "tool", "tool_call_id": "a", "name": "lint", "content": "r1"},
        ]
        reply = p.complete("sys", history, [TOOL])
        assert reply.text == "Checking." and reply.tool_calls[0].id == "t1"
        req = mock_server.requests[0]
        headers = {k.lower(): v for k, v in req["headers"].items()}
        assert req["path"] == "/v1/messages"
        assert headers["x-api-key"] == "ak"
        assert headers["anthropic-version"]
        body = req["body"]
        assert body["system"] == "sys" and body["model"] == "m"
        assert body["tools"][0]["input_schema"]["type"] == "object"
        assert body["messages"][1]["content"][0]["type"] == "tool_use"
        assert body["messages"][2] == {
            "role": "user",
            "content": [{"type": "tool_result", "tool_use_id": "a", "content": "r1"}],
        }

    def test_key_required_for_default_endpoint(self):
        with pytest.raises(LLMConfigError, match="ANTHROPIC_API_KEY"):
            Anthropic(_settings(llm_provider="anthropic"))

    def test_model_required(self, monkeypatch):
        monkeypatch.setenv("ANTHROPIC_API_KEY", "ak")
        with pytest.raises(LLMConfigError, match="llm_model for the anthropic provider"):
            Anthropic(_settings(llm_provider="anthropic"))


def _fake_bin(tmp_path, monkeypatch, name: str, script: str):
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    exe = bindir / name
    exe.write_text("#!/usr/bin/env python3\n" + script)
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{bindir}{os.pathsep}{os.environ['PATH']}")
    return tmp_path / "argv.json"


class TestCLIProviders:
    def test_claude_code(self, tmp_path, monkeypatch):
        log = _fake_bin(
            tmp_path,
            monkeypatch,
            "claude",
            "import json, sys\n"
            f"json.dump({{'argv': sys.argv[1:], 'stdin': sys.stdin.read()}}, open({str(tmp_path / 'argv.json')!r}, 'w'))\n"
            "print(json.dumps({'type': 'result', 'result': ' hello ', 'is_error': False}))\n",
        )
        p = ClaudeCodeCLI(_settings(llm_provider="claude-code", llm_model="cli-model"))
        assert p.complete("be brief", [{"role": "user", "content": "hi"}]).text == "hello"
        seen = json.loads(log.read_text())
        assert seen["argv"][:5] == ["-p", "--output-format", "json", "--tools", ""]
        assert "--system-prompt" in seen["argv"] and "cli-model" in seen["argv"]
        assert seen["stdin"] == "hi"

    def test_codex(self, tmp_path, monkeypatch):
        _fake_bin(
            tmp_path,
            monkeypatch,
            "codex",
            "import sys\n"
            "argv = sys.argv[1:]\n"
            "assert argv[0] == 'exec' and 'read-only' in argv and argv[-1] == '-'\n"
            "out = argv[argv.index('--output-last-message') + 1]\n"
            "open(out, 'w').write('answer: ' + sys.stdin.read().split('---')[0].strip())\n",
        )
        p = CodexCLI(_settings(llm_provider="codex"))
        assert p.complete("SYS", [{"role": "user", "content": "q"}]).text == "answer: SYS"

    def test_missing_binary(self, monkeypatch):
        monkeypatch.setenv("PATH", "/nonexistent")
        with pytest.raises(LLMConfigError, match="not on PATH"):
            ClaudeCodeCLI(_settings(llm_provider="claude-code"))

    def test_cli_failure(self, tmp_path, monkeypatch):
        _fake_bin(
            tmp_path, monkeypatch, "claude", "import sys\nsys.stderr.write('nope')\nsys.exit(2)\n"
        )
        p = ClaudeCodeCLI(_settings(llm_provider="claude-code"))
        with pytest.raises(LLMRequestError, match="exited 2: nope"):
            p.complete("", [{"role": "user", "content": "x"}])
