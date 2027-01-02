"""Tests for md-doc-web-editor's FastAPI server."""

import pytest
from fastapi.testclient import TestClient

from md_doc_web_editor import create_app


@pytest.fixture()
def workspace(tmp_path):
    """A small workspace with a few files and a 2-level _meta.yml cascade."""
    (tmp_path / ".git").mkdir()
    (tmp_path / "_meta.yml").write_text("product_name: acme\n", encoding="utf-8")
    (tmp_path / "_pdf-theme.css").write_text("body { color: black; }\n", encoding="utf-8")

    sub = tmp_path / "products" / "nova"
    sub.mkdir(parents=True)
    (sub / "_meta.yml").write_text("version: '3.2'\n", encoding="utf-8")
    (sub / "doc.md").write_text(
        "---\ntitle: Test Doc\n---\n\n"
        "# {{ product_name | title }} v{{ version }}\n\n"
        '{% include "header.md" %}\n',
        encoding="utf-8",
    )

    (tmp_path / "templates").mkdir()
    (tmp_path / "templates" / "header.md").write_text("Shared header\n", encoding="utf-8")

    return tmp_path


@pytest.fixture()
def client(workspace):
    return TestClient(create_app(workspace))


# ── /api/tree ────────────────────────────────────────────────────────────────


class TestTree:
    def test_tree_lists_files_and_dirs(self, client, workspace):
        r = client.get("/api/tree")
        assert r.status_code == 200
        data = r.json()
        assert data["workspace"] == str(workspace)

        # Top-level should include the _meta.yml, _pdf-theme.css, products dir,
        # and templates dir
        names = [item["name"] for item in data["tree"]]
        assert "_meta.yml" in names
        assert "_pdf-theme.css" in names
        assert "products" in names
        assert "templates" in names

    def test_tree_classifies_file_types(self, client):
        r = client.get("/api/tree")
        for item in r.json()["tree"]:
            if item["name"] == "_meta.yml":
                assert item["type"] == "meta"
            elif item["name"] == "_pdf-theme.css":
                assert item["type"] == "css"


# ── /api/file (read + write) ─────────────────────────────────────────────────


class TestFileRead:
    def test_read_file_returns_content(self, client):
        r = client.get("/api/file?path=products/nova/doc.md")
        assert r.status_code == 200
        data = r.json()
        assert data["path"] == "products/nova/doc.md"
        assert data["type"] == "md"
        assert "product_name" in data["content"]

    def test_read_missing_file_returns_404(self, client):
        r = client.get("/api/file?path=does/not/exist.md")
        assert r.status_code == 404

    def test_read_path_traversal_blocked(self, client):
        r = client.get("/api/file?path=../etc/passwd")
        assert r.status_code == 400


class TestFileWrite:
    def test_write_creates_or_updates_file(self, client, workspace):
        disk = client.get("/api/file?path=products/nova/doc.md").json()
        r = client.put(
            "/api/file",
            json={
                "path": "products/nova/doc.md",
                "content": "new content",
                "revision": disk["revision"],
            },
        )
        assert r.status_code == 200
        assert (workspace / "products" / "nova" / "doc.md").read_text() == "new content"

    def test_write_path_traversal_blocked(self, client):
        r = client.put(
            "/api/file",
            json={"path": "../escape.txt", "content": "x"},
        )
        assert r.status_code == 400


# ── /api/config ──────────────────────────────────────────────────────────────


class TestConfig:
    def test_config_returns_cascaded_layers(self, client):
        r = client.get("/api/config?path=products/nova/doc.md")
        assert r.status_code == 200
        data = r.json()
        # Three layers: workspace _meta.yml + products/nova/_meta.yml + frontmatter
        assert len(data["layers"]) == 3
        merged = data["merged"]
        assert merged["product_name"] == "acme"
        assert merged["version"] == "3.2"
        assert merged["title"] == "Test Doc"


# ── /api/css ─────────────────────────────────────────────────────────────────


class TestCss:
    def test_css_resolves_pdf_theme(self, client):
        r = client.get("/api/css?path=products/nova/doc.md")
        assert r.status_code == 200
        data = r.json()
        assert data["source"] == "_pdf-theme.css"
        assert "body { color: black; }" in data["css"]

    def test_css_returns_empty_when_no_theme(self, tmp_path):
        # Workspace with no theme files at all
        (tmp_path / ".git").mkdir()
        (tmp_path / "doc.md").write_text("# x\n", encoding="utf-8")
        client = TestClient(create_app(tmp_path))
        r = client.get("/api/css?path=doc.md")
        assert r.status_code == 200
        assert r.json()["source"] is None


# ── /api/includes ────────────────────────────────────────────────────────────


class TestIncludes:
    def test_includes_lists_resolved_templates(self, client):
        r = client.get("/api/includes?path=products/nova/doc.md")
        assert r.status_code == 200
        items = r.json()["includes"]
        assert len(items) == 1
        assert items[0]["name"] == "header.md"
        assert items[0]["found"] is True
        assert items[0]["path"] == "templates/header.md"

    def test_missing_template_marked_not_found(self, workspace, client):
        # Replace doc with one that references a missing template
        (workspace / "products" / "nova" / "doc.md").write_text(
            '---\ntitle: x\n---\n{% include "ghost.md" %}\n',
            encoding="utf-8",
        )
        r = client.get("/api/includes?path=products/nova/doc.md")
        assert r.status_code == 200
        items = r.json()["includes"]
        assert items[0]["name"] == "ghost.md"
        assert items[0]["found"] is False

    def test_non_md_file_returns_empty(self, client):
        r = client.get("/api/includes?path=_meta.yml")
        assert r.status_code == 200
        assert r.json()["includes"] == []


# ── Static / index ───────────────────────────────────────────────────────────


class TestIndex:
    def test_index_serves_html(self, client):
        r = client.get("/")
        assert r.status_code == 200
        assert "md-doc editor" in r.text
        assert "tokenizers.js" in r.text

    def test_static_assets_are_served(self, client):
        r = client.get("/static/editor.js")
        assert r.status_code == 200
        assert "registerMdDocLanguages" in r.text or "loadTree" in r.text


# ── Programmatic registration ────────────────────────────────────────────────


class TestProgrammatic:
    def test_create_app_rejects_non_dir(self, tmp_path):
        f = tmp_path / "not-a-dir"
        f.write_text("x")
        with pytest.raises(ValueError, match="not a directory"):
            create_app(f)


class TestBuildEnvironment:
    def test_build_uses_editor_python_not_path(self, client, workspace, monkeypatch):
        import subprocess
        import sys
        from pathlib import Path
        from md_doc_web_editor import server

        calls = []

        def run(command, **kwargs):
            calls.append(command)
            out = Path(command[command.index("--output") + 1]) / "doc.docx"
            out.write_bytes(b"fake docx")
            return subprocess.CompletedProcess(command, 0, "", "")

        monkeypatch.setattr(server.subprocess, "run", run)
        monkeypatch.setenv("PATH", "")
        result = client.post("/api/build", json={"path": "products/nova/doc.md", "format": "docx"})
        assert result.status_code == 200, result.text
        assert calls[0][:3] == [sys.executable, "-m", "md_doc"]
        assert client.get("/api/build/" + result.json()["token"]).content == b"fake docx"

    def test_real_word_build_without_cli_on_path(self, client, monkeypatch):
        monkeypatch.setenv("PATH", "")
        result = client.post("/api/build", json={"path": "products/nova/doc.md", "format": "docx"})
        assert result.status_code == 200, result.text
        response = client.get("/api/build/" + result.json()["token"])
        assert response.status_code == 200
        assert response.content.startswith(b"PK")


class TestCssThemeResolution:
    """The preview CSS must be what the PDF builder would use."""

    def _client(self, root):
        return TestClient(create_app(root))

    def test_word_only_theme_is_not_used_for_the_pdf_preview(self, tmp_path):
        (tmp_path / "_docx-theme.css").write_text("body { color: red; }\n", encoding="utf-8")
        (tmp_path / "_theme.css").write_text("body { color: blue; }\n", encoding="utf-8")
        (tmp_path / "doc.md").write_text("# T\n", encoding="utf-8")
        data = self._client(tmp_path).get("/api/css?path=doc.md").json()
        assert data["source"] == "_theme.css"
        assert "blue" in data["css"] and "red" not in data["css"]

    def test_pdf_theme_wins_over_shared_theme_in_the_same_folder(self, tmp_path):
        (tmp_path / "_pdf-theme.css").write_text("body { color: green; }\n", encoding="utf-8")
        (tmp_path / "_theme.css").write_text("body { color: blue; }\n", encoding="utf-8")
        (tmp_path / "doc.md").write_text("# T\n", encoding="utf-8")
        assert (
            self._client(tmp_path).get("/api/css?path=doc.md").json()["source"] == "_pdf-theme.css"
        )

    def test_imports_are_inlined_so_the_preview_is_styled(self, tmp_path):
        (tmp_path / "_theme.css").write_text("h1 { color: #123456; }\n", encoding="utf-8")
        (tmp_path / "_pdf-theme.css").write_text(
            "@import '_theme.css';\nbody { font-size: 11pt; }\n", encoding="utf-8"
        )
        (tmp_path / "doc.md").write_text("# T\n", encoding="utf-8")
        css = self._client(tmp_path).get("/api/css?path=doc.md").json()["css"]
        assert "#123456" in css and "font-size: 11pt" in css and "@import" not in css

    def test_imports_never_leave_the_workspace(self, tmp_path):
        outside = tmp_path / "outside.css"
        outside.write_text("body { background: url(secret); }\n", encoding="utf-8")
        workspace = tmp_path / "ws"
        workspace.mkdir()
        (workspace / "_pdf-theme.css").write_text("@import '../outside.css';\n", encoding="utf-8")
        (workspace / "doc.md").write_text("# T\n", encoding="utf-8")
        css = self._client(workspace).get("/api/css?path=doc.md").json()["css"]
        assert "secret" not in css


def test_dotx_build_is_served_with_the_template_media_type(tmp_path, monkeypatch):
    import subprocess as sp

    (tmp_path / "doc.md").write_text("# T\n", encoding="utf-8")
    client = TestClient(create_app(tmp_path))

    def fake_run(cmd, **kwargs):
        out = cmd[cmd.index("--output") + 1]
        from pathlib import Path

        (Path(out) / "doc.dotx").write_bytes(b"x")
        return sp.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr("md_doc_web_editor.server.subprocess.run", fake_run)
    token = client.post("/api/build", json={"path": "doc.md", "format": "dotx"}).json()["token"]
    response = client.get(f"/api/build/{token}")
    assert response.headers["content-type"].endswith("wordprocessingml.template")


def test_workspace_pdf_previews_inline_and_downloads_on_request(tmp_path):
    """The file tree previews PDFs in the pane; the download button asks for an attachment."""
    (tmp_path / "report.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")
    (tmp_path / "report.docx").write_bytes(b"PK\x03\x04")
    with TestClient(create_app(tmp_path)) as client:
        inline = client.get("/api/asset", params={"path": "report.pdf"})
        assert inline.headers["content-disposition"].startswith("inline")
        attached = client.get("/api/asset", params={"path": "report.pdf", "download": "true"})
        assert attached.headers["content-disposition"].startswith("attachment")
        # Word bytes are fetched by the in-pane renderer regardless of disposition.
        assert client.get("/api/asset", params={"path": "report.docx"}).content == b"PK\x03\x04"


def test_word_preview_library_is_served_locally(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        for name in ("jszip.min.js", "docx-preview.min.js"):
            assert client.get(f"/static/vendor/docx-preview-0.4.1/{name}").status_code == 200


# ── /api/workspace/export ───────────────────────────────────────────────────


class _FakeExportPopen:
    """Stands in for the real ``md-doc build`` sidecar process."""

    outputs = {"products/nova/doc.pdf": b"%PDF-1.4 fake"}
    returncode = 0

    def __init__(self, command, **kwargs):
        self.command = command
        out_dir = _path(command[command.index("--output") + 1])
        for name, data in self.outputs.items():
            target = out_dir / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        self.stdout = iter(
            [
                "  products/nova/doc.md  \u2192  pdf\n",
                "    \u2713 wrote products/nova/doc.pdf\n",
                "    \u2713 wrote products/nova/other.pdf\n",
                "\u2713 Build complete. (2 built, 0.1s)\n",
            ]
        )

    def wait(self):
        return self.returncode


def _path(value):
    from pathlib import Path

    return Path(value)


def _wait_for_job(client, job_id, timeout=10.0):
    import time

    deadline = time.time() + timeout
    data = {}
    while time.time() < deadline:
        data = client.get(f"/api/workspace/export/{job_id}").json()
        if data["state"] in ("succeeded", "failed"):
            return data
        time.sleep(0.05)
    raise AssertionError(f"job did not finish in time: {data}")


class TestWorkspaceExport:
    def test_export_builds_all_docs_and_zips_outputs(self, client, monkeypatch):
        import subprocess
        from md_doc_web_editor import server

        calls = []

        def fake_run(command, **kwargs):
            calls.append(command)
            if "--dry-run" in command:
                return subprocess.CompletedProcess(
                    command, 0, "  products/nova/doc.md  \u2192  pdf\n"
                )
            raise AssertionError("unexpected sync call: " + str(command))

        monkeypatch.setattr(server.subprocess, "run", fake_run)
        monkeypatch.setattr(server.subprocess, "Popen", _FakeExportPopen)

        result = client.post("/api/workspace/export", json={})
        assert result.status_code == 200, result.text
        job_id = result.json()["job_id"]

        data = _wait_for_job(client, job_id)
        assert data["state"] == "succeeded", data
        assert data["total"] == 1
        assert data["done"] == 1

        response = client.get(f"/api/workspace/export/{job_id}/download")
        assert response.status_code == 200
        assert response.content[:2] == b"PK"  # a real ZIP
        import zipfile
        import io

        names = zipfile.ZipFile(io.BytesIO(response.content)).namelist()
        assert "products/nova/doc.pdf" in names
        assert data["filename"] in response.headers["content-disposition"]

    def test_export_invalid_format_rejected(self, client):
        result = client.post("/api/workspace/export", json={"format": "epub"})
        assert result.status_code == 400

    def test_export_path_must_be_a_folder(self, client):
        result = client.post("/api/workspace/export", json={"path": "products/nova/doc.md"})
        assert result.status_code == 400

    def test_export_unknown_job_404(self, client):
        assert client.get("/api/workspace/export/nope").status_code == 404
        assert client.get("/api/workspace/export/nope/download").status_code == 404

    def test_export_reports_build_failure(self, client, monkeypatch):
        import subprocess
        from md_doc_web_editor import server

        class _FailingPopen(_FakeExportPopen):
            returncode = 1

        monkeypatch.setattr(
            server.subprocess,
            "run",
            lambda command, **kw: subprocess.CompletedProcess(
                command, 0, "  products/nova/doc.md  \u2192  pdf\n"
            ),
        )
        monkeypatch.setattr(server.subprocess, "Popen", _FailingPopen)
        job_id = client.post("/api/workspace/export", json={}).json()["job_id"]
        data = _wait_for_job(client, job_id)
        assert data["state"] == "failed"
        assert "Build failed" in (data["error"] or "")
        assert client.get(f"/api/workspace/export/{job_id}/download").status_code == 404

    def test_export_no_documents_fails(self, client, monkeypatch):
        import subprocess
        from md_doc_web_editor import server

        monkeypatch.setattr(
            server.subprocess,
            "run",
            lambda command, **kw: subprocess.CompletedProcess(
                command, 0, "Dry run \u2014 nothing built.\n"
            ),
        )
        job_id = client.post("/api/workspace/export", json={}).json()["job_id"]
        data = _wait_for_job(client, job_id)
        assert data["state"] == "failed"
        assert "No Markdown documents" in (data["error"] or "")


def test_unexpected_host_header_is_rejected(workspace):
    """A rebound DNS name must not be able to talk to the local editor."""
    app = create_app(workspace, allowed_hosts=["127.0.0.1", "localhost"])
    with TestClient(app, base_url="http://127.0.0.1:8765") as client:
        assert client.get("/api/tree").status_code == 200
        assert client.get("/api/tree", headers={"host": "evil.example:8765"}).status_code == 400


def test_host_header_allows_bracketed_ipv6(workspace):
    app = create_app(workspace, allowed_hosts=["127.0.0.1", "::1"])
    with TestClient(app, base_url="http://127.0.0.1:8765") as client:
        assert client.get("/api/tree", headers={"host": "[::1]:8765"}).status_code == 200
        assert client.get("/api/tree", headers={"host": "[::2]:8765"}).status_code == 400


def test_host_check_covers_mounted_static_files(workspace):
    """Mounted apps (static assets, plugin files) sit behind the same Host check."""
    app = create_app(workspace, allowed_hosts=["127.0.0.1", "localhost"])
    with TestClient(app, base_url="http://127.0.0.1:8765") as client:
        assert client.get("/").status_code == 200
        assert client.get("/", headers={"host": "evil.example"}).status_code == 400
        assert client.get("/static/editor.js").status_code == 200
        assert client.get("/static/editor.js", headers={"host": "evil.example"}).status_code == 400
