"""Fakes for the llm plugin tests: a local mock endpoint and scripted providers.

No test makes a real network call: HTTP tests talk to :class:`MockServer` on 127.0.0.1,
and everything else replaces `md_doc_llm.providers.get_provider` with a fake.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from md_doc_llm.providers import Reply, ToolCall


class MockServer:
    """A local HTTP server answering with queued (status, json) responses."""

    def __init__(self) -> None:
        self.responses: list[tuple[int, dict[str, Any]]] = []
        self.requests: list[dict[str, Any]] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length) or b"{}")
                outer.requests.append(
                    {"path": self.path, "headers": dict(self.headers), "body": body}
                )
                status, payload = outer.responses.pop(0) if outer.responses else (500, {})
                data = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args: Any) -> None:
                pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def close(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


def openai_text(text: str) -> dict[str, Any]:
    return {"choices": [{"message": {"role": "assistant", "content": text}}], "usage": {}}


class ScriptedProvider:
    """Returns queued replies; records every (system, messages, tools) call."""

    supports_tools = True

    def __init__(self, replies: list[Reply | str]) -> None:
        self.replies = [Reply(r) if isinstance(r, str) else r for r in replies]
        self.calls: list[dict[str, Any]] = []

    def complete(self, system, messages, tools=None):
        self.calls.append(
            {"system": system, "messages": [dict(m) for m in messages], "tools": tools}
        )
        if not self.replies:
            return Reply("(script exhausted)")
        return self.replies.pop(0)


def call(name: str, **args: Any) -> Reply:
    return Reply("", [ToolCall(f"id-{name}", name, args)])
