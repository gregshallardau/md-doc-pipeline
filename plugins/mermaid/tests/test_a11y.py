"""Text alternatives for Mermaid diagrams (md-doc #98)."""

from __future__ import annotations

import pytest

from md_doc.api import RenderContext
from md_doc_mermaid.a11y import describe
from md_doc_mermaid.fence import render_fence


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        (
            'pie title Sales by region\n "A": 1\n "B": 2\n "C": 3\n "D": 4',
            "Pie chart: Sales by region, 4 slices",
        ),
        ("flowchart LR\n A-->B\n B-->C", "Flowchart: 3 steps"),
        (
            "---\ntitle: Login\n---\nsequenceDiagram\n A->>B: hi\n B->>A: ok",
            "Sequence diagram: Login, 2 participants, 2 messages",
        ),
        (
            "gantt\n title Plan\n section S\n T1 :a1, 2024-01-01, 3d\n T2 :after a1, 2d",
            "Gantt chart: Plan, 2 tasks",
        ),
        ("erDiagram\n CUSTOMER ||--o{ ORDER : places", "Entity-relationship diagram: 2 entities"),
        (
            'xychart-beta\n title "Rev"\n x-axis [a, b, c]\n bar [1, 2, 3]',
            "Bar chart: Rev, 3 categories",
        ),
        ("mindmap\n root((R))\n  A", "Mind map: 2 nodes"),
        ("classDiagram\n A <|-- B", "Class diagram"),
    ],
)
def test_generated_description(source: str, expected: str) -> None:
    assert describe(source) == (expected, None)


def test_acc_title_and_descr_win() -> None:
    single = "flowchart LR\n accTitle: Order flow\n accDescr: Cart to delivery\n A-->B"
    assert describe(single) == ("Order flow", "Cart to delivery")
    block = 'pie title P\n accDescr {\n  Two slices,\n  north first\n }\n "N": 1\n "S": 2'
    assert describe(block) == ("Pie chart: P, 2 slices", "Two slices, north first")


def test_every_figure_of_a_fence_carries_the_text() -> None:
    figures = render_fence('pie title P\n "N": 1\n "S": 2', RenderContext(fmt="pdf", theme=None))
    assert figures and all(f.alt == "Pie chart: P, 2 slices" for f in figures)
