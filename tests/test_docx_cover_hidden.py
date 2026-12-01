"""A theme that hides a cover element hides it in Word as well as in the PDF.

Word does not render CSS, so ``display: none`` / ``visibility: hidden`` on a
``.cover-*`` rule must be read by the Word builder explicitly — otherwise text
the PDF never shows (a cover footer, say) still appears on the Word cover.
"""

from __future__ import annotations

import pdfplumber
import pytest
from docx import Document

from md_doc.builders.docx import build as build_docx
from md_doc.builders.pdf import build as build_pdf
from md_doc.theme import generate_default_theme

CONFIG = {
    "title": "Cover",
    "author": "Fixture Author",
    "date": "2026-01-01",
    "cover_page": True,
    "cover_label": "LABELWORD",
    "cover_subtitle": "SUBTITLEWORD",
    "cover_version": "VERSIONWORD",
    "cover_footer_text": "FOOTERWORD text",
}

CASES = [
    (".cover-footer", "display: none", "FOOTERWORD"),
    (".cover-footer", "visibility: hidden", "FOOTERWORD"),
    (".cover-meta", "display: none", "Prepared"),
    (".cover-label", "display: none", "LABELWORD"),
    (".cover-subtitle", "display: none", "SUBTITLEWORD"),
    (".cover-version", "display: none", "VERSIONWORD"),
]


def _texts(tmp_path, css: str) -> tuple[str, str]:
    (tmp_path / ".git").mkdir(exist_ok=True)
    (tmp_path / "_theme.css").write_text(generate_default_theme() + css)
    doc = tmp_path / "cover.md"
    doc.write_text("# Cover\n\nBody.\n")
    build_pdf(doc.read_text(), CONFIG, tmp_path / "c.pdf", doc_path=doc, repo_root=tmp_path)
    build_docx(doc.read_text(), CONFIG, tmp_path / "c.docx", doc_path=doc, repo_root=tmp_path)
    with pdfplumber.open(tmp_path / "c.pdf") as pdf:
        pdf_text = pdf.pages[0].extract_text() or ""
    word_text = "\n".join(p.text for p in Document(str(tmp_path / "c.docx")).paragraphs)
    return pdf_text, word_text


def test_visible_by_default(tmp_path):
    pdf_text, word_text = _texts(tmp_path, "")
    for _, _, word in CASES:
        assert word in pdf_text and word in word_text, word


@pytest.mark.parametrize("selector,declaration,word", CASES)
def test_hidden_in_both(tmp_path, selector, declaration, word):
    pdf_text, word_text = _texts(tmp_path, f"\n{selector} {{ {declaration}; }}\n")
    assert word not in pdf_text, "precondition: the PDF hides it"
    assert word not in word_text, f"{selector} {{ {declaration} }} must hide it in Word too"
