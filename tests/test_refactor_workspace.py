"""`md-doc refactor` against the fixture workspace (issue #99).

``tests/fixtures/refactor_workspace`` holds synthetic proposals, contracts and
policies for three fictional clients in sibling folders. Every shared passage in
it is one way the first version of the tool missed a duplicate; each must now be
found, and applying every match must leave every document's rendered HTML
unchanged. Negative cases (paragraphs that only share a phrase) must not match.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from md_doc.config import load_config
from md_doc.refactor import apply_groups, find_shared_sections, rendered_html

FIXTURE = Path(__file__).parent / "fixtures" / "refactor_workspace"


@pytest.fixture()
def ws(tmp_path, monkeypatch):
    monkeypatch.setenv("MD_DOC_DATA_DIR", str(tmp_path / "state"))
    root = tmp_path / "ws"
    shutil.copytree(FIXTURE, root)
    (root / "README.txt").unlink()
    (root / ".git").mkdir()
    return root


def _texts(group) -> str:
    return "\n".join(part.text for part in getattr(group, "parts", [group]))


def _find(groups, needle):
    found = [g for g in groups if needle in _texts(g)]
    assert found, f"no match contains {needle!r}"
    return found[0]


def _rel(ws, paths):
    return sorted(Path(p).relative_to(ws).as_posix() for p in paths)


def test_clause_with_different_client_names(ws):
    g = _find(find_shared_sections(ws), "confidential information secret")
    assert _rel(ws, g.docs) == ["clients/contoso/contract.md", "clients/northwind/contract.md"]
    assert 0.9 <= g.score < 1
    assert g.applicable
    # client_name is in each client's _meta.yml: the fragment reads it, no value is passed.
    assert "Blueshift and {{ client_name }} each agree" in g.text
    assert "payable within {{ days }} days" in g.text
    assert {(v.name, v.config) for v in g.variables} == {("client_name", True), ("days", False)}
    values = {o.doc.path.parent.name: o.values for o in g.occurrences}
    assert values["northwind"] == {"client_name": "Northwind Traders", "days": "30"}
    assert values["contoso"]["days"] == "14"


def test_paragraph_with_one_extra_sentence(ws):
    g = _find(find_shared_sections(ws), "two-week discovery phase")
    assert _rel(ws, g.docs) == [
        "clients/contoso/proposal.md",
        "clients/fabrikam/proposal.md",
        "clients/northwind/proposal.md",
    ]
    assert "legal team" not in _texts(g)


def test_bullet_and_emphasis_styles_and_soft_wraps(ws):
    g = _find(find_shared_sections(ws), "reusable proposal and")
    assert len(g.docs) == 3
    assert g.score == 1


def test_shared_section_with_an_inserted_paragraph(ws):
    g = _find(find_shared_sections(ws), "shipped document pipelines")
    assert len(g.docs) == 3
    assert "regulated industries" in _texts(g)
    assert "already delivered" not in _texts(g)
    assert len(g.parts) == 2


def test_duplicates_across_sibling_folders(ws):
    groups = find_shared_sections(ws / "clients" / "northwind", within=ws)
    g = _find(groups, "encrypted repositories")
    assert _rel(ws, g.docs) == ["clients/northwind/proposal.md", "policies/privacy.md"]
    assert g.target.parent == ws / "templates"


def test_negative_shared_phrase_is_not_a_match(ws):
    for g in find_shared_sections(ws):
        assert "takes the security of client data seriously" not in _texts(g)


def test_curly_and_straight_quotes_are_reported_but_never_applied(ws):
    g = _find(find_shared_sections(ws), "privacy officer")
    assert not g.applicable and "would change" in g.reason
    with pytest.raises(ValueError):
        apply_groups([g])


def test_heading_level_is_an_opt_in(ws):
    g = _find(find_shared_sections(ws), "duty consultant")
    assert "Reporting an incident" not in _texts(g) and g.applicable
    groups = find_shared_sections(ws, heading_levels=True)
    g = _find(groups, "duty consultant")
    assert "Reporting an incident" in _texts(g) and not g.applicable
    # The paragraph under it renders the same, so it is still offered on its own.
    [part] = [x for x in groups if "duty consultant" in _texts(x) and x.applicable]
    assert "Reporting an incident" not in _texts(part)


def test_threshold_controls_near_duplicates(ws):
    texts = [_texts(g) for g in find_shared_sections(ws, similarity=1)]
    assert not any("confidential information secret" in t for t in texts)


def test_frontmatter_keys_shared_by_a_folder(ws):
    groups = {g.field_name: g for g in find_shared_sections(ws) if g.kind == "frontmatter"}
    assert set(groups) == {"author", "status"}
    author = groups["author"]
    assert author.target == ws / "_meta.yml" and len(author.docs) == 7 and not author.overrides
    assert author.text == "author: Blueshift Consulting\n"
    status = groups["status"]
    assert status.target == ws / "clients" / "_meta.yml" and status.value == "draft"
    assert _rel(ws, status.overrides) == ["clients/contoso/proposal.md"]
    assert len(status.docs) == 4


def test_applying_every_match_keeps_the_rendered_output(ws):
    docs = sorted(ws.rglob("*.md"))
    before = {p: rendered_html(p) for p in docs}
    configs = {p: load_config(p) for p in docs}
    groups = [g for g in find_shared_sections(ws) if g.applicable]
    assert len(groups) >= 4
    apply_groups(groups)
    for p in docs:
        assert rendered_html(p) == before[p], p
        assert load_config(p) == configs[p], p
    assert (ws / "_meta.yml").read_text() == "author: Blueshift Consulting\n"
    assert (ws / "clients/_meta.yml").read_text() == "status: draft\n"
    assert "status: final" in (ws / "clients/contoso/proposal.md").read_text()
    assert "author:" not in (ws / "policies/privacy.md").read_text()
    northwind = (ws / "clients/northwind/proposal.md").read_text()
    assert "encrypted repositories" not in northwind
    contoso = (ws / "clients/contoso/proposal.md").read_text()
    assert "We have already delivered two projects" in contoso
    assert contoso.count("{% include") == 3  # deliverables (2 parts) and the approach sentences
    assert "Contoso's legal team" in contoso
    contract = (ws / "clients/northwind/contract.md").read_text()
    assert '{% with days = "30" %}{% include "confidentiality.md" %}{% endwith %}' in contract
    assert "Northwind Traders each agree" not in contract


def _cli(*args):
    from click.testing import CliRunner

    from md_doc.cli import main

    return CliRunner().invoke(main, ["refactor", *map(str, args)])


def _id(ws, needle, *scan):
    return _find(find_shared_sections(ws, *scan), needle).id


def test_cli_preview_shows_fragment_and_diffs_without_writing(ws):
    before = {p: p.read_text() for p in ws.rglob("*.md")}
    ident = _id(ws, "confidential information secret")
    result = _cli(ws, "--preview", "--match", ident)
    assert result.exit_code == 0, result.output
    assert f"[{ident}]" in result.output and "93% similar" in result.output
    assert "+Blueshift and {{ client_name }} each agree" in result.output
    assert '+{% with days = "30" %}{% include "confidentiality.md" %}{% endwith %}' in result.output
    assert "{{ days }}: 14 | 30" in result.output or "{{ days }}: 30 | 14" in result.output
    assert {p: p.read_text() for p in ws.rglob("*.md")} == before


def test_cli_applies_one_named_match_and_undoes_it(ws):
    contract = ws / "clients/northwind/contract.md"
    original = contract.read_text()
    ident = _id(ws, "confidential information secret")
    result = _cli(ws, "--apply", "--match", ident, "--name", f"{ident}=contract-terms")
    assert result.exit_code == 0, result.output
    fragment = ws / "clients/templates/contract-terms.md"
    assert fragment.is_file() and '{% include "contract-terms.md" %}' in contract.read_text()
    assert (ws / "clients/northwind/proposal.md").read_text().count("{% include") == 0
    undo = result.output.split("--undo ")[1].split()[0]
    assert _cli("--undo", undo).exit_code == 0
    assert contract.read_text() == original
    assert not (ws / "clients/templates").exists()
    again = _cli("--undo", undo)
    assert again.exit_code != 0 and "already undone" in again.output


def test_cli_undo_refuses_changed_files_unless_forced(ws):
    ident = _id(ws, "encrypted repositories")
    assert _cli(ws, "--apply", "--match", ident).exit_code == 0
    privacy = ws / "policies/privacy.md"
    privacy.write_text(privacy.read_text() + "\nA later edit.\n")
    result = _cli(ws, "--undo", "last")
    assert result.exit_code != 0 and "policies/privacy.md" in result.output
    assert _cli(ws, "--undo", "last", "--force").exit_code == 0
    assert "encrypted repositories" in privacy.read_text()


def test_cli_scans_a_folder_against_the_whole_project(ws):
    result = _cli(ws / "clients" / "northwind")
    assert result.exit_code == 0, result.output
    assert "templates/data-handling.md" in result.output and "policies/privacy.md" in result.output
    narrow = _cli(ws / "clients" / "northwind", "--within", ws / "clients")
    assert "policies/privacy.md" not in narrow.output


def test_cli_inline_reverses_one_include(ws):
    ident = _id(ws, "confidential information secret")
    assert _cli(ws, "--apply", "--match", ident).exit_code == 0
    contract = ws / "clients/contoso/contract.md"
    html = rendered_html(contract)
    result = _cli("--inline", contract)
    assert result.exit_code == 0, result.output
    text = contract.read_text()
    assert "{% include" not in text and "payable within 14 days" in text
    assert "Blueshift and {{ client_name }} each agree" in text  # config values stay variables
    assert rendered_html(contract) == html


def test_cli_rejects_unknown_ids_and_bad_names(ws):
    assert "No match with id" in _cli(ws, "--match", "ffffffff").output
    ident = _id(ws, "encrypted repositories")
    assert "expected ID=NAME" in _cli(ws, "--name", ident).output
    assert "lowercase" in _cli(ws, "--name", f"{ident}=Bad Name").output
