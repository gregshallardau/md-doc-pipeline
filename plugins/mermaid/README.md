# md-doc-mermaid

Mermaid diagrams for md-doc: a fenced `mermaid` block becomes a branded diagram in PDF,
Word and PowerPoint output. Flowcharts (with BPMN elements), sequence, class, state, ER,
Gantt, pie, timeline, mind map and the other supported types are parsed and drawn in pure
Python, with no browser and no rendering service.

The plugin imports nothing from `md_doc` except `md_doc.api`. The diagram theme, design
tokens and text measurement it uses are core (`md_doc.api`), shared with charts, tables and
every builder.

- Install: `uv sync` (it is in the default set) or `uv sync --group mermaid`. Word and
  PowerPoint pictures also need `cairosvg` (`uv sync --extra mermaid`).
- Without it, a `mermaid` block stays a code block, the build warns once and `md-doc lint`
  names the plugin to install.
- Syntax and diagram types: [handbook › Mermaid diagrams](../../docs/handbook.md#markdown-diagrams-mermaid);
  colours: [handbook › Diagram colours](../../docs/handbook.md#themes-diagram-colours).
- Python: `from md_doc_mermaid.render import render_to_svg, render_to_svgs`. The old
  `md_doc.mermaid` path still works for one minor release, with a `DeprecationWarning`.
- Tests: `uv run pytest plugins/mermaid/tests`.
