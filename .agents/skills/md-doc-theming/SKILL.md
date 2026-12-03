---
name: md-doc-theming
description: Brand and style md-doc output — create or override a theme (`_theme.css`, `_pdf-theme.css`, `_docx-theme.css`), `--mddoc-*` brand properties, `css_vars`, fonts, page size and margins, cover pages and cover layouts, page headers and footers, header bars, section heading bars, logos, Word/PDF parity, and upgrading an old theme. Use when the user asks to change how documents look rather than what they say.
compatibility: Needs a checkout or install of md-doc-pipeline (the md-doc command) to lint and build; without one, return the Markdown source unbuilt.
---

# Theming and page furniture

## Where things go

- **Look** (colours, fonts, sizes, page geometry, bar colours) → theme CSS, ideally the shared
  `_theme.css`; `--mddoc-*` custom properties hold brand defaults.
- **Toggles and content** (`cover_page`, `page_header_bar`, footer text, logo choice) → YAML
  in `_meta.yml` or frontmatter, which also overrides any `--mddoc-*` default.
- The deepest folder with a theme file wins. PDF reads `_pdf-theme.css` → `_theme.css`;
  Word reads `_docx-theme.css` → `_theme.css` → `_pdf-theme.css`.

## Recipe: new brand theme

1. `md-doc theme init <workspace>/` with the user's colours, fonts, page size and cover choice
   (never invent brand values).
2. Move shared brand rules into `_theme.css` and start `_pdf-theme.css` with
   `@import '_theme.css';`. Create `_docx-theme.css` only where Word must differ.
3. Build one representative document to PDF and Word and compare.

## Recipe: different colour for one client or product

`md-doc theme override <folder>/` writes a colour-only override for that subtree.

## Recipe: cover, headers and footers

1. Start from a layout in "Cover layout recipes" in
   [page-furniture.md](references/page-furniture.md) (classic, minimal, branded, bold,
   executive) and set `cover_page: true` plus its keys.
2. Headers: `header_logo`, `header_text`; footers: `footer_left|center|right`; coloured bar:
   `page_header_bar: true` (+ `page_header_bar_logos`); heading bars: `section_bar: true`.
3. Logos are resolved doc folder → ancestors → repo root; keep them inside the project.
4. Lint and build both PDF and Word; check the cover and the first content page.

## Recipe: one document needs a different asset or value

Use `css_vars` in its frontmatter (image values resolve through the asset cascade) instead of
copying the theme. For a one-off build: `md-doc build doc/ --theme path/_pdf-theme.css`.

## Recipe: modernise an old theme

Follow [theme-upgrade.md](references/theme-upgrade.md) step by step: brand values are never
changed, only moved; compare builds before and after.

## Rules

- Commit theme files; they are configuration.
- Check what Word honours ([themes.md](references/themes.md) "What Word reads",
  [word-and-pdf.md](references/word-and-pdf.md)) before promising a look in both formats.
- Diagram and chart colours: `--mddoc-diagram-*`, see the `md-doc-charts-diagrams` skill.

## References

| File | Read when |
|------|-----------|
| [themes.md](references/themes.md) | Theme files, cascade, `--mddoc-*`, `css_vars`, page setup, what Word reads, quick recipes |
| [page-furniture.md](references/page-furniture.md) | Every cover, bar, stripe, footer, header and section-bar key, with layout recipes |
| [word-and-pdf.md](references/word-and-pdf.md) | What is kept in step between Word and PDF, and known differences |
| [theme-upgrade.md](references/theme-upgrade.md) | Upgrading an existing theme |
