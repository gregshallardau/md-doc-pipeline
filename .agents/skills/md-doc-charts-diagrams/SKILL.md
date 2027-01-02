---
name: md-doc-charts-diagrams
description: Add charts, flowcharts and diagrams to md-doc documents and slides — Vega-Lite/Vega `chart` blocks for data (bar, line, pie, maps and the full catalogue), Mermaid diagrams (flowchart, sequence, Gantt, timeline, mind map, ER, state, class, C4, Sankey and more), and md-doc's `:::` figure components (tiers, cards, matrix, process, flow, rings). Use when the user asks for any chart, graph, flowchart, process map, org or architecture diagram, timeline or risk matrix in a document.
compatibility: Needs a checkout or install of md-doc-pipeline (the md-doc command) to lint and build; without one, return the Markdown source unbuilt.
---

# Charts and diagrams in md-doc

## Choose the tool

| Need | Use | Reference |
|------|-----|-----------|
| Numbers: trends, comparisons, shares, maps | ```` ```chart ```` (Vega-Lite as YAML) | [charts.md](references/charts.md) |
| Process, flow, sequence, schedule, structure | ```` ```mermaid ```` | [mermaid.md](references/mermaid.md), [diagram-gallery.md](references/diagram-gallery.md) |
| Flowchart with exact placement, loops, right-angle routing | `::: flow` | [diagram-components.md](references/diagram-components.md) |
| Layered framework, tiers, card row, risk/heat matrix, process with side panels | `::: rings`, `::: tiers`, `::: cards`, `::: matrix`, `::: process` | [diagram-components.md](references/diagram-components.md) |

## Recipe: data chart

1. Pick the chart type from the catalogue in [charts.md](references/charts.md) (every type is
   an official Vega-Lite/Vega example); copy its spec and replace data and field names.
2. Data inline (`data: {values: [...]}`) or `data: {url: file.csv}` relative to the document; the file must be inside the project (no `../` escapes or outside absolute paths).
   Never use remote URLs (they are not fetched).
3. Put only data and encodings in the spec — colours and fonts come from the theme.
4. Needs the charts extra (`uv run md-doc plugins install charts`); without it, or with an invalid spec, the block stays as code
   and the build warns. Build and look at the result.

## Recipe: Mermaid diagram

1. Find the diagram type in the table in [mermaid.md](references/mermaid.md) and start from its
   worked example in [diagram-gallery.md](references/diagram-gallery.md).
2. Keep labels short; quote labels with punctuation (`A["Submit form"]`).
3. Group with `subgraph`, colour with `classDef`/`class`; very tall diagrams are split across
   pages automatically.
4. PDF gets vector SVG with no external service; Word/PowerPoint need `--extra mermaid`
   (cairosvg) or the code block stays as text.

## Recipe: figure component

1. Write a fenced `::: name` block holding YAML options (all optional; defaults are WCAG-AA).
2. Quote any value containing a comma inside `{...}` — otherwise it becomes a new key.
3. Add `caption: "Figure 1.1: …"` to number and list it.
4. `md-doc lint` warns about unknown options, naming the component and line.

## Colours

Charts, Mermaid and components take colours from the theme (`--mddoc-diagram-*` properties,
brand primary first). Change them in the theme, not per diagram — see
[diagram-colours.md](references/diagram-colours.md).

## Rules

- Never invent data to fill a chart; ask for the numbers or leave the chart out.
- Use `chart` for data and Mermaid/components for structure — not a Mermaid `pie` when a
  proper chart is wanted with real axes.
- Build and look at every chart or diagram you add: a valid spec can still read badly.
- Give every chart and diagram a text alternative for screen readers and Word/PowerPoint alt
  text: a chart's `title` (and `description`), Mermaid's `accTitle:` / `accDescr:`, a
  component's `alt:`, or an `<!-- alt: … -->` line right before the fence. Without one a short
  English description is generated ("Pie chart: Sales by region, 4 slices"); write your own
  when the point of the figure is not its type and title. See the authoring skill's
  `accessibility.md`.
