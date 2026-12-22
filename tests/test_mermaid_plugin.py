"""Core's side of the Mermaid plugin (plugins/mermaid): the fence dispatcher, the
missing-plugin fallback and the deprecated ``md_doc.mermaid`` import path.

The renderer's own tests live in ``plugins/mermaid/tests``. The tests here run in the
core-only job too: those that need the plugin skip without it, and the fallback tests
switch it off so they hold either way.
"""

from __future__ import annotations

import importlib
import logging
import sys
import warnings

import pytest

from md_doc import fences, plugins
from md_doc.linter import lint_file

FENCE = '<pre><code class="language-mermaid">flowchart LR\n A --&gt; B</code></pre>'


@pytest.fixture(autouse=True)
def _fresh_registry(monkeypatch):
    # The CLI's logging setup stops md_doc records reaching caplog; undo that here.
    monkeypatch.setattr(logging.getLogger("md_doc"), "propagate", True)
    plugins.reset()
    fences._warned_missing.clear()
    yield
    plugins.reset()
    fences._warned_missing.clear()


@pytest.fixture()
def no_mermaid(monkeypatch):
    """The registry as a core-only install sees it."""
    monkeypatch.setenv(plugins.DISABLE_ENV, "mermaid")
    plugins.reset()


def _import_shim():
    sys.modules.pop("md_doc.mermaid", None)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        module = importlib.import_module("md_doc.mermaid")
    return module, caught


# ---------------------------------------------------------------------------
# With the plugin installed
# ---------------------------------------------------------------------------


def test_office_diagram_uses_natural_size_like_pdf():
    pytest.importorskip("cairosvg")
    render = pytest.importorskip("md_doc_mermaid.render", reason="needs the mermaid plugin")
    for src in ("flowchart LR\n A --&gt; B", "gauge\n value 42"):
        images: list = []
        html = fences.render_images(
            f'<pre><code class="language-mermaid">{src}</code></pre>', None, images
        )
        natural = render.svg_natural_width(render.render_to_svg(src.replace("&gt;", ">")))
        assert images and f'width="{int(natural)}"' in html


def test_pdf_fence_is_drawn_inline():
    pytest.importorskip("md_doc_mermaid", reason="needs the mermaid plugin")
    out = fences.render_html(FENCE, None)
    assert 'class="mermaid-diagram"' in out and "<svg" in out


# ---------------------------------------------------------------------------
# Without the plugin
# ---------------------------------------------------------------------------


def test_missing_plugin_keeps_the_code_block_and_names_the_plugin(no_mermaid, caplog):
    with caplog.at_level(logging.WARNING, logger="md_doc.fences"):
        assert fences.render_html(FENCE + FENCE, None) == FENCE + FENCE
        images: list = []
        assert fences.render_images(FENCE, None, images) == FENCE and images == []
    assert (
        caplog.text.count("```mermaid blocks need the mermaid plugin (uv sync --group mermaid)")
        == 1
    )


def test_missing_plugin_gets_a_lint_warning(no_mermaid, tmp_path):
    (tmp_path / ".git").mkdir()
    doc = tmp_path / "doc.md"
    doc.write_text("# T\n\n```mermaid\nflowchart LR\n  A --> B\n```\n")
    messages = [str(i) for i in lint_file(doc, repo_root=tmp_path)]
    assert any(
        "line 3: ```mermaid block needs the mermaid plugin (uv sync --group mermaid)" in m
        for m in messages
    )


def test_missing_plugin_build_keeps_the_source(no_mermaid, tmp_path):
    from md_doc.builders.pdf import build

    (tmp_path / ".git").mkdir()
    doc = tmp_path / "doc.md"
    doc.write_text("# T\n")
    sink: list[str] = []
    build(
        "# T\n\n```mermaid\nflowchart LR\n  A --> B\n```\n",
        {"title": "T", "cover_page": False},
        tmp_path / "doc.pdf",
        repo_root=tmp_path,
        doc_path=doc,
        html_sink=sink.append,
    )
    assert "language-mermaid" in sink[0] and "mermaid-diagram" not in sink[0]


# ---------------------------------------------------------------------------
# The deprecated md_doc.mermaid path
# ---------------------------------------------------------------------------


def test_old_import_path_warns_and_still_reaches_the_theme():
    shim, caught = _import_shim()
    assert any(issubclass(w.category, DeprecationWarning) for w in caught)
    from md_doc import diagram_theme

    # Theme and text measurement come from core, with or without the plugin.
    assert shim.diagram_theme is diagram_theme.diagram_theme
    assert shim._text_w is diagram_theme._text_w
    assert shim.extract_theme_from_css("h1{color:#c0392b}")["primary"] == "#c0392b"


def test_old_import_path_reaches_the_renderer():
    render = pytest.importorskip("md_doc_mermaid.render", reason="needs the mermaid plugin")
    shim, _ = _import_shim()
    assert shim.render_to_svg is render.render_to_svg
    assert "<svg" in shim.render_to_svgs("flowchart LR\n A --> B")[0]


def test_old_import_path_without_the_plugin_names_the_install(monkeypatch):
    monkeypatch.setitem(sys.modules, "md_doc_mermaid.render", None)  # import fails
    shim, _ = _import_shim()
    with pytest.raises(ImportError, match="uv sync --group mermaid"):
        shim.render_to_svg  # noqa: B018
    with pytest.raises(AttributeError):
        shim.__wrapped__  # noqa: B018
