"""AI assistant APIs: snapshot isolation, proposals, inline actions, briefs, directives."""

from __future__ import annotations

import json
import os
import time

import pytest
from fastapi.testclient import TestClient

from md_doc.llm.providers import Reply, ToolCall
from md_doc_web_editor.server import create_app


@pytest.fixture(autouse=True)
def llm_env(tmp_path_factory, monkeypatch):
    """No real user settings, keys or network during these tests."""
    from md_doc.llm import settings as llm_settings

    for name in list(os.environ):
        if name.startswith("MD_DOC_LLM") or name in {"OPENAI_API_KEY", "ANTHROPIC_API_KEY"}:
            monkeypatch.delenv(name, raising=False)
    cfg = tmp_path_factory.mktemp("llmcfg") / "llm.yml"
    monkeypatch.setenv("MD_DOC_LLM_CONFIG", str(cfg))
    llm_settings._warned.clear()
    return cfg


class Scripted:
    """Fake provider: replays queued replies, records what it was sent."""

    supports_tools = True

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def complete(self, system, messages, tools=None):
        self.calls.append(
            {"system": system, "messages": [dict(m) for m in messages], "tools": tools}
        )
        if not self.replies:
            return Reply("done")
        reply = self.replies.pop(0)
        return Reply(reply) if isinstance(reply, str) else reply


def tool(name, **args):
    return Reply("", [ToolCall(f"id-{name}-{time.monotonic_ns()}", name, args)])


@pytest.fixture
def project(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / "_brief.md").write_text("Acme Ltd. UK English, board readers.\n")
    workspace = tmp_path / "documents"
    (workspace / "clients").mkdir(parents=True)
    (workspace / "clients" / "_brief.md").write_text(
        "---\ntitle: Clients\n---\nOne folder per client.\n"
    )
    (workspace / "clients" / "letter.md").write_text("# Letter\n\nWe recieved it.\n")
    (workspace / "notes.txt").write_text("Revenue up 12%.\n")
    return workspace


@pytest.fixture
def on(llm_env):
    llm_env.write_text("llm: true\nllm_provider: openai\nllm_model: fake\n")


@pytest.fixture
def fake(monkeypatch):
    holder = {"provider": Scripted([])}
    monkeypatch.setattr("md_doc.llm.providers.get_provider", lambda s: holder["provider"])
    return holder


def client(project):
    return TestClient(create_app(project))


def wait(c, job_id, timeout=20):
    deadline = time.time() + timeout
    while time.time() < deadline:
        data = c.get(f"/api/ai/jobs/{job_id}").json()
        if data["state"] not in {"queued", "running"}:
            return data
        time.sleep(0.05)
    raise AssertionError("job did not finish")


class TestStatus:
    def test_off(self, project):
        data = client(project).get("/api/ai/status").json()
        assert data["enabled"] is False and data["userConfig"].endswith("llm.yml")

    def test_on_never_returns_the_key(self, project, llm_env, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-super-secret")
        llm_env.write_text("llm: true\nllm_model: m\n")
        data = client(project).get("/api/ai/status").json()
        assert data["enabled"] and data["keySet"] and data["keyVariable"] == "OPENAI_API_KEY"
        assert "sk-super-secret" not in json.dumps(data)

    @pytest.mark.parametrize(
        "method, url, body",
        [
            ("post", "/api/ai/ping", None),
            ("post", "/api/ai/inline", {"action": "shorten", "text": "x"}),
            ("post", "/api/ai/jobs", {"task": "hi"}),
            ("post", "/api/ai/generate", {"path": "clients/letter.md"}),
        ],
    )
    def test_ai_routes_refuse_when_off(self, project, method, url, body):
        response = getattr(client(project), method)(url, json=body)
        assert response.status_code == 409 and "llm: true" in response.json()["detail"]

    def test_ping(self, project, on, fake):
        fake["provider"] = Scripted(["pong"])
        assert client(project).post("/api/ai/ping").json()["reply"] == "pong"


class TestBrief:
    def test_cascade_with_ai_off(self, project):
        data = client(project).get("/api/brief", params={"path": "clients/letter.md"}).json()
        assert [layer["folder"] for layer in data["layers"]] == [".", "documents/clients"]
        assert data["layers"][0]["path"] == "project:_brief.md"
        assert data["layers"][1]["path"] == "clients/_brief.md"
        assert data["create"] is None

    def test_offers_create(self, project):
        data = client(project).get("/api/brief", params={"path": "notes.txt"}).json()
        assert data["create"] == "_brief.md"


class TestInline:
    def test_replacement_with_brief(self, project, on, fake):
        fake["provider"] = Scripted(["```\nShort.\n```"])
        r = client(project).post(
            "/api/ai/inline",
            json={"action": "shorten", "text": "A long passage.", "path": "clients/letter.md"},
        )
        assert r.json() == {"replacement": "Short."}
        call = fake["provider"].calls[0]
        assert "One folder per client" in call["system"] and "UK English" in call["system"]
        assert "A long passage." in call["messages"][0]["content"]

    def test_explain_answers(self, project, on, fake):
        fake["provider"] = Scripted(["It greets."])
        r = client(project).post("/api/ai/inline", json={"action": "explain", "text": "Hi"})
        assert r.json() == {"answer": "It greets."}

    def test_rewrite_needs_instruction(self, project, on, fake):
        r = client(project).post("/api/ai/inline", json={"action": "rewrite", "text": "Hi"})
        assert r.status_code == 400


class TestAgentJobs:
    def test_proposals_never_touch_disk(self, project, on, fake):
        original = (project / "clients/letter.md").read_text()
        fake["provider"] = Scripted(
            [
                tool("read_file", path="documents/clients/letter.md"),
                tool(
                    "edit_file",
                    path="documents/clients/letter.md",
                    old_text="recieved",
                    new_text="{~~recieved~>received~~}",
                ),
                tool("write_file", path="documents/clients/summary.md", content="# Summary\n"),
                tool("write_file", path="documents/clients/data.csv", content="a,b\n"),
                tool("lint", path="documents/clients/letter.md"),
                "Fixed one spelling and added a summary.",
            ]
        )
        c = client(project)
        buffers = {"clients/letter.md": "# Letter\n\nWe recieved it today.\n"}
        start = c.post(
            "/api/ai/jobs",
            json={"preset": "review", "path": "clients/letter.md", "buffers": buffers},
        )
        assert start.status_code == 202
        data = wait(c, start.json()["id"])
        assert data["state"] == "done", data
        assert data["answer"].startswith("Fixed one spelling")
        by_path = {p["path"]: p for p in data["proposals"]}
        letter = by_path["clients/letter.md"]
        assert letter["status"] == "modified"
        assert letter["base"] == buffers["clients/letter.md"]  # the unsaved buffer
        assert "{~~recieved~>received~~} it today." in letter["content"]
        assert by_path["clients/summary.md"]["status"] == "added"
        assert by_path["clients/summary.md"]["creatable"] is True
        assert by_path["clients/data.csv"]["creatable"] is False
        # nothing written to the real project
        assert (project / "clients/letter.md").read_text() == original
        assert not (project / "clients/summary.md").exists()
        kinds = [e["type"] for e in data["events"]]
        assert kinds.count("tool") >= 4 and kinds[-1] == "done"
        task = fake["provider"].calls[0]["messages"][0]["content"]
        assert "CriticMarkup" in task and "documents/clients/letter.md" in task

    def test_writes_outside_scope_are_refused(self, project, on, fake):
        fake["provider"] = Scripted(
            [tool("write_file", path="documents/notes.md", content="x"), "ok"]
        )
        c = client(project)
        job = c.post(
            "/api/ai/jobs", json={"task": "write", "path": "clients/letter.md", "scope": "folder"}
        ).json()
        data = wait(c, job["id"])
        assert data["proposals"] == []
        assert any(e["type"] == "tool_error" for e in data["events"])

    def test_conversation_continues(self, project, on, fake):
        fake["provider"] = Scripted(["First answer.", "Second answer."])
        c = client(project)
        first = wait(c, c.post("/api/ai/jobs", json={"preset": "ask", "task": "Q1"}).json()["id"])
        second = wait(
            c,
            c.post(
                "/api/ai/jobs",
                json={"preset": "ask", "task": "Q2", "conversation": first["conversation"]},
            ).json()["id"],
        )
        assert second["answer"] == "Second answer."
        sent = fake["provider"].calls[1]["messages"]
        assert sent[1]["content"] == "First answer." and "Q2" in sent[-1]["content"]

    def test_ask_is_read_only(self, project, on, fake):
        fake["provider"] = Scripted(["12%."])
        c = client(project)
        wait(c, c.post("/api/ai/jobs", json={"preset": "ask", "task": "Growth?"}).json()["id"])
        names = {t.name for t in fake["provider"].calls[0]["tools"]}
        assert "write_file" not in names

    def test_fix_includes_lint_issues(self, project, on, fake):
        fake["provider"] = Scripted(["ok"])
        c = client(project)
        issues = [{"path": "clients/letter.md", "severity": "warning", "message": "Odd thing"}]
        wait(c, c.post("/api/ai/jobs", json={"preset": "fix", "lint_issues": issues}).json()["id"])
        assert "Odd thing" in fake["provider"].calls[0]["messages"][0]["content"]

    def test_cancel(self, project, on, monkeypatch):
        import threading

        gate = threading.Event()

        class Slow(Scripted):
            def complete(self, *a, **k):
                gate.wait(5)
                return tool("list_files")

        monkeypatch.setattr("md_doc.llm.providers.get_provider", lambda s: Slow([]))
        c = client(project)
        job = c.post("/api/ai/jobs", json={"task": "loop"}).json()
        assert c.delete(f"/api/ai/jobs/{job['id']}").json() == {"ok": True}
        gate.set()
        assert wait(c, job["id"])["state"] == "cancelled"

    def test_buffer_limit(self, project, on, fake):
        buffers = {f"b{i}.md": "x" for i in range(101)}
        assert (
            client(project).post("/api/ai/jobs", json={"task": "x", "buffers": buffers}).status_code
            == 413
        )


DOC = "# Q3\n\nRevenue rose 12%.\n\n<!-- ai: Summarise for the board -->\n"


class TestDirectives:
    def test_missing_then_generated(self, project, on, fake):
        (project / "q3.md").write_text(DOC)
        fake["provider"] = Scripted(["Board summary: up 12%."])
        c = client(project)
        scan = c.post("/api/ai/directives", json={"path": "q3.md"}).json()
        assert scan["total"] == 1 and scan["missing"] == 1 and scan["enabled"] is True
        job = c.post("/api/ai/generate", json={"path": "q3.md"}).json()
        data = wait(c, job["id"])
        assert data["state"] == "done" and len(data["generated"]) == 1
        cache = project.parent / ".md-doc" / "ai-cache"
        entry = json.loads(next(cache.glob("*.json")).read_text())
        assert entry["response"] == "Board summary: up 12%." and entry["doc"] == "documents/q3.md"
        # the next scan (and preview) find it in the snapshot
        assert c.post("/api/ai/directives", json={"path": "q3.md"}).json()["missing"] == 0
        from md_doc.renderer import render
        from md_doc_web_editor.snapshots import make_snapshot

        snap_ws, _ = make_snapshot(project, project.parent.parent / "snap-check" / "p", {})
        assert "Board summary" in render(snap_ws / "q3.md", repo_root=snap_ws.parent)

    def test_unsaved_buffer_counts(self, project):
        (project / "q3.md").write_text("# Q3\n")
        data = (
            client(project)
            .post("/api/ai/directives", json={"path": "q3.md", "buffers": {"q3.md": DOC}})
            .json()
        )
        assert data["missing"] == 1 and data["enabled"] is False
