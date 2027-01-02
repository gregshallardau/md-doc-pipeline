"""Guard: the shipped themes must not force page breaks on their own.

Pages break only where the author asks (``<!-- pagebreak -->``,
``<!-- sectionbreak -->``, ``chapter_break``) or after an opt-in cover.
A rule such as ``h1 { page-break-before: always }`` in a default or example
theme would bring the old opinionated heading breaks back, in PDF and (via
``docx_theme``) in Word.
"""

import re
from pathlib import Path

import pytest

from md_doc.builders.pdf import _BASE_FIXES_CSS
from md_doc.docx_theme import _strip_comments, parse_css_for_word
from md_doc.theme import generate_base_theme, generate_default_theme

ROOT = Path(__file__).resolve().parent.parent

#: Selectors that may legitimately force a break: the explicit marker and the
#: cover (only rendered with ``cover_page: true``).
_ALLOWED = re.compile(r"\.md-doc-page-break|\.cover\b")
_BREAK_PROPS = ("break-before", "page-break-before", "break-after", "page-break-after")
_FORCED = {"always", "page", "left", "right", "recto", "verso"}

_BASE_ARGS = dict(
    org_name="Acme",
    primary="#1b4f72",
    accent="#2563eb",
    body_text="#222222",
    muted="#738599",
    body_font="Inter",
    mono_font="JetBrains Mono",
    page_size="A4",
)

_THEME_FILES = sorted(
    {ROOT / "_theme.css", *ROOT.glob("examples/**/*.css"), *ROOT.glob("templates/**/*.css")}
)
_THEME_FILES = [p for p in _THEME_FILES if p.is_file()]


_RULE = re.compile(r"([^{}]+)\{([^{}]*)\}")  # innermost blocks, so @media nesting is seen


def _forced_breaks(css: str) -> list[str]:
    offenders = []
    for match in _RULE.finditer(_strip_comments(css)):
        decls = {}
        for decl in match.group(2).split(";"):
            prop, _, value = decl.partition(":")
            decls[prop.strip().lower()] = value.replace("!important", "").strip().lower()
        for selector in match.group(1).split(","):
            selector = selector.strip()
            if _ALLOWED.search(selector):
                continue
            for prop in _BREAK_PROPS:
                if decls.get(prop) in _FORCED:
                    offenders.append(f"{selector} {{ {prop}: {decls[prop]} }}")
    return offenders


@pytest.mark.parametrize(
    "name, css",
    [
        ("generate_default_theme", generate_default_theme()),
        ("generate_base_theme", generate_base_theme(**_BASE_ARGS)),
        ("_BASE_FIXES_CSS", _BASE_FIXES_CSS),
    ],
)
def test_generated_css_forces_no_breaks(name, css):
    assert _forced_breaks(css) == [], f"{name} forces page breaks"


@pytest.mark.parametrize("path", _THEME_FILES, ids=lambda p: str(p.relative_to(ROOT)))
def test_shipped_theme_forces_no_breaks(path):
    assert _forced_breaks(path.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize("path", _THEME_FILES, ids=lambda p: str(p.relative_to(ROOT)))
def test_word_reads_no_heading_breaks_from_shipped_theme(path):
    theme = parse_css_for_word(path)
    assert not [k for k in theme if k.startswith("page_break_before_")]


def test_detector_catches_a_heading_break():
    """The guard itself must flag the rule it exists to keep out."""
    assert _forced_breaks(".report-body h1 { page-break-before: always; }")
    assert _forced_breaks("h2 { break-before: page }")
    assert not _forced_breaks(".cover { page-break-after: always; }")
    assert not _forced_breaks("h1 + * { break-before: avoid; }")
    assert _forced_breaks("@media print { h1 { page-break-before: always } }")
    assert _forced_breaks("h1, .cover { break-before: page }") == ["h1 { break-before: page }"]
