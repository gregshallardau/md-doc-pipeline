"""Tests for `md-doc refactor` (shared-section detection and extraction)."""

import pytest
from click.testing import CliRunner

from md_doc.cli import main
from md_doc.refactor import apply_groups, find_shared_sections, rendered_html
from md_doc.renderer import render

ABOUT = (
    "## About Blueshift\n\n"
    "Blueshift is a consultancy helping teams ship documents faster, with\n"
    "templates, themes and automated builds across every format.\n\n"
    "- Founded in 2015\n- Offices in Sydney and Melbourne\n"
)


@pytest.fixture(autouse=True)
def _state(tmp_path, monkeypatch):
    """Keep refactor history out of the real per-user database."""
    monkeypatch.setenv("MD_DOC_DATA_DIR", str(tmp_path / "state"))


@pytest.fixture()
def repo(tmp_path):
    (tmp_path / ".git").mkdir()
    for i, body in enumerate(["Intro A.", "Intro B.", "Intro C."]):
        (tmp_path / f"doc{i}.md").write_text(
            f"---\ntitle: Doc {i}\n---\n\n# Doc {i}\n\n{body}\n\n{ABOUT}\nUnique end {i}.\n"
        )
    return tmp_path


def test_detects_shared_run_as_one_group(repo):
    groups = find_shared_sections(repo)
    assert len(groups) == 1
    g = groups[0]
    assert g.name == "about-blueshift"
    assert len(g.docs) == 3
    assert "Founded in 2015" in g.text
    assert g.target == repo / "templates" / "about-blueshift.md"


def test_thresholds(repo):
    assert find_shared_sections(repo, min_docs=4) == []
    assert find_shared_sections(repo, min_chars=10_000) == []


def test_dry_run_changes_nothing(repo):
    before = (repo / "doc0.md").read_text()
    result = CliRunner().invoke(main, ["refactor", str(repo)])
    assert result.exit_code == 0
    assert "about-blueshift" in result.output
    assert (repo / "doc0.md").read_text() == before
    assert not (repo / "templates").exists()


def test_apply_extracts_and_preserves_output(repo):
    before = {p: " ".join(render(p).split()) for p in sorted(repo.glob("doc*.md"))}
    result = CliRunner().invoke(main, ["refactor", str(repo), "--apply"])
    assert result.exit_code == 0, result.output
    assert (repo / "templates" / "about-blueshift.md").read_text().startswith("## About")
    for p, text in before.items():
        src = p.read_text()
        assert '{% include "about-blueshift.md" %}' in src
        assert "Founded in 2015" not in src
        assert " ".join(render(p).split()) == text


def test_nested_docs_put_template_at_common_ancestor(tmp_path):
    (tmp_path / ".git").mkdir()
    for client in ("a", "b"):
        d = tmp_path / "clients" / client
        d.mkdir(parents=True)
        (d / "p.md").write_text(f"# {client}\n\n{ABOUT}\n")
    [g] = find_shared_sections(tmp_path)
    assert g.target.parent == tmp_path / "clients" / "templates"
    CliRunner().invoke(main, ["refactor", str(tmp_path), "--apply"])
    assert "Founded in 2015" in render(tmp_path / "clients" / "a" / "p.md")


def test_ignores_existing_includes_and_short_text(tmp_path):
    (tmp_path / ".git").mkdir()
    for i in range(3):
        (tmp_path / f"d{i}.md").write_text('# T\n\n{% include "x.md" %}\n\nShort.\n')
    assert find_shared_sections(tmp_path) == []


def test_fenced_code_with_blank_lines_stays_one_block(tmp_path):
    (tmp_path / ".git").mkdir()
    code = "```bash\nmd-doc build a/\n\nmd-doc build b/\n```\n"
    for i in range(2):
        (tmp_path / f"d{i}.md").write_text(f"# T{i}\n\n{code}\n")
    [g] = find_shared_sections(tmp_path, min_chars=20)
    assert g.text == code


def test_matches_existing_template_even_in_one_document(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / "templates").mkdir()
    (tmp_path / "templates" / "about.md").write_text(ABOUT)
    (tmp_path / "only.md").write_text(f"# Only\n\n{ABOUT}\nTail.\n")
    (tmp_path / "other.md").write_text("# Other\n\nNothing shared here at all.\n")
    [g] = find_shared_sections(tmp_path)
    assert g.existing and g.include == "about.md" and g.target == tmp_path / "templates/about.md"
    before = " ".join(render(tmp_path / "only.md").split())
    result = CliRunner().invoke(main, ["refactor", str(tmp_path), "--apply"])
    assert result.exit_code == 0, result.output
    assert '{% include "about.md" %}' in (tmp_path / "only.md").read_text()
    assert (tmp_path / "templates/about.md").read_text() == ABOUT
    assert " ".join(render(tmp_path / "only.md").split()) == before


def test_existing_template_claims_text_before_new_duplicates(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / "templates").mkdir()
    (tmp_path / "templates" / "about.md").write_text(ABOUT)
    for i in range(3):
        (tmp_path / f"d{i}.md").write_text(f"# D{i}\n\n{ABOUT}\n")
    groups = find_shared_sections(tmp_path)
    assert [g.existing for g in groups] == [True]
    assert len(groups[0].occurrences) == 3


def test_template_not_reachable_from_unrelated_folder(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / "a" / "templates").mkdir(parents=True)
    (tmp_path / "a" / "templates" / "about.md").write_text(ABOUT)
    (tmp_path / "b").mkdir()
    (tmp_path / "b" / "doc.md").write_text(f"# B\n\n{ABOUT}")
    assert find_shared_sections(tmp_path) == []


ITEMS = [
    "Discovery workshop with every document owner",
    "A branded theme for PDF and Word output",
    "Automated builds for every document in the workspace",
]


def _write(root, name, text):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _apply_all_keeping_output(root):
    docs = sorted(root.rglob("*.md"))
    before = {p: rendered_html(p) for p in docs}
    groups = [g for g in find_shared_sections(root) if g.applicable]
    apply_groups(groups)
    for p in docs:
        assert rendered_html(p) == before[p], p
    return groups


def test_list_that_differs_in_one_item_shares_the_rest(tmp_path):
    (tmp_path / ".git").mkdir()
    for i, extra in enumerate(["Weekly status calls", "A training day"]):
        items = "\n".join(f"- {t}" for t in [*ITEMS, extra])
        _write(tmp_path, f"d{i}.md", f"# D{i}\n\n{items}\n")
    [g] = find_shared_sections(tmp_path)
    assert g.kind == "item" and len(g.docs) == 2
    assert "Weekly" not in g.text and "training" not in g.text
    _apply_all_keeping_output(tmp_path)
    assert "- Weekly status calls" in (tmp_path / "d0.md").read_text()


def test_table_rows_shared_under_different_headers(tmp_path):
    (tmp_path / ".git").mkdir()
    rows = "| Discovery | Two weeks of interviews |\n| Build | Templates and the theme |\n"
    rows += "| Handover | Training and documentation |\n"
    _write(tmp_path, "a.md", "# A\n\n| Phase | Scope |\n| --- | --- |\n" + rows)
    _write(tmp_path, "b.md", "# B\n\n| Stage | What |\n|---|---|\n" + rows + "| Extra | x |\n")
    [g] = find_shared_sections(tmp_path, min_chars=60)
    assert g.kind == "row" and g.text.count("\n") == 3
    _apply_all_keeping_output(tmp_path)


def test_sentences_at_the_end_of_a_paragraph(tmp_path):
    (tmp_path / ".git").mkdir()
    shared = "Blueshift keeps every client file in an encrypted repository. Access ends with the engagement."
    _write(tmp_path, "a.md", f"# A\n\nAcme asked us about storage. {shared}\n")
    _write(tmp_path, "b.md", f"# B\n\nGlobex wanted a summary. {shared}\n\nEnd.\n")
    [g] = find_shared_sections(tmp_path, min_chars=60)
    assert g.kind == "sentence" and {o.inline for o in g.occurrences} == {"end"}
    assert not g.text.endswith("\n")
    _apply_all_keeping_output(tmp_path)
    assert (
        (tmp_path / "a.md").read_text().startswith("# A\n\nAcme asked us about storage. {% include")
    )


def test_safety_net_rolls_back_when_the_html_would_change(repo):
    [g] = find_shared_sections(repo)
    g.parts[0].text = g.text.replace("Founded in 2015", "Founded in 2016")
    originals = {p: p.read_text() for p in repo.glob("doc*.md")}
    with pytest.raises(RuntimeError, match="would change"):
        apply_groups([g])
    assert {p: p.read_text() for p in repo.glob("doc*.md")} == originals
    assert not (repo / "templates" / "about-blueshift.md").exists()


def test_crlf_documents_keep_their_line_endings(tmp_path):
    (tmp_path / ".git").mkdir()
    for i in range(2):
        (tmp_path / f"d{i}.md").write_bytes(f"# D{i}\n\n{ABOUT}".replace("\n", "\r\n").encode())
    _apply_all_keeping_output(tmp_path)
    data = (tmp_path / "d0.md").read_bytes()
    assert b'{% include "about-blueshift.md" %}\r\n' in data and b"\n" not in data.replace(
        b"\r\n", b""
    )


CLAUSE = (
    "This agreement is signed by {who} on behalf of the client, who confirms that they have "
    "read the scope, the payment terms and the termination clause above."
)


def test_values_are_passed_with_with_and_escaped(tmp_path):
    (tmp_path / ".git").mkdir()
    _write(tmp_path, "a.md", "# A\n\n" + CLAUSE.format(who='"Ann Lee"') + "\n")
    _write(tmp_path, "b.md", "# B\n\n" + CLAUSE.format(who="Bob Smith") + "\n")
    [g] = find_shared_sections(tmp_path)
    assert g.applicable and [v.name for v in g.variables] == ["name"]
    assert "signed by {{ name }} on behalf" in g.text
    _apply_all_keeping_output(tmp_path)
    assert '{% with name = "\\"Ann Lee\\"" %}' in (tmp_path / "a.md").read_text()


def test_copies_that_differ_by_a_sentence_are_not_parameterised(tmp_path):
    (tmp_path / ".git").mkdir()
    base = CLAUSE.format(who="the director")
    _write(tmp_path, "a.md", f"# A\n\n{base} Extra words here. More text follows.\n")
    _write(tmp_path, "b.md", f"# B\n\nAll invoices are due in thirty days. {base}\n")
    for g in find_shared_sections(tmp_path):
        assert not g.variables


def _fm(root, name, meta, body="Body text."):
    return _write(root, name, f"---\n{meta}---\n\n# {name}\n\n{body}\n")


def _meta_groups(root, **kw):
    return {g.field_name: g for g in find_shared_sections(root, **kw) if g.kind == "frontmatter"}


def test_frontmatter_key_missing_from_one_document_is_not_suggested(tmp_path):
    (tmp_path / ".git").mkdir()
    _fm(tmp_path, "a.md", "client: Acme\ntitle: A\n")
    _fm(tmp_path, "b.md", "client: Acme\ntitle: B\n")
    _fm(tmp_path, "c.md", "title: C\n")
    assert _meta_groups(tmp_path) == {}


def test_frontmatter_only_key_and_lists_move_cleanly(tmp_path):
    (tmp_path / ".git").mkdir()
    for n in "ab":
        _fm(tmp_path, f"{n}.md", "outputs:\n- pdf\n- docx\n")
    (tmp_path / "_meta.yml").write_text("outputs: [pdf]\nversion: 2\n")
    [g] = _meta_groups(tmp_path).values()
    assert g.text == "outputs:\n- pdf\n- docx\n"
    _apply_all_keeping_output(tmp_path)
    assert (tmp_path / "a.md").read_text().startswith("# a.md")
    assert (tmp_path / "_meta.yml").read_text() == "version: 2\noutputs:\n- pdf\n- docx\n"


def test_frontmatter_key_set_again_lower_down_is_not_applied(tmp_path):
    (tmp_path / ".git").mkdir()
    _fm(tmp_path, "a.md", "status: draft\n")
    _fm(tmp_path, "sub/b.md", "status: draft\n")
    (tmp_path / "sub" / "_meta.yml").write_text("status: final\n")
    [g] = _meta_groups(tmp_path).values()
    assert not g.applicable and "sub/_meta.yml" in g.reason


def test_export_keys_stay_in_frontmatter(tmp_path):
    (tmp_path / ".git").mkdir()
    for n in "ab":
        _fm(tmp_path, f"{n}.md", "export_path: Cheat Sheets\nexport: true\n")
    assert set(_meta_groups(tmp_path)) == {"export"}
    assert _meta_groups(tmp_path, frontmatter=False) == {}


def test_template_name_never_shadowed_by_a_document(tmp_path):
    (tmp_path / ".git").mkdir()
    for client in ("a", "b"):
        _write(tmp_path / client, "about-blueshift.md", f"# Proposal\n\n{ABOUT}\nFor {client}.\n")
    [g] = find_shared_sections(tmp_path)
    assert g.include != "about-blueshift.md"  # it would include the document itself
    _apply_all_keeping_output(tmp_path)
    assert find_shared_sections(tmp_path) == []
    assert "{% include" in (tmp_path / "a" / "about-blueshift.md").read_text()


def test_chosen_name_that_would_include_a_document_is_refused(tmp_path):
    (tmp_path / ".git").mkdir()
    for client in ("a", "b"):
        _write(tmp_path / client, "proposal.md", f"# Proposal\n\n{ABOUT}\nFor {client}.\n")
    [g] = find_shared_sections(tmp_path)
    g.rename("proposal")
    with pytest.raises(FileExistsError, match="choose another name"):
        apply_groups([g])


def test_lint_hints_at_paragraphs_close_to_a_template(tmp_path):
    from md_doc.linter import lint_file

    (tmp_path / ".git").mkdir()
    _write(tmp_path / "templates", "about.md", ABOUT)
    near = ABOUT.replace("faster", "quicker")
    doc = _write(tmp_path / "a", "doc.md", f"---\ntitle: A\n---\n\n# Doc\n\n{near}\nOther text.\n")
    same = _write(tmp_path / "b", "doc.md", f"# Doc\n\n{ABOUT}")
    [hint] = [i for i in lint_file(doc) if "templates/about.md" in i.message]
    assert hint.severity == "warning"
    para = doc.read_text().splitlines().index(near.splitlines()[2]) + 1
    assert hint.message.startswith(f"line {para}: this paragraph is 9")
    assert "% similar to templates/about.md" in hint.message
    [hint] = [i for i in lint_file(same) if "templates/about.md" in i.message]
    assert "repeats templates/about.md" in hint.message
    # Nothing to report once the document includes the template, or if it is unrelated.
    same.write_text('# Doc\n\n{% include "about.md" %}\n')
    assert not [i for i in lint_file(same) if "templates/" in i.message]
    # A template out of reach (in another branch of the tree) is not suggested.
    _write(tmp_path / "c" / "templates", "only-c.md", ABOUT.replace("Blueshift", "Northwind"))
    assert all("only-c" not in i.message for i in lint_file(doc))


def _link_or_skip(link, target):
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are not available here")


def test_documents_linked_from_outside_the_folder_are_ignored(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.md").write_text(f"# Secret\n\n{ABOUT}\nOnly outside.\n")
    folder = tmp_path / "project"
    folder.mkdir()
    (folder / ".git").mkdir()
    for name in ("a", "b"):
        (folder / f"{name}.md").write_text(f"# {name}\n\n{ABOUT}\nEnd {name}.\n")
    _link_or_skip(folder / "linked.md", outside / "secret.md")

    groups = find_shared_sections(folder, min_docs=2, min_chars=40)

    paths = {o.doc.path.name for g in groups for o in g.occurrences}
    assert paths == {"a.md", "b.md"}


def test_links_that_stay_inside_the_folder_are_kept(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / "real").mkdir()
    (tmp_path / "real" / "a.md").write_text(f"# a\n\n{ABOUT}\nEnd a.\n")
    (tmp_path / "b.md").write_text(f"# b\n\n{ABOUT}\nEnd b.\n")
    _link_or_skip(tmp_path / "c.md", tmp_path / "real" / "a.md")

    groups = find_shared_sections(tmp_path, min_docs=2, min_chars=40)

    assert {o.doc.path.name for g in groups for o in g.occurrences} == {"a.md", "b.md", "c.md"}
