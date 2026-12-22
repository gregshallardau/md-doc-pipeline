---
name: md-doc-authoring
description: Write a new md-doc document from a draft, notes or a brief — a report, proposal, letter, policy or handbook built to PDF or Word. Covers frontmatter, the config cascade, `{{ variables }}`, `{% include %}` fragments, Jinja logic, Markdown features (tables, callouts, footnotes, maths, images, page breaks, sections, alignment) and PDF-only features. Use whenever the user wants document content written or converted into md-doc Markdown.
compatibility: Needs a checkout or install of md-doc-pipeline (the md-doc command) to lint and build; without one, return the Markdown source unbuilt.
---

# Authoring md-doc documents

## Recipe: turn a draft into a document

1. **Find the context.** If repository tools are available, read the target folder's
   `_meta.yml` chain, theme, `templates/` and `_merge_fields.yml` (`md-doc fields <dir>`).
   Without project context, write a standalone file with `outputs: [pdf]` and
   `cover_page: false`.
2. **Frontmatter** — set only what is new or different from the parent `_meta.yml`s:
   usually `title`, plus `outputs`, `cover_page`, `author`, `date` when needed
   ([authoring.md](references/authoring.md)).
3. **Structure** — one `# H1` (the title; the cover title when `cover_page: true`), `## H2`
   for major sections, `### H3` below. Headings never force page breaks; use
   `<!-- pagebreak -->` and `<!-- sectionbreak: landscape|portrait -->`
   ([markdown.md](references/markdown.md)).
4. **Body** — tables, callouts, definition lists, footnotes, `$maths$`, images relative to
   the document. For charts and diagrams use the `md-doc-charts-diagrams` skill. Keep it
   accessible: alt text on every informative image (`![What it shows](file.png)`), no skipped
   heading levels, link text that names the destination, a header row on data tables, and an
   `<!-- alt: … -->` line before a diagram whose generated description is not enough
   ([accessibility.md](references/accessibility.md)).
5. **Reuse** — `{{ variable }}` for values defined in the cascade, `{% include "x.md" %}` for
   shared wording, conditions/loops/macros for variants
   ([templates-and-logic.md](references/templates-and-logic.md)).
6. **Validate** — `md-doc lint --render <file>` then `md-doc build <file-or-folder>`; open the
   output. Fix the `accessibility:` warnings lint reports (or say why one stays, such as a
   signature-block table). Without tools, return the source and say it was not built.

## Rules (from the handbook's agent preamble)

- Return one complete `.md` file in a fenced block (use a longer outer fence when it contains
  code fences), or save it when file edits were requested.
- Preserve source facts, names, figures, dates, caveats and obligations. Improve structure;
  do not invent content. Keep known values as text unless a reusable template is requested.
- Use only defined Jinja variables and confirmed includes and assets. New standalone
  variables go in the document's frontmatter. Ask for essential missing facts; omit unknown
  optional metadata rather than leaving placeholders.
- `[[fields]]` only for requested Word templates and `?[...]` only for requested forms
  (`md-doc-forms-templates` skill). Do not turn a letter into a blank template unasked.
- Keep supplied branding and defaults. Ask one concise question only when an ambiguity
  blocks a usable result.
- Jinja runs everywhere, code blocks included: print literal `{{`/`}}` as `{{ '{{' }}` and
  `{{ '}}' }}` — see "Showing Jinja syntax and literal braces" in
  [templates-and-logic.md](references/templates-and-logic.md).
- Live documents go in `workspace/`, not `examples/`.

## Recipe: PDF-only polish

Bookmarks, PDF/A or PDF/UA, numbered headings, page-bottom footnotes, running titles,
columns and grids, facing pages and print marks are one config key each — see
[pdf-features.md](references/pdf-features.md). Check what Word does with each key in the
`md-doc-theming` skill's `word-and-pdf.md`.

## References

| File | Read when |
|------|-----------|
| [authoring.md](references/authoring.md) | Document shape, frontmatter, cascade, variable types, maths, incremental builds |
| [markdown.md](references/markdown.md) | Every Markdown feature: callouts, captions, tables, images, page/section breaks, alignment |
| [templates-and-logic.md](references/templates-and-logic.md) | Variables, includes, conditions, loops, macros, filters, literal braces, format differences |
| [pdf-features.md](references/pdf-features.md) | WeasyPrint extras, one key each |
| [accessibility.md](references/accessibility.md) | Alt text, diagram descriptions, tagged PDF / PDF/UA, lint checks, `lang`, contrast |
