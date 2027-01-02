# md-doc MCP server (planned)

Let's build one: a [Model Context Protocol](https://modelcontextprotocol.io) server so agents can
drive md-doc directly instead of shelling out.

## Initial scope

- **Tools:** `build`, `lint`, `fields`, `new doc` / `new folder`, `export --dry-run`, each a thin
  wrapper over the CLI or its Python API.
- **Resources:** the resolved config for a path, available `[[fields]]`, the theme cascade, and
  the handbook sections (the same split `.agents/skills/` uses).
- **Prompts:** reuse the recipes in `.agents/skills/*/SKILL.md`.

## Rules

- Depends on the core. The core never imports from it.
- No logic of its own that the CLI lacks: if a tool needs something new, add it to the core
  first.
