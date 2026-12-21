"""A label above a ``?[signature]`` never parts from its signature line (#116).

The label paragraph and the signature block (rule + caption) are separate
blocks, so without a keep-together rule a page break could fall between them:
the label at the foot of one page, the line at the top of the next.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from md_doc.builders.pdf import _group_label_with_field

# Several label + signature pairs spaced by uneven filler, so page breaks land
# at different points of a pair across the document.
_PAIRS = 18


def _body(kind: str) -> str:
    parts: list[str] = []
    for k in range(_PAIRS):
        parts.extend(f"Filler {k}.{i} occupies one line of the page." for i in range(1 + k % 4))
        label = f"**Declaration {k:02d}**"
        if kind == "row":
            parts.append(
                f"{label}\n\n?[row]\n?[signature: sig_{k:02d}] | **Date** ?[date: d_{k:02d}]\n?[/row]"
            )
        else:
            parts.append(f"{label}\n\n?[signature: sig_{k:02d}]")
    return "\n\n".join(parts) + "\n"


@pytest.fixture()
def tmp_repo(tmp_path):
    (tmp_path / ".git").mkdir()
    return tmp_path


def _write(tmp_repo: Path, body: str) -> tuple[Path, str]:
    doc = tmp_repo / "form.md"
    md = f"---\ntitle: F\n---\n\n# F\n\n{body}"
    doc.write_text(md, encoding="utf-8")
    return doc, md


@pytest.mark.parametrize("kind", ["plain", "row"])
def test_pdf_signature_label_and_line_share_a_page(tmp_repo, kind):
    pytest.importorskip("weasyprint")
    import pdfplumber

    from md_doc.builders.pdf import build

    doc, md = _write(tmp_repo, _body(kind))
    out = tmp_repo / "form.pdf"
    build(md, {"title": "F", "pdf_forms": True}, out, doc_path=doc, repo_root=tmp_repo)

    label_page: dict[str, int] = {}
    field_page: dict[str, int] = {}
    with pdfplumber.open(out) as pdf:
        assert len(pdf.pages) > 2  # enough pages that breaks fall inside pairs
        for number, page in enumerate(pdf.pages, start=1):
            for k in re.findall(r"Declaration (\d\d)", page.extract_text() or ""):
                label_page[k] = number
            for annot in page.annots or []:
                name = (annot.get("data") or {}).get("T")
                if isinstance(name, bytes) and name.startswith(b"sig_"):
                    field_page[name.decode()[4:]] = number

    assert sorted(label_page) == sorted(field_page) == [f"{k:02d}" for k in range(_PAIRS)]
    split = {
        k: (label_page[k], field_page[k]) for k in label_page if label_page[k] != field_page[k]
    }
    assert not split, f"signature label and line on different pages: {split}"


def test_label_paragraph_is_grouped_with_signature_block():
    html = (
        "<p><strong>Applicant</strong></p>\n"
        '<div class="signature-field">\n<textarea class="signature-input" name="s"></textarea>\n'
        '<div class="signature-line"></div>\n<div class="signature-label">Signature</div>\n</div>\n'
        "<p>After</p>"
    )
    out = _group_label_with_field(html)
    assert out.startswith('<div class="field-group"><p><strong>Applicant</strong></p>')
    assert out.endswith("</div></div>\n<p>After</p>")


def test_label_paragraph_is_not_grouped_with_a_plain_row():
    html = '<p>Label</p>\n<table class="field-row"><tr><td><input name="a"></td></tr></table>'
    assert _group_label_with_field(html) == html


@pytest.mark.parametrize("output_format", ["docx", "dotx"])
@pytest.mark.parametrize("kind", ["plain", "row"])
def test_word_signature_label_keeps_with_next(tmp_repo, output_format, kind):
    import zipfile

    from md_doc.builders.docx import build

    doc, md = _write(tmp_repo, _body(kind))
    out = tmp_repo / f"form.{output_format}"
    build(
        md,
        {"title": "F", "cover_page": False, "pdf_forms": True},
        out,
        output_format=output_format,
        doc_path=doc,
        repo_root=tmp_repo,
    )
    with zipfile.ZipFile(out) as z:
        xml = z.read("word/document.xml").decode("utf-8")

    labels = re.findall(r"<w:p>(?:(?!</w:p>).)*?Declaration \d\d</w:t>", xml, re.DOTALL)
    assert len(labels) == _PAIRS
    assert all("<w:keepNext/>" in p for p in labels)
