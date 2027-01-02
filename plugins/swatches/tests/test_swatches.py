"""The swatches example plugin, through the installed entry point."""

from __future__ import annotations

import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from md_doc import api

import md_doc_swatches
from md_doc_swatches import render as sw


@pytest.fixture()
def project(tmp_path: Path) -> Path:
    (tmp_path / ".git").mkdir()
    (tmp_path / "_meta.yml").write_text('swatch_brand: ["#1b4f72 Navy"]\nswatch_size: 32\n')
    client = tmp_path / "client"
    client.mkdir()
    (client / "_meta.yml").write_text('swatch_brand: ["#e67e22 Orange"]\n')
    return tmp_path


BODY = "# Palette\n\n```swatches\nprimary\nSeries one\nrgb(10, 20, 30) Dark\n```\n"


def _registry():
    from importlib.metadata import entry_points

    names = {ep.name: ep.value for ep in entry_points(group="md_doc.plugins")}
    return names


def test_registered_through_the_entry_point():
    assert _registry()["swatches"] == "md_doc_swatches:plugin"
    plugin = md_doc_swatches.plugin
    assert plugin.api == api.API_VERSION
    assert set(plugin.fences) == {"swatches"}
    assert {k.name: k.merge for k in plugin.config_keys} == {
        "swatch_size": "replace",
        "swatch_brand": "append",
    }


def test_parse_reads_colours_theme_words_and_series():
    tokens = api.theme_tokens({"primary": "#112233", "accent": "#445566"})
    swatches = sw.parse(
        "primary\nNo colour\n#f00 Red\nnavy\n%% comment\n\nhsl(120, 100%, 25%) Green\n",
        tokens,
        {"swatch_brand": "#000000 Black"},
    )
    assert [(s.colour, s.label) for s in swatches] == [
        ("#000000", "Black"),
        ("#112233", "primary"),
        (api.series_colours(tokens)[0], "No colour"),
        ("#ff0000", "Red"),
        ("#000080", "#000080"),
        ("#008000", "Green"),
    ]


def test_draw_sizes_cards_by_measured_text_and_wraps():
    tokens = api.theme_tokens()
    many = [sw.Swatch("#ff0000", f"Colour number {i}") for i in range(8)]
    svg = sw.draw(many, tokens, 40, column_px=300)
    width = api.svg_natural_width(svg)
    assert width is not None and width <= 300
    assert svg.count("<rect") == 8
    assert "Colour number 7" in svg
    one = sw.draw([sw.Swatch("#ff0000", "A & B")], tokens, 40, column_px=300)
    assert "A &amp; B" in one


def test_cascade_appends_brand_lines(project: Path):
    doc = project / "client" / "doc.md"
    doc.write_text("---\nswatch_brand: ['#ffffff White']\n---\n" + BODY)
    cfg = api.load_config(doc)
    assert cfg["swatch_brand"] == ["#1b4f72 Navy", "#e67e22 Orange", "#ffffff White"]
    assert cfg["swatch_size"] == 32


def test_pdf_and_word_builds_draw_the_strip(project: Path):
    pytest.importorskip("cairosvg")
    doc = project / "client" / "doc.md"
    doc.write_text("---\ntitle: P\ncover_page: false\n---\n" + BODY)
    cfg = api.load_config(doc)
    html = api.render_html(api.render_document(doc), cfg, doc_path=doc, repo_root=project)
    assert 'class="md-doc-figure"' in html
    for label in ("Navy", "Orange", "Series one", "Dark"):
        assert f">{label}</text>" in html
    assert "language-swatches" not in html

    doc.write_text("---\ntitle: P\noutputs: [docx]\ncover_page: false\n---\n" + BODY)
    cmd = [sys.executable, "-m", "md_doc", "build", str(project), "--force"]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stdout + result.stderr
    with zipfile.ZipFile(project / "client" / "doc.docx") as zf:
        assert any(n.startswith("word/media/") for n in zf.namelist())


def test_lint_rule_and_key_validation(project: Path):
    doc = project / "doc.md"
    doc.write_text(
        "---\nswatch_size: 200\n---\n# T\n\n```swatches\n#zz Bad\nrgb(1,2,3) Fine\n```\n"
    )
    messages = {(i.severity, i.message) for i in api.lint_file(doc, repo_root=project)}
    assert ("warning", "line 7: swatches: '#zz' is not a colour") in messages
    assert ("error", "'swatch_size' must be from 16 to 96") in messages


def test_empty_block_is_reported(tmp_path: Path):
    (tmp_path / ".git").mkdir()
    doc = tmp_path / "doc.md"
    doc.write_text("# T\n\n```swatches\n%% nothing\n```\n")
    messages = [i.message for i in api.lint_file(doc, repo_root=tmp_path)]
    assert "line 3: swatches block is empty" in messages


def test_renderer_declines_an_empty_block():
    ctx = api.RenderContext(fmt="pdf", theme=None)
    assert sw.render("", ctx) is None
    figures = sw.render("#ff0000 Red", api.RenderContext(fmt="pdf", theme={"column_px": "500"}))
    assert figures and figures[0].svg and "Red" in figures[0].svg
