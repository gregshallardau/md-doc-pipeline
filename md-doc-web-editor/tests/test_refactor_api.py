"""Tests for the shared-content refactor endpoints."""

import pytest
from fastapi.testclient import TestClient

from md_doc_web_editor import create_app

ABOUT = (
    "## About Blueshift\n\n"
    "Blueshift is a consultancy helping teams ship documents faster, with\n"
    "templates, themes and automated builds across every format.\n"
)


@pytest.fixture(autouse=True)
def _state(tmp_path, monkeypatch):
    """Keep history and refactor records out of the real per-user database."""
    monkeypatch.setenv("MD_DOC_DATA_DIR", str(tmp_path / "state"))


@pytest.fixture()
def workspace(tmp_path):
    (tmp_path / ".git").mkdir()
    for client in ("a", "b", "c"):
        d = tmp_path / "clients" / client
        d.mkdir(parents=True)
        (d / "proposal.md").write_text(f"# {client}\n\n{ABOUT}\nEnd {client}.\n", encoding="utf-8")
    return tmp_path


@pytest.fixture()
def client(workspace):
    return TestClient(create_app(workspace))


def scan(client, **params):
    r = client.get("/api/refactor/scan", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def payload(group, docs=None, name=None):
    occ = group["occurrences"]
    return {
        "path": "",
        "min_docs": 2,
        "min_chars": 80,
        "key": group["key"],
        "name": group["name"] if name is None else name,
        "documents": docs or [o["path"] for o in occ],
        "revisions": {o["path"]: o["revision"] for o in occ},
    }


def test_scan_reports_groups(client):
    data = scan(client)
    assert data["scanned"] == 3
    [g] = data["groups"]
    assert g["name"] == "about-blueshift"
    assert g["target"] == "clients/templates/about-blueshift.md"
    assert g["copies"] == 3
    assert {o["path"] for o in g["occurrences"]} == {f"clients/{c}/proposal.md" for c in "abc"}
    assert g["occurrences"][0]["line"] == 3
    assert "Blueshift is a consultancy" in g["text"]


def test_scan_folder_scope_and_validation(client):
    # A folder is compared with the whole workspace: its copy and its siblings' are found.
    [g] = scan(client, path="clients/a")["groups"]
    assert g["copies"] == 3 and g["target"] == "clients/templates/about-blueshift.md"
    assert client.get("/api/refactor/scan", params={"similarity": 0.2}).status_code == 400
    assert client.get("/api/refactor/scan", params={"min_docs": 1}).status_code == 400
    assert (
        client.get("/api/refactor/scan", params={"path": "clients/a/proposal.md"}).status_code
        == 400
    )
    assert client.get("/api/refactor/scan", params={"path": "../x"}).status_code in {400, 404}


def test_apply_extracts_subset_and_keeps_snapshots(client, workspace):
    [g] = scan(client)["groups"]
    docs = [o["path"] for o in g["occurrences"]][:2]
    r = client.post("/api/refactor/apply", json=payload(g, docs, name="about-us"))
    assert r.status_code == 200, r.text
    assert r.json()["template"] == "clients/templates/about-us.md"
    assert (workspace / "clients/templates/about-us.md").read_text().startswith("## About")
    changed = {c["path"] for c in r.json()["changed"]}
    assert changed == set(docs)
    for path in docs:
        assert '{% include "about-us.md" %}' in (workspace / path).read_text()
        assert len(client.get("/api/history", params={"path": path}).json()["revisions"]) == 2
        assert not list(workspace.rglob(".editor-history"))
    other = (set(o["path"] for o in g["occurrences"]) - set(docs)).pop()
    assert "Blueshift is a consultancy" in (workspace / other).read_text()


@pytest.mark.parametrize("name", ["", "Has Space", "../evil", ".hidden", "a/b"])
def test_apply_rejects_bad_names(client, name):
    [g] = scan(client)["groups"]
    assert client.post("/api/refactor/apply", json=payload(g, name=name)).status_code == 400


def test_apply_needs_two_documents_and_fresh_revisions(client, workspace):
    [g] = scan(client)["groups"]
    one = [g["occurrences"][0]["path"]]
    assert client.post("/api/refactor/apply", json=payload(g, one)).status_code == 400
    (workspace / g["occurrences"][0]["path"]).write_text(
        (workspace / g["occurrences"][0]["path"]).read_text() + "\nedited\n"
    )
    r = client.post("/api/refactor/apply", json=payload(g))
    assert r.status_code == 409
    assert "Changed on disk" in r.json()["detail"]["message"]
    assert not (workspace / "clients/templates").exists()


def test_apply_refuses_existing_template_and_stale_scan(client, workspace):
    [g] = scan(client)["groups"]
    (workspace / "clients/templates").mkdir()
    (workspace / "clients/templates/taken.md").write_text("x")
    assert client.post("/api/refactor/apply", json=payload(g, name="taken")).status_code == 409
    bad = payload(g)
    bad["key"] = "0" * 16
    assert client.post("/api/refactor/apply", json=bad).status_code == 409


def test_crlf_documents_stay_crlf(client, workspace):
    for c in "abc":
        p = workspace / f"clients/{c}/proposal.md"
        p.write_bytes(p.read_text().replace("\n", "\r\n").encode())
    [g] = scan(client)["groups"]
    assert client.post("/api/refactor/apply", json=payload(g)).status_code == 200
    raw = (workspace / "clients/a/proposal.md").read_bytes()
    assert b'{% include "about-blueshift.md" %}\r\n' in raw
    assert raw.count(b"\n") == raw.count(b"\r\n")


def test_apply_into_chosen_parent_folder(client, workspace):
    [g] = scan(client)["groups"]
    body = payload(g)
    body["folder"] = "templates"
    r = client.post("/api/refactor/apply", json=body)
    assert r.status_code == 200, r.text
    assert r.json()["template"] == "templates/about-blueshift.md"
    assert (workspace / "templates/about-blueshift.md").exists()
    from md_doc.renderer import render

    assert "Blueshift is a consultancy" in render(workspace / "clients/a/proposal.md")


def test_subset_defaults_to_its_own_closest_folder(client, workspace):
    (workspace / "clients/a/second.md").write_text(f"# s\n\n{ABOUT}")
    [g] = scan(client)["groups"]
    docs = ["clients/a/proposal.md", "clients/a/second.md"]
    r = client.post("/api/refactor/apply", json=payload(g, docs))
    assert r.status_code == 200, r.text
    assert r.json()["template"] == "clients/a/templates/about-blueshift.md"


@pytest.mark.parametrize(
    "folder", ["clients/a/templates", "clients/templates/sub", "other", "../x"]
)
def test_apply_rejects_unreachable_locations(client, folder):
    [g] = scan(client)["groups"]
    body = payload(g)
    body["folder"] = folder
    assert client.post("/api/refactor/apply", json=body).status_code in {400, 404}


def test_matches_existing_template_and_replaces_in_one_document(client, workspace):
    (workspace / "templates").mkdir()
    (workspace / "templates" / "about.md").write_text(ABOUT)
    (workspace / "solo.md").write_text(f"# Solo\n\n{ABOUT}")
    data = scan(client)
    existing = [g for g in data["groups"] if g["existing"]]
    assert len(existing) == 1
    g = existing[0]
    assert g["name"] == "about.md" and g["target"] == "templates/about.md"
    assert g["copies"] == 4  # solo.md and the three client proposals
    body = payload(g, ["solo.md"])
    body["name"] = ""
    r = client.post("/api/refactor/apply", json=body)
    assert r.status_code == 200, r.text
    assert r.json()["existing"] and r.json()["template"] == "templates/about.md"
    assert '{% include "about.md" %}' in (workspace / "solo.md").read_text()
    assert (workspace / "templates/about.md").read_text() == ABOUT


def test_ignore_and_restore_persist_across_scans(client, workspace):
    [g] = scan(client)["groups"]
    assert g["ignored"] is False
    r = client.post(
        "/api/refactor/ignore", json={"key": g["key"], "ignored": True, "name": g["name"]}
    )
    assert r.status_code == 200
    assert scan(client)["groups"][0]["ignored"] is True
    assert not (workspace / ".editor-ignored-matches.json").exists()
    from md_doc.editor_state import get_db

    assert g["key"] in get_db().ignored(workspace)
    client.post("/api/refactor/ignore", json={"key": g["key"], "ignored": False})
    assert scan(client)["groups"][0]["ignored"] is False
    assert (
        client.post("/api/refactor/ignore", json={"key": "../x", "ignored": True}).status_code
        == 400
    )


CLAUSE = (
    "Blueshift and {name} each agree to keep the other party's confidential information "
    "secret and to use it only for this engagement, as set out in clause {n}."
)


def _near_duplicates(workspace):
    for proposal in workspace.glob("clients/*/proposal.md"):
        proposal.write_text("---\nauthor: Blueshift\n---\n\n" + proposal.read_text())
    for c, name, n in (("a", "Acme Corp", 4), ("b", "Globex", 7)):
        (workspace / f"clients/{c}/terms.md").write_text(
            "---\nauthor: Blueshift\n---\n\n# Terms\n\n" + CLAUSE.format(name=name, n=n) + "\n",
            encoding="utf-8",
        )
        (workspace / f"clients/{c}/_meta.yml").write_text(f"client: {name}\n", encoding="utf-8")


def test_scan_reports_scores_variables_and_differences(client, workspace):
    _near_duplicates(workspace)
    groups = scan(client)["groups"]
    g = next(g for g in groups if "confidential" in g["text"])
    assert g["kind"] == "block" and 0.9 <= g["score"] < 1 and g["applicable"]
    assert {v["name"]: v["config"] for v in g["variables"]} == {"client": True, "amount": False}
    a, b = g["occurrences"]
    assert a["values"] == {"client": "Acme Corp", "amount": "4"}
    assert [p for p, changed in b["segments"] if changed] == ["Globex", "7"]
    fm = next(g for g in groups if g["kind"] == "frontmatter")
    assert fm["name"] == "author" and fm["target"] == "_meta.yml"


def test_preview_apply_history_and_undo(client, workspace):
    _near_duplicates(workspace)
    g = next(g for g in scan(client)["groups"] if "confidential" in g["text"])
    body = payload(g, name="nda")
    preview = client.post("/api/refactor/preview", json=body).json()["files"]
    assert {f["path"] for f in preview} == {
        "clients/templates/nda.md",
        "clients/a/terms.md",
        "clients/b/terms.md",
    }
    fragment = next(f for f in preview if f["new"])
    assert "{{ client }} each agree" in fragment["text"]
    assert not (workspace / "clients/templates").exists()
    done = client.post("/api/refactor/apply", json=body).json()
    assert done["undo"]
    text = (workspace / "clients/b/terms.md").read_text()
    assert '{% with amount = "7" %}{% include "nda.md" %}{% endwith %}' in text
    history = client.get("/api/refactor/history").json()["refactors"]
    assert history[0]["id"] == done["undo"] and not history[0]["undone_at"]
    r = client.post("/api/refactor/undo", json={"id": done["undo"]})
    assert r.status_code == 200, r.text
    assert "Acme Corp each agree" in (workspace / "clients/a/terms.md").read_text()
    assert not (workspace / "clients/templates/nda.md").exists()
    assert client.post("/api/refactor/undo", json={"id": done["undo"]}).status_code == 409
    assert client.post("/api/refactor/undo", json={"id": "nothere1"}).status_code == 404


def test_undo_refuses_changed_files_unless_forced(client, workspace):
    [g] = scan(client)["groups"]
    done = client.post("/api/refactor/apply", json=payload(g)).json()
    target = workspace / "clients/a/proposal.md"
    target.write_text(target.read_text() + "\nLater edit.\n")
    r = client.post("/api/refactor/undo", json={"id": done["undo"]})
    assert r.status_code == 409 and r.json()["detail"]["paths"] == ["clients/a/proposal.md"]
    assert (
        client.post("/api/refactor/undo", json={"id": done["undo"], "force": True}).status_code
        == 200
    )


def test_frontmatter_match_moves_to_meta(client, workspace):
    _near_duplicates(workspace)
    fm = next(g for g in scan(client)["groups"] if g["kind"] == "frontmatter")
    r = client.post("/api/refactor/apply", json=payload(fm, name=""))
    assert r.status_code == 200, r.text
    assert (workspace / "_meta.yml").read_text() == "author: Blueshift\n"
    assert "author" not in (workspace / "clients/a/terms.md").read_text()


def test_matches_that_would_change_the_output_are_refused(client, workspace):
    for c in "ab":
        quote = "\u201cfair use\u201d" if c == "a" else '"fair use"'
        (workspace / f"clients/{c}/q.md").write_text(
            f"# Q\n\nEvery quotation in our reports follows the {quote} rules and names its "
            "source, its author and the year it was published.\n",
            encoding="utf-8",
        )
    g = next(g for g in scan(client)["groups"] if "quotation" in g["text"])
    assert not g["applicable"] and "would change" in g["reason"]
    assert client.post("/api/refactor/apply", json=payload(g)).status_code == 422


def test_inline_replaces_one_include(client, workspace):
    [g] = scan(client)["groups"]
    client.post("/api/refactor/apply", json=payload(g))
    path = "clients/a/proposal.md"
    r = client.post("/api/refactor/inline", json={"path": path, "name": "about-blueshift.md"})
    assert r.status_code == 200, r.text
    text = (workspace / path).read_text()
    assert "{% include" not in text and "Blueshift is a consultancy" in text
    assert (
        client.post("/api/refactor/inline", json={"path": path, "name": "x.md"}).status_code == 422
    )
    assert (
        client.post(
            "/api/refactor/inline", json={"path": path, "name": "x.md", "revision": "0"}
        ).status_code
        == 409
    )


def test_scan_ignores_documents_linked_from_outside_the_workspace(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.md").write_text(f"# Secret\n\n{ABOUT}\nOnly outside.\n", encoding="utf-8")
    workspace = tmp_path / "project"
    (workspace / ".git").mkdir(parents=True)
    for name in ("a", "b"):
        (workspace / f"{name}.md").write_text(
            f"# {name}\n\n{ABOUT}\nEnd {name}.\n", encoding="utf-8"
        )
    try:
        (workspace / "linked.md").symlink_to(outside / "secret.md")
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are not available here")

    with TestClient(create_app(workspace)) as client:
        data = scan(client)

    paths = {o["path"] for g in data["groups"] for o in g["occurrences"]}
    assert paths == {"a.md", "b.md"}
