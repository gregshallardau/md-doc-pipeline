# Plugins

Everything optional lives here. The core (`md_doc/` at the repo root) is the md-doc CLI and
pipeline. It must stay lean and **never imports from `plugins/`**. Plugins depend on the core,
never the other way round, and import only `md_doc.api`.

How to install, use and write plugins: [handbook › Plugins](../docs/handbook.md#plugins). The
design, hook points and migration plan are in [ARCHITECTURE.md](ARCHITECTURE.md). Tracking
issues: #100 (golden-output tests, first), #101 (phase 1), #102 (guided setup), #96 (docs site),
under the umbrella #94.

| Plugin | Status | Kind |
|--------|--------|------|
| [`mermaid/`](mermaid/README.md) | Available (default install) | Python, uv workspace member: ```` ```mermaid ```` diagrams, the `bpmn` type included |
| [`swatches/`](swatches/README.md) | Available (example) | Python, uv workspace member: ```` ```swatches ```` colour strips |
| [`llm/`](llm/README.md) | Available (opt-in install; off until `llm: true`) | Python, uv workspace member: `md-doc ai`, `<!-- ai: -->` generation, the `brief` key, the editor's AI assistant |
| [`mcp/`](mcp/README.md) | Planned | MCP server wrapping the CLI |
| [`vscode/`](vscode/README.md) | Planned | VS Code extension |

Python plugins are uv workspace members listed explicitly in the root `pyproject.toml`
(`[tool.uv.workspace] members`) and share its single `uv.lock`. Non-Python plugins (Neovim,
VS Code) are not members.

Install and remove them with `uv run md-doc setup` (a checklist), `uv run md-doc plugins
install NAME` or the browser editor's Plugins menu. Each plugin's `pyproject.toml` describes
it for those (`project.description` and `[tool.md-doc.setup]`).

Planned moves into this folder: charts, the PowerPoint builder, the web editor, the Neovim plugin and possibly the sync backends.
The `bpmn` diagram type (#85) is part of the Mermaid renderer and moved with it; a separate
BPMN plugin for modeler files (`.bpmn` XML) is still an open question in
[ARCHITECTURE.md](ARCHITECTURE.md).
