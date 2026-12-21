# md-doc-swatches

The example plugin for the md-doc plugin API: a fenced `swatches` block becomes a strip of
colour swatches in PDF, Word and PowerPoint output.

It is small on purpose. It uses every phase-1 hook (a fence renderer, two config keys with
the `replace` and `append` merge strategies, and a lint rule) and imports nothing from
`md_doc` except `md_doc.api`, so it is the pattern to copy when writing a plugin.

- Install: `uv sync` (it is in the default set) or `uv sync --group swatches`.
- Usage, config keys and the plugin API: [handbook › Plugins](../../docs/handbook.md#plugins).
- Tests: `uv run pytest plugins/swatches/tests`.
