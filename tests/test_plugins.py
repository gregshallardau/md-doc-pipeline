"""The plugin registry, the fence dispatcher, plugin config keys and lint rules.

These tests use fake plugins injected as entry points, so they pass with or
without the first-party plugins installed.
"""

from __future__ import annotations

import logging
from html import escape
import sys
import types
from importlib.metadata import EntryPoint
from pathlib import Path

import pytest

from md_doc import api, fences, plugins
from md_doc.config import load_config
from md_doc.config_schema import validate_config
from md_doc.linter import lint_file

GROUP = plugins.ENTRY_POINT_GROUP


@pytest.fixture(autouse=True)
def _fresh_registry(monkeypatch):
    # The CLI's logging setup stops md_doc records reaching caplog; undo that here.
    monkeypatch.setattr(logging.getLogger("md_doc"), "propagate", True)
    plugins.reset()
    fences._warned_missing.clear()
    yield
    plugins.reset()
    fences._warned_missing.clear()


def _install(monkeypatch, **objects):
    """Make each ``name=object`` an entry point in the md_doc.plugins group (and only those)."""
    module = types.ModuleType("fake_md_doc_plugins")
    eps = []
    for name, obj in objects.items():
        setattr(module, name, obj)
        eps.append(EntryPoint(name=name, value=f"fake_md_doc_plugins:{name}", group=GROUP))
    monkeypatch.setitem(sys.modules, "fake_md_doc_plugins", module)

    def entry_points(*, group=None, **_kw):
        return [ep for ep in eps if ep.group == group]

    monkeypatch.setattr("importlib.metadata.entry_points", entry_points)
    plugins.reset()


def _box(source: str, ctx: api.RenderContext):
    SOURCES.append(source)
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 40">'
        f'<rect width="120" height="40" fill="#123456"/><text>{escape(source)}</text></svg>'
    )
    return [api.Figure(svg=svg)]


SOURCES: list[str] = []
BOX = api.Plugin(name="box", fences={"box": _box})


def _doc(tmp_path: Path, body: str, meta: str = "") -> Path:
    (tmp_path / ".git").mkdir(exist_ok=True)
    if meta:
        (tmp_path / "_meta.yml").write_text(meta)
    doc = tmp_path / "doc.md"
    doc.write_text(body)
    return doc


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------


def test_builtins_route_charts():
    reg = plugins.registry()
    assert reg.builtin == {"charts"}  # Mermaid is the plugins/mermaid plugin now
    assert {reg.fence(lang)[0] for lang in ("chart", "vega-lite", "vega")} == {"charts"}


def test_mermaid_is_an_entry_point_plugin_when_installed():
    from importlib.metadata import entry_points

    eps = {ep.name: ep.value for ep in entry_points(group=GROUP)}
    reg = plugins.registry()
    if "mermaid" not in eps:  # the core-only install
        assert reg.fence("mermaid") is None
        assert "uv sync --group mermaid" in plugins.install_hint("mermaid")
        return
    assert eps["mermaid"] == "md_doc_mermaid:plugin"
    assert reg.fence("mermaid")[0] == "mermaid" and not reg.is_builtin("mermaid")


def test_entry_point_plugins_are_discovered_lazily(monkeypatch):
    calls = []

    def factory():
        calls.append(1)
        return BOX

    _install(monkeypatch, box=factory)
    assert calls == []  # nothing imported until the first lookup
    assert plugins.registry().fence("box")[0] == "box"
    plugins.registry()
    assert calls == [1]


def test_broken_and_mismatched_plugins_are_skipped_with_a_warning(monkeypatch, caplog):
    def broken():
        raise RuntimeError("boom")

    _install(
        monkeypatch,
        broken=broken,
        future=api.Plugin(name="future", api=api.API_VERSION + 1),
        notaplugin=object(),
        box=BOX,
    )
    with caplog.at_level(logging.WARNING, logger="md_doc.plugins"):
        reg = plugins.registry()
    assert set(reg.failed) == {"broken", "future", "notaplugin"}
    assert "boom" in reg.failed["broken"]
    assert "API" in reg.failed["future"]
    assert "box" in reg.plugins  # the others still load
    assert "failed to load" in caplog.text


def test_disable_env_skips_plugins_including_builtins(monkeypatch):
    _install(monkeypatch, box=BOX)
    monkeypatch.setenv(plugins.DISABLE_ENV, "box, mermaid")
    reg = plugins.registry()
    assert reg.fence("box") is None and reg.fence("mermaid") is None
    assert reg.fence("chart") is not None


def test_a_later_plugin_replaces_a_fence_renderer(monkeypatch):
    _install(monkeypatch, zz=api.Plugin(name="zz", fences={"mermaid": _box}))
    assert plugins.registry().fence("mermaid")[0] == "zz"


def test_plugins_cannot_redefine_core_config_keys(monkeypatch):
    _install(monkeypatch, bad=api.Plugin(name="bad", config_keys=(api.ConfigKey("cover_page"),)))
    assert plugins.registry().config_key("cover_page") is None


# ---------------------------------------------------------------------------
# Fence dispatcher
# ---------------------------------------------------------------------------

HTML = '<p>x</p><pre><code class="language-box">hi &amp; bye</code></pre>'


def test_pdf_fences_become_sized_inline_figures(monkeypatch):
    _install(monkeypatch, box=BOX)
    out = fences.render_html(HTML, None)
    assert out.startswith('<p>x</p><div class="md-doc-figure" style="width:120px;')
    assert SOURCES[-1] == "hi & bye"  # the renderer gets the source, unescaped


def test_office_fences_become_numbered_pictures(monkeypatch):
    pytest.importorskip("cairosvg")
    _install(monkeypatch, box=BOX)
    images: list = [(b"earlier", 1, 1)]
    out = fences.render_images(HTML, None, images, fmt="docx")
    assert '<img src="mermaid://1" alt="Box diagram" width="120">' in out
    assert len(images) == 2 and images[1][0].startswith(b"\x89PNG")


def test_render_context_carries_the_document(monkeypatch, tmp_path):
    seen = {}

    def spy(source, ctx):
        seen["ctx"] = ctx
        return None  # declined: stays a code block

    _install(monkeypatch, spy=api.Plugin(name="spy", fences={"box": spy}))
    doc = _doc(tmp_path, "x")
    out = fences.render_html(
        HTML, {"primary": "#000000"}, config={"a": 1}, doc_path=doc, repo_root=tmp_path
    )
    assert out == HTML
    ctx = seen["ctx"]
    assert (ctx.fmt, ctx.config["a"], ctx.base_dir, ctx.theme["primary"]) == (
        "pdf",
        1,
        tmp_path,
        "#000000",
    )
    (tmp_path / "logo.png").write_bytes(b"x")
    assert ctx.resolve_asset("logo.png") == tmp_path / "logo.png"


def test_a_failing_plugin_leaves_the_code_block(monkeypatch, caplog):
    def bad(source, ctx):
        raise ValueError("nope")

    _install(monkeypatch, bad=api.Plugin(name="bad", fences={"box": bad}))
    with caplog.at_level(logging.WARNING, logger="md_doc.fences"):
        assert fences.render_html(HTML, None) == HTML
    assert "Plugin 'bad' failed" in caplog.text


def test_html_only_figure_stays_code_in_office(monkeypatch):
    _install(
        monkeypatch,
        h=api.Plugin(name="h", fences={"box": lambda s, c: [api.Figure(html="<b>pdf</b>")]}),
    )
    assert fences.render_html(HTML, None).endswith("<b>pdf</b>")
    images: list = []
    assert fences.render_images(HTML, None, images) == HTML and images == []


def test_unknown_languages_are_left_alone():
    html = '<pre><code class="language-python">x = 1</code></pre>'
    assert fences.render_html(html, None) == html


# ---------------------------------------------------------------------------
# Missing plugin
# ---------------------------------------------------------------------------

MISSING_BODY = "# T\n\n```swatches\n#ff0000 Red\n```\n"


def test_missing_plugin_fence_renders_as_code_and_warns_once(monkeypatch, caplog):
    monkeypatch.setenv(plugins.DISABLE_ENV, "swatches")
    html = '<pre><code class="language-swatches">#ff0000 Red</code></pre>'
    with caplog.at_level(logging.WARNING, logger="md_doc.fences"):
        assert fences.render_html(html + html, None) == html + html
        images: list = []
        assert fences.render_images(html, None, images) == html
    assert caplog.text.count("the swatches plugin (uv sync --group swatches)") == 1


def test_missing_plugin_fence_gets_a_lint_warning(monkeypatch, tmp_path):
    monkeypatch.setenv(plugins.DISABLE_ENV, "swatches,mermaid")
    doc = _doc(tmp_path, MISSING_BODY + '\n```mermaid\npie\n "a": 1\n```\n')
    messages = [str(i) for i in lint_file(doc, repo_root=tmp_path)]
    assert any(
        "line 3: ```swatches block needs the swatches plugin (uv sync --group swatches)" in m
        for m in messages
    )
    assert any("line 7: ```mermaid block needs the mermaid plugin" in m for m in messages)


def test_missing_plugin_pdf_build_keeps_the_source(monkeypatch, tmp_path):
    monkeypatch.setenv(plugins.DISABLE_ENV, "swatches")
    doc = _doc(tmp_path, MISSING_BODY)
    html = api.render_html(MISSING_BODY, {"cover_page": False}, doc_path=doc, repo_root=tmp_path)
    assert 'class="language-swatches"' in html and "#ff0000 Red" in html


# ---------------------------------------------------------------------------
# Config keys
# ---------------------------------------------------------------------------

KEYS = api.Plugin(
    name="keys",
    config_keys=(
        api.ConfigKey("k_notes", type="list", merge="append"),
        api.ConfigKey("k_text", type="str", merge="append"),
        api.ConfigKey("k_map", type="map", merge="append"),
        api.ConfigKey("k_size", type="int", range=(1, 10)),
        api.ConfigKey("k_ratio", type="float", range=(0, 1)),
        api.ConfigKey("k_on", type="bool"),
        api.ConfigKey("k_mode", type="enum", choices=frozenset({"a", "b"})),
    ),
)


def test_append_keys_accumulate_down_the_cascade(monkeypatch, tmp_path):
    _install(monkeypatch, keys=KEYS)
    (tmp_path / ".git").mkdir()
    (tmp_path / "_meta.yml").write_text(
        "k_notes: [root]\nk_text: Root brief.\nk_map: {a: 1, b: 1}\nk_size: 3\n"
    )
    sub = tmp_path / "client"
    sub.mkdir()
    (sub / "_meta.yml").write_text(
        "k_notes: client\nk_text: Client brief.\nk_map: {b: 2}\nk_size: 5\n"
    )
    doc = sub / "doc.md"
    doc.write_text("---\nk_notes: [doc]\n---\n# T\n")
    cfg = load_config(doc, repo_root=tmp_path)
    assert cfg["k_notes"] == ["root", "client", "doc"]
    assert cfg["k_text"] == "Root brief.\n\nClient brief."
    assert cfg["k_map"] == {"a": 1, "b": 2}
    assert cfg["k_size"] == 5  # replace: the deepest value wins


def test_null_resets_an_append_key(monkeypatch, tmp_path):
    _install(monkeypatch, keys=KEYS)
    doc = _doc(tmp_path, "---\nk_notes: null\n---\n", meta="k_notes: [root]\n")
    assert load_config(doc, repo_root=tmp_path)["k_notes"] is None


def test_plugin_keys_are_validated(monkeypatch):
    _install(monkeypatch, keys=KEYS)
    assert validate_config({"k_size": 4, "k_ratio": 0.5, "k_on": "yes", "k_mode": "A"}) == []
    errors = validate_config(
        {"k_size": 11, "k_ratio": "x", "k_on": 3, "k_mode": "c", "k_text": 1, "k_map": [1]}
    )
    assert [e[0] for e in errors] == ["error"] * 6
    assert validate_config({"k_siez": 1}) == [
        ("warning", "Unknown config key 'k_siez' — did you mean 'k_size'?")
    ]


def test_plugin_bool_keys_are_coerced_for_builders(monkeypatch):
    from md_doc.cli import _render_config_strings

    _install(monkeypatch, keys=KEYS)
    assert _render_config_strings({"k_on": "false"})["k_on"] is False


# ---------------------------------------------------------------------------
# Lint rules
# ---------------------------------------------------------------------------


def test_plugin_lint_rules_report_with_line_numbers(monkeypatch, tmp_path):
    def rule(ctx: api.LintContext):
        for language, _src, line in api.iter_fences(ctx.body, ctx.body_start_line):
            if language == "box":
                yield api.LintMessage("error", "box blocks are banned", line)

    def broken(ctx):
        raise KeyError("x")

    _install(monkeypatch, rules=api.Plugin(name="rules", lint=(rule, broken)))
    doc = _doc(tmp_path, "---\ntitle: T\n---\n# T\n\n```box\nhi\n```\n")
    issues = lint_file(doc, repo_root=tmp_path)
    found = {(i.severity, i.message) for i in issues}
    assert ("error", "line 6: box blocks are banned") in found
    assert any("plugin 'rules' lint rule failed" in m for _s, m in found)


# ---------------------------------------------------------------------------
# The public API surface
# ---------------------------------------------------------------------------


def test_api_exports_exist_and_are_versioned():
    assert api.API_VERSION == plugins.API_VERSION == 1
    missing = [name for name in api.__all__ if not hasattr(api, name)]
    assert not missing


def test_api_theme_and_text_measurement():
    theme = api.extract_theme_from_css(
        "h1{color:#c0392b} h2{color:rgb(0,128,0)} body{font-family:Arial}"
    )
    assert theme["primary"] == "#c0392b" and theme["accent"] == "#008000"
    tokens = api.theme_tokens(theme)
    assert tokens["primary"] == "#c0392b"
    assert len(api.series_colours(tokens)) == 8
    assert api.series_colours(api.theme_tokens())[0] == api.CATEGORICAL[0]
    assert api.css_color_to_hex("navy") == "#000080"
    assert api.mix("#000000", "#ffffff", 0.5) == "#808080"
    assert api.lighten("#000000", 1) == "#ffffff"
    assert api.luminance("#ffffff") == pytest.approx(1)
    wide = api.text_width("WWWW", api.FONT_SIZE, 700, font="DejaVu Sans, sans-serif")
    assert wide > api.text_width("iiii", api.FONT_SIZE, 400, font="DejaVu Sans, sans-serif") > 0
    svg = '<svg viewBox="0 0 321 10"></svg>'
    assert api.svg_natural_width(svg) == 321


def test_api_config_assets_and_theme_css(tmp_path):
    doc = _doc(tmp_path, "---\ntitle: Doc\n---\n# {{ title }}\n", meta="author: A\nlang: en\n")
    (tmp_path / "_theme.css").write_text("h1 { color: #112233 }")
    (tmp_path / "pic.png").write_bytes(b"x")
    assert api.find_repo_root(tmp_path / "doc.md") == tmp_path.resolve()
    cfg = api.load_config(doc, repo_root=tmp_path)
    assert cfg["author"] == "A" and api.coerce_bool("yes")
    assert api.load_merge_fields(doc, repo_root=tmp_path) == {}
    assert api.resolve_asset("pic.png", doc, tmp_path) == tmp_path / "pic.png"
    css = api.resolve_theme_css(cfg, tmp_path, doc)
    assert css and "#112233" in css
    assert "# Doc" in api.render_document(doc, repo_root=tmp_path)
    assert api.lint_file(doc, repo_root=tmp_path) == []
    assert api.lint_directory(tmp_path, repo_root=tmp_path) == {}


def test_api_svg_to_png():
    pytest.importorskip("cairosvg")
    png = api.svg_to_png('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 20"></svg>')
    assert png is not None and png[1:] == (10, 20)


def test_doctor_lists_plugins(monkeypatch):
    from click.testing import CliRunner

    from md_doc.cli import main

    def broken():
        raise RuntimeError("boom")

    _install(monkeypatch, box=BOX, broken=broken)
    monkeypatch.setenv(plugins.DISABLE_ENV, "charts")
    result = CliRunner().invoke(main, ["doctor"], env={"MD_DOC_NO_COLOR": "1"})
    assert result.exit_code == 0, result.output
    out = result.output
    assert "Plugins (md-doc plugin API 1)" in out
    assert "✓ box  v? — ```box" in out
    assert "✗ broken — RuntimeError: boom" in out
    assert "· charts — disabled by MD_DOC_PLUGINS_DISABLE" in out
    # Only the fake plugins are installed here: Mermaid is reported as missing.
    assert "· mermaid — not installed (uv sync --group mermaid)" in out
    assert "· swatches — not installed (uv sync --group swatches)" in out
