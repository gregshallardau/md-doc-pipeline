# md-doc VS Code extension (planned)

Let's build one: the VS Code counterpart to the Neovim plugin.

## Initial scope

- Preview `{% include %}` fragments and resolve `{{ variables }}` inline (parity with
  the Neovim plugin).
- Run `md-doc lint` on save and show the results as diagnostics.
- Commands: build the current document, open the output, show available `[[fields]]`.
- Syntax highlighting for `?[...]` form fields, CriticMarkup, `<!-- slide -->` directives and
  fenced diagram languages. The grammar should come from what the installed plugins register,
  not a hard-coded list.

## Rules

- TypeScript, not a uv workspace member.
- Talks to md-doc only through the CLI (or the MCP server), never by importing Python.
