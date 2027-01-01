"""Lint hint: paragraphs that (nearly) repeat a template the document could include."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ._similar import ratio
from ._text import Doc, Unit, read_doc

#: Block kinds compared; headings, code, tables and Jinja are left to ``md-doc refactor``.
_KINDS = {"paragraph", "list", "quote"}


@dataclass
class TemplateHint:
    line: int  # 1-based line of the paragraph in the document
    score: float
    template: Path


def _reachable_templates(doc_path: Path, repo_root: Path) -> list[Path]:
    from ..renderer import _build_search_dirs

    files: list[Path] = []
    for directory in _build_search_dirs(doc_path, repo_root):
        folder = Path(directory)
        if folder.name != "templates" or not folder.is_dir():
            continue
        for file in sorted(folder.rglob("*.md")):
            rel = file.relative_to(folder)
            if not any(part.startswith((".", "_")) for part in rel.parts):
                files.append(file)
    return files


def _candidates(doc: Doc, min_chars: int) -> list[Unit]:
    return [
        b
        for b in doc.blocks
        if b.kind in _KINDS and b.chars >= min_chars and "{%" not in b.raw and "{{" not in b.raw
    ]


def similar_templates(
    doc_path: Path,
    repo_root: Path,
    *,
    similarity: float = 0.9,
    min_chars: int = 80,
) -> list[TemplateHint]:
    """Paragraphs of ``doc_path`` at least ``similarity`` alike a paragraph of a template
    the document can include (one from a ``templates/`` folder on its include path).
    Each paragraph is reported once, against its closest template paragraph."""
    doc_path = Path(doc_path).resolve()
    if doc_path.parent.name == "templates":
        return []
    doc = read_doc(doc_path)
    blocks = _candidates(doc, min_chars)
    if not blocks:
        return []
    best: dict[int, TemplateHint] = {}
    for file in _reachable_templates(doc_path, repo_root):
        if file.resolve() == doc_path:
            continue
        try:
            template = read_doc(file)
        except (OSError, UnicodeDecodeError):
            continue
        for tpl in template.blocks:
            if tpl.kind not in _KINDS or tpl.chars < min_chars:
                continue
            tpl_canon = [t.canon for t in tpl.tokens]
            for block in blocks:
                if block.kind != tpl.kind:
                    continue
                score = ratio([t.canon for t in block.tokens], tpl_canon)
                held = best.get(block.start)
                if score >= similarity and (held is None or score > held.score):
                    lead = len(block.raw) - len(block.raw.lstrip())
                    line = doc.line_of(block.start + lead) + 1
                    best[block.start] = TemplateHint(line, score, file)
    return sorted(best.values(), key=lambda h: h.line)
