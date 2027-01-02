"""The ``fonts`` key reaches the Word path: font names, table layout and charts (#124).

A family supplied by ``fonts`` is available on every machine, as it is to the PDF.
These tests build against fonts shipped in the repository and simulate different
machines with a private fontconfig setup, so they do not depend on the fonts the
machine running them has installed.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest
from docx import Document
from docx.oxml.ns import qn

from md_doc import docx_theme
from md_doc.builders.docx import build

ROOT = Path(__file__).resolve().parent.parent
_FONT_DIR = next(
    (p.parent for p in ROOT.glob("md-doc-web-editor/**/standard_fonts/LiberationSans-Regular.ttf")),
    None,
)
pytestmark = pytest.mark.skipif(_FONT_DIR is None, reason="bundled Liberation fonts not found")

THEME = """
@page { size: A4; margin: 25mm 20mm 22mm 25mm; }
body { font-family: 'Brand', sans-serif; font-size: 10pt; }
h1, h2 { font-family: 'Brand', sans-serif; }
th, td { padding: 4pt 9pt; font-size: 10pt; }
"""

BODY = """# Fonts

Body text.

| Name | Description | Amount |
| --- | --- | --- |
| Widget Wonderful | A remarkably wide description of mmmm and WWWW things | 1,234,567.89 |
| Gadget | Short | 12 |
"""


def _project(root: Path, with_fonts: bool = True) -> tuple[Path, dict]:
    """A project whose theme asks for 'Brand', supplied (or not) by the fonts key."""
    (root / ".git").mkdir(parents=True, exist_ok=True)
    (root / "fonts").mkdir(exist_ok=True)
    for name in ("Regular", "Bold"):
        shutil.copy(_FONT_DIR / f"LiberationSans-{name}.ttf", root / "fonts")
    (root / "_theme.css").write_text(THEME)
    doc = root / "doc.md"
    doc.write_text(BODY)
    config: dict = {"title": "Fonts", "cover_page": False}
    if with_fonts:
        config["fonts"] = [
            {
                "family": "Brand",
                "regular": "fonts/LiberationSans-Regular.ttf",
                "bold": "fonts/LiberationSans-Bold.ttf",
            }
        ]
    return doc, config


def _ascii_fonts(path: Path) -> set[str]:
    body = Document(str(path)).element.body
    return {el.get(qn("w:ascii")) for el in body.iter(qn("w:rFonts")) if el.get(qn("w:ascii"))}


def _grid(path: Path) -> list[int]:
    grid = Document(str(path)).tables[0]._tbl.find(qn("w:tblGrid"))
    return [int(col.get(qn("w:w"))) for col in grid.findall(qn("w:gridCol"))]


@pytest.mark.parametrize("machine_font", ["DejaVu Sans", "FreeSerif"])
def test_word_gets_the_supplied_family(tmp_path, monkeypatch, machine_font):
    # Whatever the build machine would match, the supplied family is the one Word gets.
    monkeypatch.setattr(docx_theme, "_match_installed", lambda stack: machine_font)
    doc, config = _project(tmp_path)
    out = tmp_path / "doc.docx"
    build(BODY, config, out, doc_path=doc, repo_root=tmp_path)
    assert _ascii_fonts(out) == {"Brand"}


def test_word_falls_back_to_the_machine_without_the_fonts_key(tmp_path, monkeypatch):
    monkeypatch.setattr(docx_theme, "_match_installed", lambda stack: "FreeSerif")
    doc, config = _project(tmp_path, with_fonts=False)
    out = tmp_path / "doc.docx"
    build(BODY, config, out, doc_path=doc, repo_root=tmp_path)
    assert _ascii_fonts(out) == {"FreeSerif"}


def test_supplied_family_follows_css_fallback_order(monkeypatch):
    supplied = {"brand": "Brand"}
    monkeypatch.setattr(docx_theme, "_match_installed", lambda stack: "Inter")
    # An installed family listed first still wins, as in the PDF ...
    assert docx_theme._supplied_font_stack("'Inter', 'Brand', sans-serif", supplied) == "Inter"
    # ... but one that is not installed falls through to the supplied family.
    assert docx_theme._supplied_font_stack("'Missing', 'Brand', serif", supplied) == "Brand"
    assert docx_theme._supplied_font_stack("brand, sans-serif", supplied) == "Brand"
    assert docx_theme._supplied_font_stack("'Other', sans-serif", supplied) is None


_BUILD_SCRIPT = textwrap.dedent("""
    import json, sys
    from pathlib import Path
    from docx import Document
    from docx.oxml.ns import qn
    from md_doc.builders.docx import build

    root, body, config = Path(sys.argv[1]), sys.argv[2], json.loads(sys.argv[3])
    out = root / "doc.docx"
    build(body, config, out, doc_path=root / "doc.md", repo_root=root)
    document = Document(str(out))
    grid = document.tables[0]._tbl.find(qn("w:tblGrid"))
    print(json.dumps({
        "grid": [int(c.get(qn("w:w"))) for c in grid.findall(qn("w:gridCol"))],
        "fonts": sorted({e.get(qn("w:ascii")) for e in document.element.body.iter(qn("w:rFonts"))
                         if e.get(qn("w:ascii"))}),
    }))
    """)


def _build_on_machine(tmp_path: Path, machine: str, font_file: str, with_fonts: bool) -> dict:
    """Build in a process whose fontconfig sees only *font_file* (a simulated machine)."""
    fonts = tmp_path / f"{machine}-fonts"
    fonts.mkdir()
    shutil.copy(_FONT_DIR / font_file, fonts)
    conf = tmp_path / f"{machine}.conf"
    conf.write_text(
        '<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig>'
        f"<dir>{fonts}</dir><cachedir>{tmp_path / (machine + '-cache')}</cachedir>"
        "</fontconfig>"
    )
    project = tmp_path / f"{machine}-project-{with_fonts}"
    project.mkdir()
    doc, config = _project(project, with_fonts=with_fonts)
    env = {**os.environ, "FONTCONFIG_FILE": str(conf)}
    result = subprocess.run(
        [sys.executable, "-c", _BUILD_SCRIPT, str(project), BODY, json.dumps(config)],
        capture_output=True,
        text=True,
        env=env,
        cwd=ROOT,
        timeout=300,
        check=True,
    )
    return json.loads(result.stdout.strip().splitlines()[-1])


def test_table_geometry_does_not_depend_on_the_machine_fonts(tmp_path):
    # Two "machines" whose only installed font differs, so their fallback differs.
    italic = "LiberationSans-Italic.ttf"
    bold = "LiberationSans-BoldItalic.ttf"
    without = [
        _build_on_machine(tmp_path, "a", italic, with_fonts=False),
        _build_on_machine(tmp_path, "b", bold, with_fonts=False),
    ]
    # The simulation is real: without the fonts key the column widths follow the machine.
    assert without[0]["grid"] != without[1]["grid"]

    a = _build_on_machine(tmp_path, "c", italic, with_fonts=True)
    b = _build_on_machine(tmp_path, "d", bold, with_fonts=True)
    assert a["fonts"] == b["fonts"] == ["Brand"]
    assert a["grid"] == b["grid"]


def test_table_layout_measures_with_the_supplied_files(tmp_path):
    from md_doc.table_layout import css_column_weights

    _project(tmp_path)
    css = tmp_path / "_theme.css"
    rows = [[(False, "Widget Wonderful"), (False, "WWWW mmmm WWWW mmmm"), (False, "1")]]
    from md_doc.pdf_features import _font_face

    regular = _font_face("Brand", tmp_path / "fonts/LiberationSans-Regular.ttf", "400", "normal")
    bold = _font_face("Brand", tmp_path / "fonts/LiberationSans-Bold.ttf", "400", "normal")
    # The same table measured with a wider face for 'Brand' gets different columns.
    assert css_column_weights(rows, css, 300, regular) != css_column_weights(rows, css, 300, bold)
