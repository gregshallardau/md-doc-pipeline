"""Tests for the Jinja2 Markdown renderer."""

import textwrap
from pathlib import Path

import pytest

from md_doc.renderer import render, render_string

# ── Fixtures ──────────────────────────────────────────────────────────────────


@pytest.fixture()
def tmp_repo(tmp_path):
    """Minimal repo with .git marker and root _meta.yml."""
    (tmp_path / ".git").mkdir()
    return tmp_path


def write_meta(directory: Path, data: str) -> None:
    (directory / "_meta.yml").write_text(textwrap.dedent(data))


def write_md(path: Path, content: str) -> None:
    path.write_text(textwrap.dedent(content))


# ── render_string tests ───────────────────────────────────────────────────────


class TestRenderString:
    def test_plain_passthrough(self):
        assert render_string("# Hello", {}) == "# Hello"

    def test_variable_substitution(self):
        result = render_string("Hello {{ name }}!", {"name": "Greg"})
        assert result == "Hello Greg!"

    def test_for_loop(self):
        source = "{% for item in items %}- {{ item }}\n{% endfor %}"
        result = render_string(source, {"items": ["a", "b", "c"]})
        assert "- a" in result
        assert "- b" in result
        assert "- c" in result

    def test_undefined_variable_renders_blank(self):
        result = render_string("Hello {{ missing }}!", {})
        assert result == "Hello !"

    def test_strict_raises_on_undefined(self):
        from jinja2 import UndefinedError

        with pytest.raises(UndefinedError):
            render_string("Hello {{ missing }}!", {}, strict=True)

    def test_include_fragment(self, tmp_path):
        fragment = tmp_path / "header.md"
        fragment.write_text("## AIB Header\n")
        source = "{% include 'header.md' %}\n# Body"
        result = render_string(source, {}, search_dirs=[tmp_path])
        assert "## AIB Header" in result
        assert "# Body" in result


# ── render() (file-based) tests ───────────────────────────────────────────────


class TestRender:
    def test_simple_variable_from_meta(self, tmp_repo):
        write_meta(tmp_repo, "product: Acme Insurance\n")
        doc = tmp_repo / "letter.md"
        write_md(doc, "Product: {{ product }}\n")
        result = render(doc, repo_root=tmp_repo)
        assert "Product: Acme Insurance" in result

    def test_frontmatter_preserved_verbatim(self, tmp_repo):
        doc = tmp_repo / "doc.md"
        content = "---\ntitle: My Doc\n---\n\nHello {{ world }}\n"
        doc.write_text(content)
        result = render(doc, repo_root=tmp_repo, extra_context={"world": "Greg"})
        assert result.startswith("---\ntitle: My Doc\n---\n")
        assert "Hello Greg" in result

    def test_frontmatter_variable_available(self, tmp_repo):
        doc = tmp_repo / "doc.md"
        doc.write_text("---\nauthor: Greg\n---\n\nBy {{ author }}\n")
        result = render(doc, repo_root=tmp_repo)
        assert "By Greg" in result

    def test_include_from_templates_subdir(self, tmp_repo):
        templates = tmp_repo / "templates"
        templates.mkdir()
        (templates / "footer.md").write_text("---\n*Confidential*\n")
        doc = tmp_repo / "doc.md"
        doc.write_text("# Main\n\n{% include 'footer.md' %}\n")
        result = render(doc, repo_root=tmp_repo)
        assert "*Confidential*" in result

    def test_include_from_doc_local_templates(self, tmp_repo):
        subdir = tmp_repo / "binder"
        subdir.mkdir()
        local_templates = subdir / "templates"
        local_templates.mkdir()
        (local_templates / "intro.md").write_text("## Product Intro\n")
        doc = subdir / "letter.md"
        doc.write_text("{% include 'intro.md' %}\n# Body\n")
        result = render(doc, repo_root=tmp_repo)
        assert "## Product Intro" in result

    def test_extra_context_overrides_config(self, tmp_repo):
        write_meta(tmp_repo, "product: Old\n")
        doc = tmp_repo / "doc.md"
        doc.write_text("{{ product }}\n")
        result = render(doc, repo_root=tmp_repo, extra_context={"product": "Override"})
        assert "Override" in result

    def test_config_values_available(self, tmp_repo):
        write_meta(tmp_repo, "version: '2.1'\nstatus: draft\n")
        doc = tmp_repo / "doc.md"
        doc.write_text("Version {{ version }} — {{ status }}\n")
        result = render(doc, repo_root=tmp_repo)
        assert "Version 2.1" in result
        assert "draft" in result

    def test_no_frontmatter_renders_body(self, tmp_repo):
        doc = tmp_repo / "doc.md"
        doc.write_text("# Hello {{ name }}\n")
        result = render(doc, repo_root=tmp_repo, extra_context={"name": "World"})
        assert result == "# Hello World\n"

    def test_nested_templates_intermediate_dir(self, tmp_repo):
        """templates/ in an intermediate ancestor dir is found (deepest wins)."""
        mid = tmp_repo / "products"
        deep = mid / "renewals"
        deep.mkdir(parents=True)
        (mid / "templates").mkdir()
        (mid / "templates" / "mid-header.md").write_text("## Mid Header\n")
        doc = deep / "letter.md"
        doc.write_text("{% include 'mid-header.md' %}\n# Body\n")
        result = render(doc, repo_root=tmp_repo)
        assert "## Mid Header" in result

    def test_nested_templates_deeper_overrides_ancestor(self, tmp_repo):
        """A templates/fragment.md closer to the document overrides the same name higher up."""
        mid = tmp_repo / "products"
        deep = mid / "renewals"
        deep.mkdir(parents=True)
        (mid / "templates").mkdir()
        (mid / "templates" / "header.md").write_text("## Mid Header\n")
        (deep / "templates").mkdir()
        (deep / "templates" / "header.md").write_text("## Deep Header\n")
        doc = deep / "letter.md"
        doc.write_text("{% include 'header.md' %}\n# Body\n")
        result = render(doc, repo_root=tmp_repo)
        assert "## Deep Header" in result
        assert "## Mid Header" not in result


class TestSeparateMergedTables:
    """Tables from adjacent {% include %} fragments must stay separate tables."""

    def test_include_boundary_tables_stay_separate(self, tmp_path):
        import markdown as md

        from md_doc.renderer import render

        (tmp_path / ".git").mkdir()
        tdir = tmp_path / "templates"
        tdir.mkdir()
        (tdir / "a.md").write_text("| A |\n|---|\n| 1 |\n", encoding="utf-8")
        (tdir / "b.md").write_text("| B |\n|---|\n| 2 |\n", encoding="utf-8")
        doc = tmp_path / "doc.md"
        doc.write_text(
            '---\ntitle: T\n---\n\n{% include "a.md" %}\n{% include "b.md" %}\n',
            encoding="utf-8",
        )
        body = render(doc, repo_root=tmp_path).split("---", 2)[-1]
        html = md.markdown(body, extensions=["tables"])
        assert html.count("<table") == 2

    def test_single_table_untouched(self):
        from md_doc.renderer import _separate_merged_tables

        t = "| A | B |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |\n"
        assert _separate_merged_tables(t) == t

    def test_separated_tables_untouched(self):
        from md_doc.renderer import _separate_merged_tables

        t = "| A |\n|---|\n| 1 |\n\n| B |\n|---|\n| 2 |\n"
        assert _separate_merged_tables(t) == t


# ── Macros see the variables of the folder the document lives in ──────────────


class TestSharedMacros:
    @pytest.fixture()
    def library(self, tmp_repo):
        (tmp_repo / "templates").mkdir()
        write_md(
            tmp_repo / "templates" / "macros.md",
            """\
            {% macro sign_off(name) %}Regards, {{ name }} ({{ client }}, {{ tier }}){% endmacro %}
            {% macro shadow(client) %}{{ client }}{% endmacro %}
            """,
        )
        write_meta(tmp_repo, "tier: standard\n")
        for folder, client, extra in (
            ("acme", "Acme", ""),
            ("blueshift", "Blueshift", "tier: gold\n"),
        ):
            (tmp_repo / folder).mkdir()
            write_meta(tmp_repo / folder, f"client: {client}\n{extra}")
            write_md(
                tmp_repo / folder / "doc.md",
                """\
                ---
                title: T
                ---
                {% from "macros.md" import sign_off %}{{ sign_off("Greg") }}
                """,
            )
        return tmp_repo

    def test_shared_macro_uses_each_folders_variables(self, library):
        acme = render(library / "acme" / "doc.md", repo_root=library)
        blue = render(library / "blueshift" / "doc.md", repo_root=library)
        assert "Regards, Greg (Acme, standard)" in acme
        assert "Regards, Greg (Blueshift, gold)" in blue

    def test_document_frontmatter_overrides_folder_value_inside_macro(self, library):
        doc = library / "acme" / "doc.md"
        doc.write_text(doc.read_text().replace("title: T", "title: T\nclient: Override"))
        assert "(Override, standard)" in render(doc, repo_root=library)

    def test_macro_arguments_win_over_variables(self, library):
        doc = library / "acme" / "doc.md"
        write_md(
            doc,
            """\
            ---
            title: T
            ---
            {% from "macros.md" import shadow %}{{ shadow("arg") }}
            """,
        )
        assert render(doc, repo_root=library).strip().endswith("arg")

    def test_strict_flags_a_variable_missing_inside_a_macro(self, library):
        from jinja2 import UndefinedError

        (library / "templates" / "macros.md").write_text(
            "{% macro m() %}{{ not_defined }}{% endmacro %}"
        )
        doc = library / "acme" / "doc.md"
        write_md(
            doc,
            """\
            ---
            title: T
            ---
            {% from "macros.md" import m %}{{ m() }}
            """,
        )
        with pytest.raises(UndefinedError):
            render(doc, repo_root=library, strict=True)

    def test_variables_set_in_the_document_need_with_context(self, library):
        (library / "templates" / "ctx.md").write_text(
            "{% macro note() %}[{{ local_note }}]{% endmacro %}"
        )
        doc = library / "acme" / "doc.md"
        write_md(
            doc,
            """\
            ---
            title: T
            ---
            {% set local_note = "hi" %}
            {% from "ctx.md" import note %}A{{ note() }}
            {% from "ctx.md" import note as note2 with context %}B{{ note2() }}
            """,
        )
        out = render(doc, repo_root=library)
        assert "A[]" in out and "B[hi]" in out

    def test_render_string_macros_see_the_context(self, tmp_path):
        (tmp_path / "m.md").write_text("{% macro hi() %}Hi {{ who }}{% endmacro %}")
        out = render_string(
            '{% from "m.md" import hi %}{{ hi() }}', {"who": "Ann"}, search_dirs=[tmp_path]
        )
        assert out == "Hi Ann"


class TestLayeredMacroLibraries:
    @pytest.fixture()
    def tree(self, tmp_repo):
        for path in ("templates", "acme/templates", "acme/proj/templates"):
            (tmp_repo / path).mkdir(parents=True)
        write_meta(tmp_repo, "client: Root\n")
        write_meta(tmp_repo / "acme", "client: Acme\n")
        write_md(
            tmp_repo / "templates" / "macros.md",
            """\
            {% macro sign_off(n) %}root-sign({{ n }},{{ client }}){% endmacro %}
            {% macro badge(t) %}root-badge({{ t }}){% endmacro %}
            """,
        )
        write_md(
            tmp_repo / "acme" / "templates" / "macros.md",
            "{% macro badge(t) %}acme-badge({{ t }}){% endmacro %}\n",
        )
        write_md(
            tmp_repo / "acme" / "proj" / "templates" / "macros.md",
            "{% macro extra() %}proj-extra{% endmacro %}\n",
        )
        return tmp_repo

    def _doc(self, directory: Path, body: str) -> Path:
        directory.mkdir(parents=True, exist_ok=True)
        doc = directory / "doc.md"
        write_md(doc, "---\ntitle: T\n---\n" + body + "\n")
        return doc

    IMPORT = '{% from "macros.md" import sign_off, badge %}{{ sign_off("G") }} {{ badge("x") }}'

    def test_root_library_applies_where_there_is_no_override(self, tree):
        out = render(self._doc(tree / "blue", self.IMPORT), repo_root=tree)
        assert "root-sign(G,Root) root-badge(x)" in out

    def test_deeper_file_overrides_one_macro_and_inherits_the_rest(self, tree):
        out = render(self._doc(tree / "acme" / "docs", self.IMPORT), repo_root=tree)
        assert "root-sign(G,Acme) acme-badge(x)" in out

    def test_three_levels_combine(self, tree):
        body = self.IMPORT + '{% from "macros.md" import extra %}{{ extra() }}'
        out = render(self._doc(tree / "acme" / "proj", body), repo_root=tree)
        assert "root-sign(G,Acme) acme-badge(x)proj-extra" in out

    def test_macro_file_beside_the_document_is_the_deepest_layer(self, tree):
        folder = tree / "acme" / "docs"
        folder.mkdir(parents=True)
        write_md(folder / "macros.md", "{% macro badge(t) %}local({{ t }}){% endmacro %}\n")
        out = render(self._doc(folder, self.IMPORT), repo_root=tree)
        assert "root-sign(G,Acme) local(x)" in out

    def test_other_fragments_still_use_the_deepest_file_only(self, tree):
        write_md(tree / "templates" / "footer.md", "root footer\n")
        write_md(tree / "acme" / "templates" / "footer.md", "acme footer\n")
        out = render(self._doc(tree / "acme" / "docs", '{% include "footer.md" %}'), repo_root=tree)
        assert "acme footer" in out and "root footer" not in out

    def test_macro_libraries_with_a_prefix_also_layer(self, tree):
        write_md(
            tree / "templates" / "legal-macros.md",
            "{% macro a() %}A-root{% endmacro %}{% macro b() %}B-root{% endmacro %}\n",
        )
        write_md(
            tree / "acme" / "templates" / "legal-macros.md", "{% macro b() %}B-acme{% endmacro %}\n"
        )
        doc = self._doc(
            tree / "acme" / "docs", '{% from "legal-macros.md" import a, b %}{{ a() }}{{ b() }}'
        )
        assert "A-rootB-acme" in render(doc, repo_root=tree)


def test_mermaid_hexagon_survives_jinja(tmp_path):
    doc = tmp_path / "d.md"
    (tmp_path / "pyproject.toml").write_text("", encoding="utf-8")
    doc.write_text(
        "# T\n\n```mermaid\nflowchart TD\n  A --> MQ{{Message queue}}\n  A --> h{{Hex}}\n```\n\n"
        "Version {{ v }} and {{ v }}.\n",
        encoding="utf-8",
    )
    out = render(doc, repo_root=tmp_path, extra_context={"v": "1.2"})
    assert "MQ{{Message queue}}" in out and "h{{Hex}}" in out
    assert "Version 1.2 and 1.2." in out  # ordinary variables are still filled in


def test_mermaid_standalone_variable_is_still_a_variable(tmp_path):
    doc = tmp_path / "d.md"
    (tmp_path / "pyproject.toml").write_text("", encoding="utf-8")
    doc.write_text("```mermaid\nflowchart TD\n  A[{{ name }}] --> B\n```\n", encoding="utf-8")
    assert "A[Zed]" in render(doc, repo_root=tmp_path, extra_context={"name": "Zed"})


def test_heading_followed_by_heading_travels_with_it():
    from md_doc.builders.pdf import _keep_heading_with_next

    html = "<h2>Section</h2>\n<h3>Case</h3>\n<p>Body text</p>\n"
    out = _keep_heading_with_next(html)
    assert out.count('class="keep-with-next"') == 1
    wrapped = out.split('class="keep-with-next">')[1].split("</div>")[0]
    assert "<h2>Section</h2>" in wrapped and "<h3>Case</h3>" in wrapped
