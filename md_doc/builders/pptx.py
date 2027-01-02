"""python-pptx builder for .pptx (PowerPoint) output.

Converts rendered Markdown into a slide deck. Unlike the flowing pdf/docx
builders, this one *segments* the document into slides:

- the first ``# H1`` (or config ``title``) becomes a **title slide**;
- each ``# H1`` after that becomes a **section-divider slide**;
- each ``## H2`` becomes a **content slide** (heading → slide title);
- a ``<!-- slide -->`` marker forces a new slide anywhere.

The ``slide_split`` config key selects the strategy: ``h2`` (default) splits on
H2, ``h1`` only on H1, ``marker`` only on ``<!-- slide -->``.

Deck-first layout directives (see ``docs/handbook.md#slides``)::

    <!-- slide: section -->      forced section divider
    <!-- slide: columns -->      multi-column body; <!-- col --> divides columns
    <!-- slide: quote -->        large centred quote + attribution
    <!-- slide: stat -->         big-number stat tiles (one per bullet)
    <!-- slide: image -->        image showcase (picture fills the body)
    <!-- slide: center -->       vertically centred content
    <!-- slide: ... background=#1b4f72 -->   solid slide background (any layout;
                                 dark fills flip the text to white automatically)

A directive starts a new slide; the next heading becomes that slide's title
instead of starting another. Content within a slide (lists, paragraphs,
tables, images, Mermaid diagrams, code blocks) is laid out top-to-bottom in
the body area, shrinking text to fit when a slide overflows. A
``<!-- notes: … -->`` comment attaches speaker notes to the current slide.

Public API
----------
    build(rendered_md, config, out_path, *, doc_path=None, repo_root=None)
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from typing import Any

import markdown
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Emu, Inches, Pt

from .. import stages
from ..hooks import after_html as after_html_hooks
from ..accessibility import set_picture_alt
from ..linebreaks import backslash_line_breaks
from ..docx_theme import _hex_to_rgb, resolve_docx_theme
from ._assets import (
    _EMU_PER_PX,
    _MERMAID_IMG_RE,
    _drop_empty_table_headers,
    _resolve_asset,
)

logger = logging.getLogger(__name__)

_MD_EXTENSIONS = [
    "tables",
    "fenced_code",
    "footnotes",
    "def_list",
    "abbr",
    "attr_list",
    "md_in_html",
    "md_doc.lists",  # a change of list marker type starts a new list
]

_SLIDE_BREAK_RE = re.compile(r"<!--\s*slide\s*-->", re.IGNORECASE)
_NOTES_RE = re.compile(r"<!--\s*notes:\s*(.*?)\s*-->", re.IGNORECASE | re.DOTALL)
# <!-- slide: layout key=value … --> directive (comment body, after stripping)
_DIRECTIVE_RE = re.compile(r"^slide\s*:\s*(.*)$", re.IGNORECASE | re.DOTALL)
_DIRECTIVE_ARG_RE = re.compile(r'(\w[\w-]*)\s*=\s*("([^"]*)"|\'([^\']*)\'|\S+)')
# Pad slide/col comments with blank lines so markdown always treats them as
# block-level (a directive glued to a paragraph would otherwise end up inline).
_BLOCK_COMMENT_RE = re.compile(r"<!--\s*(?:slide\b[^>]*?|col)\s*-->", re.IGNORECASE)

_LAYOUT_ALIASES = {
    "two-column": "columns",
    "twocol": "columns",
    "cols": "columns",
    "columns": "columns",
    "section": "section",
    "quote": "quote",
    "stat": "stat",
    "stats": "stat",
    "image": "image",
    "center": "center",
    "centre": "center",
}

_SLIDE_SIZES = {"16:9": (Inches(13.333), Inches(7.5)), "4:3": (Inches(10), Inches(7.5))}


# ---------------------------------------------------------------------------
# Slide model
# ---------------------------------------------------------------------------


@dataclass
class _Run:
    text: str
    bold: bool = False
    italic: bool = False
    code: bool = False


@dataclass
class _Para:
    runs: list[_Run] = field(default_factory=list)
    level: int = 0
    kind: str = "para"  # para | bullet | number | code
    col: int = 0  # column index on a `columns` layout


@dataclass
class _Slide:
    title: str | None = None
    kind: str = "content"  # title | section | content
    layout: str | None = None  # directive layout: columns|quote|stat|image|center|None
    background: str | None = None  # solid slide fill (hex)
    from_directive: bool = False  # created by <!-- slide: … --> (title adoption)
    paras: list[_Para] = field(default_factory=list)
    # (mermaid idx, col, alt) / (image file, col, alt); alt None = not given
    images: list[tuple[int, int, str | None]] = field(default_factory=list)
    files: list[tuple[Path, int, str | None]] = field(default_factory=list)
    tables: list[tuple[list[list[str]], int]] = field(default_factory=list)  # (rows, col)
    notes: list[str] = field(default_factory=list)

    def is_empty(self) -> bool:
        return not (self.paras or self.images or self.files or self.tables or self.title)

    def has_content(self) -> bool:
        return bool(self.paras or self.images or self.files or self.tables)

    def n_cols(self) -> int:
        cols = [p.col for p in self.paras]
        cols += [c for _, c, _a in self.images] + [c for _, c, _a in self.files]
        cols += [c for _, c in self.tables]
        return max(cols, default=0) + 1


def _parse_directive_args(args: str) -> tuple[str | None, str | None]:
    """Parse the body of a ``<!-- slide: … -->`` directive.

    Returns ``(layout, background)``. The first bare token is the layout name
    (resolved through :data:`_LAYOUT_ALIASES`); ``background=#hex`` may appear
    on any layout. Unknown layouts fall back to the default content layout so
    a typo degrades gracefully instead of crashing the build.
    """
    background: str | None = None
    rest = args.strip()
    for m in _DIRECTIVE_ARG_RE.finditer(rest):
        key = m.group(1).lower()
        value = m.group(3) if m.group(3) is not None else (m.group(4) or m.group(2))
        if key == "background":
            background = value.strip()
    bare = _DIRECTIVE_ARG_RE.sub("", rest).strip().split()
    layout: str | None = None
    if bare:
        layout = _LAYOUT_ALIASES.get(bare[0].lower())
        if layout is None:
            logger.warning("pptx: unknown slide layout %r — using default content layout.", bare[0])
    return layout, background


# ---------------------------------------------------------------------------
# HTML → slides
# ---------------------------------------------------------------------------


class _SlideParser(HTMLParser):
    """Walk the document HTML and produce a list of :class:`_Slide`."""

    def __init__(self, split: str, doc_path: Path | None, repo_root: Path | None) -> None:
        super().__init__()
        self.convert_charrefs = True
        self._split = split
        self._doc_path = doc_path
        self._repo_root = repo_root
        self.slides: list[_Slide] = []
        self._cur: _Slide | None = None

        self._para: _Para | None = None
        self._cur_col = 0  # column cursor on `columns` slides (advanced by <!-- col -->)
        self._bold = False
        self._italic = False
        self._code = False
        self._list_stack: list[str] = []
        self._in_pre = False
        self._pre_text = ""
        self._pending_heading: str | None = None
        self._heading_text = ""
        self._in_quote = False

        # table state
        self._in_table = False
        self._cur_row: list[str] | None = None
        self._cur_table: list[list[str]] | None = None
        self._cell = ""
        self._in_cell = False

    # -- slide/paragraph management ------------------------------------------

    def _new_slide(
        self,
        title: str | None,
        kind: str,
        layout: str | None = None,
        background: str | None = None,
        from_directive: bool = False,
    ) -> None:
        self._cur = _Slide(
            title=title,
            kind=kind,
            layout=layout,
            background=background,
            from_directive=from_directive,
        )
        self.slides.append(self._cur)
        self._para = None
        self._cur_col = 0

    def _slide(self) -> _Slide:
        if self._cur is None:
            self._new_slide(None, "content")
        assert self._cur is not None
        return self._cur

    def _start_para(self, kind: str) -> None:
        # Ensure the slide exists *first* — _slide() may create one via
        # _new_slide(), which resets self._para.
        slide = self._slide()
        self._para = _Para(level=max(len(self._list_stack) - 1, 0), kind=kind, col=self._cur_col)
        slide.paras.append(self._para)

    def _add_text(self, text: str) -> None:
        if self._para is None or not text:
            return
        self._para.runs.append(
            _Run(text=text, bold=self._bold, italic=self._italic, code=self._code)
        )

    # -- HTMLParser callbacks ------------------------------------------------

    def handle_starttag(self, tag: str, attrs: list) -> None:
        tag = tag.lower()
        if self._in_cell and tag not in ("td", "th", "tr", "table"):
            return  # inline cell markup collected as text

        if tag in ("h1", "h2", "h3", "h4"):
            self._pending_heading = tag  # capture text, act on end tag
            self._heading_text = ""
        elif tag == "p":
            if not self._in_table:
                self._start_para("quote" if self._in_quote else "para")
        elif tag == "blockquote":
            self._in_quote = True
        elif tag in ("ul", "ol"):
            self._list_stack.append(tag)
        elif tag == "li":
            kind = "number" if self._list_stack and self._list_stack[-1] == "ol" else "bullet"
            self._start_para(kind)
        elif tag in ("strong", "b"):
            self._bold = True
        elif tag in ("em", "i"):
            self._italic = True
        elif tag == "code" and not self._in_pre:
            self._code = True
        elif tag == "pre":
            self._in_pre = True
            self._pre_text = ""
        elif tag == "img":
            self._embed_image(dict(attrs))
        elif tag == "table":
            self._in_table = True
            self._cur_table = []
        elif tag == "tr" and self._in_table:
            self._cur_row = []
        elif tag in ("td", "th") and self._in_table:
            self._in_cell = True
            self._cell = ""
        elif tag == "br" and self._para is not None:
            self._para.runs.append(_Run(text="\n"))

    def handle_startendtag(self, tag: str, attrs: list) -> None:
        if tag.lower() == "img":
            self._embed_image(dict(attrs))
        else:
            self.handle_starttag(tag, attrs)
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in ("h1", "h2", "h3", "h4"):
            self._finish_heading(tag)
        elif tag in ("ul", "ol"):
            if self._list_stack:
                self._list_stack.pop()
        elif tag in ("li", "p"):
            self._para = None
        elif tag == "blockquote":
            self._in_quote = False
        elif tag in ("strong", "b"):
            self._bold = False
        elif tag in ("em", "i"):
            self._italic = False
        elif tag == "code" and not self._in_pre:
            self._code = False
        elif tag == "pre":
            self._in_pre = False
            para = _Para(kind="code", col=self._cur_col)
            para.runs.append(_Run(text=self._pre_text.rstrip("\n"), code=True))
            self._slide().paras.append(para)
            self._pre_text = ""
        elif tag in ("td", "th") and self._in_table:
            self._in_cell = False
            if self._cur_row is not None:
                self._cur_row.append(self._cell.strip())
        elif tag == "tr" and self._in_table:
            if self._cur_row and self._cur_table is not None:
                self._cur_table.append(self._cur_row)
            self._cur_row = None
        elif tag == "table":
            self._in_table = False
            if self._cur_table:
                self._slide().tables.append((self._cur_table, self._cur_col))
            self._cur_table = None

    def handle_data(self, data: str) -> None:
        if getattr(self, "_pending_heading", None):
            self._heading_text += data
            return
        if self._in_pre:
            self._pre_text += data
            return
        if self._in_cell:
            self._cell += data
            return
        self._add_text(data)

    def handle_comment(self, data: str) -> None:
        text = data.strip()
        if text in ("slidebreak", "slide"):
            self._new_slide(None, "content")
            return
        if text == "col":
            # Advance the column cursor; content that follows lands in the
            # next column of a `columns` slide.
            self._slide()
            self._cur_col += 1
            return
        dm = _DIRECTIVE_RE.match(text)
        if dm:
            layout, background = _parse_directive_args(dm.group(1))
            kind = "section" if layout == "section" else "content"
            self._new_slide(None, kind, layout=layout, background=background, from_directive=True)
            return
        m = _NOTES_RE.match(f"<!--{data}-->")
        if m:
            self._slide().notes.append(m.group(1).strip())

    # -- helpers -------------------------------------------------------------

    def _adopt_title(self, text: str) -> bool:
        """Give a heading to the current slide instead of starting a new one.

        A layout directive opens a fresh, untitled slide; the very next heading
        names that slide rather than splitting to another.
        """
        cur = self._cur
        if (
            cur is not None
            and (cur.layout or cur.from_directive)
            and cur.title is None
            and not cur.has_content()
        ):
            cur.title = text
            return True
        return False

    def _finish_heading(self, tag: str) -> None:
        text = getattr(self, "_heading_text", "").strip()
        self._pending_heading = None
        if tag in ("h1", "h2") and self._adopt_title(text):
            return
        if tag == "h1":
            self._new_slide(text, "section")
        elif tag == "h2" and self._split in ("h2",):
            self._new_slide(text, "content")
        else:
            # heading kept inline as a bold lead-in paragraph
            self._start_para("para")
            self._para.runs.append(_Run(text=text, bold=True))
            self._para = None

    def _embed_image(self, attrs: dict) -> None:
        src = attrs.get("src") or ""
        m = _MERMAID_IMG_RE.fullmatch(src)
        if m:
            self._slide().images.append((int(m.group(1)), self._cur_col, attrs.get("alt")))
            return
        path = _resolve_asset(src, self._doc_path, self._repo_root)
        if path is not None:
            self._slide().files.append((path, self._cur_col, attrs.get("alt")))
        else:
            logger.warning("pptx: could not resolve image %r — skipped.", src)


# ---------------------------------------------------------------------------
# Rendering slides → python-pptx
# ---------------------------------------------------------------------------


def _layout(prs: Presentation, name: str, fallback: int):
    for lyt in prs.slide_layouts:
        if lyt.name.strip().lower() == name.lower():
            return lyt
    idx = min(fallback, len(prs.slide_layouts) - 1)
    return prs.slide_layouts[idx]


def _rgb(hex_str: str | None) -> RGBColor | None:
    if not hex_str:
        return None
    try:
        r, g, b = _hex_to_rgb(hex_str)
        return RGBColor(r, g, b)
    except Exception:
        return None


# Slide-appropriate default font sizes (theme supplies *print* pt sizes that are
# too small for slides, so families + colours come from the theme but sizes are
# medium-specific).
_BODY_PT = 18.0
_CODE_PT = 14.0
_TABLE_HEADER_PT = 14.0
_TABLE_BODY_PT = 12.0


def _write_para(tf, para: _Para, first: bool, theme: dict, scale: float = 1.0, align=None) -> None:
    p = tf.paragraphs[0] if first else tf.add_paragraph()
    p.level = min(para.level, 4)
    if align is not None:
        p.alignment = align

    body_font = theme.get("font_body")
    code_font = theme.get("font_code", "Courier New")
    body_color = _rgb(theme.get("color_body"))
    strong_color = _rgb(theme.get("color_strong")) or body_color
    em_color = _rgb(theme.get("color_em")) or body_color
    code_color = _rgb(theme.get("color_code")) or body_color
    quote_color = _rgb(theme.get("color_blockquote")) or em_color
    is_code = para.kind == "code"
    is_quote = para.kind == "quote"

    for run in para.runs:
        r = p.add_run()
        r.text = run.text
        mono = run.code or is_code
        if run.bold:
            r.font.bold = True
        if run.italic or is_quote:
            r.font.italic = True
        # family + size (size is slide-appropriate, not the theme's print size)
        if mono:
            r.font.name = code_font
            r.font.size = Pt(max(_CODE_PT * scale, 10.0))
        else:
            if body_font:
                r.font.name = body_font
            r.font.size = Pt(max(_BODY_PT * scale, 12.0))
        # colour precedence: code > strong > em > quote > body
        colour = (
            code_color
            if mono
            else (
                strong_color
                if run.bold
                else em_color if run.italic else quote_color if is_quote else body_color
            )
        )
        if colour is not None:
            r.font.color.rgb = colour


def _fill_text_frame(tf, paras: list[_Para], theme: dict, scale: float = 1.0, align=None) -> None:
    tf.word_wrap = True
    try:
        from pptx.enum.text import MSO_AUTO_SIZE

        tf.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
    except Exception:
        pass
    first = True
    for para in paras:
        _write_para(tf, para, first, theme, scale=scale, align=align)
        first = False


def _para_text(para: _Para) -> str:
    return "".join(r.text for r in para.runs)


def _estimate_paras_height_in(paras: list[_Para], width_in: float) -> float:
    """Rough rendered height (inches) of *paras* wrapped to *width_in*.

    Used to pick a shrink factor when a slide overflows — an estimate is fine,
    python-pptx can't measure text.
    """
    total = 0.0
    for para in paras:
        text = _para_text(para)
        if para.kind == "code":
            # monospace at _CODE_PT: ~13.5 chars/inch, 0.24in per line
            cpl = max(width_in * 13.5, 10.0)
            lines = sum(max(1, -(-len(line) // int(cpl))) for line in (text.split("\n") or [""]))
            total += lines * 0.24 + 0.08
        else:
            # body at _BODY_PT: ~10.5 chars/inch, 0.30in per line
            cpl = max((width_in - para.level * 0.35) * 10.5, 10.0)
            lines = max(1, -(-len(text) // int(cpl)))
            total += lines * 0.30 + 0.04
    return total


def _add_table(slide, rows: list[list[str]], left, top, width, theme: dict) -> Emu:
    n_rows = len(rows)
    n_cols = max(len(r) for r in rows)
    height = Emu(int(Pt(24).emu * n_rows))
    shape = slide.shapes.add_table(n_rows, n_cols, left, top, width, height)
    table = shape.table

    header_bg = _rgb(theme.get("color_table_header_bg"))
    header_fg = _rgb(theme.get("color_table_header_text"))
    alt_bg = _rgb(theme.get("color_table_row_alt_bg"))
    body_color = _rgb(theme.get("color_body"))
    body_font = theme.get("font_body")
    uppercase = bool(theme.get("uppercase_th"))

    for r_idx, row in enumerate(rows):
        is_header = r_idx == 0
        for c_idx in range(n_cols):
            cell = table.cell(r_idx, c_idx)
            text = row[c_idx] if c_idx < len(row) else ""
            if is_header and uppercase:
                text = text.upper()
            cell.text = text
            for p in cell.text_frame.paragraphs:
                p.font.size = Pt(_TABLE_HEADER_PT if is_header else _TABLE_BODY_PT)
                if body_font:
                    p.font.name = body_font
                if is_header:
                    p.font.bold = True
                    if header_fg:
                        p.font.color.rgb = header_fg
                elif body_color:
                    p.font.color.rgb = body_color
            # Row fill: header colour, else alternating shading (CSS nth-child(even)
            # → the 2nd, 4th … body rows, i.e. odd 0-based table index).
            fill_col = header_bg if is_header else (alt_bg if r_idx % 2 == 1 else None)
            if fill_col is not None:
                cell.fill.solid()
                cell.fill.fore_color.rgb = fill_col
    return height


def _style_title(shape, theme: dict, level: int) -> None:
    """Colour + font a slide title from the theme's heading style (color_hN)."""
    if shape is None or not shape.has_text_frame:
        return
    color = _rgb(theme.get(f"color_h{level}")) or _rgb(theme.get("color_h1"))
    font = theme.get(f"font_h{level}") or theme.get("font_body")
    para = shape.text_frame.paragraphs[0]
    if color:
        para.font.color.rgb = color
    if font:
        para.font.name = font
    for r in para.runs:
        if color:
            r.font.color.rgb = color
        if font:
            r.font.name = font


def _is_dark(hex_color: str) -> bool:
    r, g, b = _hex_to_rgb(hex_color)
    return (0.299 * r + 0.587 * g + 0.114 * b) < 140


def _apply_background(slide, s: _Slide, theme: dict) -> dict:
    """Fill the slide background; on dark fills flip the text palette to white."""
    if not s.background:
        return theme
    colour = _rgb(s.background)
    if colour is None:
        return theme
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = colour
    if _is_dark(s.background):
        theme = {
            **theme,
            "color_body": "#ffffff",
            "color_h1": "#ffffff",
            "color_h2": "#ffffff",
            "color_strong": "#ffffff",
            "color_em": "#e8ecf1",
            "color_blockquote": "#e8ecf1",
            "color_code": "#e8ecf1",
        }
    return theme


def _body_area(prs: Presentation, has_title: bool) -> tuple:
    """(left, top, width, bottom) of the content region below the title."""
    margin = Inches(0.6)
    top = Inches(1.6) if has_title else Inches(0.6)
    width = prs.slide_width - margin * 2
    bottom = prs.slide_height - Inches(0.4)
    return margin, top, width, bottom


def _render_body_region(
    slide,
    s: _Slide,
    col: int | None,
    images: list[tuple[bytes, int, int]],
    theme: dict,
    left,
    top,
    width,
    bottom,
) -> None:
    """Stack paras/tables/pictures top-to-bottom in a rectangular region.

    *col* filters content to one column of a ``columns`` slide (None = all).
    Text shrinks to fit the region rather than spilling off the canvas.
    """
    cursor = top
    paras = [p for p in s.paras if col is None or p.col == col]
    tables = [rows for rows, c in s.tables if col is None or c == col]
    imgs = [(i, a) for i, c, a in s.images if col is None or c == col]
    files = [(f, a) for f, c, a in s.files if col is None or c == col]

    if paras:
        width_in = Emu(width).inches
        est_in = _estimate_paras_height_in(paras, width_in)
        # Reserve a rough footprint for tables/pictures that share the region.
        reserved_in = 1.8 * (len(tables) + len(imgs) + len(files) > 0)
        avail_in = max(Emu(int(bottom - cursor)).inches - reserved_in, 1.0)
        scale = 1.0
        if est_in > avail_in:
            scale = max(avail_in / est_in, 0.55)
            est_in = avail_in
        est = Emu(int(Inches(est_in).emu))
        box = slide.shapes.add_textbox(left, cursor, width, min(est, bottom - cursor))
        _fill_text_frame(box.text_frame, paras, theme, scale=scale)
        cursor = Emu(cursor + est + Inches(0.1))

    for rows in tables:
        if cursor >= bottom:
            break
        h = _add_table(slide, rows, left, cursor, width, theme)
        cursor = Emu(cursor + h + Inches(0.2))

    for idx, alt in imgs:
        if idx >= len(images) or cursor >= bottom:
            continue
        png, w_px, h_px = images[idx]
        cursor = _place_picture(
            slide, BytesIO(png), w_px, h_px, left, cursor, width, bottom, alt=alt
        )

    for path, alt in files:
        if cursor >= bottom:
            break
        w_px, h_px = _image_size(path)
        cursor = _place_picture(slide, str(path), w_px, h_px, left, cursor, width, bottom, alt=alt)


def _image_size(path: Path) -> tuple[int, int]:
    try:
        from PIL import Image

        with Image.open(path) as im:
            return im.width, im.height
    except Exception:
        return 800, 600


def _render_columns_slide(prs, slide, s, images, theme) -> None:
    left, top, width, bottom = _body_area(prs, s.title is not None)
    n = max(min(s.n_cols(), 4), 2)
    gap = Inches(0.4)
    col_w = Emu(int((width - gap * (n - 1)) / n))
    for c in range(n):
        col_left = Emu(int(left + c * (col_w + gap)))
        _render_body_region(slide, s, c, images, theme, col_left, top, col_w, bottom)


def _render_quote_slide(prs, slide, s, theme) -> None:
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN

    left, top, width, bottom = _body_area(prs, s.title is not None)
    quote_paras: list[_Para] = []
    attributions: list[_Para] = []
    for p in s.paras:
        if _para_text(p).strip().startswith(("—", "–", "--")):
            attributions.append(p)
        else:
            quote_paras.append(p)

    box = slide.shapes.add_textbox(left, top, width, Emu(int(bottom - top)))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    accent = _rgb(theme.get("color_h1")) or _rgb(theme.get("color_body"))
    muted = _rgb(theme.get("color_em")) or accent
    body_font = theme.get("font_body")
    first = True
    for para in quote_paras:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.alignment = PP_ALIGN.CENTER
        text = _para_text(para).strip()
        r = p.add_run()
        r.text = f"“{text}”" if not text.startswith(("“", '"')) else text
        r.font.size = Pt(28)
        r.font.italic = True
        if body_font:
            r.font.name = body_font
        if accent:
            r.font.color.rgb = accent
    for para in attributions:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = _para_text(para).strip()
        r.font.size = Pt(15)
        if body_font:
            r.font.name = body_font
        if muted:
            r.font.color.rgb = muted


def _render_stat_slide(prs, slide, s, theme) -> None:
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN

    left, top, width, bottom = _body_area(prs, s.title is not None)
    tiles = [p for p in s.paras if p.runs][:4]
    if not tiles:
        return
    n = len(tiles)
    gap = Inches(0.3)
    tile_w = Emu(int((width - gap * (n - 1)) / n))
    accent = _rgb(theme.get("color_h1"))
    muted = _rgb(theme.get("color_em")) or _rgb(theme.get("color_body"))
    body_font = theme.get("font_body")

    for i, para in enumerate(tiles):
        value = "".join(r.text for r in para.runs if r.bold).strip()
        label = "".join(r.text for r in para.runs if not r.bold).strip()
        if not value:
            # No bold run — first run is the value, the rest the label.
            value = para.runs[0].text.strip()
            label = "".join(r.text for r in para.runs[1:]).strip()
        tile_left = Emu(int(left + i * (tile_w + gap)))
        box = slide.shapes.add_textbox(tile_left, top, tile_w, Emu(int(bottom - top)))
        tf = box.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        vp = tf.paragraphs[0]
        vp.alignment = PP_ALIGN.CENTER
        vr = vp.add_run()
        vr.text = value
        vr.font.size = Pt(44)
        vr.font.bold = True
        if body_font:
            vr.font.name = body_font
        if accent:
            vr.font.color.rgb = accent
        if label:
            lp = tf.add_paragraph()
            lp.alignment = PP_ALIGN.CENTER
            lr = lp.add_run()
            lr.text = label
            lr.font.size = Pt(14)
            if body_font:
                lr.font.name = body_font
            if muted:
                lr.font.color.rgb = muted


def _render_image_slide(prs, slide, s, images, theme) -> None:
    from pptx.enum.text import PP_ALIGN

    left, top, width, bottom = _body_area(prs, s.title is not None)
    caption_paras = [p for p in s.paras if _para_text(p).strip()]
    caption_h = Inches(0.45) if caption_paras else Inches(0)
    area_h = Emu(int(bottom - top - caption_h))

    pictures: list[tuple[Any, int, int, str | None]] = []
    for idx, _c, alt in s.images:
        if idx < len(images):
            png, w_px, h_px = images[idx]
            pictures.append((BytesIO(png), w_px, h_px, alt))
    for path, _c, alt in s.files:
        w_px, h_px = _image_size(path)
        pictures.append((str(path), w_px, h_px, alt))

    if pictures:
        # Side-by-side when multiple pictures; each centred in its slot.
        n = len(pictures)
        slot_w = Emu(int(width / n))
        for i, (source, w_px, h_px, alt) in enumerate(pictures):
            slot_left = Emu(int(left + i * slot_w))
            disp_w = min(Emu(w_px * _EMU_PER_PX), Emu(int(slot_w - Inches(0.2))))
            disp_h = Emu(int(disp_w * h_px / max(w_px, 1)))
            if disp_h > area_h:
                disp_h = area_h
                disp_w = Emu(int(disp_h * w_px / max(h_px, 1)))
            x = Emu(int(slot_left + (slot_w - disp_w) / 2))
            y = Emu(int(top + (area_h - disp_h) / 2))
            _set_alt(slide.shapes.add_picture(source, x, y, width=disp_w, height=disp_h), alt)

    if caption_paras:
        box = slide.shapes.add_textbox(left, Emu(int(bottom - caption_h)), width, caption_h)
        _fill_text_frame(box.text_frame, caption_paras, theme, scale=14.0 / _BODY_PT)
        for p in box.text_frame.paragraphs:
            p.alignment = PP_ALIGN.CENTER


def _render_center_slide(prs, slide, s, images, theme) -> None:
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN

    left, top, width, bottom = _body_area(prs, s.title is not None)
    if s.paras:
        box = slide.shapes.add_textbox(left, top, width, Emu(int(bottom - top)))
        tf = box.text_frame
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        _fill_text_frame(tf, s.paras, theme, align=PP_ALIGN.CENTER)


def _render_slide(
    prs: Presentation,
    s: _Slide,
    images: list[tuple[bytes, int, int]],
    theme: dict,
    title_layout,
    section_layout,
    content_layout,
    fallback_title: str = "",
) -> None:
    """Add slide *s*. A slide with no heading gets *fallback_title* as an
    off-slide title: invisible, but every slide has a title for screen readers
    and the outline (reading order)."""
    if s.kind == "title":
        slide = prs.slides.add_slide(title_layout)
        theme = _apply_background(slide, s, theme)
        slide.shapes.title.text = s.title or "Presentation"
        _style_title(slide.shapes.title, theme, 1)
        # subtitle placeholder (idx 1) → any body paras (author/date/product)
        if len(slide.placeholders) > 1 and s.paras:
            _fill_text_frame(slide.placeholders[1].text_frame, s.paras, theme)
        _attach_notes(slide, s)
        return

    if s.kind == "section":
        slide = prs.slides.add_slide(section_layout)
        theme = _apply_background(slide, s, theme)
        slide.shapes.title.text = s.title or ""
        _style_title(slide.shapes.title, theme, 1)
        # Any content that followed the H1 before the next heading goes in body.
        if s.paras and len(slide.placeholders) > 1:
            _fill_text_frame(slide.placeholders[1].text_frame, s.paras, theme)
        _attach_notes(slide, s)
        return

    # content slide — Title Only layout + a manually laid-out body region
    slide = prs.slides.add_slide(content_layout)
    theme = _apply_background(slide, s, theme)
    if slide.shapes.title is not None:
        slide.shapes.title.text = s.title or ""
        _style_title(slide.shapes.title, theme, 2)  # content titles come from H2
        if not s.title and fallback_title:
            _offslide_title(prs, slide.shapes.title, fallback_title)

    if s.layout == "columns":
        _render_columns_slide(prs, slide, s, images, theme)
    elif s.layout == "quote":
        _render_quote_slide(prs, slide, s, theme)
    elif s.layout == "stat":
        _render_stat_slide(prs, slide, s, theme)
    elif s.layout == "image":
        _render_image_slide(prs, slide, s, images, theme)
    elif s.layout == "center":
        _render_center_slide(prs, slide, s, images, theme)
    else:
        left, top, width, bottom = _body_area(prs, True)
        _render_body_region(slide, s, None, images, theme, left, top, width, bottom)

    _attach_notes(slide, s)


def _offslide_title(prs: Presentation, shape: Any, text: str) -> None:
    """Give an untitled slide a title that sits just above the visible slide."""
    shape.text = text
    height = shape.height or Inches(1)
    shape.left, shape.width, shape.height = 0, prs.slide_width, height
    shape.top = -int(height) - int(Inches(0.1))


def _set_alt(picture: Any, alt: str | None) -> None:
    """Alt text on a picture (empty = decorative); ``None`` = none was given."""
    if alt is not None:
        set_picture_alt(picture, alt)


def _place_picture(
    slide, source, w_px, h_px, left, top, max_width, bottom, alt: str | None = None
) -> Emu:
    avail_h = bottom - top
    disp_w = min(Emu(w_px * _EMU_PER_PX), max_width)
    disp_h = Emu(int(disp_w * h_px / max(w_px, 1)))
    if disp_h > avail_h:
        disp_h = Emu(int(avail_h))
        disp_w = Emu(int(disp_h * w_px / max(h_px, 1)))
    x = Emu(int(left + (max_width - disp_w) / 2))  # centre horizontally
    _set_alt(slide.shapes.add_picture(source, x, top, width=disp_w, height=disp_h), alt)
    return Emu(top + disp_h + Inches(0.15))


def _attach_notes(slide, s: _Slide) -> None:
    if s.notes:
        slide.notes_slide.notes_text_frame.text = "\n".join(s.notes)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def _strip_frontmatter(md: str) -> str:
    return re.sub(r"^---\s*\n.*?\n---\s*\n", "", md, count=1, flags=re.DOTALL)


def _extract_title(md: str) -> str | None:
    m = re.search(r"^#\s+(.+)$", md, re.MULTILINE)
    return m.group(1).strip() if m else None


def build(
    rendered_md: str,
    config: dict[str, Any],
    out_path: Path,
    *,
    doc_path: Path | None = None,
    repo_root: Path | None = None,
) -> None:
    """Convert rendered Markdown to a .pptx slide deck."""
    out_path = Path(out_path).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    split = str(config.get("slide_split", "h2")).lower()
    if split not in ("h1", "h2", "marker"):
        split = "h2"

    from ..critic import prepare as prepare_review_markup

    from ..components import expand_components

    review = stages.begin("review")
    body = prepare_review_markup(_strip_frontmatter(rendered_md), config, "pptx")
    review.end()
    directives = stages.begin("directives")
    # ``::: name`` figures become embedded pictures, as in Word
    body = expand_components(body, "docx", config.get("callout_style"), config.get("callouts"))
    title = config.get("title") or _extract_title(body) or out_path.stem
    author = str(config.get("author", ""))
    # Like `author`, the title slide shows a date only when one is configured:
    # decks do not invent metadata (PDF and Word always print a date, so they
    # fall back to md_doc.document_date). An explicit `date` reads the same
    # in every format.
    date = str(config.get("date", ""))
    product = str(config.get("product", ""))

    # Convert Markdown → HTML, splitting on explicit slide markers first.
    # ([[field]] markers are a Word-only mechanism; markdown leaves them as
    # literal text, which is the right behaviour for slides.)
    # Slide/col directives must sit on their own block so markdown emits them
    # as top-level comments (a directive glued to a paragraph would be inline).
    body = _BLOCK_COMMENT_RE.sub(lambda m: f"\n\n{m.group(0)}\n\n", body)
    body = _SLIDE_BREAK_RE.sub('\n\n<hr class="md-doc-slide-break">\n\n', body)
    directives.end()
    html_stage = stages.begin("html")
    html = markdown.Markdown(extensions=_MD_EXTENSIONS).convert(backslash_line_breaks(body))
    html = _drop_empty_table_headers(html)

    # Theme (colours + fonts from the CSS cascade) + mermaid diagram theme.
    theme = resolve_docx_theme(doc_path, repo_root, config) if (doc_path and repo_root) else {}
    theme = theme or {}
    mermaid_theme = None
    try:
        from .pdf import _resolve_css, _resolve_logo
        from ..docx_theme import _load_css_with_imports
        from ..diagram_theme import diagram_theme

        css = _resolve_css(config, repo_root, doc_path=doc_path)
        mermaid_theme = diagram_theme(
            _load_css_with_imports(css) if css and css.exists() else None,
            config,
            lambda value: _resolve_logo(value, repo_root, doc_path),
            column_px=880,
        )
    except Exception:
        mermaid_theme = None
    # Fenced blocks plugins render (Mermaid, charts, ...) become pictures.
    from ..fences import render_images as _render_fences
    from .docx import _render_component_svgs

    images: list[tuple[bytes, int, int]] = []
    html_stage.end()
    html = _render_fences(
        html,
        mermaid_theme,
        images,
        fmt="pptx",
        config=config,
        doc_path=doc_path,
        repo_root=repo_root,
    )
    html_stage = stages.begin("html")
    html = _render_component_svgs(html, images)
    # after_html build hooks observe the slides' HTML (they cannot change it).
    after_html_hooks(html)
    html_stage.end()

    # "layout" for slides: segmenting the HTML into slides and placing them.
    layout = stages.begin("layout")

    # Presentation base + slide size.
    template = (
        _resolve_asset(str(config["pptx_template"]), doc_path, repo_root)
        if config.get("pptx_template")
        else None
    )
    prs = Presentation(str(template)) if template else Presentation()
    size = str(config.get("slide_size", "16:9"))
    if size in _SLIDE_SIZES and not template:
        prs.slide_width, prs.slide_height = _SLIDE_SIZES[size]

    # Parse HTML into slides; the slide-break <hr> becomes a sentinel comment
    # that the parser turns into a fresh slide boundary.
    html = html.replace('<hr class="md-doc-slide-break">', "<!--slidebreak-->")
    parser = _SlideParser(split, doc_path, repo_root)
    parser.feed(html)
    slides = [s for s in parser.slides if not s.is_empty()]

    # Prepend a title slide from config metadata.
    title_slide = _Slide(title=title, kind="title")
    meta = _build_title_meta(product, author, date)
    if meta:
        title_slide.paras = meta
    # If the body's first slide is a section made from the leading H1 that equals
    # the title, fold it into the title slide instead of duplicating it.
    if slides and slides[0].kind == "section" and (slides[0].title or "").strip() == title.strip():
        title_slide.paras = title_slide.paras or slides[0].paras
        slides = slides[1:]

    all_slides = [title_slide, *slides]

    title_layout = _layout(prs, "Title Slide", 0)
    section_layout = _layout(prs, "Section Header", 2)
    content_layout = _layout(prs, "Title Only", 5)

    last_title = title or "Presentation"
    for s in all_slides:
        _render_slide(
            prs,
            s,
            images,
            theme,
            title_layout,
            section_layout,
            content_layout,
            fallback_title=f"{last_title} (continued)",
        )
        if s.title:
            last_title = s.title
    layout.end()

    with stages.stage("write"):
        prs.save(str(out_path))


def _build_title_meta(product: str, author: str, date: str) -> list[_Para]:
    paras: list[_Para] = []
    if product:
        paras.append(_Para(runs=[_Run(text=product)]))
    if author:
        paras.append(_Para(runs=[_Run(text=author)]))
    if date:
        paras.append(_Para(runs=[_Run(text=date)]))
    return paras
