"""A numbered list straight after a bullet list (or the reverse) is a list of its own (#118)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from click.testing import CliRunner
from docx import Document

from md_doc import critic
from md_doc.builders.pdf import _MD_EXTENSIONS, _expand_form_fields
from md_doc.cli import main
from md_doc.math import markdown_html


def _html(body: str) -> str:
    return markdown_html(body, _MD_EXTENSIONS)


def _tags(html: str) -> list[str]:
    """The list open/close tags in document order, e.g. ``['ul', '/ul', 'ol', '/ol']``."""
    return re.findall(r"<(/?(?:ul|ol))\b", html)


@pytest.mark.parametrize("gap", ["\n\n", "\n"], ids=["blank-line", "no-blank-line"])
def test_bullets_then_numbers(gap):
    html = _html(f"- a\n- b{gap}1. x\n2. y\n")
    assert _tags(html) == ["ul", "/ul", "ol", "/ol"]
    assert re.search(r"<ul>\s*<li>a</li>\s*<li>b</li>\s*</ul>", html)
    assert re.search(r"<ol>\s*<li>x</li>\s*<li>y</li>\s*</ol>", html)


@pytest.mark.parametrize("gap", ["\n\n", "\n"], ids=["blank-line", "no-blank-line"])
def test_numbers_then_bullets(gap):
    html = _html(f"1. x\n2. y{gap}- a\n- b\n")
    assert _tags(html) == ["ol", "/ol", "ul", "/ul"]


def test_tight_lists_stay_tight_when_split():
    # Before the fix, the joined list turned loose and wrapped items in <p>.
    assert "<p>" not in _html("- a\n- b\n\n1. x\n2. y\n")


def test_three_alternating_lists():
    html = _html("- a\n\n1. x\n\n- b\n")
    assert _tags(html) == ["ul", "/ul", "ol", "/ol", "ul", "/ul"]


@pytest.mark.parametrize(
    "body, expected",
    [
        ("- a\n    - b\n\n    1. x\n    2. y\n", ["ul", "ul", "/ul", "ol", "/ol", "/ul"]),
        ("- a\n    1. x\n    - b\n", ["ul", "ol", "/ol", "ul", "/ul", "/ul"]),
        ("1. a\n    1. x\n\n    - b\n", ["ol", "ol", "/ol", "ul", "/ul", "/ol"]),
    ],
)
def test_nested_change_of_type(body, expected):
    assert _tags(_html(body)) == expected


def test_nested_list_of_other_type_stays_inside_its_item():
    html = _html("- a\n    1. x\n    2. y\n- b\n")
    assert _tags(html) == ["ul", "ol", "/ol", "/ul"]


@pytest.mark.parametrize("marker", ["-", "*", "+", "1."])
def test_loose_list_of_one_type_stays_one_list(marker):
    html = _html(f"{marker} a\n\n{marker} b\n\n{marker} c\n")
    tag = "ol" if marker == "1." else "ul"
    assert _tags(html) == [tag, f"/{tag}"]
    assert html.count("<li>") == 3


def test_different_bullet_characters_stay_one_list():
    assert _tags(_html("- a\n* b\n+ c\n")) == ["ul", "/ul"]


def test_list_starting_at_another_number():
    html = _html("- a\n\n3. x\n4. y\n")
    assert _tags(html) == ["ul", "/ul", "ol", "/ol"]
    assert re.search(r"<ol>\s*<li>x</li>\s*<li>y</li>", html)


def test_fenced_code_is_untouched():
    html = _html("```\n- a\n1. b\n```\n")
    assert _tags(html) == []
    assert "- a\n1. b" in html


def test_list_item_paragraphs_and_code_stay_in_their_list():
    html = _html("1. x\n\n    para\n\n        code\n\n- c\n")
    assert _tags(html) == ["ol", "/ol", "ul", "/ul"]
    assert re.search(r"<ol>.*para.*code.*</ol>", html, re.DOTALL)


def test_blockquote_lists_split():
    html = _html("> - a\n> - b\n>\n> 1. x\n")
    assert _tags(html) == ["ul", "/ul", "ol", "/ol"]


def test_form_fields_in_adjacent_lists():
    body = _expand_form_fields(
        "- ?[checkbox: a, label=A]\n- ?[checkbox: b, label=B]\n\n1. ?[text: x]\n2. ?[text: y]\n",
        True,
    )
    html = _html(body)
    assert _tags(html) == ["ul", "/ul", "ol", "/ol"]
    assert re.search(r"<ol>\s*<li><input[^>]*name=\"x\"", html)


@pytest.mark.parametrize("mode", ["accept", "show"])
def test_criticmarkup_in_adjacent_lists(mode):
    body = critic.prepare(
        "- {++added++} a\n- b\n\n1. {--gone--} x\n2. y\n", {"review_markup": mode}, "pdf"
    )
    html = _html(body)
    assert _tags(html) == ["ul", "/ul", "ol", "/ol"]
    if mode == "show":
        assert '<li><ins class="critic-ins">added</ins> a</li>' in html
        assert '<li><del class="critic-del">gone</del> x</li>' in html


def test_pptx_uses_the_extension():
    from md_doc.builders import pptx

    assert "md_doc.lists" in pptx._MD_EXTENSIONS


def _styles(tmp_path: Path, body: str) -> dict[str, str]:
    (tmp_path / "pyproject.toml").write_text("", encoding="utf-8")
    (tmp_path / "d.md").write_text(f"---\ntitle: T\noutputs: [docx]\n---\n\n{body}", "utf-8")
    result = CliRunner().invoke(main, ["build", str(tmp_path / "d.md"), "--force"])
    assert result.exit_code == 0, result.output
    return {p.text: p.style.name for p in Document(str(tmp_path / "d.docx")).paragraphs}


def test_docx_second_list_is_numbered(tmp_path):
    styles = _styles(tmp_path, "- one\n- two\n\n1. first\n2. second\n")
    assert styles["one"] == styles["two"] == "List Bullet"
    assert styles["first"] == styles["second"] == "List Number"
