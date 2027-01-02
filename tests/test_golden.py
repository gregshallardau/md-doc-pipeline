"""Golden-output tests: reference documents built to PDF and DOCX, compared with approved outputs.

The documents in ``tests/golden/documents/`` cover the features people rely on (cover page,
header and section bars, tables, lists, callouts, footnotes, Mermaid diagrams and charts,
maths, forms, review markup, page and section breaks, a client override theme). They are
built once per run with the real ``md-doc build`` command, and every output is compared
with the approved copy in ``tests/golden/approved/``:

* **PDF** by structure, not bytes: per page the size, text runs with their font, size,
  colour and box, filled/stroked rectangles, images and annotations (links, form fields),
  with positions compared to a tolerance; plus a low-resolution PNG of every page compared
  with a blurred, thresholded pixel difference.
* **DOCX** by the normalised XML of the body, styles, headers, footers, footnotes and
  comments (volatile attributes such as rsids and dates removed) plus a text and structure
  summary.

``uv run pytest tests/test_golden.py --update-golden`` rewrites the approved outputs; review
the git diff and commit it with the change that caused it. Set ``MD_DOC_GOLDEN_ARTIFACTS`` to
keep the actual outputs and visual differences of a failing run (CI uploads them).

Determinism: the fixture date and author are fixed in ``_meta.yml``, ``SOURCE_DATE_EPOCH`` is
set, and every font in the fixture theme is ``Golden Sans``, bound with the ``fonts`` key to
the Liberation Sans files vendored with the web editor's pdf.js. The build also runs under a
fontconfig file whose only installed font is that family (``_pinned_fonts``), because the
Word builder and the chart renderer look fonts up on the machine as well. So neither format
depends on the fonts installed on the machine. See docs/handbook.md#word-and-pdf-golden-outputs.
"""

from __future__ import annotations

import difflib
import importlib.util
import io
import json
import logging
import os
import re
import shutil
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pdfplumber
import pypdfium2 as pdfium
import pytest
from click.testing import CliRunner
from lxml import etree
from PIL import Image as PIL_Image
from PIL import ImageFilter as PIL_ImageFilter

from md_doc import charts
from md_doc.cli import main

REPO = Path(__file__).resolve().parent.parent
GOLDEN = Path(__file__).parent / "golden"
DOCUMENTS = GOLDEN / "documents"
APPROVED = GOLDEN / "approved"
FONT_GLOB = "md-doc-web-editor/md_doc_web_editor/static/vendor/pdfjs-*/standard_fonts"
FONTS = ("Regular", "Bold", "Italic", "BoldItalic")

#: 2026-10-07T00:00:00Z, the fixture date: tracked-change and PDF metadata timestamps.
SOURCE_DATE_EPOCH = "1791331200"

#: Every output the fixtures produce, relative to the build output directory.
REVIEW_VARIANTS = ("clean", "original", "simple", "hybrid", "markup")
OUTPUTS = [
    "report.pdf",
    "report.docx",
    "diagrams.pdf",
    "diagrams.docx",
    "form-form.pdf",
    "form.docx",
    "charts.pdf",
    "charts.docx",
    "clients/stormfront/proposal.pdf",
    "clients/stormfront/proposal.docx",
    *(f"review-{variant}.{ext}" for variant in REVIEW_VARIANTS for ext in ("pdf", "docx")),
]
#: Outputs that need an optional extra; skipped (not failed) when it is missing.
NEEDS_CHARTS = {"charts.pdf", "charts.docx"}
#: Outputs that need the mermaid plugin (plugins/mermaid); skipped in a core-only install.
NEEDS_MERMAID = {"diagrams.pdf", "diagrams.docx"}
MERMAID = importlib.util.find_spec("md_doc_mermaid") is not None


def _available(name: str) -> bool:
    if name in NEEDS_CHARTS and not charts.available():
        return False
    return MERMAID or name not in NEEDS_MERMAID


# Tolerances. Text, fonts, colours and page count must match exactly; positions are
# rounded to 0.5pt and may move by up to POSITION_TOLERANCE (a fraction of a line) so
# sub-point differences in text shaping between machines do not fail the suite.
ROUND = 0.5
POSITION_TOLERANCE = 1.0  # pt
SIZE_TOLERANCE = 0.05  # pt, font sizes
PNG_DPI = 36
PIXEL_THRESHOLD = 48  # 0-255 per channel after a 1px blur
PIXEL_FRACTION = 0.001  # at most 0.1% of the page's pixels may differ

#: Word parts compared as normalised XML (python-docx boilerplate such as numbering and
#: settings is left out).
DOCX_PARTS = re.compile(r"word/(document|styles|footnotes|comments|header\d+|footer\d+)\.xml")
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
#: Attributes that change between otherwise identical builds or carry build times.
VOLATILE_ATTRS = {
    f"{{{W}}}date",
    "{http://schemas.microsoft.com/office/word/2010/wordml}paraId",
    "{http://schemas.microsoft.com/office/word/2010/wordml}textId",
}


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------


def _round(value: float) -> float:
    return round(float(value) / ROUND) * ROUND


def _clear_font_caches() -> None:
    """Forget the installed-font lookups md-doc caches per process.

    Cleared around the golden build so it neither reuses answers from the machine's fonts
    nor leaves its pinned answers behind for later tests.
    """
    from md_doc import diagram_theme, docx_theme, table_layout

    docx_theme._resolve_font_stack.cache_clear()
    table_layout._layout.cache_clear()
    table_layout._code_pitch.cache_clear()
    table_layout._row_heights.cache_clear()
    diagram_theme._FONT_FILE_CACHE.clear()


def _pinned_fonts(font_dir: Path, root: Path) -> Path:
    """Install the fixture font as ``Golden Sans``; return a fontconfig file with only it.

    The PDF takes the family from the ``fonts`` key, but the Word builder also asks the
    machine: it resolves CSS fallback lists (``'Golden Sans', sans-serif``), sizes table
    columns, code lines and form rows by laying them out with WeasyPrint from the theme CSS
    alone, and measures text with ``fc-match``. On an ordinary machine those find its default
    sans (Inter on one, DejaVu Sans on the CI runner) and the .docx changes with it. Under the
    returned file every such lookup, generic families included, finds the Liberation Sans
    files renamed ``Golden Sans``. Vega-Lite (vl-convert) keeps its own font list, so the
    renamed files are registered there too and charts are measured with the font they show.
    """
    from fontTools.ttLib import TTFont

    installed = root / "installed-fonts"
    installed.mkdir()
    for face in FONTS:
        font = TTFont(font_dir / f"LiberationSans-{face}.ttf")
        full = "Golden Sans" + {"Regular": "", "BoldItalic": " Bold Italic"}.get(face, f" {face}")
        name_table = font["name"]
        name_table.removeNames(nameID=16)  # typographic family/subfamily, if any
        name_table.removeNames(nameID=17)
        for name_id, value in {1: "Golden Sans", 4: full, 6: f"GoldenSans-{face}"}.items():
            name_table.setName(value, name_id, 3, 1, 0x409)
            name_table.setName(value, name_id, 1, 0, 0)
        font.save(installed / f"GoldenSans-{face}.ttf")
    if charts.available():
        import vl_convert

        vl_convert.register_font_directory(str(installed))
    conf = root / "fonts.conf"
    conf.write_text(
        '<?xml version="1.0"?>\n<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">\n'
        f"<fontconfig><dir>{installed}</dir><cachedir>{root / 'fc-cache'}</cachedir>"
        "</fontconfig>\n"
    )
    return conf


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Build every fixture document once, in a throwaway copy of the fixture tree."""
    if not (REPO / "md-doc-web-editor").is_dir():  # e.g. the source archive
        pytest.skip("golden fixture fonts come from md-doc-web-editor; needs a repository checkout")
    font_dirs = sorted(REPO.glob(FONT_GLOB))
    assert font_dirs, f"golden fixture fonts not found ({FONT_GLOB}): update FONT_GLOB"
    root = tmp_path_factory.mktemp("golden")
    src, out = root / "src", root / "out"
    shutil.copytree(DOCUMENTS, src)
    (src / ".git").mkdir()  # the cascade root
    (src / "fonts").mkdir()
    for face in FONTS:
        shutil.copy(font_dirs[-1] / f"LiberationSans-{face}.ttf", src / "fonts")
    if not charts.available():
        (src / "charts.md").unlink()
    if not MERMAID:
        (src / "diagrams.md").unlink()

    logger = logging.getLogger("md_doc")
    saved = logger.level, list(logger.handlers), logger.propagate
    pinned_env = {
        "SOURCE_DATE_EPOCH": SOURCE_DATE_EPOCH,
        # Read afresh by every WeasyPrint FontConfiguration and by fc-match subprocesses.
        "FONTCONFIG_FILE": str(_pinned_fonts(font_dirs[-1], root)),
    }
    previous_env = {key: os.environ.get(key) for key in pinned_env}
    os.environ.update(pinned_env)
    _clear_font_caches()
    try:
        result = CliRunner().invoke(
            main, ["--quiet", "build", str(src), "--force", "--strict", "-o", str(out)]
        )
    finally:
        for key, value in previous_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        _clear_font_caches()
        logger.setLevel(saved[0])
        logger.handlers[:] = saved[1]
        logger.propagate = saved[2]
    assert result.exit_code == 0, result.output
    return out


def _artifacts(name: str) -> Path | None:
    base = os.environ.get("MD_DOC_GOLDEN_ARTIFACTS")
    if not base:
        return None
    path = Path(base) / name
    shutil.rmtree(path, ignore_errors=True)
    path.mkdir(parents=True)
    return path


# ---------------------------------------------------------------------------
# PDF summary
# ---------------------------------------------------------------------------


def _colour(value: Any) -> str:
    """A PDF fill/stroke colour as ``#rrggbb`` (or ``none``)."""
    if value is None:
        return "none"
    if isinstance(value, (int, float)):
        value = (value,)
    try:
        channels = [float(c) for c in value]
    except (TypeError, ValueError):
        return "pattern"
    if len(channels) == 1:
        channels = channels * 3
    if len(channels) == 4:  # CMYK
        c, m, y, k = channels
        channels = [(1 - c) * (1 - k), (1 - m) * (1 - k), (1 - y) * (1 - k)]
    if len(channels) != 3:
        return "pattern"
    return "#" + "".join(f"{round(c * 255):02x}" for c in channels)


def _box(obj: dict[str, Any]) -> list[float]:
    return [_round(obj[k]) for k in ("x0", "top", "x1", "bottom")]


def _runs(page: Any) -> list[list[Any]]:
    """Words merged into runs of one line, font, size and colour, in reading order."""
    words = page.extract_words(
        extra_attrs=["fontname", "size", "non_stroking_color"], keep_blank_chars=True
    )
    runs: list[list[Any]] = []
    for word in words:
        font = re.sub(r"^[A-Z]{6}\+", "", word["fontname"])
        style = [font, _round(word["size"] * 10) / 10, _colour(word["non_stroking_color"])]
        if runs:
            last = runs[-1]
            same_line = abs(last[5] - word["top"]) < 1 and last[1:4] == style
            if same_line and 0 <= word["x0"] - last[6] < word["size"] * 0.6:
                last[0] += " " + word["text"]
                last[6] = word["x1"]
                last[7] = max(last[7], word["bottom"])
                continue
        runs.append([word["text"], *style, word["x0"], word["top"], word["x1"], word["bottom"]])
    return [[*run[:4], *(_round(v) for v in run[4:])] for run in runs]


def pdf_summary(path: Path) -> dict[str, Any]:
    pages = []
    with pdfplumber.open(path) as document:
        for page in document.pages:
            rects = sorted(
                [
                    _colour(rect.get("non_stroking_color") if rect.get("fill") else None),
                    _colour(rect.get("stroking_color") if rect.get("stroke") else None),
                    *_box(rect),
                ]
                for rect in page.rects
            )
            annots = sorted(
                [
                    str(annot.get("data", {}).get("Subtype", "")).strip("/'"),
                    str(annot.get("title") or annot.get("uri") or ""),
                    *_box(annot),
                ]
                for annot in page.annots
            )
            pages.append(
                {
                    "size": [_round(page.width), _round(page.height)],
                    "runs": _runs(page),
                    "rects": rects,
                    "images": sorted(_box(image) for image in page.images),
                    "annots": annots,
                }
            )
    return {"pages": pages}


def dump_pdf_summary(summary: dict[str, Any]) -> str:
    """JSON with one run/rect/image/annotation per line, so review diffs stay readable."""
    lines = ['{"pages": [']
    for p, page in enumerate(summary["pages"]):
        lines.append(" {")
        lines.append(f'  "size": {json.dumps(page["size"])},')
        keys = ["runs", "rects", "images", "annots"]
        for k, key in enumerate(keys):
            items = page[key]
            close = "]" + ("," if k < len(keys) - 1 else "")
            if not items:
                lines.append(f'  "{key}": []' + close[1:])
                continue
            lines.append(f'  "{key}": [')
            for i, item in enumerate(items):
                sep = "," if i < len(items) - 1 else ""
                lines.append("   " + json.dumps(item, ensure_ascii=False) + sep)
            lines.append("  " + close)
        lines.append(" }" + ("," if p < len(summary["pages"]) - 1 else ""))
    lines.append("]}")
    return "\n".join(lines) + "\n"


#: Per item kind: how many leading fields are compared exactly (text, font, colours, names);
#: the rest are numbers compared with a tolerance. A run's font size (index 2) is the
#: exception: it is numeric but held to SIZE_TOLERANCE.
_EXACT_FIELDS = {"runs": 4, "rects": 2, "images": 0, "annots": 2}


def _item_matches(kind: str, actual: list[Any], approved: list[Any]) -> bool:
    exact = _EXACT_FIELDS[kind]
    if len(actual) != len(approved):
        return False
    for index, (a, b) in enumerate(zip(actual, approved)):
        if kind == "runs" and index == 2:
            ok = abs(a - b) <= SIZE_TOLERANCE
        elif index < exact:
            ok = a == b
        else:
            ok = abs(a - b) <= POSITION_TOLERANCE
        if not ok:
            return False
    return True


def compare_pdf_summaries(actual: dict[str, Any], approved: dict[str, Any]) -> list[str]:
    """Differences beyond the tolerances, as readable lines (empty when they match)."""
    if len(actual["pages"]) != len(approved["pages"]):
        return [f"page count {len(actual['pages'])} != approved {len(approved['pages'])}"]
    problems: list[str] = []
    for number, (got, want) in enumerate(zip(actual["pages"], approved["pages"]), 1):
        if any(abs(a - b) > ROUND for a, b in zip(got["size"], want["size"])):
            problems.append(f"page {number}: size {got['size']} != approved {want['size']}")
        for kind in _EXACT_FIELDS:
            if len(got[kind]) != len(want[kind]):
                problems.append(
                    f"page {number}: {len(got[kind])} {kind} != approved {len(want[kind])}"
                )
                continue
            for a, b in zip(got[kind], want[kind]):
                if not _item_matches(kind, a, b):
                    problems.append(f"page {number} {kind}: {a} != approved {b}")
    return problems


# ---------------------------------------------------------------------------
# PDF pictures
# ---------------------------------------------------------------------------


def pdf_pages_png(path: Path) -> list[Any]:
    images = []
    document = pdfium.PdfDocument(str(path))
    try:
        for index in range(len(document)):
            bitmap = document[index].render(scale=PNG_DPI / 72)
            images.append(bitmap.to_pil().convert("RGB"))
            bitmap.close()
    finally:
        document.close()
    return images


def png_bytes(image: Any) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def visual_difference(actual: Any, approved: Any) -> tuple[float, Any]:
    """Fraction of pixels that differ noticeably after a 1px blur, and a difference image."""
    if actual.size != approved.size:
        return 1.0, None
    blur = PIL_ImageFilter.GaussianBlur(1)
    a = np.asarray(actual.convert("RGB").filter(blur), dtype=np.int16)
    b = np.asarray(approved.convert("RGB").filter(blur), dtype=np.int16)
    changed = np.abs(a - b).max(axis=2) > PIXEL_THRESHOLD
    diff = np.full(changed.shape + (3,), 255, dtype=np.uint8)
    diff[changed] = (220, 0, 0)
    return float(changed.mean()), PIL_Image.fromarray(diff)


# ---------------------------------------------------------------------------
# DOCX
# ---------------------------------------------------------------------------


def _strip_volatile(root: Any) -> None:
    for element in root.iter():
        if not isinstance(element.tag, str):
            continue
        for attr in list(element.attrib):
            local = etree.QName(attr).localname
            if attr in VOLATILE_ATTRS or local.startswith("rsid"):
                del element.attrib[attr]


def _keep_used_styles(styles: Any, used: set[str]) -> None:
    """Drop the template's unused style definitions (and latent styles) from styles.xml.

    The kept set is every style the compared parts reference, the defaults of each type,
    and everything those are based on or linked to, so a change to any style that can
    affect the document still shows up.
    """
    definitions = {s.get(f"{{{W}}}styleId"): s for s in styles.iter(f"{{{W}}}style")}
    keep = set(used) | {
        sid for sid, s in definitions.items() if s.get(f"{{{W}}}default") in {"1", "true"}
    }
    pending = list(keep)
    while pending:
        style = definitions.get(pending.pop())
        if style is None:
            continue
        for ref in ("basedOn", "link", "next"):
            node = style.find(f"{{{W}}}{ref}")
            target = node.get(f"{{{W}}}val") if node is not None else None
            if target and target not in keep:
                keep.add(target)
                pending.append(target)
    for sid, style in definitions.items():
        if sid not in keep:
            style.getparent().remove(style)
    for latent in list(styles.iter(f"{{{W}}}latentStyles")):
        latent.getparent().remove(latent)


def docx_parts(path: Path) -> dict[str, str]:
    """Normalised, pretty-printed XML of the compared Word parts."""
    parser = etree.XMLParser(remove_blank_text=True)
    roots: dict[str, Any] = {}
    with zipfile.ZipFile(path) as archive:
        for name in sorted(archive.namelist()):
            if DOCX_PARTS.fullmatch(name):
                roots[name.removeprefix("word/")] = etree.fromstring(archive.read(name), parser)
    used = {
        node.get(f"{{{W}}}val")
        for name, root in roots.items()
        if name != "styles.xml"
        for tag in ("pStyle", "rStyle", "tblStyle")
        for node in root.iter(f"{{{W}}}{tag}")
    }
    if "styles.xml" in roots:
        _keep_used_styles(roots["styles.xml"], used)
    parts: dict[str, str] = {}
    for name, root in roots.items():
        _strip_volatile(root)
        parts[name] = etree.tostring(root, pretty_print=True, encoding="unicode")
    return parts


def _text(element: Any) -> str:
    out = []
    for node in element.iter():
        tag = etree.QName(node).localname if isinstance(node.tag, str) else ""
        if tag == "t" and node.text:
            inserted = any(etree.QName(a).localname == "ins" for a in node.iterancestors())
            out.append(f"[+{node.text}+]" if inserted else node.text)
        elif tag == "delText" and node.text:
            out.append(f"[-{node.text}-]")
        elif tag == "tab":
            out.append("\t")
        elif tag == "br":
            out.append("[page break]" if node.get(f"{{{W}}}type") == "page" else "\n")
        elif tag in {"drawing", "pict"}:
            out.append("[image]")
        elif tag == "oMath":
            out.append("[math]")
        elif tag == "fldChar" and node.get(f"{{{W}}}fldCharType") == "begin":
            out.append("[field]")
    return "".join(out)


def _style(element: Any) -> str:
    style = element.find(f"{{{W}}}pPr/{{{W}}}pStyle")
    return style.get(f"{{{W}}}val") if style is not None else "Normal"


def _section(sect: Any) -> str:
    size = sect.find(f"{{{W}}}pgSz")
    if size is None:
        return "SECTION"
    orient = size.get(f"{{{W}}}orient", "portrait")
    return f"SECTION {size.get(f'{{{W}}}w')}x{size.get(f'{{{W}}}h')} {orient}"


def docx_summary(path: Path) -> str:
    """A readable outline: paragraphs with their style, tables, sections, headers, media."""
    lines: list[str] = []
    with zipfile.ZipFile(path) as archive:
        body = etree.fromstring(archive.read("word/document.xml")).find(f"{{{W}}}body")
        for block in body:
            tag = etree.QName(block).localname
            if tag == "p":
                lines.append(f"P[{_style(block)}] {_text(block)}".rstrip())
                sect = block.find(f"{{{W}}}pPr/{{{W}}}sectPr")
                if sect is not None:
                    lines.append(_section(sect))
            elif tag == "tbl":
                rows = block.findall(f"{{{W}}}tr")
                columns = len(block.findall(f"{{{W}}}tblGrid/{{{W}}}gridCol"))
                lines.append(f"TABLE {len(rows)}x{columns}")
                for row in rows:
                    cells = [_text(cell).replace("\n", " ") for cell in row.findall(f"{{{W}}}tc")]
                    lines.append("  | " + " | ".join(cells))
            elif tag == "sectPr":
                lines.append(_section(block))
        for name in sorted(archive.namelist()):
            match = re.fullmatch(r"word/((?:header|footer|footnotes|comments)\d*)\.xml", name)
            if match:
                text = _text(etree.fromstring(archive.read(name))).strip()
                lines.append(f"{match.group(1).upper()}: {text}")
        for name in sorted(n for n in archive.namelist() if n.startswith("word/media/")):
            with PIL_Image.open(io.BytesIO(archive.read(name))) as image:
                lines.append(f"MEDIA {Path(name).suffix} {image.width}x{image.height}")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Approval
# ---------------------------------------------------------------------------


def _diff(approved: str, actual: str, name: str, limit: int = 60) -> str:
    lines = list(
        difflib.unified_diff(
            approved.splitlines(), actual.splitlines(), f"approved/{name}", f"actual/{name}", n=1
        )
    )
    more = f"\n... {len(lines) - limit} more diff lines" if len(lines) > limit else ""
    return "\n".join(lines[:limit]) + more


def _approved_files(directory: Path) -> Iterator[Path]:
    return (
        (p for p in sorted(directory.iterdir()) if p.is_file()) if directory.is_dir() else iter(())
    )


def approved_dir(name: str) -> Path:
    """``approved/report.pdf.golden/``: the suffix keeps .gitignore's ``*.pdf`` off it."""
    return APPROVED / f"{name}.golden"


def _write_approved(directory: Path, files: dict[str, bytes]) -> None:
    shutil.rmtree(directory, ignore_errors=True)
    directory.mkdir(parents=True)
    for name, data in files.items():
        (directory / name).write_bytes(data)


def _output(built: Path, name: str) -> Path:
    if name in NEEDS_CHARTS and not charts.available():
        pytest.skip("Vega-Lite charts need the charts extra (vl-convert-python)")
    if name in NEEDS_MERMAID and not MERMAID:
        pytest.skip("Mermaid diagrams need the mermaid plugin (uv sync --group mermaid)")
    path = built / name
    assert path.is_file(), f"{name} was not built"
    return path


UPDATE_HINT = "If the change is intended, run `uv run pytest tests/test_golden.py --update-golden`"


def test_outputs_match_the_manifest(built: Path) -> None:
    """A new or vanished output must be added to OUTPUTS (and approved) deliberately."""
    produced = sorted(
        p.relative_to(built).as_posix()
        for p in built.rglob("*")
        if p.is_file() and not p.name.startswith(".")
    )
    expected = sorted(n for n in OUTPUTS if _available(n))
    assert produced == expected
    approved = {
        p.parent.relative_to(APPROVED).as_posix().removesuffix(".golden")
        for p in APPROVED.rglob("summary.*")
    }
    stale = sorted(approved - set(OUTPUTS))
    assert not stale, f"approved outputs with no fixture (delete them): {stale}"


PINNED_FONT = "Golden Sans"


def test_word_fonts_are_pinned(built: Path) -> None:
    """The Word output names only the pinned family, never a font found on the machine.

    The Word builder resolves the theme's ``'Golden Sans', sans-serif`` against the installed
    fonts; without ``_pinned_fonts`` that writes the machine's default sans (Inter on one,
    DejaVu Sans on another) into the .docx.
    """
    # The compared parts only: styles.xml keeps the styles the document uses, not the
    # template's unused ones (whose fixed fonts such as Courier come from python-docx).
    word_fonts = {
        font
        for docx in built.rglob("*.docx")
        for xml in docx_parts(docx).values()
        for font in re.findall(r'w:(?:ascii|hAnsi|cs)="([^"]*)"', xml)
    }
    assert word_fonts <= {PINNED_FONT}, f"Word output names machine fonts: {sorted(word_fonts)}"


_WORD_PARTS = re.compile(r"word/(document|header\d*|footer\d*)\.xml")


def test_word_pictures_have_text_alternatives(built: Path) -> None:
    """Every picture in the Word outputs has alt text or is marked decorative (#98)."""
    from md_doc.accessibility import is_decorative

    missing = []
    for docx in sorted(built.rglob("*.docx")):
        with zipfile.ZipFile(docx) as z:
            for part in z.namelist():
                if not _WORD_PARTS.fullmatch(part):
                    continue
                root = etree.fromstring(z.read(part))
                for doc_pr in root.iter(
                    "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}docPr"
                ):
                    if not (doc_pr.get("descr") or "").strip() and not is_decorative(doc_pr):
                        missing.append(f"{docx.relative_to(built)}:{part}:{doc_pr.get('name')}")
    assert not missing, f"pictures without alt text or a decorative flag: {missing}"


def test_word_headings_do_not_skip_levels(built: Path) -> None:
    """Body headings use real Heading N styles and never skip a level (#98)."""
    for docx in sorted(built.rglob("*.docx")):
        with zipfile.ZipFile(docx) as z:
            xml = z.read("word/document.xml").decode()
        levels = [int(n) for n in re.findall(r'<w:pStyle w:val="Heading(\d)"/>', xml)]
        assert levels, f"{docx.name} has no Heading styles"
        for before, after in zip(levels, levels[1:]):
            assert after <= before + 1, f"{docx.name} skips from Heading {before} to {after}"


@pytest.mark.parametrize("name", [n for n in OUTPUTS if n.endswith(".pdf")])
def test_pdf_matches_approved(built: Path, name: str, request: pytest.FixtureRequest) -> None:
    pdf = _output(built, name)
    summary = pdf_summary(pdf)
    images = pdf_pages_png(pdf)
    directory = approved_dir(name)
    if request.config.getoption("--update-golden"):
        files = {"summary.json": dump_pdf_summary(summary).encode()}
        files.update({f"page-{i}.png": png_bytes(im) for i, im in enumerate(images, 1)})
        _write_approved(directory, files)
        return
    summary_file = directory / "summary.json"
    assert summary_file.is_file(), f"no approved output for {name}. {UPDATE_HINT}"
    approved = json.loads(summary_file.read_text())
    artifacts = _artifacts(name)
    problems = compare_pdf_summaries(summary, approved)
    approved_pngs = sorted(directory.glob("page-*.png"), key=lambda p: int(p.stem[5:]))
    if len(approved_pngs) != len(images):
        problems.append(f"{len(images)} page images != approved {len(approved_pngs)}")
    for number, (image, png) in enumerate(zip(images, approved_pngs), 1):
        with PIL_Image.open(png) as reference:
            fraction, diff = visual_difference(image, reference.convert("RGB"))
        if fraction > PIXEL_FRACTION:
            problems.append(
                f"page {number}: {fraction:.2%} of pixels differ (limit {PIXEL_FRACTION:.2%})"
            )
            if artifacts and diff is not None:
                diff.save(artifacts / f"page-{number}-difference.png")
    if artifacts:
        shutil.copy(pdf, artifacts / Path(name).name)
        (artifacts / "summary.json").write_text(dump_pdf_summary(summary))
        for number, image in enumerate(images, 1):
            image.save(artifacts / f"page-{number}.png")
    if problems:
        shown = "\n".join(problems[:30])
        more = f"\n... and {len(problems) - 30} more" if len(problems) > 30 else ""
        diff_text = _diff(summary_file.read_text(), dump_pdf_summary(summary), "summary.json")
        pytest.fail(
            f"{name} differs from the approved output:\n{shown}{more}\n\n{diff_text}\n\n"
            f"{UPDATE_HINT}"
        )


@pytest.mark.parametrize("name", [n for n in OUTPUTS if n.endswith(".docx")])
def test_docx_matches_approved(built: Path, name: str, request: pytest.FixtureRequest) -> None:
    docx = _output(built, name)
    actual = {"summary.txt": docx_summary(docx), **docx_parts(docx)}
    directory = approved_dir(name)
    if request.config.getoption("--update-golden"):
        _write_approved(directory, {k: v.encode() for k, v in actual.items()})
        return
    assert (directory / "summary.txt").is_file(), f"no approved output for {name}. {UPDATE_HINT}"
    approved = {p.name: p.read_text() for p in _approved_files(directory)}
    artifacts = _artifacts(name)
    if artifacts:
        shutil.copy(docx, artifacts / Path(name).name)
        for part, text in actual.items():
            (artifacts / part).write_text(text)
    problems = []
    if sorted(actual) != sorted(approved):
        problems.append(f"parts {sorted(actual)} != approved {sorted(approved)}")
    # The outline first: it is the quickest to read.
    for part in sorted(set(actual) & set(approved), key=lambda p: p != "summary.txt"):
        if actual[part] != approved[part]:
            problems.append(_diff(approved[part], actual[part], part))
    if problems:
        pytest.fail(
            f"{name} differs from the approved output:\n"
            + "\n\n".join(problems[:3])
            + f"\n\n{UPDATE_HINT}"
        )
