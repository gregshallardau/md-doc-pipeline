"""One dispatcher for fenced code blocks rendered by plugins, for every format.

After Markdown becomes HTML, a fence is ``<pre><code class="language-X">``. Each
builder calls this module once, at a fixed point, and every block whose
language has a registered renderer (:mod:`md_doc.plugins`) is replaced:

- PDF (:func:`render_html`): the figure's ``html``, or its ``svg`` in a sized
  ``<div>``, inline in the page.
- Word and PowerPoint (:func:`render_images`): a PNG appended to the builder's
  picture list and referenced as ``<img src="mermaid://N">`` (the name predates
  plugins; it is the side channel every figure uses).

A block the renderer declines (returns ``None``), or that cannot be drawn in
this format, stays a code block. A block whose language belongs to a known
plugin that is not installed also stays a code block, with one warning per run
naming the plugin; ``md-doc lint`` reports it per document.

This is the ``diagrams`` build stage (:mod:`md_doc.stages`): each plugin's
renders are timed as one ``diagrams`` entry named after the plugin, and when the
stage is turned off (``--skip diagrams``, ``build_stages: {diagrams: false}``)
every fence stays a code block.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

from html import escape as html_escape

from . import stages
from .accessibility import alt_text, default_alt, label_svg
from .plugins import Figure, RenderContext, install_hint, registry

logger = logging.getLogger(__name__)

# An optional ``<!-- alt: … -->`` comment right before the fence is its text
# alternative (group ``alt``); it is consumed with the block.
_BLOCK_RE = re.compile(
    r"(?:<!--\s*alt\s*:(?P<alt>(?:(?!-->).)*)-->\s*)?"
    r'<pre><code\s+class="language-([\w.+-]+)">(.*?)</code></pre>',
    re.DOTALL | re.IGNORECASE,
)

# Fenced blocks in Markdown source (for lint): opening fence, language, body.
_MD_FENCE_RE = re.compile(
    r"^(?P<fence>`{3,}|~{3,})[ \t]*(?P<lang>[\w.+-]+)[^\n]*\n(?P<src>.*?)^(?P=fence)[ \t]*$",
    re.MULTILINE | re.DOTALL,
)

_warned_missing: set[str] = set()

Image = tuple[bytes, int, int]


def _unescape(source: str) -> str:
    """Reverse the HTML entity escaping the Markdown converter applies."""
    return (
        source.replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", '"')
        .replace("&#39;", "'")
    )


def _warn_missing(language: str) -> None:
    hint = install_hint(language)
    if hint and language not in _warned_missing:
        _warned_missing.add(language)
        logger.warning(
            "```%s blocks need %s; leaving them as code blocks",
            language,
            hint,
        )


def _render(language: str, source: str, ctx: RenderContext) -> Sequence[Figure] | None:
    reg = registry()
    found = reg.fence(language)
    if found is None:
        _warn_missing(language)
        return None
    name, render = found
    handle = stages.begin("diagrams", plugin=name, detail=language)
    if reg.is_builtin(name):
        try:
            figures = render(source, ctx)
        except BaseException as exc:
            handle.fail(exc)
            raise
        handle.end()
        return figures
    try:
        figures = render(source, ctx)
    except Exception as exc:  # a plugin's bug must not stop the build
        logger.warning(
            "Plugin %r failed on a ```%s block: %s: %s; leaving it as a code block",
            name,
            language,
            type(exc).__name__,
            exc,
        )
        handle.end()
        return None
    handle.end()
    return figures


def _skip(html: str, config: Mapping[str, Any] | None) -> bool:
    """Is the diagrams stage off? Reports it as skipped when the page has fences."""
    if not stages.is_skipped("diagrams", config):
        return False
    fences = registry().fences
    if any(m.group(2) in fences or install_hint(m.group(2)) for m in _BLOCK_RE.finditer(html)):
        stages.skipped("diagrams")
    return True


def _figure_text(
    fig: Figure, language: str, override: str | None, index: int, count: int
) -> tuple[str, str | None]:
    """``(alt, long_desc)`` for figure *index* of *count* from one fence.

    The author's ``<!-- alt: … -->`` wins (empty means decorative), then the
    renderer's own text, then a generic name for the language.
    """
    if override is not None:
        alt, long_desc = " ".join(override.split()), None
    else:
        alt = fig.alt or default_alt(language)
        long_desc = fig.long_desc
    if alt and count > 1:
        alt = f"{alt} (part {index + 1} of {count})"
    return alt, long_desc


def _figure_html(fig: Figure, alt: str = "", long_desc: str | None = None) -> str | None:
    if fig.html is not None:
        if "<svg" in fig.html:
            return label_svg(fig.html, alt, long_desc)
        return fig.html
    if fig.svg is not None:
        from .diagram_theme import svg_natural_width

        width = svg_natural_width(fig.svg)
        size = f"width:{width:.0f}px;max-width:100%;" if width else ""
        svg = label_svg(fig.svg, alt, long_desc)
        return f'<div class="md-doc-figure" style="{size}margin:10pt auto 14pt auto;">{svg}</div>'
    if fig.png is not None:
        import base64

        data, w, _h = fig.png
        text = html_escape(alt_text(alt, long_desc), quote=True)
        return (
            f'<div class="md-doc-figure" style="width:{w}px;max-width:100%;'
            f'margin:10pt auto 14pt auto;"><img src="data:image/png;base64,'
            f'{base64.b64encode(data).decode()}" alt="{text}" style="width:100%"></div>'
        )
    return None


def _alt_override(m: re.Match[str]) -> str | None:
    """The ``<!-- alt: … -->`` text captured before a fence, if there was one."""
    raw = m.group("alt")
    return None if raw is None else _unescape(raw.strip())


def _figure_png(fig: Figure) -> Image | None:
    if fig.png is not None:
        return fig.png
    if fig.svg is not None:
        from .builders._assets import _svg_to_png

        return _svg_to_png(fig.svg)
    return None


def _context(
    fmt: str,
    theme: dict[str, str] | None,
    config: Mapping[str, Any] | None,
    doc_path: Path | None,
    repo_root: Path | None,
) -> RenderContext:
    return RenderContext(
        fmt=fmt, theme=theme, config=config or {}, doc_path=doc_path, repo_root=repo_root
    )


def render_html(
    html: str,
    theme: dict[str, str] | None,
    *,
    config: Mapping[str, Any] | None = None,
    doc_path: Path | None = None,
    repo_root: Path | None = None,
) -> str:
    """Replace rendered fences in PDF-bound *html* with inline figures."""
    if _skip(html, config):
        return html
    ctx = _context("pdf", theme, config, doc_path, repo_root)

    def _replace(m: re.Match[str]) -> str:
        language = m.group(2)
        if language not in registry().fences and not install_hint(language):
            return m.group(0)
        figures = _render(language, _unescape(m.group(3)), ctx)
        if not figures:
            return m.group(0)
        override = _alt_override(m)
        parts = [
            _figure_html(fig, *_figure_text(fig, language, override, i, len(figures)))
            for i, fig in enumerate(figures)
        ]
        if any(part is None for part in parts):
            return m.group(0)
        return "\n".join(p for p in parts if p is not None)

    return _BLOCK_RE.sub(_replace, html)


def render_images(
    html: str,
    theme: dict[str, str] | None,
    images: list[Image],
    *,
    fmt: str = "docx",
    config: Mapping[str, Any] | None = None,
    doc_path: Path | None = None,
    repo_root: Path | None = None,
) -> str:
    """Replace rendered fences in Office-bound *html* with ``mermaid://N`` pictures.

    PNGs are appended to *images*; a fence that cannot be rasterised (no
    cairosvg, or an ``html``-only figure) stays a code block.
    """
    if _skip(html, config):
        return html
    ctx = _context(fmt, theme, config, doc_path, repo_root)

    def _replace(m: re.Match[str]) -> str:
        language = m.group(2)
        if language not in registry().fences and not install_hint(language):
            return m.group(0)
        figures = _render(language, _unescape(m.group(3)), ctx)
        if not figures:
            return m.group(0)
        pngs = [_figure_png(fig) for fig in figures]
        if any(png is None for png in pngs):
            return m.group(0)
        override = _alt_override(m)
        out = []
        for i, (fig, png) in enumerate(zip(figures, pngs)):
            assert png is not None
            images.append(png)
            text = html_escape(
                alt_text(*_figure_text(fig, language, override, i, len(figures))), quote=True
            )
            # Natural size, as in the PDF; the builder caps it at the text width.
            out.append(
                f'<p><img src="mermaid://{len(images) - 1}" alt="{text}" '
                f'width="{int(png[1])}"></p>'
            )
        return "\n".join(out)

    return _BLOCK_RE.sub(_replace, html)


def iter_fences(body: str, first_line: int = 1) -> Iterator[tuple[str, str, int]]:
    """``(language, source, line)`` for each fenced block in Markdown *body*.

    ``line`` is the opening fence's line number, counting *body*'s first line as
    *first_line*.
    """
    for m in _MD_FENCE_RE.finditer(body):
        line = first_line + body.count("\n", 0, m.start())
        yield m.group("lang"), m.group("src"), line
