"""
Detect Markdown passages repeated across documents and move them to templates.

:func:`find_shared_sections` scans a folder for text that appears in several
documents and reports each *match* (a :class:`Group`):

- whole blocks (paragraphs, lists, tables, fenced code ...), compared as
  normalised Markdown tokens, so ``-``/``*``/``+`` bullets, ``**``/``__``,
  curly/straight quotes and soft line wraps do not hide a match;
- runs of blocks that are shared apart from one inserted paragraph (applied as
  two fragments, the inserted paragraph left in place);
- list items, table rows, and sentences at the start or end of a paragraph;
- near-duplicates that differ in a few words (a score below 1, see
  ``similarity``);
- text that duplicates a fragment already in a ``templates/`` folder.

:func:`apply_groups` writes each match to a ``templates/`` fragment and replaces
every copy with an ``{% include %}``, then renders the affected documents to HTML
to prove the output did not change, rolling back if it did. A match whose copies
would render differently is reported (``applicable`` is ``False``) and never
applied.

:func:`apply_refactor` does the same and records the change in the per-user
state database; :func:`undo_refactor` reverses it. :func:`inline_include` is the
reverse refactor for one document: it replaces an include with the template's
text.
"""

from __future__ import annotations

from ._apply import Plan, apply_groups, include_tag, plan, rendered_html
from ._detect import Group, Occurrence, Part, Variable, find_shared_sections
from ._hint import TemplateHint, similar_templates
from ._history import (
    Applied,
    UndoConflict,
    apply_refactor,
    includes_in,
    inline_include,
    refactor_history,
    undo_refactor,
)
from ._text import discover as _discover

__all__ = [
    "Applied",
    "Group",
    "Plan",
    "UndoConflict",
    "Occurrence",
    "Part",
    "TemplateHint",
    "Variable",
    "_discover",
    "apply_groups",
    "apply_refactor",
    "find_shared_sections",
    "include_tag",
    "includes_in",
    "inline_include",
    "plan",
    "refactor_history",
    "similar_templates",
    "rendered_html",
    "undo_refactor",
]
