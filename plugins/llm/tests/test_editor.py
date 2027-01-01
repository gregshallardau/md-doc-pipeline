"""The editor's AI assistant routes: snapshot isolation, proposals, inline actions, the
brief and directive status. Runs against the real editor app with the plugin installed."""

from __future__ import annotations

import json
import time

import pytest

pytest.importorskip("md_doc_web_editor", reason="the browser editor is not installed")
pytest.importorskip("httpx", reason="FastAPI's test client needs httpx")

from fastapi.testclient import TestClient  # noqa: E402

from md_doc import api  # noqa: E402
from md_doc_llm.providers import Reply  # noqa: E402
from md_doc_web_editor.server import create_app  # noqa: E402

from llm_helpers import ScriptedProvider, call  # noqa: E402

PREFIX = "/api/plugins/llm"


@pytest.fixture
def project(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / "_meta.yml").write_text("brief: Acme Ltd. UK English, board readers.\n")
    workspace = tmp_path / "documents"
    (workspace / "clients").mkdir(parents=True)
    (workspace / "clients" / "_meta.yml").write_text("brief: One folder per client.\n")
    (workspace / "clients" / "letter.md").write_text("# Letter\n\nWe recieved it.\n")
    (workspace / "notes.txt").write_text("Revenue up 12%.\n")
    return workspace


@pytest.fixture
def on(isolated_llm_env):
    isolated_llm_env.write_text("llm: true\nllm_provider: openai\nllm_model: fake\n")


@pytest.fixture
def fake(monkeypatch):
    holder = {"provider": ScriptedProvider([])}
    monkeypatch.setattr("md_doc_llm.providers.get_provider", lambda s: holder["provider"])
    return holder


class Client:
    """The editor app with its session token on every request (plugin routes need it)."""

    def __init__(self, project):
        self.http = TestClient(create_app(project))
        self.headers = {"X-Editor-Token": self.http.get("/api/capabilities").json()["session"]}

    def get(self, url, **kw):
        return self.http.get(PREFIX + url, headers=self.headers, **kw)

    def post(self, url, **kw):
        return self.http.post(PREFIX + url, headers=self.headers, **kw)

    def delete(self, url, **kw):
        return self.http.delete(PREFIX + url, headers=self.headers, **kw)

    def wait(self, job_id, timeout=20):
        deadline = time.time() + timeout
        while time.time() < deadline:
            data = self.get(f"/jobs/{job_id}").json()
            if data["state"] not in {"queued", "running"}:
                return data
            time.sleep(0.05)
        raise AssertionError("job did not finish")


def test_extension_is_listed(project):
    c = Client(project)
    listing = {p["name"]: p for p in c.http.get("/api/plugins").json()["plugins"]}
    assert listing["llm"]["routes"] == PREFIX
    assert listing["llm"]["scripts"] == ["/static/plugins/llm/assistant.js"]
    assert listing["llm"]["styles"] == ["/static/plugins/llm/assistant.css"]
    assert "MdDocEditor.plugin" in c.http.get("/static/plugins/llm/assistant.js").text
    # every plugin route needs the session token, GET included
    assert c.http.get(PREFIX + "/status").status_code == 403


class TestStatus:
    def test_off(self, project):
        data = Client(project).get("/status").json()
        assert data["enabled"] is False and data["userConfig"].endswith("llm.yml")

    def test_on_never_returns_the_key(self, project, isolated_llm_env, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-super-secret")
        isolated_llm_env.write_text("llm: true\nllm_model: m\n")
        data = Client(project).get("/status").json()
        assert data["enabled"] and data["keySet"] and data["keyVariable"] == "OPENAI_API_KEY"
        assert "sk-super-secret" not in json.dumps(data)

    def test_cli_provider(self, project, isolated_llm_env, monkeypatch):
        monkeypatch.setenv("PATH", "/nonexistent")
        isolated_llm_env.write_text("llm: true\nllm_provider: codex\n")
        data = Client(project).get("/status").json()
        assert data["binary"] == "codex" and data["binaryFound"] is False

    def test_bad_settings(self, project, isolated_llm_env):
        isolated_llm_env.write_text("llm_provider: bogus\n")
        data = Client(project).get("/status").json()
        assert data["enabled"] is False and "Unknown llm_provider" in data["error"]

    @pytest.mark.parametrize(
        "url, body",
        [
            ("/ping", None),
            ("/inline", {"action": "shorten", "text": "x"}),
            ("/jobs", {"task": "hi"}),
            ("/generate", {"path": "clients/letter.md"}),
        ],
    )
    def test_ai_routes_refuse_when_off(self, project, url, body):
        response = Client(project).post(url, json=body)
        assert response.status_code == 409 and "llm: true" in response.json()["detail"]

    def test_ping(self, project, on, fake):
        fake["provider"] = ScriptedProvider(["pong"])
        assert Client(project).post("/ping").json()["reply"] == "pong"

    def test_ping_failure(self, project, on, monkeypatch):
        from md_doc_llm.providers import LLMRequestError

        class Down:
            def complete(self, *a, **k):
                raise LLMRequestError("endpoint down")

        monkeypatch.setattr("md_doc_llm.providers.get_provider", lambda s: Down())
        response = Client(project).post("/ping")
        assert response.status_code == 502 and "endpoint down" in response.json()["detail"]


class TestBrief:
    def test_cascade_with_ai_off(self, project):
        c = Client(project)
        data = c.get("/brief", params={"path": "clients/letter.md"}).json()
        assert data == {"brief": "One folder per client.", "fromDocument": False}
        assert c.get("/brief").json()["brief"] == "Acme Ltd. UK English, board readers."

    def test_document_sets_its_own(self, project):
        (project / "clients/letter.md").write_text("---\nbrief: Just this letter.\n---\n# L\n")
        data = Client(project).get("/brief", params={"path": "clients/letter.md"}).json()
        assert data == {"brief": "Just this letter.", "fromDocument": True}

    def test_path_must_stay_inside(self, project):
        assert Client(project).get("/brief", params={"path": "../../etc"}).status_code == 400


class TestInline:
    def test_replacement_with_brief(self, project, on, fake):
        fake["provider"] = ScriptedProvider(["```\nShort.\n```"])
        r = Client(project).post(
            "/inline",
            json={"action": "shorten", "text": "A long passage.", "path": "clients/letter.md"},
        )
        assert r.json() == {"replacement": "Short."}
        sent = fake["provider"].calls[0]
        assert "## Brief\n\nOne folder per client" in sent["system"]
        assert "A long passage." in sent["messages"][0]["content"]

    def test_explain_answers(self, project, on, fake):
        fake["provider"] = ScriptedProvider(["It greets."])
        r = Client(project).post("/inline", json={"action": "explain", "text": "Hi"})
        assert r.json() == {"answer": "It greets."}
        assert "Acme Ltd." in fake["provider"].calls[0]["system"]  # the workspace's brief

    def test_rewrite_needs_instruction(self, project, on, fake):
        r = Client(project).post("/inline", json={"action": "rewrite", "text": "Hi"})
        assert r.status_code == 400


class TestAgentJobs:
    def test_proposals_never_touch_disk(self, project, on, fake):
        original = (project / "clients/letter.md").read_text()
        fake["provider"] = ScriptedProvider(
            [
                call("read_file", path="documents/clients/letter.md"),
                call(
                    "edit_file",
                    path="documents/clients/letter.md",
                    old_text="recieved",
                    new_text="{~~recieved~>received~~}",
                ),
                call("write_file", path="documents/clients/summary.md", content="# Summary\n"),
                call("write_file", path="documents/clients/data.csv", content="a,b\n"),
                call("lint", path="documents/clients/letter.md"),
                "Fixed one spelling and added a summary.",
            ]
        )
        c = Client(project)
        buffers = {"clients/letter.md": "# Letter\n\nWe recieved it today.\n"}
        start = c.post(
            "/jobs", json={"preset": "review", "path": "clients/letter.md", "buffers": buffers}
        )
        assert start.status_code == 202
        data = c.wait(start.json()["id"])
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
        assert "One folder per client" in fake["provider"].calls[0]["system"]

    def test_writes_outside_scope_are_refused(self, project, on, fake):
        fake["provider"] = ScriptedProvider(
            [call("write_file", path="documents/notes.md", content="x"), "ok"]
        )
        c = Client(project)
        job = c.post(
            "/jobs", json={"task": "write", "path": "clients/letter.md", "scope": "folder"}
        ).json()
        data = c.wait(job["id"])
        assert data["proposals"] == []
        assert any(e["type"] == "tool_error" for e in data["events"])

    def test_workspace_scope(self, project, on, fake):
        fake["provider"] = ScriptedProvider(
            [call("write_file", path="documents/notes.md", content="# N\n"), "ok"]
        )
        c = Client(project)
        job = c.post("/jobs", json={"task": "write", "scope": "workspace"}).json()
        data = c.wait(job["id"])
        assert [p["path"] for p in data["proposals"]] == ["notes.md"]

    def test_conversation_continues(self, project, on, fake):
        fake["provider"] = ScriptedProvider(["First answer.", "Second answer."])
        c = Client(project)
        first = c.wait(c.post("/jobs", json={"preset": "ask", "task": "Q1"}).json()["id"])
        second = c.wait(
            c.post(
                "/jobs",
                json={"preset": "ask", "task": "Q2", "conversation": first["conversation"]},
            ).json()["id"]
        )
        assert second["answer"] == "Second answer."
        sent = fake["provider"].calls[1]["messages"]
        assert sent[1]["content"] == "First answer." and "Q2" in sent[-1]["content"]

    def test_ask_is_read_only(self, project, on, fake):
        fake["provider"] = ScriptedProvider(["12%."])
        c = Client(project)
        c.wait(c.post("/jobs", json={"preset": "ask", "task": "Growth?"}).json()["id"])
        names = {t.name for t in fake["provider"].calls[0]["tools"]}
        assert "write_file" not in names

    def test_fix_includes_lint_issues(self, project, on, fake):
        fake["provider"] = ScriptedProvider(["ok"])
        c = Client(project)
        issues = [{"path": "clients/letter.md", "severity": "warning", "message": "Odd thing"}]
        c.wait(c.post("/jobs", json={"preset": "fix", "lint_issues": issues}).json()["id"])
        assert "Odd thing" in fake["provider"].calls[0]["messages"][0]["content"]

    @pytest.mark.parametrize(
        "body, error",
        [
            ({"preset": "review"}, "Open a document to review"),
            ({"preset": "agent", "task": " "}, "Type an instruction"),
        ],
    )
    def test_bad_requests_fail_the_job(self, project, on, fake, body, error):
        c = Client(project)
        data = c.wait(c.post("/jobs", json=body).json()["id"])
        assert data["state"] == "failed" and error in data["error"]

    def test_provider_error_fails_the_job(self, project, on, monkeypatch):
        from md_doc_llm.providers import LLMRequestError

        class Down:
            def complete(self, *a, **k):
                raise LLMRequestError("endpoint down")

        monkeypatch.setattr("md_doc_llm.providers.get_provider", lambda s: Down())
        c = Client(project)
        data = c.wait(c.post("/jobs", json={"task": "hi"}).json()["id"])
        assert data["state"] == "failed" and "endpoint down" in data["error"]

    def test_cancel(self, project, on, monkeypatch):
        import threading

        gate = threading.Event()

        class Slow(ScriptedProvider):
            def complete(self, *a, **k):
                gate.wait(5)
                return call("list_files")

        monkeypatch.setattr("md_doc_llm.providers.get_provider", lambda s: Slow([]))
        c = Client(project)
        job = c.post("/jobs", json={"task": "loop"}).json()
        assert c.delete(f"/jobs/{job['id']}").json() == {"ok": True}
        gate.set()
        assert c.wait(job["id"])["state"] == "cancelled"
        assert c.get("/jobs/nope").status_code == 404
        assert c.delete("/jobs/nope").status_code == 404

    def test_cli_agent_job(self, project, on, isolated_llm_env, tmp_path, monkeypatch):
        import os
        import stat

        bindir = tmp_path / "bin"
        bindir.mkdir()
        exe = bindir / "claude"
        exe.write_text(
            "#!/usr/bin/env python3\nimport sys\nsys.stdin.read()\n"
            "open('clients/new.md', 'w').write('# New\\n')\nprint('Wrote it.')\n"
        )
        exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
        monkeypatch.setenv("PATH", f"{bindir}{os.pathsep}{os.environ['PATH']}")
        isolated_llm_env.write_text("llm: true\nllm_provider: claude-code\n")
        c = Client(project)
        job = c.post("/jobs", json={"task": "write", "scope": "workspace"}).json()
        data = c.wait(job["id"])
        assert data["state"] == "done", data
        assert data["answer"] == "Wrote it."
        assert [p["path"] for p in data["proposals"]] == ["clients/new.md"]
        assert not (project / "clients/new.md").exists()

    def test_buffer_limit(self, project, on, fake):
        buffers = {f"b{i}.md": "x" for i in range(101)}
        assert Client(project).post(
            "/jobs", json={"task": "x", "buffers": buffers}
        ).status_code == (413)


DOC = "# Q3\n\nRevenue rose 12%.\n\n<!-- ai: Summarise for the board -->\n"


class TestDirectives:
    def test_missing_then_generated(self, project, on, fake):
        (project / "q3.md").write_text(DOC)
        fake["provider"] = ScriptedProvider(["Board summary: up 12%."])
        c = Client(project)
        scan = c.post("/directives", json={"path": "q3.md"}).json()
        assert scan["total"] == 1 and scan["missing"] == 1 and scan["enabled"] is True
        job = c.post("/generate", json={"path": "q3.md"}).json()
        data = c.wait(job["id"])
        assert data["state"] == "done" and len(data["generated"]) == 1
        assert data["summary"]["items"][0]["status"] == "generated"
        cache = project.parent / ".md-doc" / "ai-cache"
        entry = json.loads(next(cache.glob("*.json")).read_text())
        assert entry["response"] == "Board summary: up 12%." and entry["doc"] == "documents/q3.md"
        # the next scan (and preview) find it in the snapshot
        assert c.post("/directives", json={"path": "q3.md"}).json()["missing"] == 0
        # the preview snapshot carries the cache (EditorExtension.preview_files)
        from md_doc_web_editor.snapshots import make_snapshot

        snap_ws, _ = make_snapshot(project, project.parent.parent / "snap-check" / "p", {})
        assert "Board summary" in api.render_document(snap_ws / "q3.md", snap_ws.parent)

    def test_unsaved_buffer_counts(self, project):
        (project / "q3.md").write_text("# Q3\n")
        c = Client(project)
        data = c.post("/directives", json={"path": "q3.md", "buffers": {"q3.md": DOC}}).json()
        assert data["missing"] == 1 and data["enabled"] is False

    def test_errors(self, project, on, fake):
        c = Client(project)
        assert c.post("/directives", json={"path": "notes.txt"}).status_code == 400
        (project / "bad.md").write_text("<!-- ai colour=red: x -->\n")
        data = c.post("/directives", json={"path": "bad.md"}).json()
        assert data["total"] == 0 and "unknown ai option" in data["error"]
        job = c.post("/generate", json={"path": "bad.md"}).json()
        failed = c.wait(job["id"])
        assert failed["state"] == "failed" and "unknown ai option" in failed["error"]
        job = c.post("/generate", json={"path": "notes.txt"}).json()
        assert c.wait(job["id"])["error"] == "Choose a Markdown document"


def test_reply_type():
    assert Reply("x").tool_calls == []
