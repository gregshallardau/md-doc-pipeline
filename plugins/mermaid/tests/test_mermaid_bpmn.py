"""BPMN 2.0 (ISO/IEC 19510) diagrams."""

from md_doc_mermaid import render as m

_GOOD = """bpmn LR
  pool A
    s@{ shape: start-event, label: "Go" }
    t@{ shape: user-task, label: "Work" }
    g@{ shape: xor-gateway, label: "Ok?" }
    e@{ shape: end-event, label: "Done" }
    x@{ shape: end-event, trigger: terminate, label: "Stop" }
  end
  s --> t --> g
  g -->|yes| e
  g -->|no| x
"""


def test_detected_and_rendered_with_standard_symbols():
    assert m._detect_diagram_type(_GOOD) == "bpmn"
    svg = m.render_to_svg(_GOOD, m.DEFAULT_THEME)
    assert 'stroke-width="3.5"' in svg  # end event: thick ring
    assert svg.count("<polygon") >= 1  # gateway diamond
    assert "Work" in svg and "Ok?" in svg


def test_elements_get_bpmn_kinds_and_shapes():
    fc = m.parse_bpmn(_GOOD)
    assert fc.nodes["s"].kind == "bpmn:start-event"
    assert fc.nodes["g"].shape == "diamond"
    assert fc.nodes["x"].trigger == "terminate"
    assert [g.id for g in fc.subgraphs] == ["A"]


def test_flow_kinds():
    fc = m.parse_bpmn(
        "bpmn\n  a@{ shape: task }\n  b@{ shape: task }\n  a -.-> b\n  a -.- b\n  a --> b\n"
    )
    msg, assoc, seq = fc.edges
    assert (msg.tail, msg.head) == ("circle", "triangle")
    assert (assoc.style, assoc.head) == ("dotted", "none")
    assert (seq.style, seq.head) == ("solid", "arrow")


def test_well_formed_process_has_no_issues():
    assert m.bpmn_issues(m.parse_bpmn(_GOOD)) == []


def test_departures_from_the_standard_are_reported(monkeypatch):
    src = """bpmn LR
  pool A
    s@{ shape: start-event }
    t@{ shape: task }
    g@{ shape: xor-gateway }
  end
  pool B
    u@{ shape: task }
  end
  t --> s
  s --> t
  t --> g
  g --> u
"""
    logged: list[str] = []
    monkeypatch.setattr(m.logger, "warning", lambda msg, *a: logged.append(msg % a))
    fc = m.parse_bpmn(src)
    text = " ".join(m.bpmn_issues(fc))
    assert "no end event" in text
    assert "start event s has an incoming" in text
    assert "crosses pools" in text
    assert "splits without a condition" not in text  # only one outgoing flow
    assert any(line.startswith("BPMN:") for line in logged)


def test_message_flow_inside_one_pool_is_reported():
    src = "bpmn\n  pool A\n    a@{ shape: task }\n    b@{ shape: task }\n  end\n  a -.-> b\n"
    assert any("stays inside one pool" in i for i in m.bpmn_issues(m.parse_bpmn(src)))


def test_plain_flowchart_task_shape_is_not_bpmn():
    fc = m.parse("flowchart LR\n  a@{ shape: task, label: x }\n")
    assert fc.nodes["a"].kind == "task"  # the raw hint only; no BPMN symbol is drawn
    assert 'rx="12"' in m.render_to_svg(
        "flowchart LR\n  a@{ shape: task, label: x }\n", m.DEFAULT_THEME
    )
