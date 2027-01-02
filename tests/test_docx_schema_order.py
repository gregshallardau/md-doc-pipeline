"""Word output keeps property elements in ECMA-376 schema order.

LibreOffice tolerates misordered or repeated ``w:pPr`` / ``w:rPr`` /
``w:tblPr`` / ``w:tcPr`` children, but Microsoft Word refuses the whole file
("unreadable content"). The cover page used to break this, which made every
Word document with ``cover_page: true`` fail to open in Word.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest
from lxml import etree

from md_doc.builders._ooxml_order import _ORDERS, _REPEATABLE, normalize_element
from md_doc.builders.docx import build

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

COVERS = {
    "default": {},
    "everything": {
        "cover_bar_position": "both",
        "cover_bar_logo": "logo.png",
        "cover_logo": "logo.png",
        "cover_stripe": True,
        "cover_stripe_text": "SIDE",
        "cover_subtitle": "Sub",
        "cover_version": "v2",
        "cover_meta_detail": "Line A\nLine B",
    },
    "text-on-bar": {"cover_text_on_bar": True, "cover_bar_height": "140mm"},
    "background": {
        "cover_background": "#eeeeee",
        "cover_text_align": "center",
        "page_header_bar": True,
        "header_logo": "logo.png",
        "footer_left": "Acme",
    },
}


@pytest.fixture()
def tmp_repo(tmp_path):
    (tmp_path / ".git").mkdir()
    from PIL import Image

    Image.new("RGB", (200, 60), "red").save(tmp_path / "logo.png")
    return tmp_path


def _build(tmp_repo: Path, config: dict, fmt: str) -> Path:
    md = (
        "# Cover Test\n\n[TOC]\n\nDear [[contact_name]].\n\n## Section\n\n"
        "| a | b |\n|---|---|\n| 1 | 2 |\n\n> quote\n"
    )
    doc_path = tmp_repo / "doc.md"
    doc_path.write_text(md, encoding="utf-8")
    out = tmp_repo / f"out.{fmt}"
    build(
        md,
        {"title": "Cover Test", "author": "Ada", "cover_page": True, **config},
        out,
        output_format=fmt,
        doc_path=doc_path,
        repo_root=tmp_repo,
    )
    return out


def _parts(out: Path) -> dict[str, etree._Element]:
    with zipfile.ZipFile(out) as z:
        return {
            n: etree.fromstring(z.read(n))
            for n in z.namelist()
            if n.startswith("word/") and n.endswith(".xml") and "/theme/" not in n
        }


def _order_problems(root: etree._Element) -> list[str]:
    problems = []
    for container in root.iter(*_ORDERS):
        order = _ORDERS[container.tag]
        ranks = [order[c.tag] for c in container if c.tag in order]
        if ranks != sorted(ranks):
            names = [etree.QName(c).localname for c in container]
            problems.append(f"{etree.QName(container).localname}: {names}")
        tags = [c.tag for c in container if c.tag in order and c.tag not in _REPEATABLE]
        if len(tags) != len(set(tags)):
            problems.append(f"duplicate child in {etree.QName(container).localname}")
    return problems


@pytest.mark.parametrize("fmt", ["docx", "dotx"])
@pytest.mark.parametrize("variant", sorted(COVERS))
def test_cover_output_is_schema_ordered(tmp_repo, variant, fmt):
    out = _build(tmp_repo, COVERS[variant], fmt)
    for name, root in _parts(out).items():
        assert _order_problems(root) == [], name


def test_cover_specifics(tmp_repo):
    """The exact constructs that made Word reject the cover."""
    out = _build(tmp_repo, {}, "docx")
    body = _parts(out)["word/document.xml"]
    for pPr in body.iter(f"{W}pPr"):
        rpr = pPr.find(f"{W}rPr")
        if rpr is not None:
            # Paragraph-mark rPr sits after every pPrBase element.
            assert all(
                c.tag in (f"{W}rPr", f"{W}sectPr", f"{W}pPrChange") for c in rpr.itersiblings()
            )
            assert len(rpr.findall(f"{W}sz")) <= 1
    frame = next(body.iter(f"{W}framePr")).getparent()
    tags = [etree.QName(c).localname for c in frame]
    assert tags.index("framePr") < tags.index("pBdr") < tags.index("jc")
    tblPr = next(body.iter(f"{W}tblPr"))
    tags = [etree.QName(c).localname for c in tblPr]
    assert tags.index("tblW") < tags.index("tblBorders") < tags.index("tblLook")


def test_settings_update_fields_before_compat(tmp_repo):
    settings = _parts(_build(tmp_repo, {}, "docx"))["word/settings.xml"]
    tags = [etree.QName(c).localname for c in settings]
    assert "updateFields" in tags  # the [TOC] marker adds it
    assert tags.index("updateFields") < tags.index("compat")
    assert settings.find(f"{W}zoom").get(f"{W}percent") == "100"


def test_normalize_keeps_last_duplicate_and_extensions():
    xml = (
        f'<w:rPr xmlns:w="{W[1:-1]}" xmlns:x="urn:x">'
        '<w:sz w:val="2"/><x:ext/><w:b/><w:sz w:val="20"/></w:rPr>'
    )
    root = etree.fromstring(xml)
    normalize_element(root)
    # The later sz wins; the unknown element keeps its place relative to its
    # (absent) predecessor; b moves before sz.
    assert [etree.QName(c).localname for c in root] == ["ext", "b", "sz"]
    assert root.find(f"{W}sz").get(f"{W}val") == "20"
