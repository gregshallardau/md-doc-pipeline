"""Smoke + regression tests for the pure-Python Mermaid renderer."""

from __future__ import annotations

import re

import pytest

from md_doc import mermaid as m

_SAMPLES = {
    "flowchart": "flowchart LR\n  A --> B\n  B --> C",
    "pie": 'pie\n"A" : 30\n"B" : 70',
    "donut": 'donut\n"A" : 30\n"B" : 70',
    "bar": 'bar\n"Jan" : 10\n"Feb" : 20',
    "gauge": "gauge\n  value: 42\n  min: 0\n  max: 100",
    "sequence": "sequenceDiagram\n  Alice->>Bob: Hi\n  Bob-->>Alice: Hello",
    "timeline": "timeline\n  2021 : Founded\n  2022 : Launched",
    "gantt": "gantt\n  section S\n  Task A : a1, 2024-01-01, 3d",
    "mindmap": "mindmap\n  root\n    branch1\n    branch2",
    "er": "erDiagram\n  CUSTOMER ||--o{ ORDER : places",
    "state": "stateDiagram-v2\n  [*] --> Idle\n  Idle --> Running\n  Running --> [*]",
}


@pytest.mark.parametrize("name,source", list(_SAMPLES.items()))
def test_render_to_svg_smoke(name, source):
    svg = m.render_to_svg(source)  # some types wrap the <svg> in a sizing <div>
    assert "<svg" in svg and "</svg>" in svg
    assert len(svg) > 100  # produced real content, not an empty shell


def test_detect_diagram_type():
    assert m._detect_diagram_type('pie\n"x": 1') == "pie"
    assert m._detect_diagram_type("erDiagram\n A ||--|| B : x") == "er"
    assert m._detect_diagram_type("flowchart TD\n A-->B") == "flowchart"


# ── regression tests for the code-review fixes ──────────────────────────────


def test_er_attributes_are_parsed():
    erd = m.parse_er(
        "erDiagram\n"
        "  CUSTOMER {\n    string name\n    int age\n  }\n"
        "  CUSTOMER ||--o{ ORDER : places\n"
    )
    assert erd.entities["CUSTOMER"].attributes == ["string name", "int age"]


def test_full_circle_pie_renders_a_circle():
    svg = m.render_pie_svg(m.parse_pie('pie\n"Done" : 100'))
    assert "<circle" in svg


def test_full_circle_donut_punches_hole():
    svg = m.render_donut_svg(m.parse_pie('pie\n"Done" : 100'))
    assert svg.count("<circle") >= 2


def test_flowchart_unquoted_labels_register_nodes():
    # Unquoted labels (A[Plan]) are the common Mermaid form and must register
    # nodes with the right shape, not fall through to raw tokens (which crashed
    # layout with a KeyError).
    fc = m.parse("flowchart LR\n  A[Plan] --> B[Build]\n  B --> C[Ship]")
    assert set(fc.nodes) == {"A", "B", "C"}
    assert {(e.src, e.dst) for e in fc.edges} == {("A", "B"), ("B", "C")}
    assert m.render_to_svg("flowchart LR\n  A[Plan] --> B[Build]\n  B --> C[Ship]")


def test_flowchart_all_unquoted_shapes():
    src = (
        "flowchart TD\n R[rect]\n D{diamond}\n S([stadium])\n Rn(rounded)\n"
        " Ci((circle))\n Cy[(cyl)]\n Hx{{hex}}\n Sr[[sub]]\n R-->D"
    )
    fc = m.parse(src)
    shapes = {fc.nodes[n].shape for n in fc.nodes}
    assert shapes == {
        "rect",
        "diamond",
        "stadium",
        "rounded",
        "circle",
        "cylinder",
        "hexagon",
        "subroutine",
    }


def test_subgraph_edge_members_assigned():
    fc = m.parse("flowchart LR\n  subgraph G1\n    A --> B\n  end")
    assert set(fc.subgraphs[0].node_ids) == {"A", "B"}


# Subgraph membership follows Mermaid's flowDb.addSubGraph / makeUniq: when a block's
# ``end`` is reached, every node its statements mention joins it, wherever the node first
# appeared, unless a group that closed earlier already owns the node.
_REVIEW = (
    "flowchart LR\n A[Draft] --> B{Approved?}\n B -->|yes| C([Publish])\n"
    " B -.->|no| D[(Archive)]\n subgraph Review\n B\n end"
)


def test_node_mentioned_before_its_subgraph_joins_it():
    fc = m.parse(_REVIEW)
    assert fc.subgraphs[0].node_ids == ["B"]


def test_edge_inside_subgraph_pulls_in_both_ends():
    fc = m.parse("flowchart LR\n A --> B\n B --> C\n subgraph G\n B --> C\n end")
    assert fc.subgraphs[0].node_ids == ["B", "C"]
    assert [(e.src, e.dst) for e in fc.edges] == [("A", "B"), ("B", "C"), ("B", "C")]


def test_node_in_two_subgraphs_stays_in_the_first_to_close():
    # Mermaid drops a node from a later group when an earlier-closed one already lists it
    fc = m.parse("flowchart LR\n A --> B\n subgraph One\n A\n end\n subgraph Two\n A\n B\n end")
    by_id = {sg.id: sg.node_ids for sg in fc.subgraphs}
    assert by_id == {"One": ["A"], "Two": ["B"]}


def test_nested_subgraph_keeps_a_node_the_outer_block_also_lists():
    fc = m.parse(
        "flowchart TB\n X --> Y\n subgraph Outer\n X\n subgraph Inner\n X\n Y\n end\n Z\n end"
    )
    by_id = {sg.id: sg for sg in fc.subgraphs}
    assert by_id["Inner"].node_ids == ["X", "Y"]
    assert by_id["Outer"].node_ids == ["Z"]
    assert by_id["Outer"].children == ["Inner"]
    m.layout(fc)
    outer, inner = by_id["Outer"], by_id["Inner"]
    assert outer.x <= inner.x and inner.x + inner.w <= outer.x + outer.w
    assert outer.y <= inner.y and inner.y + inner.h <= outer.y + outer.h


def test_genuinely_empty_subgraph_still_gets_a_frame():
    fc = m.parse("flowchart LR\n A --> B\n subgraph Empty\n end")
    m.layout(fc)
    sg = fc.subgraphs[0]
    assert sg.node_ids == [] and sg.w > 0 and sg.h > 0
    for n in fc.nodes.values():  # drawn beside the nodes, not over them
        assert sg.x + sg.w <= n.x or n.x + n.w <= sg.x or sg.y + sg.h <= n.y or n.y + n.h <= sg.y


def test_subgraph_frame_encloses_a_node_mentioned_earlier_in_the_svg():
    svg = m.render_svg(m.parse(_REVIEW))
    frames = re.findall(
        r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)" rx="8"[^>]*/>\s*'
        r"<text[^>]*>Review</text>",
        svg,
    )
    assert len(frames) == 1  # one frame, and it is the one titled Review
    fx, fy, fw, fh = map(float, frames[0])
    diamond = re.search(r'<polygon points="([^"]+)"[^>]*/>\s*<text[^>]*>Approved\?</text>', svg)
    assert diamond
    pts = [tuple(map(float, p.split(","))) for p in diamond.group(1).split()]
    for x, y in pts:
        assert fx < x < fx + fw and fy < y < fy + fh
    # the branches leaving the decision start on its outline, not in mid-air
    cx = sum(x for x, _ in pts) / 4
    cy = sum(y for _, y in pts) / 4
    hw = max(x for x, _ in pts) - cx
    hh = max(y for _, y in pts) - cy
    starts = [
        (float(a), float(b))
        for a, b in re.findall(r'<path d="M ([\d.]+),([\d.]+) ', svg)
        if float(a) > cx
    ]
    assert len(starts) == 2
    for x, y in starts:
        assert abs(abs(x - cx) / hw + abs(y - cy) / hh - 1) < 0.02


def test_escape_helper():
    assert m._escape("a < b & c > d") == "a &lt; b &amp; c &gt; d"


def test_labels_are_xml_escaped_in_output():
    # A slice label with special chars must be escaped in the rendered SVG.
    svg = m.render_pie_svg(m.parse_pie('pie\n"A & B" : 100'))
    assert "A &amp; B" in svg
    assert "A & B" not in svg


def test_sequence_arrows_do_not_become_participant_names():
    diagram = m.parse_sequence("sequenceDiagram\nAlice->>Bob: Request\nBob-->>Alice: Reply")
    assert diagram.participants == ["Alice", "Bob"]
    assert [(message.src, message.dst, message.arrow) for message in diagram.messages] == [
        ("Alice", "Bob", "->>"),
        ("Bob", "Alice", "-->>"),
    ]


def test_gauge_wrapper_rasterizes_for_word():
    pytest.importorskip("cairosvg")
    from md_doc.builders._assets import _svg_to_png

    result = _svg_to_png(m.render_to_svg("gauge\nvalue 42\nmax 100"))
    assert result is not None and result[0].startswith(b"\x89PNG")


def test_office_diagram_uses_natural_size_like_pdf():
    from md_doc.builders._assets import _render_mermaid_to_images

    for src in ("flowchart LR\n A --&gt; B", "gauge\n value 42"):
        html, images = _render_mermaid_to_images(
            f'<pre><code class="language-mermaid">{src}</code></pre>', None
        )
        natural = m.svg_natural_width(m.render_to_svg(src.replace("&gt;", ">")))
        assert images and f'width="{int(natural)}"' in html


def test_pdf_wrapper_keeps_natural_size_and_shrinks_to_fit():
    html = m.process_html(
        '<pre><code class="language-mermaid">flowchart LR\n A --&gt; B</code></pre>'
    )
    natural = m.svg_natural_width(html)
    assert f"width:{natural:.0f}px;max-width:100%" in html


def test_diagram_text_uses_one_type_scale():
    sizes = set()
    for src in (
        "flowchart TD\n A[One] --> B[Two]",
        "sequenceDiagram\n A->>B: hi",
        'pie\n "A" : 1\n "B" : 2',
    ):
        sizes |= set(re.findall(r'font-size="([\d.]+)"', m.render_to_svg(src)))
    assert sizes <= {"9.5", "10", "10.5", "11", "11.5", "12", "13", "13.5", "22", "30"}


def _overlaps(fc: m.Flowchart) -> list[tuple[str, str]]:
    nodes = list(fc.nodes.values())
    return [
        (a.id, b.id)
        for i, a in enumerate(nodes)
        for b in nodes[i + 1 :]
        if a.x < b.x + b.w and b.x < a.x + a.w and a.y < b.y + b.h and b.y < a.y + a.h
    ]


def test_td_flowchart_siblings_do_not_overlap():
    fc = m.parse("flowchart TD\n A --> B\n B -->|Yes| C\n B -->|No| D\n C --> E\n D --> E")
    m.layout(fc)
    assert _overlaps(fc) == []
    assert fc.nodes["C"].x != fc.nodes["D"].x
    # the shared child sits between its parents, and the root is centred over B
    c, d, e = fc.nodes["C"], fc.nodes["D"], fc.nodes["E"]
    assert c.x < e.x + e.w / 2 < d.x + d.w
    assert fc.nodes["A"].x + fc.nodes["A"].w / 2 == fc.nodes["B"].x + fc.nodes["B"].w / 2


def test_cycle_does_not_push_node_past_descendant():
    fc = m.parse("flowchart LR\n A --> B\n B --> C\n C --> B")
    levels = m._compute_levels(fc)
    assert levels["A"] < levels["B"] < levels["C"]


def test_gantt_bars_follow_dates_and_dependencies():
    gc = m.parse_gantt(
        "gantt\n section S\n A : a1, 2026-01-01, 10d\n B : after a1, 20d\n C : 2026-01-31, 10d"
    )
    _, spans = m._resolve_gantt(gc)
    assert spans == [(0.0, 10.0), (10.0, 30.0), (30.0, 40.0)]
    svg = m.render_gantt_svg(gc)
    bars = [
        (float(x), float(w))
        for x, w in re.findall(r'<rect x="([\d.]+)" y="[\d.]+" width="([\d.]+)" height="12"', svg)
    ]
    assert len(bars) == 3
    (ax, aw), (bx, bw), (cx, _cw) = bars
    assert bw == pytest.approx(2 * aw, rel=0.02)  # 20d is twice 10d
    assert bx == pytest.approx(ax + aw, abs=0.2)  # B starts when A ends
    assert cx == pytest.approx(bx + bw, abs=0.2)
    assert ">5 Jan<" in svg and ">12 Jan<" in svg  # weekly ticks fall on Mondays


def test_gantt_status_tags_are_not_task_ids():
    gc = m.parse_gantt("gantt\n Build : done, b1, 2026-01-01, 5d")
    assert gc.tasks[0].task_id == "b1" and gc.tasks[0].duration == "5d"


def test_state_diagram_markers_and_reciprocal_edges_do_not_collide():
    sd = m.parse_state(
        "stateDiagram-v2\n [*] --> Idle\n Idle --> Run : go\n Run --> Idle : stop\n Run --> [*]"
    )
    svg = m.render_state_svg(sd)
    drawn = svg.split("</defs>")[1]
    assert drawn.count("<circle") == 4  # filled start dot + end marker (3 circles)
    paths = [line for line in svg.splitlines() if line.startswith("<path") and "arr" in line]
    assert len(paths) == len(set(paths)) == 4  # go/stop edges take separate lanes


@pytest.mark.parametrize("direction", ["TD", "LR"])
def test_long_and_back_edges_route_around_nodes(direction):
    fc = m.parse(
        f"flowchart {direction}\n A --> B\n B --> C\n C --> D\n A --> D\n"
        " B --> E\n E --> D\n C --> B"
    )
    m.layout(fc)
    assert _overlaps(fc) == []
    assert fc.waypoints, "multi-level edges should reserve lanes"
    for pts in fc.waypoints.values():
        for px, py in pts:
            for n in fc.nodes.values():
                inside = n.x <= px <= n.x + n.w and n.y <= py <= n.y + n.h
                assert not inside, f"lane point ({px}, {py}) crosses node {n.id}"
    assert not any(n.shape == "dummy" for n in fc.nodes.values())
    svg = m.render_svg(fc)
    assert "__lane" not in svg


def test_lr_branches_are_ordered_without_overlap():
    fc = m.parse(
        "flowchart LR\n A --> B\n A --> C\n B --> D\n C --> D\n B --> E\n D --> F\n E --> F\n A --> F"
    )
    m.layout(fc)
    assert _overlaps(fc) == []


_DENSE = """flowchart TD
    A[Request] --> B{Auth?}
    B -->|ok| C[Load profile]
    B -->|fail| D[Reject]
    C --> E[Fetch orders]
    C --> F[Fetch prefs]
    C --> G[Fetch billing]
    E --> H[Merge]
    F --> H
    G --> H
    E --> I[Recommend]
    F --> I
    H --> J{Valid?}
    I --> J
    J -->|yes| K[Render]
    J -->|no| L[Fallback]
    L --> K
    K --> M[Respond]
    D --> M
    A --> M
    G --> K
    L --> C
"""


def test_dense_chart_ordering_reduces_crossings():
    fc = m.parse(_DENSE)
    m.layout(fc)
    assert fc.crossings <= 3
    assert fc.crossings < fc.crossings_unordered
    assert _overlaps(fc) == []


def test_edges_leaving_one_node_use_separate_ports():
    svg = m.render_to_svg(
        "%%{ mddoc: { bundle_edges: false } }%%\nflowchart TD\n A --> B\n A --> C\n A --> D\n A --> E"
    )
    starts = {
        line.split('d="M ')[1].split(" L")[0]
        for line in svg.splitlines()
        if line.startswith("<path") and "arr" in line
    }
    assert len(starts) == 4  # each edge leaves from its own point on the node


def test_branch_turns_are_staggered():
    svg = m.render_to_svg(
        "%%{ mddoc: { bundle_edges: false } }%%\nflowchart TD\n A --> B\n A --> C\n A --> D\n A --> E"
    )
    turns = {
        line.split(" L ")[1].split(",")[1]
        for line in svg.splitlines()
        if line.startswith("<path") and "arr" in line
    }
    assert len(turns) >= 3  # horizontal runs sit at different heights, not one trunk


def _edges(src):
    return [(e.src, e.dst, e.label, e.style, e.head, e.tail) for e in m.parse(src).edges]


def test_text_labelled_edges_keep_their_nodes():
    assert _edges(
        "flowchart TD\n A -- some text --> B\n B -. dotted label .-> C\n C == thick ==> D"
    ) == [
        ("A", "B", "some text", "solid", "arrow", "none"),
        ("B", "C", "dotted label", "dotted", "arrow", "none"),
        ("C", "D", "thick", "thick", "arrow", "none"),
    ]


def test_circle_cross_and_bidirectional_edges():
    assert _edges("flowchart TD\n A --o B\n B --x C\n C <--> D\n D o--o E\n E --- F") == [
        ("A", "B", "", "solid", "circle", "none"),
        ("B", "C", "", "solid", "cross", "none"),
        ("C", "D", "", "solid", "arrow", "arrow"),
        ("D", "E", "", "solid", "circle", "circle"),
        ("E", "F", "", "solid", "none", "none"),
    ]


def test_operators_inside_labels_and_names_are_not_edges():
    edges = _edges('flowchart TD\n A["a --> b"] --> B\n C-->|yes (really)|D\n Box-->I')
    assert [(e[0], e[1], e[2]) for e in edges] == [
        ("A", "B", ""),
        ("C", "D", "yes (really)"),
        ("Box", "I", ""),
    ]


def test_ampersand_fans_out_and_in():
    assert [(e[0], e[1]) for e in _edges("flowchart TD\n A --> B & C\n B & C --> D")] == [
        ("A", "B"),
        ("A", "C"),
        ("B", "D"),
        ("C", "D"),
    ]


def test_classdef_style_and_linkstyle_are_applied():
    fc = m.parse(
        "flowchart TD\n A[Ok]:::good --> B[Bad]:::bad\n"
        " classDef good fill:#d4edda,stroke:#28a745\n classDef bad fill:#f8d7da\n"
        " style A stroke-width:4px\n linkStyle 0 stroke:#dc3545"
    )
    assert fc.nodes["A"].css == {"fill": "#d4edda", "stroke": "#28a745", "stroke-width": "4px"}
    assert fc.nodes["B"].css == {"fill": "#f8d7da"}
    assert fc.edges[0].css == {"stroke": "#dc3545"}
    svg = m.render_svg(fc)
    assert 'fill="#d4edda"' in svg and 'stroke="#dc3545"' in svg
    assert 'id="arr-dc3545"' in svg  # arrowhead matches the edge colour


def test_subgraph_heading_forms_and_nesting():
    fc = m.parse(
        'flowchart LR\n subgraph one [First]\n A --> B\n subgraph inner["In ner"]\n X\n end\n end\n'
        ' subgraph "Quoted Title"\n C --> D\n end\n B --> C'
    )
    by_id = {sg.id: sg for sg in fc.subgraphs}
    assert by_id["one"].label == "First" and by_id["one"].children == ["inner"]
    assert by_id["inner"].node_ids == ["X"]
    assert by_id["Quoted_Title"].label == "Quoted Title"
    m.layout(fc)
    outer, inner = by_id["one"], by_id["inner"]
    assert outer.x <= inner.x and outer.x + outer.w >= inner.x + inner.w  # frame wraps child


def test_extra_shapes_parse_and_render():
    fc = m.parse("flowchart TD\n A>Flag] --> B[/Para/]\n B --> C[\\Alt\\]\n C --> D[/Trap\\]")
    assert [fc.nodes[n].shape for n in "ABCD"] == [
        "flag",
        "parallelogram",
        "parallelogram_alt",
        "trapezoid",
    ]
    assert m.render_svg(fc).count("<polygon") >= 4


def test_front_matter_and_init_directives_are_ignored():
    for pre in ("---\ntitle: T\n---\n", "%%{init: {'theme':'forest'}}%%\n"):
        assert m._detect_diagram_type(pre + "sequenceDiagram\n A->>B: hi") == "sequence"
        assert "<svg" in m.render_to_svg(pre + "flowchart TD\n A --> B")


def test_unsupported_diagram_types_fail_cleanly(monkeypatch):
    kind = "futureChart"
    monkeypatch.setattr(m, "_UNSUPPORTED_TYPES", (kind,))
    with pytest.raises(m.UnsupportedDiagramError):
        m.render_to_svg(f"{kind}\n  anything")
    html = f'<pre><code class="language-mermaid">{kind}\n x</code></pre>'
    assert m.process_html(html) == html  # the PDF path keeps the code block


def test_edge_corners_are_rounded():
    svg = m.render_to_svg("flowchart TD\n A --> B\n A --> C")
    assert " Q " in svg


def test_sequence_aliases_actors_notes_blocks_and_activation():
    sd = m.parse_sequence(
        "sequenceDiagram\n autonumber\n actor C as Customer\n participant W as Web app\n"
        " C->>+W: Checkout\n alt ok\n W-->>C: Done\n else failed\n W--xC: Error\n end\n"
        " Note over C,W: idempotent\n W-)C: async\n W-->>-C: bye"
    )
    assert sd.participants == ["C", "W"]
    assert sd.labels == {"C": "Customer", "W": "Web app"} and sd.actors == {"C"}
    assert sd.autonumber
    kinds = [type(e).__name__ for e in sd.events]
    assert kinds.count("SeqBlock") == 3 and "SeqNote" in kinds
    assert [(x.arrow, x.activate) for x in sd.messages] == [
        ("->>", "+"),
        ("-->>", ""),
        ("--x", ""),
        ("-)", ""),
        ("-->>", "-"),
    ]
    svg = m.render_sequence_svg(sd)
    assert "Customer" in svg and "Web app" in svg and ">alt<" in svg and "[failed]" in svg
    assert "idempotent" in svg and "url(#seq-cross)" in svg and "url(#seq-open)" in svg


def test_gauge_accepts_colon_syntax():
    gc = m.parse_gauge("gauge\n title CSAT\n value: 72\n min: 0\n max: 100")
    assert (gc.title, gc.value, gc.min_val, gc.max_val) == ("CSAT", 72, 0, 100)
    assert ">72<" in m.render_gauge_svg(gc)


def test_pie_title_and_show_data_on_header_line():
    pc = m.parse_pie('pie showData title Pets\n "Dogs" : 386\n "Cats" : 85')
    assert pc.title == "Pets" and pc.show_data
    svg = m.render_pie_svg(pc)
    assert ">Pets<" in svg and "386" in svg


def test_pie_uses_validated_palette_in_order_and_folds_tail():
    slices = "".join(f'\n "S{i}" : {20 - i}' for i in range(10))
    svg = m.render_pie_svg(m.parse_pie("pie" + slices))
    fills = re.findall(r'<path d="[^"]+" fill="(#[0-9a-f]{6})"', svg)
    assert fills[:7] == m._CATEGORICAL[:7] and fills[-1] == m._OTHER
    assert ">Other<" in svg


def test_bar_axis_uses_round_ticks():
    assert m._nice_ticks(0, 190) == [0, 50, 100, 150, 200]
    assert m._nice_ticks(0, 7.3) == [0, 2, 4, 6, 8]
    svg = m.render_bar_svg(m.parse_bar("xychart-beta\n x-axis [Q1, Q2]\n bar [120, 190]"))
    assert ">150<" in svg and ">152<" not in svg
    assert m._fmt_num(1250) == "1.3K" and m._fmt_num(2_500_000) == "2.5M"


def test_er_keys_and_cardinality():
    erd = m.parse_er(
        "erDiagram\n CUSTOMER ||--o{ ORDER : places\n ORDER }|..|| SHIP : uses\n"
        " ORDER {\n int id PK\n string customer_id FK\n }"
    )
    assert erd.entities["ORDER"].keys == ["PK", "FK"]
    a, b = erd.relations
    assert (a.card_a, a.card_b, a.style) == ("one", "zero_many", "solid")
    assert (b.card_a, b.card_b, b.style) == ("one_many", "one", "dotted")
    svg = m.render_er_svg(erd)
    assert "url(#er-zero_many)" in svg and "url(#er-one-s)" in svg and ">PK<" in svg


def test_timeline_sections_and_continuation_lines():
    tl = m.parse_timeline(
        "timeline\n section Early\n 2021 : Founded\n : Seed\n section Later\n 2023 : A"
    )
    assert [(e.period, e.events, e.section) for e in tl.entries] == [
        ("2021", ["Founded", "Seed"], "Early"),
        ("2023", ["A"], "Later"),
    ]


def test_mindmap_strips_shapes_and_balances_sides():
    root = m.parse_mindmap(
        "mindmap\n  root((Plan))\n    a[Alpha]\n    b(Beta)\n    c{{Gamma}}\n    d))Delta(("
    )
    assert root.label == "Plan"
    assert [c.label for c in root.children] == ["Alpha", "Beta", "Gamma", "Delta"]
    svg = m.render_mindmap_svg(root)
    xs = [float(x) for x in re.findall(r'<rect x="(-?[\d.]+)"', svg)]
    assert min(xs) < 0 < max(xs) or len(set(xs)) > 2  # branches on both sides of the root


def test_structural_diagrams_follow_the_brand_not_a_rainbow():
    theme = {"primary": "#7a1f5c", "accent": "#0f766e"}
    svg = m.render_to_svg("flowchart TD\n A([Start]) --> B[Step] --> C{Ok?}", theme)
    assert 'fill="#7a1f5c"' in svg  # terminal uses the brand primary
    assert not any(c in svg for c in m._CATEGORICAL)


def test_class_diagram_members_and_relations():
    cd = m.parse_class(
        "classDiagram\n class Animal {\n <<abstract>>\n +String name\n -int age\n"
        " +makeSound()* void\n +count()$ int\n }\n class Pond {\n +List~Duck~ ducks\n }\n"
        ' Animal <|-- Duck\n Fish --|> Animal\n Pond "1" *-- "many" Duck : contains\n'
        ' Duck ..> Fish : eats\n Swimmer <|.. Duck\n note for Pond "one pond"'
    )
    animal = cd.classes["Animal"]
    assert animal.annotation == "abstract"
    assert [
        (mb.visibility, mb.text, mb.method, mb.static, mb.abstract) for mb in animal.members
    ] == [
        ("+", "String name", False, False, False),
        ("-", "int age", False, False, False),
        ("+", "makeSound() void", True, False, True),
        ("+", "count() int", True, True, False),
    ]
    assert cd.classes["Pond"].members[0].text == "List<Duck> ducks"
    rels = [
        (r.a, r.b, r.end_a, r.end_b, r.dashed, r.label, r.card_a, r.card_b) for r in cd.relations
    ]
    assert ("Animal", "Duck", "inherit", "none", False, "", "", "") in rels
    assert ("Animal", "Fish", "inherit", "none", False, "", "", "") in rels  # parent laid out first
    assert ("Pond", "Duck", "composition", "none", False, "contains", "1", "many") in rels
    assert ("Duck", "Fish", "none", "arrow", True, "eats", "", "") in rels
    assert ("Swimmer", "Duck", "inherit", "none", True, "", "", "") in rels
    svg = m.render_class_svg(cd)
    for marker in ("cls-inherit-s", "cls-composition-s", "cls-arrow"):
        assert f"url(#{marker})" in svg
    assert "&#171;abstract&#187;" in svg or "«abstract»" in svg
    assert "one pond" in svg and ">many<" in svg
    animal_box = re.search(r">Animal<", svg)
    assert animal_box


def test_journey_scores_use_status_colours():
    jr = m.parse_journey(
        "journey\n title Day\n section Work\n Make tea: 5: Me\n Do work: 1: Me, Cat"
    )
    assert [(x.name, x.score, x.actors, x.section) for x in jr.tasks] == [
        ("Make tea", 5, ["Me"], "Work"),
        ("Do work", 1, ["Me", "Cat"], "Work"),
    ]
    svg = m.render_journey_svg(jr)
    assert m._SCORE_COLORS[5] in svg and m._SCORE_COLORS[1] in svg
    assert ">Cat<" in svg and ">Work<" in svg


def test_git_graph_branches_merges_and_cherry_picks():
    gg = m.parse_git(
        'gitGraph\n commit id: "a"\n branch dev\n checkout dev\n commit id: "b"\n'
        ' checkout main\n merge dev tag: "v1"\n cherry-pick id: "b"\n'
        " commit type: HIGHLIGHT"
    )
    assert gg.branches == ["main", "dev"]
    kinds = [(c.branch, c.kind) for c in gg.commits]
    assert kinds == [
        ("main", "normal"),
        ("dev", "normal"),
        ("main", "merge"),
        ("main", "cherry"),
        ("main", "highlight"),
    ]
    merge = gg.commits[2]
    assert merge.parents == ["a", "b"] and merge.tag == "v1"
    assert gg.cherry_sources[3] == "b"
    svg = m.render_git_svg(gg)
    assert ">main<" in svg and ">dev<" in svg and ">v1<" in svg


def test_wide_left_to_right_charts_fit_the_column():
    src = (
        "flowchart LR\n A([Customer submits an order]) --> B[Order form is validated]\n"
        " B --> C{Is the order valid?}\n C -->|yes| D[Pick and pack the items]\n"
        " D --> E[(Update inventory system)]\n E --> F([Delivered to the customer])"
    )
    fitted = m.svg_natural_width(m.render_to_svg(src, {"column_px": "628"}))
    assert fitted is not None and fitted <= 628
    off = m.render_to_svg(
        '%%{init: {"flowchart": {"autoFit": false}}}%%\n' + src, {"column_px": "628"}
    )
    assert (m.svg_natural_width(off) or 0) > 628  # authors can keep the original layout


def test_text_is_measured_with_the_real_font():
    m._ACTIVE_FONT.set("DejaVu Sans")
    path = m._font_file("DejaVu Sans", 400)
    if path is None:
        pytest.skip("fontconfig/DejaVu not available")
    real = m._text_w("Reject and notify customer")
    m._ACTIVE_FONT.set("Liberation Sans, Arial")
    narrower = m._text_w("Reject and notify customer")
    assert real > narrower  # DejaVu is wider; boxes are sized from the face actually used


def test_registered_fonts_are_used_for_measurement(tmp_path):
    ziamath = pytest.importorskip("ziamath")
    from pathlib import Path

    font = Path(ziamath.__file__).parent / "fonts" / "STIXTwoMath-Regular.ttf"
    if not font.is_file():
        pytest.skip("test font missing")
    m.register_fonts([("Diagram Test Face", font, "400")])
    assert m._font_file("Diagram Test Face, sans-serif", 400) == font


def test_dark_mode_from_init_and_from_a_dark_theme():
    dark = m.render_to_svg("%%{init: {'theme':'dark'}}%%\npie\n \"A\" : 1\n \"B\" : 2")
    assert 'data-surface="#0d1117"' in dark and m._CATEGORICAL_DARK[0] in dark
    theme = m.extract_theme_from_css("body { background: #111418; color: #e6e6e6; }")
    assert theme["mode"] == "dark" and theme["surface"] == "#111418"
    flow = m.render_to_svg("flowchart TD\n A[One] --> B[Two]", theme)
    assert 'data-surface="#111418"' in flow and "#e6e6e6" in flow
    light = m.render_to_svg('pie\n "A" : 1')
    assert "data-surface" not in light


def test_dark_diagrams_rasterise_on_their_surface():
    from md_doc.builders._assets import _svg_to_png

    png = _svg_to_png(m.render_to_svg("%%{init: {'theme':'dark'}}%%\nflowchart LR\n A --> B"))
    if png is None:
        pytest.skip("cairosvg not installed")
    from io import BytesIO

    from PIL import Image

    assert Image.open(BytesIO(png[0])).convert("RGB").getpixel((1, 1)) == (13, 17, 23)


def test_named_themes_and_theme_variables():
    forest = m.render_to_svg("%%{init: {'theme':'forest'}}%%\nflowchart TD\n A([Go]) --> B")
    assert 'fill="#2f6f3e"' in forest
    base = m.render_to_svg(
        '---\nconfig:\n  theme: base\n  themeVariables:\n    primaryColor: "#7a1f5c"\n---\n'
        "flowchart TD\n A([Go]) --> B"
    )
    assert 'fill="#7a1f5c"' in base


def test_front_matter_title_is_drawn():
    svg = m.render_to_svg("---\ntitle: Order flow\n---\nflowchart LR\n A --> B")
    assert ">Order flow<" in svg


def test_quadrant_points_classes_and_label_placement():
    qc = m.parse_quadrant(
        "quadrantChart\n title Reach\n x-axis Low --> High\n y-axis Bad --> Good\n"
        " quadrant-1 Expand\n A: [0.4, 0.34]\n B:::hot: [0.78, 0.34] radius: 8\n"
        " classDef hot color: #d03b3b"
    )
    assert (qc.x_low, qc.x_high, qc.y_low, qc.y_high) == ("Low", "High", "Bad", "Good")
    assert qc.quadrants[0] == "Expand"
    assert qc.points[1][3] == {"color": "#d03b3b", "radius": "8"}
    svg = m.render_quadrant_svg(qc)
    assert 'fill="#d03b3b"' in svg and ">Expand<" in svg


def test_sankey_layers_and_quoted_csv():
    sk = m.parse_sankey('sankey\nWind,Grid,10\nGrid,"Heating, homes",6\nGrid,Industry,4')
    assert sk.links == [
        ("Wind", "Grid", 10.0),
        ("Grid", "Heating, homes", 6.0),
        ("Grid", "Industry", 4.0),
    ]
    svg = m.render_sankey_svg(sk)
    assert ">Heating, homes<" in svg and svg.count('fill-opacity="0.32"') == 3


def test_radar_axes_curves_and_options():
    rd = m.parse_radar(
        'radar-beta\n axis a["A"], b["B"], c["C"]\n curve x["X"]{1, 2, 3}\n'
        " curve y{ c: 3, a: 1, b: 2 }\n max 5\n graticule polygon\n ticks 4"
    )
    assert rd.axes == [("a", "A"), ("b", "B"), ("c", "C")]
    assert rd.curves == [("X", [1.0, 2.0, 3.0]), ("y", [1.0, 2.0, 3.0])]
    assert (rd.max_val, rd.graticule, rd.ticks) == (5.0, "polygon", 4)
    assert m.render_radar_svg(rd).count("<polygon") >= 4 + 2


def test_treemap_areas_follow_values():
    root = m.parse_treemap('treemap-beta\n"G"\n    "A": 30\n    "B": 10\n"H"\n    "C": 60')
    assert [c.name for c in root.children] == ["G", "H"]
    rects = m._squarify([60, 30, 10], 0, 0, 100, 100)
    areas = [w * h for _, _, w, h in rects]
    assert areas == pytest.approx([6000, 3000, 1000], rel=1e-6)
    assert ">A<" in m.render_treemap_svg(root)


def test_packet_ranges_relative_bits_and_rows():
    pk = m.parse_packet('packet\n0-15: "Src"\n+16: "Dst"\n32: "FIN"\n+31: "Rest"')
    assert pk.fields == [(0, 15, "Src"), (16, 31, "Dst"), (32, 32, "FIN"), (33, 63, "Rest")]
    svg = m.render_packet_svg(pk)
    assert ">Src<" in svg and "rotate(-90)" in svg  # one-bit field labelled vertically


def test_block_grid_spans_arrows_and_groups():
    bd = m.parse_block(
        'block\n columns 3\n a["A"] arrow<["go"]>(right) b\n space:2 c\n'
        " block:grp:3\n  d e\n end\n grp --> c\n style a fill:#fde"
    )
    kinds = [(k.kind, k.id, k.span) for k in bd.root.children]
    assert kinds == [
        ("node", "a", 1),
        ("arrow", "arrow", 1),
        ("node", "b", 1),
        ("space", "", 2),
        ("node", "c", 1),
        ("group", "grp", 3),
    ]
    assert bd.edges == [("grp", "c", "", "arrow")]
    assert bd.root.children[0].css == {"fill": "#fde"}
    svg = m.render_block_svg(bd)
    assert ">go<" in svg and 'fill="#fde"' in svg


def test_kanban_columns_and_metadata():
    cols = m.parse_kanban(
        "kanban\n  Todo\n    t1[Write docs]@{ ticket: MC-1, assigned: 'knsv', priority: 'High' }\n"
        "  [Done]\n    t2[Ship]"
    )
    assert [c.title for c in cols] == ["Todo", "Done"]
    assert cols[0].items[0].meta == {"ticket": "MC-1", "assigned": "knsv", "priority": "High"}
    svg = m.render_kanban_svg(cols)
    assert ">MC-1<" in svg and m._PRIORITY_COLORS["high"] in svg


def test_architecture_grid_from_edge_sides():
    ad = m.parse_architecture(
        "architecture-beta\n group api(cloud)[API]\n service db(database)[Database] in api\n"
        " service server(server)[Server] in api\n service disk(disk)[Disk] in api\n"
        " junction j\n db:L -- R:server\n disk:T -- B:server\n server:T --> B:j"
    )
    grid = m._arch_grid(ad)
    assert grid["db"][0] == grid["server"][0] + 1 and grid["db"][1] == grid["server"][1]
    assert grid["disk"][1] == grid["server"][1] + 1
    assert grid["j"][1] == grid["server"][1] - 1
    svg = m.render_architecture_svg(ad)
    assert ">API<" in svg and "url(#arr)" in svg


def test_c4_elements_boundaries_and_relations():
    cd = m.parse_c4(
        'C4Container\n title Banking\n Person(c, Customer, "A customer")\n'
        ' Container_Boundary(b, "Internet Banking") {\n'
        '  Container(spa, "SPA", "JavaScript, Angular", "The app")\n'
        '  ContainerDb(db, "Database", "SQL")\n }\n'
        ' System_Ext(mail, "E-mail")\n Rel(c, spa, "Uses", "HTTPS")\n'
        ' Rel_Back(db, spa, "Reads")\n BiRel(spa, mail, "Sends")\n'
        ' UpdateLayoutConfig($c4ShapeInRow="3", $c4BoundaryInRow="1")'
    )
    spa = cd.elements["spa"]
    assert (spa.level, spa.techn, spa.descr) == ("container", "JavaScript, Angular", "The app")
    assert cd.elements["db"].shape == "db" and cd.elements["mail"].ext
    assert [b.label for b in cd.root.boundaries] == ["Internet Banking"]
    assert [(r.src, r.dst, r.bi) for r in cd.rels] == [
        ("c", "spa", False),
        ("spa", "db", False),
        ("spa", "mail", True),
    ]
    assert (cd.shape_in_row, cd.boundary_in_row) == (3, 1)
    svg = m.render_c4_svg(cd)
    assert "[Container: JavaScript, Angular]" in svg and ">Internet Banking<" in svg


def test_requirement_cards_and_both_relation_directions():
    rd = m.parse_requirement(
        "requirementDiagram\n requirement r1 {\n id: 1\n text: Must pay.\n risk: high\n"
        " verifymethod: test\n }\n element svc {\n type: service\n }\n"
        " svc - satisfies -> r1\n r1 <- traces - svc"
    )
    assert rd.nodes["r1"].fields[0] == ("id", "1")
    assert rd.relations == [("svc", "r1", "satisfies"), ("svc", "r1", "traces")]
    svg = m.render_requirement_svg(rd)
    assert "«satisfies»" in svg and ">High<" in svg and "«Element»" in svg


def test_zenuml_translates_to_a_sequence():
    sd, title = m.parse_zenuml(
        "zenuml\n title Orders\n @Actor Client\n Client->Svc.create(o) {\n"
        "  ok = Check.run(o)\n  if(ok) {\n   return id\n  } else {\n   @return\n"
        "   Svc->Client: no\n  }\n }\n par {\n  Svc->Mail: hi\n }"
    )
    assert title == "Orders" and sd.actors == {"Client"}
    msgs = [(x.src, x.dst, x.label, x.arrow) for x in sd.messages]
    assert msgs == [
        ("Client", "Svc", "create(o)", "->>"),
        ("Svc", "Check", "run(o)", "->>"),
        ("Check", "Svc", "ok", "-->>"),
        ("Svc", "Client", "id", "-->>"),
        ("Svc", "Client", "no", "-->>"),
        ("Svc", "Mail", "hi", "-)"),
    ]
    blocks = [(e.kind, e.label) for e in sd.events if isinstance(e, m.SeqBlock)]
    assert blocks == [("alt", "ok"), ("else", ""), ("end", ""), ("par", ""), ("end", "")]
    assert ">Orders<" in m.render_to_svg("zenuml\n title Orders\n A->B: hi")


@pytest.mark.parametrize(
    "source",
    [
        "quadrantChart\n A: [0.5, 0.5]",
        "sankey-beta\nA,B,1",
        "radar-beta\n axis a, b, c\n curve x{1,2,3}",
        'treemap-beta\n"A": 1',
        'packet-beta\n0-7: "A"',
        "block-beta\n a b",
        "kanban\n  Todo\n    [x]",
        "architecture-beta\n service a(server)[A]",
        "C4Context\n Person(a, A)",
        "requirementDiagram\n requirement r {\n id: 1\n }",
        "zenuml\n A->B: hi",
    ],
)
def test_every_new_type_renders(source):
    svg = m.render_to_svg(source)
    assert svg.startswith("<svg") and m.svg_natural_width(svg)


def test_fonts_registered_after_a_raster_still_apply():
    ziamath = pytest.importorskip("ziamath")
    from pathlib import Path

    from md_doc.builders._assets import _svg_to_png

    font = Path(ziamath.__file__).parent / "fonts" / "STIXTwoMath-Regular.ttf"
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="100%" viewBox="0 0 300 40">'
        '<text x="4" y="28" font-family="Late Face Test" font-size="22">Late</text></svg>'
    )
    before = _svg_to_png(svg)
    if before is None or not font.is_file():
        pytest.skip("cairosvg or test font missing")
    generation = m.font_generation()
    copy = Path(str(font))  # a path not yet registered under this family
    m._FC_ADDED.discard(copy)
    m.register_fonts([("Late Face Test", copy, "400")])
    assert m.font_generation() > generation


@pytest.mark.parametrize(
    "source, kind",
    [
        ("usecase-beta\nactor U\nU --> (Login)", "usecase"),
        ("swimlane-beta LR\nsubgraph A\n x\nend", "swimlanes"),
        ("agentflow-beta\na --> b", "agentflow"),
        ("treeView-beta\nsrc/\n  a.py", "treeview"),
        ("ishikawa-beta\nEffect\n  Cause", "ishikawa"),
        ("venn-beta\nset A", "venn"),
        ("cynefin-beta\ncomplex", "cynefin"),
        ("wardley-beta\ncomponent A [0.5, 0.5]", "wardley"),
        ('railroad-ebnf-beta\na = "x" ;', "railroad"),
        ('railroad-beta\na = terminal("x") ;', "railroad"),
        ("eventmodeling\ntf 01 ui CartUI", "eventmodeling"),
    ],
)
def test_newest_diagram_types_render(source, kind):
    assert m._detect_diagram_type(source) == kind
    svg = m.render_to_svg(source)
    assert svg.startswith("<svg") and "NaN" not in svg


def test_unknown_types_still_default_to_flowchart():
    assert m._detect_diagram_type("A --> B") == "flowchart"
    assert m._detect_diagram_type("stateDiagram-v2\n [*] --> A") == "state"


def test_pipe_label_after_cross_and_circle_ends():
    fc = m.parse("flowchart TD\n a --x|no| b\n c --o|maybe| d")
    assert [(e.src, e.dst, e.label, e.head) for e in fc.edges] == [
        ("a", "b", "no", "cross"),
        ("c", "d", "maybe", "circle"),
    ]


def test_flowchart_shape_metadata_and_subgraph_edges():
    fc = m.parse(
        'flowchart LR\n a@{ shape: doc, label: "Spec" }\n subgraph G\n  x --> y\n end\n a --> G\n G --> z'
    )
    assert fc.nodes["a"].shape == "document" and fc.nodes["a"].label == "Spec"
    assert ("a", "x") in [(e.src, e.dst) for e in fc.edges]
    assert ("y", "z") in [(e.src, e.dst) for e in fc.edges]
    assert "G" not in fc.nodes


def test_sibling_subgraph_frames_do_not_overlap():
    fc = m.parse_usecase(
        'usecase-beta\nactor C\nactor S\nsystemBoundary Store\n B("Browse")\n K("Checkout")\nend\n'
        'systemBoundary Ship\n T("Track")\nend\nC --> B\nC --> K\nC --> T\nS --> T\nK ..> : include B'
    )
    m.layout(fc)
    a, b = fc.subgraphs
    assert a.y + a.h <= b.y or b.y + b.h <= a.y or a.x + a.w <= b.x or b.x + b.w <= a.x


def test_usecase_actors_ellipses_and_include():
    fc = m.parse_usecase(
        'usecase-beta\nactor Customer\nsystemBoundary Shop\n  Pay("Pay")\nend\n'
        "Customer --> Pay\nPay ..> : include Login"
    )
    assert fc.nodes["Customer"].shape == "actor"
    assert fc.nodes["Pay"].shape == "ellipse"
    assert fc.subgraphs[0].node_ids == ["Pay"]
    inc = [e for e in fc.edges if e.label == "«include»"]
    assert inc and inc[0].style == "dotted"


def test_swimlanes_flip_downwards_when_too_wide():
    src = "swimlane-beta LR\n" + "\n".join(
        f"s{i}[Step number {i}] --> s{i + 1}[Step number {i + 1}]" for i in range(8)
    )
    fc = m.parse_swimlanes(src)
    m.render_swimlanes_svg(fc, {"column_px": "600"})
    assert fc.direction == "TD"


def test_agentflow_collapsed_flow_and_failure_edge():
    fc = m.parse_agentflow(
        'agentflow-beta LR\nflow f["Agent"]\n a --> b\nend\nf@{ view: collapsed }\nstart --> a\nb --x stop'
    )
    assert fc.nodes["f"].label == "Agent" and "a" not in fc.nodes
    assert any(e.head == "cross" and e.css.get("stroke") for e in fc.edges)


def test_treeview_box_drawing_and_descriptions():
    rows = m.parse_treeview(
        "treeView-beta\nsrc/\n├── a.py ## entry\n└── lib/\n    └── b.py :::highlight"
    )
    assert [(r.label, r.depth) for r in rows] == [
        ("src/", 0),
        ("a.py", 1),
        ("lib/", 1),
        ("b.py", 2),
    ]
    assert rows[1].desc == "entry" and rows[3].highlight and rows[2].is_dir


def test_ishikawa_effect_and_categories():
    effect, cats = m.parse_ishikawa(
        "ishikawa-beta\nSlow site\n  People\n    Training\n  Tools\n    Old CI"
    )
    assert effect == "Slow site" and [c.label for c in cats] == ["People", "Tools"]
    assert "Old CI" in m.render_ishikawa_svg(effect, cats)


def test_venn_sets_unions_text_and_style():
    data = m.parse_venn(
        'venn-beta\ntitle T\nset A["Alpha"]:20\n  text A1["React"]\nset B\nunion A,B["AB"]:3\nstyle A fill:#ff6b6b'
    )
    assert [s["label"] for s in data["sets"]] == ["Alpha", "B"]
    assert data["unions"][0]["ids"] == ["A", "B"] and data["unions"][0]["size"] == 3
    svg = m.render_venn_svg(data)
    assert "#ff6b6b" in svg and "React" in svg and svg.count("<circle") == 2


def test_cynefin_domains_items_and_transitions():
    data = m.parse_cynefin(
        'cynefin-beta\ncomplex\n  "Probe"\nclear\n  "Fix"\nconfusion\n  "Huh"\ncomplex --> clear : "Learned"\nclear --> clear'
    )
    assert data["items"]["complex"] == ["Probe"] and data["transitions"] == [
        ("complex", "clear", "Learned")
    ]
    svg = m.render_cynefin_svg(data)
    for word in ("Complex", "Complicated", "Chaotic", "Clear", "Confusion", "Learned"):
        assert word in svg


def test_wardley_components_links_and_evolution():
    data = m.parse_wardley(
        "wardley-beta\ntitle Map\nevolution A@0.3 -> B -> C\nanchor User [0.9, 0.9]\n"
        "component Real-time API [0.6, 0.5] label [-20, 5] (build) (inertia)\n"
        "User -> Real-time API\nUser +'feeds'> Real-time API\nevolve Real-time API 0.8\n"
        'note "Watch" [0.3, 0.3]\nannotation 1,[0.5, 0.5] "Key"\naccelerator "AI" [0.2, 0.2]'
    )
    comp = data["components"]["Real-time API"]
    assert comp["decorators"] == ["build", "inertia"] and comp["label"] == (-20.0, 5.0)
    assert data["stages"][0] == ("A", 0.3)
    assert data["links"][1]["label"] == "feeds" and data["links"][1]["flow"]
    svg = m.render_wardley_svg(data)
    assert "Watch" in svg and "Key" in svg and "AI" in svg


@pytest.mark.parametrize(
    "source",
    [
        'railroad-ebnf-beta\nn = [ "-" ] digit { digit } ;\ndigit = "0" | "1" ;',
        'railroad-abnf-beta\nn = [ "-" ] 1*DIGIT ; comment\nDIGIT = %x30-39 ;',
        'railroad-peg-beta\nN <- "-"? !"0" D+ ;\nD <- "0" / "1" ;',
        'railroad-beta\nn = sequence(optional(terminal("-")), oneOrMore(nonterminal("digit"))) ;',
    ],
)
def test_railroad_notations_parse_to_rules(source):
    data = m.parse_railroad(source)
    assert data["rules"][0][0] in ("n", "N")
    svg = m.render_railroad_svg(data)
    for name, _ in data["rules"]:
        assert f">{name}<" in svg


def test_railroad_long_rule_wraps_to_column():
    terms = " ".join(f'"token{i}"' for i in range(20))
    svg = m.render_railroad_svg(
        m.parse_railroad(f"railroad-ebnf-beta\nr = {terms} ;"), {"column_px": "500"}
    )
    assert float(re.search(r'viewBox="0 0 ([\d.]+)', svg).group(1)) <= 500


def test_eventmodeling_lanes_data_and_links():
    data = m.parse_eventmodeling(
        "eventmodeling\ntf 01 ui CartUI\ntf 02 cmd AddItem [[Add]]\ntf 03 evt ItemAdded { id: string }\n"
        "rf 04 evt Inventory.Changed\ntf 05 rmo Cart ->> 03\ndata Add {\n  sku: string\n}"
    )
    frames = data["frames"]
    assert [f["kind"] for f in frames] == ["ui", "cmd", "evt", "evt", "rmo"]
    assert frames[1]["data"] == ["sku: string"] and frames[2]["data"] == ["id: string"]
    assert frames[3]["reset"] and frames[3]["ns"] == "Inventory" and frames[4]["refs"] == ["03"]
    svg = m.render_eventmodeling_svg(data)
    assert "Inventory" in svg and "COMMAND" in svg


def test_c4_labelled_neighbours_get_room_and_relations_avoid_cards():
    cd = m.parse_c4(
        'C4Context\nSystem(a, "A")\nSystem(b, "B")\nSystem(c, "C")\n'
        'Rel(a, b, "A rather long relationship label")\nRel(a, c, "Skips")'
    )
    svg = m.render_c4_svg(cd)
    assert " Q " in svg  # a to c bends around b


# ---------------------------------------------------------------------------
# Subgraphs laid out as blocks: own direction, colours, frame edges, routing
# ---------------------------------------------------------------------------

_TWO_COLUMNS = """flowchart LR
  subgraph GOV["Government"]
    direction TB
    G1 --> G2 --> G3
  end
  subgraph IND["Industry"]
    direction TB
    I1 --> I2 --> I3
  end
  G2 -.->|regulates| I2
  style GOV fill:#dbeafe,stroke:#1d4ed8
  style IND fill:#ccfbf1,stroke:#0f766e
"""


def _path_points(d: str) -> list[tuple[float, float]]:
    nums = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?(?:e-?\d+)?", d)]
    return list(zip(nums[0::2], nums[1::2]))


def _overlap(a: m.Subgraph, b: m.Subgraph) -> bool:
    return a.x < b.x + b.w and b.x < a.x + a.w and a.y < b.y + b.h and b.y < a.y + a.h


def test_subgraph_direction_and_style_make_two_coloured_columns():
    fc = m.parse(_TWO_COLUMNS)
    gov, ind = fc.subgraphs
    assert gov.direction == ind.direction == "TB" and fc.direction == "LR"
    assert gov.css == {"fill": "#dbeafe", "stroke": "#1d4ed8"}
    svg = m.render_svg(fc)
    # Each column runs top to bottom, the columns sit side by side
    for ids in (["G1", "G2", "G3"], ["I1", "I2", "I3"]):
        col = [fc.nodes[n] for n in ids]
        assert len({round(n.x) for n in col}) == 1
        assert col[0].y < col[1].y < col[2].y
    assert gov.x + gov.w < ind.x and abs(gov.y - ind.y) < 1
    assert 'fill="#dbeafe" stroke="#1d4ed8"' in svg and 'fill="#ccfbf1" stroke="#0f766e"' in svg
    # One dotted link, straight across between the middle nodes
    dotted = re.findall(r'<path d="([^"]+)"[^>]*stroke-dasharray="5 3"', svg)
    assert len(dotted) == 1
    pts = _path_points(dotted[0])
    g2, i2 = fc.nodes["G2"], fc.nodes["I2"]
    assert len({round(y) for _, y in pts}) == 1
    assert abs(pts[0][0] - (g2.x + g2.w)) < 1 and abs(pts[-1][0] - i2.x) < 1


def test_subgraph_class_and_label_colour():
    fc = m.parse(
        "flowchart LR\n subgraph A[Dark]\n x\n end\n"
        " classDef navy fill:#1e3a8a,stroke:#0f172a,stroke-dasharray:4 2\n class A navy"
    )
    svg = m.render_svg(fc)
    assert fc.subgraphs[0].css["fill"] == "#1e3a8a"
    assert 'stroke-dasharray="4 2"' in svg
    assert re.search(r'fill="#ffffff">Dark</text>', svg)  # light title on a dark frame


def test_edges_to_a_subgraph_meet_its_frame_and_labels_do_not_collide():
    fc = m.parse(
        "flowchart LR\n subgraph GOV[Government]\n direction TB\n A --> B\n end\n"
        " subgraph IND[Industry]\n direction TB\n C --> D\n end\n"
        " GOV -->|funds| IND\n GOV -->|appoints| IND"
    )
    assert [(e.src_group, e.dst_group) for e in fc.edges[-2:]] == [("GOV", "IND")] * 2
    svg = m.render_svg(fc)
    gov, ind = fc.subgraphs
    frame_paths = [
        _path_points(d)
        for d in re.findall(r'<path d="([^"]+)" stroke=[^>]*marker-end', svg)
        if (pts := _path_points(d)) and abs(pts[0][0] - (gov.x + gov.w)) < 1
    ]
    assert len(frame_paths) == 2
    for pts in frame_paths:
        assert abs(pts[-1][0] - ind.x) < 1  # ends on the Industry frame, not a node in it
    pills = [
        (float(x), float(y), float(x) + float(w), float(y) + 15)
        for x, y, w in re.findall(
            r'<rect x="([\d.-]+)" y="([\d.-]+)" width="([\d.]+)" height="15"', svg
        )
    ]
    assert len(pills) == 2
    a, b = pills
    assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]


def test_cross_group_edge_routes_around_a_frame_in_between():
    fc = m.parse(
        "flowchart LR\n subgraph GOV[Government]\n direction TB\n G1 --> G2\n end\n"
        " subgraph MID[Regulator]\n direction TB\n M1 --> M2\n end\n"
        " subgraph IND[Industry]\n direction TB\n I1 --> I2\n end\n"
        " GOV --> MID\n MID --> IND\n G1 -.->|consults| I1"
    )
    svg = m.render_svg(fc)
    mid = next(sg for sg in fc.subgraphs if sg.id == "MID")
    dotted = re.findall(r'<path d="([^"]+)"[^>]*stroke-dasharray="5 3"', svg)
    assert len(dotted) == 1
    pts = _path_points(dotted[0])
    frame = (mid.x, mid.y, mid.x + mid.w, mid.y + mid.h)
    assert not m._polyline_hits(pts, [frame])
    # ... and starts on G1 and ends on I1
    g1, i1 = fc.nodes["G1"], fc.nodes["I1"]
    assert g1.x - 1 <= pts[0][0] <= g1.x + g1.w + 1 and g1.y - 1 <= pts[0][1] <= g1.y + g1.h + 1
    assert i1.x - 1 <= pts[-1][0] <= i1.x + i1.w + 1 and i1.y - 1 <= pts[-1][1] <= i1.y + i1.h + 1
    # The detour fits inside the drawing
    vb = [float(v) for v in re.search(r'viewBox="([^"]+)"', svg).group(1).split()]
    ox, oy = (float(v) for v in re.search(r"translate\(([-\d.]+),([-\d.]+)\)", svg).groups())
    assert all(0 <= x + ox <= vb[2] and 0 <= y + oy <= vb[3] for x, y in pts)


@pytest.mark.parametrize("seed", range(12))
def test_subgraph_frames_never_overlap(seed: int):
    import random

    rng = random.Random(seed)
    lines = [f"flowchart {rng.choice(['LR', 'TD'])}"]
    groups = rng.randint(2, 4)
    for g in range(groups):
        lines.append(f" subgraph S{g}[Group {g}]")
        if rng.random() < 0.7:
            lines.append(f"  direction {rng.choice(['LR', 'TB'])}")
        for k in range(rng.randint(1, 3)):
            lines.append(f"  n{g}_{k}[Node {g}.{k}]")
        if rng.random() < 0.4:
            lines += [f"  subgraph S{g}x[Inner {g}]", f"   n{g}_9[Deep {g}]", "  end"]
        lines.append(" end")
    nodes = [ln.split("[")[0].strip() for ln in lines if ln.strip().startswith("n")]
    for _ in range(rng.randint(2, 7)):
        a, b = rng.sample(nodes, 2)
        lines.append(f" {a} --> {b}")
    lines.append(f" S0 --> S{groups - 1}")
    fc = m.parse("\n".join(lines))
    m.render_svg(fc)
    by_id = {sg.id: sg for sg in fc.subgraphs}
    parent = {c: sg.id for sg in fc.subgraphs for c in sg.children}
    for a in fc.subgraphs:
        for b in fc.subgraphs:
            if a.id < b.id and parent.get(a.id) == parent.get(b.id):
                assert not _overlap(a, b), (a.id, b.id, "\n".join(lines))
    for child, up in parent.items():
        c, p = by_id[child], by_id[up]
        assert p.x <= c.x and c.x + c.w <= p.x + p.w and p.y <= c.y and c.y + c.h <= p.y + p.h


# ---------------------------------------------------------------------------
# Renderer behaviour: direction, invisible links, rows, warnings
# ---------------------------------------------------------------------------

_SIX_STEPS = (
    "flowchart LR\n  A[Receive the complaint] --> B[Log it in the register] --> "
    "C[Assign an investigator] --> D[Investigate the issue] --> E[Agree on the remedy] --> "
    "F[Close and report back]"
)
_BRANCHING = (
    "flowchart LR\n  A[Receive] --> B{Valid?}\n  B -->|yes| C[Assign an investigator]\n"
    "  B -->|no| X[Reject the complaint]\n"
    "  C --> D[Investigate the issue] --> E[Agree on the remedy] --> F[Close and report back]"
)


def _boxes(svg: str) -> list[tuple[float, float]]:
    """(x, y) of every node rectangle (the ones with a soft shadow beneath)."""
    return [
        (float(x), float(y))
        for x, y in re.findall(r'<rect x="([\d.-]+)" y="([\d.-]+)"[^>]*rx="6" fill="#', svg)
    ]


def test_long_linear_chain_wraps_into_rows_instead_of_flipping():
    fc = m.parse(_SIX_STEPS)
    m.render_svg(fc, {"column_px": "640"})
    assert fc.direction == "LR"
    order = [fc.nodes[n] for n in "ABCDEF"]
    rows: dict[float, list[m.Node]] = {}
    for node in order:
        rows.setdefault(round(node.y + node.h / 2), []).append(node)
    assert len(rows) >= 2
    for row in rows.values():  # each row reads left to right
        assert [n.x for n in row] == sorted(n.x for n in row)
    tops = list(rows)
    assert tops == sorted(tops)  # rows run top to bottom, in chain order
    assert m._flow_extent(fc)[2] <= 640
    assert len(fc.fixed_routes) == len(rows) - 1  # one line joins each pair of rows


@pytest.mark.parametrize(
    "directive",
    [
        '%%{init: {"flowchart": {"keepDirection": true}}}%%',
        "%%{ mddoc: { keep_direction: true } }%%",
    ],
)
def test_keep_direction_stops_the_flip(directive: str):
    svg = m.render_to_svg(f"{directive}\n{_BRANCHING}", {"column_px": "640"})
    fc = m.parse(_BRANCHING)
    m.render_svg(fc, {"column_px": "640", "keep_direction": "1"})
    assert fc.direction == "LR"
    xs = [fc.nodes[n].x for n in "ABCDEF"]
    assert xs == sorted(xs)
    # without it the same diagram flips to top-down
    flipped = m.parse(_BRANCHING)
    m.render_svg(flipped, {"column_px": "640"})
    assert flipped.direction == "TD"
    assert m._config_theme(m._diagram_config(f"{directive}\nflowchart LR"))["keep_direction"] == "1"
    assert svg.count("<text") >= 7


def test_invisible_links_shape_the_layout_but_are_not_drawn():
    fc = m.parse("flowchart LR\n  A[Alpha] ~~~ B[Beta]\n  B --> C[Gamma]")
    assert [(e.src, e.dst, e.invisible) for e in fc.edges] == [
        ("A", "B", True),
        ("B", "C", False),
    ]
    svg = m.render_svg(fc)
    assert "Alpha" in svg and "Beta" in svg and "Gamma" in svg
    assert fc.nodes["A"].x < fc.nodes["B"].x < fc.nodes["C"].x  # A ranks before B
    assert len(re.findall(r'marker-end="url\(#arr\)"', svg)) == 1  # only B --> C


@pytest.fixture
def mermaid_logs(caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch):
    """caplog for md_doc.mermaid, even after a CLI test stopped md_doc logs propagating."""
    import logging

    monkeypatch.setattr(logging.getLogger("md_doc"), "propagate", True)
    with caplog.at_level("WARNING", logger="md_doc.mermaid"):
        yield caplog


def test_unreadable_lines_warn_and_name_the_line(mermaid_logs: pytest.LogCaptureFixture):
    m.render_to_svg("flowchart LR\n  A --> B\n  this is ((not valid")
    m.render_to_svg("sequenceDiagram\n  Alice->>Bob: Hi\n  Alice wobbles")
    m.render_to_svg("gantt\n  section S\n  Task A : a1, 2024-01-01, 3d\n  nonsense here")
    m.render_to_svg('pie\n  "A" : 30\n  B 70')
    text = mermaid_logs.text
    for line in ("this is ((not valid", "Alice wobbles", "nonsense here", "B 70"):
        assert repr(line) in text


def test_a_diagram_with_nothing_to_draw_warns(mermaid_logs: pytest.LogCaptureFixture):
    m.render_to_svg("flowchart LR\n  ((( )))")
    assert "no nodes" in mermaid_logs.text


def test_edgeless_left_to_right_nodes_form_a_row_and_wrap():
    fc = m.parse("flowchart LR\n  A[Policy]\n  B[Process]\n  C[People]\n  D[Platform]")
    m.render_svg(fc)
    ys = {round(fc.nodes[n].y) for n in "ABCD"}
    assert len(ys) == 1
    assert [fc.nodes[n].x for n in "ABCD"] == sorted(fc.nodes[n].x for n in "ABCD")
    many = m.parse("flowchart LR\n" + "\n".join(f"  N{i}[Label number {i}]" for i in range(9)))
    m.render_svg(many, {"column_px": "640"})
    assert len({round(n.y) for n in many.nodes.values()}) >= 2
    assert m._flow_extent(many)[2] <= 640


def test_diagram_taller_than_a_page_warns(mermaid_logs: pytest.LogCaptureFixture):
    chain = "flowchart TD\n" + "\n".join(f"  s{i} --> s{i + 1}" for i in range(30))
    m.render_to_svg(chain, {"column_px": "640", "page_px": "945"})
    assert "tall but a page holds 945px" in mermaid_logs.text
    mermaid_logs.clear()
    m.render_to_svg("flowchart TD\n  a --> b", {"column_px": "640", "page_px": "945"})
    assert not mermaid_logs.text
    assert "page_px" in m.diagram_theme(None)


# ---------------------------------------------------------------------------
# Colour: sequence boxes and rects, Gantt, mind map, Venn
# ---------------------------------------------------------------------------


def test_sequence_boxes_and_coloured_rect_regions():
    sd = m.parse_sequence(
        "sequenceDiagram\n box rgb(219, 234, 254) Government\n participant M as Minister\n"
        " participant D\n end\n box Team\n participant O\n end\n participant P\n"
        " M->>D: Set\n rect rgb(254, 243, 199)\n D->>O: Issue\n end\n O->>P: Serve"
    )
    assert [(b.label, b.color, b.members) for b in sd.boxes] == [
        ("Government", "rgb(219, 234, 254)", ["M", "D"]),
        ("Team", "", ["O"]),  # a first word that is no colour is part of the label
    ]
    assert sd.participants == ["M", "D", "O", "P"]
    svg = m.render_sequence_svg(sd)
    assert re.search(r'fill="rgb\(219, 234, 254\)" stroke="none"', svg)  # the box band
    assert re.search(r'fill="rgb\(254, 243, 199\)" stroke="none"', svg)  # the rect region
    assert ">Government</text>" in svg and ">Team</text>" in svg
    assert "[rgb(" not in svg  # a rect's colour is never printed as a label
    assert 'transform="translate(0,22)"' in svg


def test_gantt_section_and_task_colours():
    gc = m.parse_gantt(
        "gantt\n dateFormat YYYY-MM-DD\n classDef gov fill:#1d4ed8\n classDef ind fill:#0f766e\n"
        " classDef risk fill:#b45309,stroke:#78350f\n section Government:::gov\n"
        " Draft :p1, 2026-01-05, 20d\n Consult :crit, p2, after p1, 15d\n section Industry\n"
        " Prepare :i1, 2026-01-20, 25d\n Pilot:::risk :i2, after i1, 10d\n class Industry ind"
    )
    assert gc.section_classes == {"Government": ["gov"], "Industry": ["ind"]}
    assert [t.name for t in gc.tasks] == ["Draft", "Consult", "Prepare", "Pilot"]
    assert gc.tasks[3].classes == ["risk"]
    svg = m.render_gantt_svg(gc)
    fills = re.findall(
        r'<rect x="[\d.]+" y="[\d.]+" width="[\d.]+" height="12" rx="3" fill="([^"]+)"', svg
    )
    assert fills == ["#1d4ed8", m._CRITICAL, "#0f766e", "#b45309"]  # crit beats its section
    assert 'fill="#b45309" stroke="#78350f"' in svg


def test_mindmap_classes_and_styles_colour_nodes_and_branches():
    root = m.parse_mindmap(
        "mindmap\n  root((Regulation))\n    gov[Government]:::gov\n      Policy\n"
        "    ind[Industry]\n      Operators\n    Public\n    :::gov\n"
        "  classDef gov fill:#dbeafe,stroke:#1d4ed8,color:#1e3a8a\n"
        "  classDef ind fill:#ccfbf1,stroke:#0f766e\n  class ind ind\n  style root fill:#1f2937"
    )
    by_label = {c.label: c for c in root.children}
    assert by_label["Government"].css["fill"] == "#dbeafe"
    assert by_label["Industry"].css["stroke"] == "#0f766e"
    assert by_label["Public"].classes == ["gov"]  # Mermaid's ``:::`` on the next line
    assert root.css == {"fill": "#1f2937"}
    svg = m.render_mindmap_svg(root)
    assert 'fill="#dbeafe" stroke="#1d4ed8"' in svg and 'fill="#1e3a8a">Government<' in svg
    assert 'fill="#1f2937"' in svg and 'fill="#ffffff">Regulation<' in svg
    # Policy sits on the Government branch: its border is a tint of the class stroke
    assert m._tint("#1d4ed8", 0.6, m._tokens()) in svg


def test_venn_class_and_inline_class():
    data = m.parse_venn(
        'venn-beta\n set GOV["Government"]:::gov\n set IND["Industry"]\n'
        ' union GOV,IND["Both"]\n classDef gov fill:#1d4ed8\n classDef ind fill:#0f766e\n'
        " class IND ind\n style IND stroke:#000000"
    )
    assert data["styles"]["GOV"] == {"fill": "#1d4ed8"}
    assert data["styles"]["IND"] == {"fill": "#0f766e", "stroke": "#000000"}
    svg = m.render_venn_svg(data)
    assert 'fill="#1d4ed8"' in svg and 'fill="#0f766e"' in svg and 'stroke="#000000"' in svg


# ---------------------------------------------------------------------------
# Tall diagrams split across pages
# ---------------------------------------------------------------------------

_PAGE = {"column_px": "640", "page_px": "945"}
_TALL = "flowchart TD\n" + "\n".join(
    f"  s{i}[Step {i}] --> s{i + 1}[Step {i + 1}]" for i in range(1, 31)
)


def _part_windows(parts: list[str]) -> list[tuple[float, float]]:
    """(top, bottom) of each part, in layout coordinates."""
    out = []
    for svg in parts:
        top = float(re.search(r'translate\([-\d.]+,(-?[\d.]+)\)">', svg).group(1))
        height = float(re.search(r'viewBox="0 0 [\d.]+ ([\d.]+)"', svg).group(1))
        out.append((-top, -top + height))
    return out


def test_tall_flowchart_splits_between_ranks_with_lettered_connectors():
    fc = m.parse(_TALL)
    parts = m.render_svg_parts(fc, _PAGE)
    assert len(parts) >= 3
    windows = _part_windows(parts)
    for (a0, a1), (b0, _b1) in zip(windows, windows[1:]):
        assert a1 == b0  # the parts tile the drawing without overlap or gaps
    for svg in parts:  # each part fits on a page (with room for spacing)
        assert float(re.search(r'viewBox="0 0 [\d.]+ ([\d.]+)"', svg).group(1)) <= 945
    # No node is cut: each sits wholly inside exactly one part
    for node in fc.nodes.values():
        inside = [w for w in windows if w[0] <= node.y and node.y + node.h <= w[1]]
        assert len(inside) == 1, node.id
    # Every connector letter ends one part and starts the next
    letters = [re.findall(r'font-weight="600" fill="[^"]+">([A-Z]+)</text></g>', p) for p in parts]
    for k in range(len(parts) - 1):
        shared = set(letters[k]) & set(letters[k + 1])
        assert len(shared) == 1
    assert letters[0] == ["A"] and "A" in letters[1]
    # each part clips to its own window, with ids unique to the diagram
    clips = [re.search(r'clipPath id="([^"]+)"', p).group(1) for p in parts]
    assert len(set(clips)) == len(parts)


def test_split_keeps_every_edge_crossing_a_cut_and_frames_grow():
    src = (
        "flowchart TD\n"
        + "\n".join(f"  a{i} --> a{i + 1}" for i in range(14))
        + "\n  a13 -.-> a2\n  subgraph G[Group]\n"
        + "\n".join(f"    g{i}" for i in range(8))
        + "\n  end\n  a14 --> g0\n"
        + "\n".join(f"  g{i} --> g{i + 1}" for i in range(7))
    )
    fc = m.parse(src)
    parts = m.render_svg_parts(fc, _PAGE)
    assert len(parts) >= 2
    first = re.findall(r'font-weight="600" fill="[^"]+">([A-Z]+)</text></g>', parts[0])
    assert len(first) >= 2  # the main line and the dotted loop back both continue
    frame = fc.subgraphs[0]
    members = [fc.nodes[n] for n in frame.node_ids]
    assert frame.y < min(n.y for n in members)
    assert frame.y + frame.h > max(n.y + n.h for n in members)


def test_short_diagrams_other_types_and_no_page_size_stay_whole():
    assert len(m.render_to_svgs("flowchart TD\n  a --> b", _PAGE)) == 1
    assert len(m.render_to_svgs('pie\n  "A" : 1', _PAGE)) == 1
    assert len(m.render_to_svgs(_TALL, {"column_px": "640"})) == 1
    assert m.render_to_svg(_TALL, _PAGE).count("<svg") == 1  # the single-SVG API is unchanged
    assert len(m.render_to_svgs(_TALL, _PAGE)) >= 3
    state = "stateDiagram-v2\n  direction TB\n" + "\n".join(
        f"  s{i} --> s{i + 1}" for i in range(30)
    )
    assert len(m.render_to_svgs(state, _PAGE)) >= 2


def test_wrapped_rows_split_between_rows():
    chain = "flowchart LR\n" + "\n".join(
        f"  s{i}[Step {i}] --> s{i + 1}[Step {i + 1}]" for i in range(60)
    )
    fc = m.parse(chain)
    parts = m.render_svg_parts(fc, _PAGE)
    assert len(parts) >= 2
    windows = _part_windows(parts)
    for node in fc.nodes.values():
        assert sum(w[0] <= node.y and node.y + node.h <= w[1] for w in windows) == 1


def test_pdf_html_and_word_images_get_one_block_per_part():
    from md_doc.builders._assets import _render_mermaid_to_images

    html = f'<pre><code class="language-mermaid">{_TALL}</code></pre>'
    out = m.process_html(html, _PAGE)
    assert out.count('class="mermaid-diagram"') >= 3
    rewritten, images = _render_mermaid_to_images(html, _PAGE)
    if images:  # cairosvg installed
        assert len(images) >= 3 and rewritten.count("mermaid://") == len(images)


def test_unsplittable_diagram_still_warns(mermaid_logs: pytest.LogCaptureFixture):
    huge = "flowchart TD\n  a[" + "<br>".join(f"line {i}" for i in range(220)) + "]"
    parts = m.render_to_svgs(huge, _PAGE)
    assert len(parts) == 1
    assert "tall but a page holds" in mermaid_logs.text


# ---------------------------------------------------------------------------
# Edge routing and labels
# ---------------------------------------------------------------------------


def _edge_paths(svg: str) -> list[list[tuple[float, float]]]:
    """Corner points of every edge path in the SVG (quadratic corner arcs reduced to corners)."""
    out = []
    for d in re.findall(r'<path d="(M [^"]+)"[^>]*stroke-linejoin="round"', svg):
        pts = [
            (float(a), float(b))
            for a, b in re.findall(r"(?:M|L|Q [\d.\-]+,[\d.\-]+) ?(-?[\d.]+),(-?[\d.]+)", d)
        ]
        if pts:
            out.append(pts)
    return out


def test_edges_into_a_decision_each_get_their_own_entry_point():
    svg = m.render_to_svg(
        "flowchart TD\n"
        "  A --> D{Pick}\n  B --> D\n  C --> D\n  E --> D\n"
        "  D --> X\n  D --> Y\n  D --> Z\n"
    )
    ends = [pts[-1] for pts in _edge_paths(svg) if pts]
    arrivals = {round(p[0]) for p in ends[:4]}
    assert len(arrivals) == 4, "four incoming edges should not share one point on the diamond"


def test_diamond_edges_end_on_the_outline_not_the_bounding_box():
    fc = m.parse("flowchart TD\n  A --> D{Pick}\n  B --> D\n  C --> D")
    m.layout(fc)
    ports = m._assign_ports(fc)
    d = fc.nodes["D"]
    for i in range(3):
        port = ports[(i, "in")]
        inset = m._port_inset(d, port.offset, False)
        if abs(port.offset) > 1:
            assert inset > 0, "an off-centre edge must run on to meet the diamond's slanted side"


def test_node_with_many_edges_grows_a_lane_for_each():
    targets = "\n".join(f"  A --> T{i}" for i in range(8))
    fc = m.parse("flowchart LR\n" + targets)
    m.layout(fc)
    assert fc.nodes["A"].h >= m._FAN_LANE * 8 / 0.8 - 1


def test_edge_label_stays_inside_the_drawing():
    svg = m.render_to_svg(
        "flowchart TD\n  A -->|a very long label that sits far out to the side of its edge| B\n"
        "  A --> C\n  B --> D\n  C --> D\n"
    )
    x0, _y0, width, _h = (float(v) for v in re.search(r'viewBox="([^"]+)"', svg).group(1).split())
    shift = float(re.search(r'<g transform="translate\((-?[\d.]+)', svg).group(1))
    pills = re.findall(r'<rect x="(-?[\d.]+)" y="[\d.\-]+" width="([\d.]+)" height="15"', svg)
    assert pills
    for x, w in pills:
        left = float(x) + shift
        assert left >= x0 - 0.5 and left + float(w) <= x0 + width + 0.5


def test_labels_do_not_sit_on_another_edge():
    svg = m.render_to_svg(
        "flowchart TD\n  S{Pick} -->|one| A\n  S -->|two| B\n  S -->|three| C\n"
        "  S -->|four| D\n  A --> E\n  B --> E\n  C --> E\n  D --> E\n"
    )
    labels = [
        (float(x), float(y), float(w))
        for x, y, w in re.findall(
            r'<rect x="(-?[\d.]+)" y="(-?[\d.]+)" width="([\d.]+)" height="15"', svg
        )
    ]
    assert len(labels) == 4
    boxes = [(x, y, x + w, y + 15) for x, y, w in labels]
    for i, a in enumerate(boxes):
        for b in boxes[i + 1 :]:
            assert not (a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3])


# ---------------------------------------------------------------------------
# Subgraph block layout and shared corridors
# ---------------------------------------------------------------------------

_LAYERS = """flowchart TD
    subgraph One[Layer one]
        a1 --> a2
    end
    subgraph Two[Layer two]
        b1 --> b2
        b2 --> b3
    end
    subgraph Three[Layer three]
        c1 --> c2
    end
    a1 --> b1
    a2 --> b3
    b2 --> c1
    b3 --> c2
    a2 --> c2
    x[Outside] --> a1
"""


def test_plain_subgraphs_get_block_layout_with_separate_frames():
    fc = m.parse(_LAYERS)
    m.layout(fc)
    assert fc.clusters is not None, "any subgraph should be laid out as a block"
    frames = [sg for sg in fc.subgraphs if sg.w > 0]
    assert len(frames) == 3
    for i, a in enumerate(frames):
        for b in frames[i + 1 :]:
            apart = a.x + a.w <= b.x or b.x + b.w <= a.x or a.y + a.h <= b.y or b.y + b.h <= a.y
            assert apart, f"frames {a.id} and {b.id} overlap"


def test_every_member_sits_inside_its_own_frame_and_no_stranger_does():
    fc = m.parse(_LAYERS)
    m.layout(fc)
    for sg in fc.subgraphs:
        members = set(m._subgraph_members(fc, sg))
        for nid, n in fc.nodes.items():
            inside = (
                sg.x <= n.x
                and n.x + n.w <= sg.x + sg.w
                and sg.y <= n.y
                and n.y + n.h <= sg.y + sg.h
            )
            assert inside == (nid in members), f"{nid} vs frame {sg.id}"


def test_edges_sharing_a_corridor_are_fanned_apart():
    routes = {
        1: [(0.0, 0.0), (0.0, 20.0), (100.0, 20.0), (100.0, 200.0), (150.0, 200.0), (150.0, 220.0)],
        2: [
            (10.0, 0.0),
            (10.0, 20.0),
            (100.0, 20.0),
            (100.0, 190.0),
            (160.0, 190.0),
            (160.0, 220.0),
        ],
    }
    m._nudge_overlaps(routes, [1, 2])
    x1, x2 = routes[1][2][0], routes[2][2][0]
    assert abs(x1 - x2) >= 5, "the two vertical runs at x=100 should no longer coincide"
    # the corners moved with their run, so every segment stays axis-aligned
    for pts in routes.values():
        for a, b in zip(pts, pts[1:]):
            assert abs(a[0] - b[0]) < 0.01 or abs(a[1] - b[1]) < 0.01
    # the first and last runs stay pinned to their ports
    assert routes[1][0] == (0.0, 0.0) and routes[1][-1] == (150.0, 220.0)


def test_rank_gap_grows_with_the_edges_crossing_it():
    few = m.parse("flowchart TD\n  A --> B\n  A --> C")
    many = m.parse("flowchart TD\n" + "\n".join(f"  A{i} --> B{i}" for i in range(12)))
    m.layout(few)
    m.layout(many)
    gap_few = few.nodes["B"].y - (few.nodes["A"].y + few.nodes["A"].h)
    gap_many = many.nodes["B0"].y - (many.nodes["A0"].y + many.nodes["A0"].h)
    assert gap_many > gap_few


def test_split_diagram_parts_leave_room_for_the_heading_and_margins():
    steps = "\n".join(f"  s{i}[Step {i}] --> s{i + 1}[Step {i + 1}]" for i in range(1, 12))
    theme = {"page_px": "945", "column_px": "700"}
    parts = m.render_to_svgs("flowchart TD\n" + steps, theme)
    assert len(parts) >= 2
    for part in parts:
        height = float(re.search(r'viewBox="[\d.\-]+ [\d.\-]+ [\d.]+ ([\d.]+)"', part).group(1))
        assert height <= 945 - m._PART_RESERVE + 1


def test_split_diagram_parts_are_balanced_not_greedy():
    steps = "\n".join(f"  s{i}[Step {i}] --> s{i + 1}[Step {i + 1}]" for i in range(1, 14))
    parts = m.render_to_svgs("flowchart TD\n" + steps, {"page_px": "945", "column_px": "700"})
    heights = [
        float(re.search(r'viewBox="[\d.\-]+ [\d.\-]+ [\d.]+ ([\d.]+)"', p).group(1)) for p in parts
    ]
    assert min(heights) >= 0.4 * max(heights), f"a sliver of a part: {heights}"


def test_tall_unsplittable_diagram_shrinks_to_fit_the_page():
    rows = "\n".join(f"    Task {i} :t{i}, 2026-01-{(i % 27) + 1:02d}, 3d" for i in range(1, 36))
    source = "gantt\n    dateFormat YYYY-MM-DD\n    section A\n" + rows
    theme = {"page_px": "945", "column_px": "700"}
    plain = m.render_to_svg(source, theme)
    fitted = m.render_to_svgs(source, theme)
    assert len(fitted) == 1
    assert _svg_h(plain) > 945 - m._PART_RESERVE
    assert _svg_h(fitted[0]) <= 945 - m._PART_RESERVE + 1
    assert "scale(" in fitted[0]


def test_diagram_too_tall_to_shrink_readably_is_left_alone():
    classes = "\n".join(f"    C{i} <|-- C{i + 1}" for i in range(1, 40))
    svg = m.render_to_svgs("classDiagram\n" + classes, {"page_px": "945", "column_px": "700"})
    assert len(svg) == 1 and "scale(" not in svg[0]


_SEQ_THEME = {"page_px": "945", "column_px": "700"}


def _tall_sequence(extra: str = "") -> str:
    body = "\n".join(f"    A->>B: request {i}\n    B-->>A: reply {i}" for i in range(1, 40))
    return (
        "sequenceDiagram\n    autonumber\n    participant A as Client\n    participant B as Server\n"
        + body
        + extra
    )


def test_tall_sequence_diagram_splits_between_messages():
    parts = m.render_to_svgs(_tall_sequence(), _SEQ_THEME)
    assert len(parts) >= 2
    for part in parts:
        assert "Client" in part and "Server" in part, "every part repeats the participant header"
        assert _svg_h(part) <= 945 - m._PART_RESERVE + 1


def _svg_h(svg: str) -> float:
    return float(re.search(r'viewBox="[\d.\-]+ [\d.\-]+ [\d.]+ ([\d.]+)"', svg).group(1))


def test_sequence_autonumber_continues_across_parts():
    sd = m.parse_sequence(_tall_sequence())
    parts = m.split_sequence(sd, _SEQ_THEME, 945 - m._PART_RESERVE)
    assert len(parts) >= 2
    assert parts[0].number_start == 0
    assert parts[1].number_start == len(parts[0].messages)
    assert sum(len(p.messages) for p in parts) == len(sd.messages)


def test_sequence_is_never_cut_inside_a_block():
    body = "\n".join(f"    A->>B: m{i}" for i in range(1, 12))
    block = (
        "    alt first\n"
        + "\n".join(f"        A->>B: inside {i}" for i in range(1, 40))
        + "\n    else other\n        B-->>A: no\n    end\n"
    )
    sd = m.parse_sequence("sequenceDiagram\n" + body + "\n" + block + body)
    for cut in m._sequence_cuts(sd):
        depth = 0
        for ev in sd.events[:cut]:
            if isinstance(ev, m.SeqBlock):
                depth += 1 if ev.kind == "alt" else -1 if ev.kind == "end" else 0
        assert depth == 0, f"cut at {cut} falls inside the alt block"


def test_self_loop_is_drawn_with_its_label() -> None:
    svg = m.render_to_svg("flowchart TD\nA[Start] --> B{Check}\nB -->|retry| B\n", m.DEFAULT_THEME)
    assert "retry" in svg
    # arrowhead path for A->B plus the loop: two edge paths with markers
    assert svg.count('marker-end="url(#arr)"') == 2


def test_parent_is_centred_over_a_branch_pushed_aside() -> None:
    """A subtree that crowds its neighbour must not leave its parent off to one side."""
    src = """flowchart TD
    R{Root} -->|a| A{A}
    R -->|b| B{B}
    A --> A1[A1]
    A --> A2[A2]
    B --> B1[B1]
    B --> C{C}
    C --> C1[C1]
    C --> C2[C2]
    C --> C3[C3]
    """
    fc = m.parse(src)
    m.layout(fc)

    def mid(n: str) -> float:
        return fc.nodes[n].x + fc.nodes[n].w / 2

    kids = [mid("A"), mid("B")]
    assert abs(mid("R") - sum(kids) / 2) < 30


def test_detour_does_not_leave_a_node_by_its_side_in_a_down_chart() -> None:
    src = """flowchart TD
    subgraph Top
      A[One]
      B[Two]
      C[Support tickets]
    end
    subgraph Mid
      D[Batch]
      E[Event]
    end
    A --> D
    B --> E
    C --> D
    """
    svg = m.render_to_svg(src, m.DEFAULT_THEME)
    # every edge path starts at the bottom of its node: no path begins on a node's side
    fc = m.parse(src)
    m.layout(fc)
    c = fc.nodes["C"]
    starts = [
        tuple(map(float, mt.groups())) for mt in re.finditer(r'<path d="M ([\d.]+),([\d.]+)', svg)
    ]
    assert starts  # drew edges
    assert not any(
        abs(x - c.x) < 1 or abs(x - (c.x + c.w)) < 1 for x, y in starts if c.y < y < c.y + c.h
    )


def test_group_members_follow_the_order_of_their_neighbours_in_earlier_groups() -> None:
    """Two sources feeding two targets in the other order must not cross over."""
    src = """flowchart TD
    subgraph S[S]
      A[Web]
      B[Tickets]
    end
    subgraph T[T]
      X[Batch]
      Y[Events]
    end
    A --> Y
    B --> X
    """
    fc = m.parse(src)
    m.layout(fc)
    ax, bx = fc.nodes["A"].x, fc.nodes["B"].x
    xx, yx = fc.nodes["X"].x, fc.nodes["Y"].x
    assert (ax < bx) == (yx < xx)  # A feeds Y, B feeds X: same left-to-right order


def test_route_quality_counts_crossings_before_bends() -> None:
    other = {1: [(0.0, 50.0), (100.0, 50.0)]}
    crossing = [(50.0, 0.0), (50.0, 100.0)]
    clear = [(150.0, 0.0), (150.0, 100.0)]
    assert m._route_quality(crossing, other)[0] == 1
    assert m._route_quality(clear, other)[0] == 0
    assert m._route_quality(clear, other) < m._route_quality(crossing, other)


def test_lone_edge_between_overlapping_nodes_is_a_straight_line() -> None:
    svg = m.render_to_svg("flowchart TD\nA[Wide node here] --> B[Other node]\n", m.DEFAULT_THEME)
    paths = re.findall(r'<path d="([^"]+)"', svg)
    edge = next(p for p in paths if p.startswith("M "))
    assert " Q " not in edge  # no bends, hence no corner curves


def test_layout_cost_prefers_straight_uncrossed_lines() -> None:
    def cost(pos_b: float, pos_d: float) -> float:
        fc = m.Flowchart(direction="TD")
        for nid, x, y in (("A", 0, 0), ("B", pos_b, 100), ("C", 200, 0), ("D", pos_d, 100)):
            fc.nodes[nid] = m.Node(nid, nid, "rect", x, y, 80, 40)
        fc.edges = [m.Edge("A", "B"), m.Edge("C", "D")]
        return m._layout_cost(fc, False)

    straight = cost(0, 200)
    crossed = cost(200, 0)
    jogged = cost(40, 240)
    assert straight < jogged < crossed


def test_group_rows_of_different_length_line_up_with_their_sources() -> None:
    src = """flowchart TD
    subgraph S[S]
      A[One]
      B[Two]
      C[Three]
      D[Four]
      E[Five]
    end
    subgraph T[T]
      W[Under three]
      X[Under five]
    end
    C --> W
    E --> X
    """
    svg = m.render_to_svg(src, m.DEFAULT_THEME)
    paths = re.findall(r'<path d="([^"]+)"', svg)
    edges = [p for p in paths if p.startswith("M ") and not p.endswith("Z")]
    assert len(edges) == 2
    assert not any(" Q " in p for p in edges)  # both lines run straight: no bends


def test_fan_in_runs_nest_without_crossing() -> None:
    src = """flowchart TD
    subgraph U[Up]
      A[A]
      B[B]
      C[C]
      D[D]
    end
    subgraph L[Low]
      T[Target]
      O[Other]
    end
    A --> T
    B --> T
    C --> T
    D --> T
    """
    svg = m.render_to_svg(src, m.DEFAULT_THEME)
    paths = [
        p
        for p in re.findall(r'<path d="([^"]+)"', svg)
        if p.startswith("M ") and not p.endswith("Z")
    ]
    pts = [
        [tuple(map(float, c.split(","))) for c in re.findall(r"-?[\d.]+,-?[\d.]+", p)]
        for p in paths
    ]
    crossings = sum(
        m._segments_cross(a0, a1, b0, b1)
        for i, p in enumerate(pts)
        for q in pts[i + 1 :]
        for a0, a1 in zip(p, p[1:])
        for b0, b1 in zip(q, q[1:])
    )
    assert crossings == 0


def test_tidy_route_snaps_pixel_jogs_flat() -> None:
    pts = [(10.0, 0.0), (10.02, 50.0), (10.1, 50.0), (10.1, 90.0)]
    assert m._tidy_route(pts) == [(10.0, 0.0), (10.0, 90.0)]
    z = [(0.0, 0.0), (0.0, 40.0), (60.0, 40.0), (60.0, 90.0)]
    assert m._tidy_route(z) == z


def test_loop_back_leaves_and_enters_by_the_sides() -> None:
    svg = m.render_to_svg(
        "flowchart TD\n  A[Start] --> B[Middle]\n  B --> C[Check]\n  C -->|again| A\n",
        m.DEFAULT_THEME,
    )
    edges = [
        p
        for p in re.findall(r'<path d="([^"]+)"', svg)
        if p.startswith("M ") and not p.endswith("Z")
    ]
    loop = max(
        edges,
        key=lambda p: max(float(c.split(",")[0]) for c in re.findall(r"-?[\d.]+,-?[\d.]+", p)),
    )
    nums = [tuple(map(float, c.split(","))) for c in re.findall(r"-?[\d.]+,-?[\d.]+", loop)]
    # the first run leaves sideways (horizontal), not out of the bottom of the node
    assert abs(nums[0][1] - nums[1][1]) < 0.5 and abs(nums[0][0] - nums[1][0]) > 5


def test_slot_offsets_give_the_aligned_edge_the_middle() -> None:
    items = [(0, "out", 100.0), (1, "out", 160.0), (2, "out", 260.0)]
    offsets = m._slot_offsets(items, centre=160.0, extent=100.0, spread=0.8)
    assert offsets[(1, "out")] == 0.0
    assert offsets[(0, "out")] < 0.0 < offsets[(2, "out")]
    lone = m._slot_offsets([(0, "out", 50.0)], centre=160.0, extent=100.0, spread=0.8)
    assert lone == {(0, "out"): 0.0}


def test_tidy_route_straightens_a_small_step_between_ports() -> None:
    assert m._tidy_route([(0.0, 0.0), (0.0, 20.0), (3.0, 20.0), (3.0, 40.0)]) == [
        (0.0, 0.0),
        (0.0, 40.0),
    ]


def test_decision_branches_leave_by_the_corners_and_the_middle() -> None:
    src = """flowchart TD
    D{Carrier} -->|Express| A[Express courier]
    D -->|Standard| B[National post]
    D -->|Freight| C[Freight forwarder]
    """
    svg = m.render_to_svg(src, m.DEFAULT_THEME)
    edges = [
        [tuple(map(float, c.split(","))) for c in re.findall(r"-?[\d.]+,-?[\d.]+", p)]
        for p in re.findall(r'<path d="([^"]+)"', svg)
        if p.startswith("M ") and not p.endswith("Z")
    ]
    assert len(edges) == 3
    # each branch turns at most once: a corner exit runs sideways first, the middle one is straight
    bends = sorted(len({round(x) for x, _y in e}) for e in edges)
    assert bends[0] == 1  # the middle branch is a straight vertical line


def test_double_circle_node_parses_and_draws_two_rings():
    svg = m.render_to_svg("flowchart LR\n a[A] --> m(((Done))) --> n>Flag]\n", m.DEFAULT_THEME)
    assert "Done" in svg
    assert svg.count("<circle") >= 2


def test_chain_straightens_as_one_unit(monkeypatch):
    seen = {}
    orig = m._draw_flowchart

    def spy(fc, t):
        seen.update({k: n.x + n.w / 2 for k, n in fc.nodes.items()})
        return orig(fc, t)

    monkeypatch.setattr(m, "_draw_flowchart", spy)
    src = (
        "flowchart TD\n a[Rectangle] --> b(Rounded) --> c([Stadium]) --> d[[Subroutine]]\n"
        " d --> e[(Database)] --> f((Circle)) --> g{Diamond} --> h{{Hexagon}}\n"
        " h --> i[/Parallelogram/] --> j[\\Alt parallelogram\\] --> k[/Trapezoid\\]\n"
        " n>Flag]\n"
    )
    m.render_to_svg(src, m.DEFAULT_THEME)
    xs = [x for k, x in seen.items() if k != "n"]
    assert max(xs) - min(xs) <= 2


def test_no_flowchart_line_runs_through_a_node():
    import re

    text = open("examples/chart-stress-test/flowcharts-realistic.md").read()
    src = re.findall(r"```mermaid\n(.*?)```", text, re.S)[12]  # R13: stacked channel column
    fc = m.parse(src)
    th = m._tokens(dict(m.DEFAULT_THEME))
    m.layout(fc, th)
    drawing = m._draw_flowchart(fc, th)
    boxes = [(n.x + 3, n.y + 3, n.x + n.w - 3, n.y + n.h - 3) for n in fc.nodes.values() if n.w > 0]
    for pts in drawing.lines:
        assert not m._polyline_hits(pts, boxes)


_FAN = "flowchart TD\n  S --> A\n  S --> B\n  S --> C\n  S --> D\n  S --> E\n"


def test_fan_out_leaves_as_one_trunk_drawn_like_any_other_line():
    on = m.render_to_svg(_FAN, m.DEFAULT_THEME)
    cfg = m._config_theme(m._diagram_config("%%{ mddoc: { bundle_edges: false } }%%\n" + _FAN))
    off = m.render_to_svg(_FAN, {**m.DEFAULT_THEME, **cfg})
    assert on != off  # bundled
    assert 'stroke-width="3.5"' not in on  # but never heavier than the other lines


def test_bundle_edges_can_be_switched_off():
    cfg = m._config_theme(m._diagram_config("%%{ mddoc: { bundle_edges: false } }%%\n" + _FAN))
    assert cfg["bundle_edges"] == "0"
    svg = m.render_to_svg(_FAN, {**m.DEFAULT_THEME, **cfg})
    assert 'stroke-width="3.5"' not in svg


def test_split_label_balances_two_lines():
    assert m._split_label("no response in 5 days") == ["no response", "in 5 days"]
    assert m._split_label("short") is None


def test_pptx_fence_tries_left_to_right_for_a_wide_slide():
    """PowerPoint pictures go through the fence dispatcher; a tall top-down flowchart is
    redrawn left-to-right when that fills the 2:1 slide frame better."""
    from md_doc.plugins import RenderContext
    from md_doc.plugins.builtin import _mermaid

    src = "flowchart TD\n" + "\n".join(f" N{i} --> N{i + 1}" for i in range(8))

    def ratio(fmt: str) -> float:
        figs = _mermaid(src, RenderContext(fmt=fmt, theme=None, config={}))
        assert figs and figs[0].svg
        w, h = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', figs[0].svg).groups()
        return float(w) / float(h)

    assert ratio("docx") < 1 < ratio("pptx")
