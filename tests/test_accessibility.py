"""Accessibility (#98): text alternatives, structure, language, lint rules.

The reference document ``tests/fixtures/accessibility/reference.md`` is built once
to PDF/UA-1, Word and PowerPoint. Its PDF is validated with veraPDF when veraPDF is
installed (``VERAPDF`` names the command, else ``verapdf`` on ``PATH``); CI's
``accessibility`` job installs it. Without veraPDF that one test is skipped.
"""

from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest
from click.testing import CliRunner
from lxml import etree

from md_doc import accessibility as a11y
from md_doc.cli import main

FIXTURE = Path(__file__).parent / "fixtures" / "accessibility"
WP = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"

try:
    import md_doc_mermaid  # noqa: F401

    HAVE_MERMAID = True
except ImportError:  # pragma: no cover - the plugin ships in the default install
    HAVE_MERMAID = False


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def test_label_svg_adds_role_title_and_desc() -> None:
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"><rect/></svg>'
    out = a11y.label_svg(svg, "Sales & costs", "Two bars")
    assert 'role="img"' in out and 'alt="Sales &amp; costs. Two bars"' in out
    assert "<title>Sales &amp; costs</title><desc>Two bars</desc><rect/>" in out


def test_label_svg_replaces_an_existing_title_and_label() -> None:
    svg = '<svg aria-label="old"><title>old</title><rect/></svg>'
    out = a11y.label_svg(svg, "new")
    assert out.count("<title>") == 1 and "<title>new</title>" in out
    assert 'aria-label="new"' in out and "old" not in out


def test_label_svg_empty_alt_is_decorative() -> None:
    out = a11y.label_svg("<svg><rect/></svg>", "")
    assert 'aria-hidden="true"' in out and "<title>" not in out


def test_label_svg_inside_html_labels_the_first_svg() -> None:
    html = '<div class="x"><svg width="1"><g/></svg></div>'
    assert a11y.label_svg(html, "A").startswith('<div class="x"><svg width="1" role="img"')


def test_alt_text_and_default_alt() -> None:
    assert a11y.alt_text("Short.", "Longer  text") == "Short. Longer text"
    assert a11y.alt_text(None, None) == ""
    assert a11y.default_alt("chart") == "Chart"
    assert a11y.default_alt("swatches") == "Swatches diagram"


def test_contrast_ratio() -> None:
    assert a11y.contrast_ratio((0, 0, 0), (255, 255, 255)) == pytest.approx(21)
    assert a11y.contrast_ratio((119, 119, 119), (255, 255, 255)) == pytest.approx(4.48, abs=0.01)


def test_word_picture_alt_and_decorative_flag() -> None:
    import io

    from docx import Document
    from PIL import Image

    png = io.BytesIO()
    Image.new("RGB", (2, 2)).save(png, format="PNG")
    doc = Document()
    first = doc.add_paragraph().add_run().add_picture(io.BytesIO(png.getvalue()))
    second = doc.add_paragraph().add_run().add_picture(io.BytesIO(png.getvalue()))
    a11y.set_picture_alt(first, "  A   chart ")
    a11y.set_picture_alt(second, "")
    a11y.mark_decorative(second)  # idempotent
    doc_prs = list(doc.element.body.iter(f"{WP}docPr"))
    assert doc_prs[0].get("descr") == "A chart" and not a11y.is_decorative(doc_prs[0])
    assert doc_prs[1].get("descr") is None and a11y.is_decorative(doc_prs[1])
    assert etree.tostring(doc_prs[1]).count(b"decorative ") == 1


# ---------------------------------------------------------------------------
# Figures: alt comment, generated text, components, charts
# ---------------------------------------------------------------------------


def _fence_html(language: str, source: str, before: str = "") -> str:
    from html import escape

    return f'{before}<pre><code class="language-{language}">{escape(source)}</code></pre>'


@pytest.mark.skipif(not HAVE_MERMAID, reason="needs the mermaid plugin")
def test_alt_comment_overrides_the_generated_text() -> None:
    from md_doc import fences

    src = 'pie title Sales\n  "A": 1\n  "B": 2\n'
    generated = fences.render_html(_fence_html("mermaid", src), None)
    assert "<title>Pie chart: Sales, 2 slices</title>" in generated
    custom = fences.render_html(_fence_html("mermaid", src, "<!-- alt: Sales split -->\n"), None)
    assert "<title>Sales split</title>" in custom and "<!-- alt" not in custom
    decorative = fences.render_html(_fence_html("mermaid", src, "<!-- alt: -->"), None)
    assert 'aria-hidden="true"' in decorative


@pytest.mark.skipif(not HAVE_MERMAID, reason="needs the mermaid plugin")
def test_office_pictures_carry_the_alt_text() -> None:
    pytest.importorskip("cairosvg")
    from md_doc import fences

    images: list = []
    src = "flowchart LR\n  accTitle: Order flow\n  accDescr: Cart to delivery\n  A --> B\n"
    out = fences.render_images(_fence_html("mermaid", src), None, images, fmt="docx")
    assert 'alt="Order flow. Cart to delivery"' in out


def test_component_alt_option_and_default() -> None:
    from md_doc.components import expand_components

    block = "::: process\nsteps: [Plan, Build]\n{alt}:::\n"
    default = expand_components(block.format(alt=""), fmt="pdf")
    assert re.search(r'<svg[^>]*role="img"', default) and "<title>" in default
    custom = expand_components(block.format(alt="alt: Two steps\n"), fmt="docx")
    assert 'alt="Two steps"' in custom


def test_chart_description() -> None:
    from md_doc import charts

    assert charts.describe("mark: bar\ntitle: Revenue\n") == ("Bar chart: Revenue", None)
    assert charts.describe('{"mark": {"type": "line"}, "description": "Up"}') == (
        "Line chart",
        "Up",
    )
    assert charts.describe("layer:\n  - mark: area\n") == ("Area chart", None)
    assert charts.describe("[not a mapping") == ("Chart", None)


# ---------------------------------------------------------------------------
# Lint
# ---------------------------------------------------------------------------


def test_markdown_problems() -> None:
    body = "\n".join(
        [
            "# Title",  # 1
            "### Skipped",  # 2
            "![](a.png) and ![Logo](b.png)",  # 3
            '<img src="c.png"> <img src="d.png" alt="">',  # 4
            "[click here](https://x.test) [](https://y.test) [](#heading) [Report](r.pdf)",  # 5
            "",  # 6
            "| | |",  # 7
            "| --- | --- |",  # 8
            "| a | b |",  # 9
            "```",  # 10
            "![](ignored.png) [here](x)",  # 11
            "```",  # 12
            "`![](inline.png)` <!-- ![](comment.png) -->",  # 13
        ]
    )
    found = a11y.markdown_problems(body, first_line=10)
    lines = sorted({line for line, _ in found})
    assert lines == [11, 12, 13, 14, 16]
    text = " | ".join(message for _, message in found)
    assert "h1 to h3" in text and "'a.png' has no alt text" in text
    assert "'c.png' has no alt attribute" in text and "d.png" not in text
    assert "'click here'" in text and "https://y.test' has no text" in text
    assert "#heading" not in text and "no header row" in text


def test_lang_problem() -> None:
    assert "no `lang`" in (a11y.lang_problem({}) or "")
    assert "not a language tag" in (a11y.lang_problem({"lang": "english!"}) or "")
    assert a11y.lang_problem({"lang": "en-GB"}) is None


def test_theme_contrast_problems() -> None:
    css = ":root { --ink: #999999; } body { color: var(--ink); } h2 { color: #e67e22 } h1 { color: #000 }"
    problems = a11y.theme_contrast_problems(css, {})
    assert any(p.startswith("Body text (#999999 on #ffffff)") for p in problems)
    assert any(p.startswith("h2 headings") for p in problems)
    assert not any(p.startswith("h1") for p in problems)
    scoped = a11y.theme_contrast_problems(".report-body h3 { color: #ffcc00 }", {})
    assert scoped and scoped[0].startswith("h3 headings (#ffcc00")
    bar = a11y.theme_contrast_problems(
        "body { color: #000 }",
        {"page_header_bar": True, "page_header_bar_color": "#ffff00"},
    )
    assert bar and bar[0].startswith("Page header bar text (#ffffff on #ffff00)")


def test_example_themes_meet_contrast_minimums() -> None:
    from md_doc.linter import lint_file

    root = Path(__file__).resolve().parents[1]
    docs = sorted((root / "examples").rglob("*.md"))
    assert docs
    problems = [
        f"{doc.relative_to(root)}: {issue.message}"
        for doc in docs
        for issue in lint_file(doc, repo_root=root)
        if issue.category == "accessibility" and "contrast" in issue.message
    ]
    assert problems == []


def _lint(tmp_path: Path, frontmatter: str, body: str, css: str | None = None):
    from md_doc.linter import lint_file

    (tmp_path / ".git").mkdir(exist_ok=True)
    if css is not None:
        (tmp_path / "_theme.css").write_text(css)
    doc = tmp_path / "d.md"
    doc.write_text(f"---\ntitle: T\n{frontmatter}---\n{body}")
    return [i for i in lint_file(doc, repo_root=tmp_path) if i.category == "accessibility"]


def test_lint_reports_warnings_with_lines(tmp_path: Path) -> None:
    issues = _lint(tmp_path, "", "# T\n\n![](a.png)\n", css="body { color: #aaa }")
    assert all(i.severity == "warning" for i in issues)
    image = next(i for i in issues if "a.png" in i.message)
    assert image.line == 6 and image.message.startswith("line 6: accessibility:")
    assert any("no `lang`" in i.message and i.line is None for i in issues)
    assert any("Body text (#aaaaaa" in i.message and "_theme.css" in i.message for i in issues)


def test_lint_strict_makes_errors_and_off_skips(tmp_path: Path) -> None:
    strict = _lint(tmp_path, "accessibility: strict\n", "# T\n\n![](a.png)\n")
    assert strict and all(i.severity == "error" for i in strict)
    assert _lint(tmp_path, "accessibility: off\n", "# T\n\n![](a.png)\n") == []
    assert _lint(tmp_path, "lang: en\n", "# T\n\n![Chart](a.png)\n") == []


def test_accessibility_key_is_validated() -> None:
    from md_doc.config_schema import validate_config

    assert validate_config({"accessibility": "strict"}) == []
    assert validate_config({"accessibility": False}) == []  # a bare `off` in YAML
    assert validate_config({"accessibility": "loud"})[0][0] == "error"
    assert a11y.accessibility_mode(False) == "off" and a11y.accessibility_mode("STRICT") == "strict"


# ---------------------------------------------------------------------------
# PDF: tagged figures, title display, form field names
# ---------------------------------------------------------------------------


def _pdf_catalog_and_figures(path: Path) -> tuple[dict, list]:
    from pdfminer.pdfdocument import PDFDocument
    from pdfminer.pdfparser import PDFParser
    from pdfminer.pdftypes import resolve1
    from pdfminer.psparser import PSLiteral

    figures: list = []
    with path.open("rb") as fh:
        doc = PDFDocument(PDFParser(fh))
        catalog = {k: resolve1(v) for k, v in doc.catalog.items()}

        def walk(element: object) -> None:
            element = resolve1(element)
            if isinstance(element, dict):
                kind = resolve1(element.get("S"))
                if isinstance(kind, PSLiteral) and kind.name == "Figure":
                    alt = resolve1(element.get("Alt"))
                    figures.append(alt.decode() if isinstance(alt, bytes) else alt)
                kids = resolve1(element.get("K"))
                for kid in kids if isinstance(kids, list) else [kids]:
                    walk(kid)

        walk(catalog.get("StructTreeRoot"))
        viewer = resolve1(catalog.get("ViewerPreferences")) or {}
        catalog["ViewerPreferences"] = {k: resolve1(v) for k, v in viewer.items()}
    return catalog, figures


def test_display_title_finisher_on_untagged_pdf(tmp_path: Path) -> None:
    import weasyprint

    from md_doc.pdf_features import display_title_finisher

    out = tmp_path / "t.pdf"
    weasyprint.HTML(string="<title>Doc</title><p>x</p>").write_pdf(
        out, finisher=display_title_finisher()
    )
    catalog, _ = _pdf_catalog_and_figures(out)
    assert catalog["ViewerPreferences"].get("DisplayDocTitle") is True
    untitled = tmp_path / "u.pdf"
    weasyprint.HTML(string="<p>x</p>").write_pdf(untitled, finisher=display_title_finisher())
    assert "DisplayDocTitle" not in _pdf_catalog_and_figures(untitled)[0]["ViewerPreferences"]


def test_inline_svg_is_a_tagged_figure_with_alt(tmp_path: Path) -> None:
    import weasyprint

    from md_doc.pdf_features import enable_svg_figure_tags

    enable_svg_figure_tags()
    enable_svg_figure_tags()  # idempotent
    svg = a11y.label_svg(
        '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"><rect width="5" height="5"/></svg>',
        "A square",
    )
    out = tmp_path / "t.pdf"
    weasyprint.HTML(string=f'<html lang="en"><body><p>x</p>{svg}</body></html>').write_pdf(
        out, pdf_tags=True
    )
    assert _pdf_catalog_and_figures(out)[1] == ["A square"]


def test_form_fields_get_accessible_names() -> None:
    from md_doc.builders.pdf import _collect_form_field_meta

    meta = _collect_form_field_meta(
        '<input type="text" name="contact_email">'
        '<label class="option-item"><input type="checkbox" name="agree"> I agree</label>'
        '<input type="text" name="who" title="Full name">'
        '<span><label><input type="radio" name="size" value="s"> Small</label></span>'
    )
    assert meta["contact_email"]["accessible_name"] == "Contact email"
    assert meta["agree"]["accessible_name"] == "I agree"
    assert meta["who"]["tooltip"] == "Full name"
    assert meta["size"]["accessible_name"] == "Size"  # a radio group is named by its field


# ---------------------------------------------------------------------------
# The reference document, in every format
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def reference(tmp_path_factory: pytest.TempPathFactory) -> Path:
    if not HAVE_MERMAID:
        pytest.skip("needs the mermaid plugin")
    pytest.importorskip("cairosvg")
    root = tmp_path_factory.mktemp("a11y")
    (root / ".git").mkdir()
    for item in FIXTURE.iterdir():
        shutil.copy(item, root / item.name)
    result = CliRunner().invoke(main, ["build", str(root), "--force"])
    assert result.exit_code == 0, result.output
    return root


def test_reference_pdf_tags_every_figure(reference: Path) -> None:
    catalog, figures = _pdf_catalog_and_figures(reference / "reference.pdf")
    assert catalog["Lang"] == b"en-GB"
    assert catalog["ViewerPreferences"].get("DisplayDocTitle") is True
    assert "Order flow from cart to delivery" in figures
    assert "Pie chart: Revenue by region, 3 slices" in figures
    assert "Company logo" in figures and "Logo" in figures
    assert all(figures), f"figures without /Alt: {figures}"


def test_reference_docx_pictures_language_and_headers(reference: Path) -> None:
    with zipfile.ZipFile(reference / "reference.docx") as z:
        parts = {n: z.read(n) for n in z.namelist() if n.endswith(".xml")}
    descriptions = []
    for name, xml in parts.items():
        if not re.fullmatch(r"word/(document|header\d*|footer\d*)\.xml", name):
            continue
        for doc_pr in etree.fromstring(xml).iter(f"{WP}docPr"):
            assert doc_pr.get("descr") or a11y.is_decorative(doc_pr), (name, doc_pr.get("name"))
            descriptions.append(doc_pr.get("descr"))
    assert "Order flow from cart to delivery" in descriptions
    assert "Company logo" in descriptions and "Logo" in descriptions
    assert b'w:lang w:val="en-GB"' in parts["word/styles.xml"]
    assert b"<dc:language>en-GB</dc:language>" in parts["docProps/core.xml"]
    assert b"<w:tblHeader/>" in parts["word/document.xml"]


def test_reference_pptx_pictures_and_slide_titles(reference: Path) -> None:
    from pptx import Presentation

    prs = Presentation(str(reference / "reference.pptx"))
    for slide in prs.slides:
        assert slide.shapes.title is not None and slide.shapes.title.text.strip()
        for shape in slide.shapes:
            if shape.shape_type == 13:  # picture
                c_nv_pr = shape._element.nvPicPr.cNvPr
                assert c_nv_pr.get("descr") or a11y.is_decorative(c_nv_pr)


def test_untitled_slide_gets_an_offslide_title(tmp_path: Path) -> None:
    from pptx import Presentation

    (tmp_path / ".git").mkdir()
    (tmp_path / "deck.md").write_text(
        "---\ntitle: Deck\noutputs: [pptx]\nslide_split: marker\n---\n"
        "# Deck\n\n<!-- slide -->\n\nNo heading here.\n"
    )
    result = CliRunner().invoke(main, ["build", str(tmp_path), "--force"])
    assert result.exit_code == 0, result.output
    prs = Presentation(str(tmp_path / "deck.pptx"))
    last = prs.slides[-1].shapes.title
    assert last.text == "Deck (continued)" and last.top < 0


def _verapdf() -> list[str] | None:
    command = os.environ.get("VERAPDF")
    if command:
        return shlex.split(command)
    found = shutil.which("verapdf")
    return [found] if found else None


def test_reference_pdf_passes_verapdf_ua1(reference: Path) -> None:
    command = _verapdf()
    if command is None:
        pytest.skip("veraPDF is not installed (set VERAPDF or put verapdf on PATH)")
    result = subprocess.run(
        [*command, "-f", "ua1", "--format", "xml", str(reference / "reference.pdf")],
        capture_output=True,
        text=True,
        timeout=300,
    )
    report = result.stdout
    assert 'isCompliant="true"' in report, report[-4000:]
