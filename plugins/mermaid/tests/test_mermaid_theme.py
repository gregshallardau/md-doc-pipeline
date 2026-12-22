"""Mermaid diagrams draw with the brand theme core reads (see tests/test_diagram_theme_css.py)."""

import re

from md_doc import api

from md_doc_mermaid import render as m

PIE = 'pie\n "A" : 5\n "B" : 4\n "C" : 3\n "D" : 2'


def _fills(svg: str) -> list[str]:
    return re.findall(r'<path d="[^"]+" fill="(#[0-9a-f]{6})"', svg)


class TestSeriesPalette:
    def test_default_theme_keeps_the_validated_palette(self):
        assert _fills(m.render_pie_svg(m.parse_pie(PIE)))[:4] == list(api.CATEGORICAL[:4])

    def test_brand_leads_the_chart_series(self):
        theme = api.extract_theme_from_css("h1{color:#c0392b} h2{color:#16a085}")
        fills = _fills(m.render_pie_svg(m.parse_pie(PIE), theme))
        assert fills[:2] == ["#c0392b", "#16a085"]
        assert len(set(fills)) == len(fills)

    def test_default_keyword_opts_out(self):
        css = "h1{color:#c0392b} :root{--mddoc-diagram-palette:default}"
        theme = api.extract_theme_from_css(css)
        assert _fills(m.render_pie_svg(m.parse_pie(PIE), theme))[:4] == list(api.CATEGORICAL[:4])

    def test_charts_beyond_pie_use_the_brand(self):
        theme = api.extract_theme_from_css("h1{color:#c0392b} h2{color:#16a085}")
        bar = m.render_bar_svg(m.parse_bar("xychart-beta\n x-axis [a, b]\n bar [1, 2]"), theme)
        assert "#c0392b" in bar
        gantt = m.render_to_svg("gantt\n section S\n T :a, 2024-01-01, 3d", theme)
        assert "#c0392b" in gantt
