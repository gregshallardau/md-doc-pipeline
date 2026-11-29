"""Tests for ::: component blocks (callouts and the framework rings figure)."""

from __future__ import annotations

from md_doc.components import (
    DEFAULT_CALLOUT_COLOR,
    _contrast,
    decode_svg_ref,
    expand_components,
    framework_rings_svg,
    resolve_callouts,
)

#: A project's own kinds, as a _meta.yml would declare them.
KINDS = {
    "warning": {"label": "Warning", "color": "#c0392b", "background": "#fdeceb"},
    "tip": {"label": "Tip", "color": "#2e9e5b"},
    "aside": {"color": "#555"},
}


def test_no_kinds_are_built_in_except_the_neutral_callout() -> None:
    assert set(resolve_callouts()) == {"callout"}
    source = "::: must\nx\n:::\n"
    assert expand_components(source) == source  # not a component unless declared


def test_neutral_callout_works_without_config() -> None:
    out = expand_components("::: callout\nHeads up.\n:::\n")
    assert 'class="callout callout-callout"' in out
    assert f"border-left-color:{DEFAULT_CALLOUT_COLOR}" in out
    assert "callout-label" not in out and "Heads up." in out and ":::" not in out


def test_declared_kinds_expand_with_label_and_colours() -> None:
    out = expand_components("::: warning\nMind the gap.\n:::\n", callouts=KINDS)
    assert "callout-warning" in out
    assert "background:#fdeceb" in out and "border-left-color:#c0392b" in out
    assert "<strong>Warning</strong>" in out and "Mind the gap." in out


def test_kind_defaults_tint_background_and_readable_label() -> None:
    kinds = resolve_callouts(KINDS)
    tip = kinds["tip"]
    assert tip.rule == "#2e9e5b" and tip.background not in ("", tip.rule)
    assert _contrast(tip.label_color, tip.background) >= 4.5
    assert kinds["aside"].rule == "#555555" and kinds["aside"].label == ""


def test_labels_are_escaped() -> None:
    out = expand_components("::: x\nbody\n:::\n", callouts={"x": {"label": "<b>&"}})
    assert "<strong>&lt;b&gt;&amp;</strong>" in out


def test_bad_callout_config_is_ignored_with_defaults() -> None:
    kinds = resolve_callouts(
        {"rings": {}, "9bad": {}, "odd": "text", "c": {"color": "red"}, "ok": None}
    )
    assert set(kinds) == {"callout", "c", "ok"}  # figure names and bad names stay out
    assert kinds["c"].rule == DEFAULT_CALLOUT_COLOR
    assert set(resolve_callouts(["not", "a", "mapping"])) == {"callout"}


def test_callout_style_rule_keeps_rule_drops_fill_and_label() -> None:
    out = expand_components("::: warning\nAct.\n:::\n", "pdf", "rule", KINDS)
    assert "callout-rule" in out and "border-left-color:#c0392b" in out
    assert "background:none" in out and "#fdeceb" not in out
    assert "Warning" not in out and "Act." in out


def test_callout_style_plain_is_unboxed_text() -> None:
    out = expand_components("::: tip\nTry this.\n:::\n", "pdf", "PLAIN", KINDS)
    assert '<div class="callout callout-tip callout-plain"' in out
    assert "<blockquote" not in out and "Tip" not in out and "background" not in out
    assert "Try this." in out


def test_unknown_callout_style_falls_back_to_box() -> None:
    out = expand_components("::: tip\nx\n:::\n", "pdf", "fancy", KINDS)
    assert "<strong>Tip</strong>" in out


def test_components_are_left_alone_inside_code_fences() -> None:
    source = "```markdown\n::: callout\nexample\n:::\n```\n"
    assert expand_components(source) == source


def test_unknown_component_is_left_as_written() -> None:
    source = "::: nonsense\nhello\n:::\n"
    assert expand_components(source) == source


def test_unclosed_block_takes_the_rest_of_the_file() -> None:
    out = expand_components("::: callout\nlast words\n")
    assert "callout-callout" in out and "last words" in out


def test_line_count_is_preserved() -> None:
    source = "a\n\n::: callout\nx\ny\n:::\n\nb\n"
    # The block collapses into HTML but trailing newlines keep later lines near
    # their original positions for diagnostics.
    assert expand_components(source).count("\n") >= source.count("\n") - 1


def test_rings_svg_uses_supplied_labels() -> None:
    svg = framework_rings_svg(
        {
            "rings": [{"label": "One", "fill": "#eeeeee", "text": "#111111"}],
            "centre": {"label": "Hub"},
            "satellites": ["Alpha", "Beta", "Gamma"],
        }
    )
    for text in ("One", "Hub", "Alpha", "Beta", "Gamma"):
        assert text in svg
    assert svg.startswith("<svg") and "viewBox" in svg


def test_rings_defaults_are_neutral() -> None:
    svg = framework_rings_svg()
    assert "Outer" in svg and "Centre" in svg and "Equipment" not in svg


def test_framework_svg_accepts_overrides_and_escapes_text() -> None:
    svg = framework_rings_svg({"title": "<b>Hi</b>", "satellites": ["Keep"]})
    assert "&lt;b&gt;" in svg and "<b>" not in svg
    assert "Keep" in svg


def test_figure_is_inline_svg_for_pdf_and_reference_for_docx() -> None:
    pdf = expand_components("::: rings\ncaption: Figure X\n:::\n", "pdf")
    assert "<figure" in pdf and "<svg" in pdf and "Figure X" in pdf
    docx = expand_components("::: rings\n:::\n", "docx")
    assert "<svg" not in docx
    import re

    src = re.search(r'src="([^"]+)"', docx).group(1)
    assert (decode_svg_ref(src) or "").startswith("<svg")
    assert decode_svg_ref("other.png") is None


def test_bullet_css_and_png() -> None:
    from md_doc.bullets import bullet_css, bullet_png

    assert bullet_css({}) == "" and bullet_png({}) is None
    assert bullet_css({"bullet_style": "bogus"}) == ""
    css = bullet_css({"bullet_style": "leaf", "bullet_color": "#5ab379"})
    assert "list-style-image" in css and "5ab379" in css.lower().replace("%23", "")
    png = bullet_png({"bullet_style": "dot", "bullet_color": "#5ab379"})
    assert png is None or png.startswith(b"\x89PNG")
    # Unsafe colours fall back to the default rather than reaching the CSS.
    assert "expression" not in bullet_css(
        {"bullet_style": "dot", "bullet_color": "red;expression(1)"}
    )


def test_toc_config_options() -> None:
    from md_doc.math import markdown_html
    from md_doc.toc import page_number_css, toc_extension_config

    opts = toc_extension_config({"toc_title": "Contents", "toc_depth": "3"})
    html = markdown_html("[TOC]\n\n## A\n\n### B\n\n#### C\n", ["toc"], toc_options=opts)
    assert "toctitle" in html and "Contents" in html
    assert 'href="#b"' in html and 'href="#c"' not in html
    assert page_number_css({}) and not page_number_css({"toc_page_numbers": False})


def test_quote_after_a_callout_stays_outside_it() -> None:
    import markdown

    for style in ("box", "rule"):
        source = "::: callout\nBoxed.\n:::\n\n> Quoted.\n"
        html = markdown.markdown(expand_components(source, "pdf", style), extensions=["md_in_html"])
        assert html.count("<blockquote") == 2, style
        callout = html[: html.index("</blockquote>")]
        assert "Boxed." in callout and "Quoted." not in callout, style


def _rendered_styles(tmp_path, monkeypatch, body: str, config: dict) -> dict[str, tuple[str, str]]:
    """(font-style, colour) of each text run in the PDF builder's own HTML."""
    from weasyprint import HTML

    from md_doc.builders import pdf

    captured: dict[str, str] = {}
    monkeypatch.setattr(pdf, "_write_pdf", lambda html, *a: captured.update(html=html))
    (tmp_path / ".git").mkdir()
    pdf.build(
        f"# T\n\n{body}",
        {"title": "T", **config},
        tmp_path / "o.pdf",
        repo_root=tmp_path,
        doc_path=tmp_path / "d.md",
    )
    document = HTML(string=captured["html"], base_url=str(tmp_path)).render()
    found = {}
    for page in document.pages:
        for box in page._page_box.descendants():
            if getattr(box, "text", "").strip():
                found[box.text.strip()] = (box.style["font_style"], box.style["color"])
    return found


def test_pdf_callouts_are_upright_like_word(tmp_path, monkeypatch) -> None:
    styles = _rendered_styles(
        tmp_path,
        monkeypatch,
        "Body.\n\n::: note\nBoxed.\n:::\n\n> Quoted.\n",
        {"callouts": {"note": {"label": "NOTE", "color": "#2f6b62"}}},
    )
    assert styles["Boxed."][0] == "normal" and styles["NOTE"][0] == "normal"
    assert styles["Quoted."][0] == "italic"  # ordinary quotes keep the theme's italic
    assert styles["Boxed."][1] == styles["Body."][1] != styles["Quoted."][1]  # body colour
