---
name: md-doc-slides
description: Create PowerPoint slide decks with md-doc from Markdown — deck-first structure, slide splitting, section/columns/stat/quote/image/center layouts, per-slide backgrounds, speaker notes, brand master templates. Use when the user asks for a deck, presentation, slides, pitch or quarterly review, or to turn a document or notes into slides.
compatibility: Needs a checkout or install of md-doc-pipeline (the md-doc command) to lint and build; without one, return the Markdown source unbuilt.
---

# Slide decks (`pptx`)

## Recipe: raw content to a deck

1. **Setup** (frontmatter or the deck folder's `_meta.yml`): `outputs: [pptx]`,
   `slide_size: "16:9"` (quoted), `slide_split: h2` (default), optional `pptx_template`.
2. **Skeleton** — `# Title` → title slide (with `product`/`author`/`date`); later `# H1` →
   section dividers; each `## H2` → one content slide.
3. **One idea per slide.** 3–6 short bullets; move detail, sources and caveats into
   `<!-- notes: … -->` speaker notes rather than dropping them.
4. **Layouts** — put a directive on its own line, blank lines around it; the next heading
   titles that slide:
   - `<!-- slide: section background=#1b4f72 -->` divider
   - `<!-- slide: columns -->` with `<!-- col -->` between 2–4 columns
   - `<!-- slide: stat -->` bullets like `- **47%** revenue growth`
   - `<!-- slide: quote -->` with `— Name` attribution
   - `<!-- slide: image -->` picture, chart or Mermaid fills the body
   - `<!-- slide: center -->` single statement
   - `<!-- slide -->` forces a plain break; `background=#hex` works on any directive.
5. **Build** `md-doc build <deck> --format pptx`, open it; if a slide auto-shrank, split it.

Worked example: `examples/blueshift/decks/quarterly-review.md`.

## Rules

- Write deck-first; do not push a print document (letterheads, legal blocks) through as-is.
- Do not invent metrics, quotes or images to fill a layout. Use `stat` only with real numbers.
- Review marks are applied (accepted) in decks; `[[fields]]` and forms do not apply.
- Charts and Mermaid embed as PNG (needs `--extra charts` / `--extra mermaid`) — see the
  `md-doc-charts-diagrams` skill.

## Reference

[slides.md](references/slides.md) — setup, segmentation, every layout directive, tips.
