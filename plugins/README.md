# Plugins

Everything optional lives here. The core (`md_doc/` at the repo root) is the md-doc CLI and
pipeline. It must stay lean and **never imports from `plugins/`**. Plugins depend on the core,
never the other way round.

The design, hook points and migration plan are in [ARCHITECTURE.md](ARCHITECTURE.md).

| Plugin | Status | Kind |
|--------|--------|------|
| [`mcp/`](mcp/README.md) | Planned | MCP server wrapping the CLI |
| [`vscode/`](vscode/README.md) | Planned | VS Code extension |

Planned moves into this folder: Mermaid, charts, BPMN, the PowerPoint builder, the LLM
integration (`feature/llm-integration`), the web editor,
the Neovim plugin and possibly the sync backends.
