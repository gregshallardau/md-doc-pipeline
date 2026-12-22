"""The mermaid plugin as md-doc sees it: entry point, fence renderer, fallbacks."""

from __future__ import annotations

from importlib.metadata import entry_points

import pytest

from md_doc import api

import md_doc_mermaid
from md_doc_mermaid import render as m

SOURCE = "flowchart LR\n A --> B"


def _ctx(fmt: str) -> api.RenderContext:
    return api.RenderContext(fmt=fmt, theme=None)


def test_registered_through_the_entry_point():
    eps = {ep.name: ep.value for ep in entry_points(group="md_doc.plugins")}
    assert eps["mermaid"] == "md_doc_mermaid:plugin"
    plugin = md_doc_mermaid.plugin
    assert plugin.name == "mermaid" and plugin.api == api.API_VERSION
    assert set(plugin.fences) == {"mermaid"}


def test_pdf_gets_the_wrapped_inline_diagram():
    figures = md_doc_mermaid.plugin.fences["mermaid"](SOURCE, _ctx("pdf"))
    assert figures and len(figures) == 1
    assert figures[0].html and 'class="mermaid-diagram"' in figures[0].html


@pytest.mark.parametrize("fmt", ["docx", "dotx", "pptx"])
def test_office_formats_get_svgs_to_rasterise(fmt):
    figures = md_doc_mermaid.plugin.fences["mermaid"](SOURCE, _ctx(fmt))
    assert figures and all(f.svg and f.svg.startswith("<svg") for f in figures)


@pytest.mark.parametrize("fmt", ["pdf", "docx", "pptx"])
def test_an_unsupported_diagram_stays_a_code_block(fmt, monkeypatch, caplog):
    monkeypatch.setattr(m, "_UNSUPPORTED_TYPES", ("futureChart",))
    with caplog.at_level("WARNING", logger="md_doc.mermaid"):
        assert md_doc_mermaid.plugin.fences["mermaid"]("futureChart\n x", _ctx(fmt)) is None
    assert "Mermaid" in caplog.text


def test_a_wide_flowchart_keeps_its_direction_on_a_slide():
    from md_doc_mermaid.fence import render_best_orientation

    assert render_best_orientation(SOURCE, None, 2.0) == m.render_to_svgs(SOURCE, None)
    many = "flowchart TD\n" + "\n".join(f" N{i} --> N{i + 1}" for i in range(8))
    assert render_best_orientation(many, None, 2.0) == m.render_to_svgs(
        many.replace("flowchart TD", "flowchart LR"), None
    )
