"""Keep a bullet list and a numbered list apart when one directly follows the other.

Python-Markdown appends any list item to the list just before it, whatever its marker,
so a numbered list straight after a bullet list (or the reverse) became more items of
the first list. :class:`SeparateListsExtension` swaps in list processors that start a
new list when the marker type changes at the same indentation, with or without a blank
line in between. Everything else (loose lists, nesting, the ignored start number of a
``3.`` list) behaves as before.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as etree

from markdown import Markdown
from markdown.blockparser import BlockParser
from markdown.blockprocessors import OListProcessor, UListProcessor
from markdown.extensions import Extension


class _SeparateMixin:
    """Split a block where the item marker type changes; join only lists of one type."""

    TAG: str
    tab_length: int

    def _other_re(self) -> re.Pattern[str]:
        marker = r"[*+-]" if self.TAG == "ol" else r"\d+\."
        return re.compile(r"^[ ]{0,%d}%s[ ]+" % (self.tab_length - 1, marker))

    def _split(self, blocks: list[str]) -> None:
        """Move the lines from the first other-type item on into a block of their own."""
        lines = blocks[0].split("\n")
        other = self._other_re()
        for index, line in enumerate(lines[1:], start=1):
            if other.match(line):
                blocks[0] = "\n".join(lines[:index])
                blocks.insert(1, "\n".join(lines[index:]))
                return


class _OListProcessor(_SeparateMixin, OListProcessor):
    SIBLING_TAGS = ["ol"]

    def run(self, parent: etree.Element, blocks: list[str]) -> None:
        self._split(blocks)
        super().run(parent, blocks)


class _UListProcessor(_SeparateMixin, UListProcessor):
    SIBLING_TAGS = ["ul"]

    def run(self, parent: etree.Element, blocks: list[str]) -> None:
        self._split(blocks)
        super().run(parent, blocks)


class SeparateListsExtension(Extension):
    """Start a new list when the marker type changes (``-`` ↔ ``1.``)."""

    def extendMarkdown(self, md: Markdown) -> None:  # noqa: N802 - Markdown API name
        parser: BlockParser = md.parser
        parser.blockprocessors.register(_OListProcessor(parser), "olist", 40)
        parser.blockprocessors.register(_UListProcessor(parser), "ulist", 30)


def makeExtension(**kwargs: object) -> SeparateListsExtension:  # noqa: N802 - Markdown API
    return SeparateListsExtension(**kwargs)
