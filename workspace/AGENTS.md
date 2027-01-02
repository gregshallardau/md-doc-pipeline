# AGENTS.md

This file provides guidance to AI coding agents (Claude Code, Codex, Gemini CLI, Cursor, Copilot and others) when working inside the `workspace/` folder. You are here to **author documents**, not to modify the pipeline itself.

---

## Your job here

Write `.md` files that the pipeline will build into PDF, Word, or mail-merge templates. You are not modifying pipeline source code. If you need to change how the pipeline works, go to the repo root.

---

## Folder structure

Every company lives in its own folder under `workspace/`. The structure inside is yours to define — nest as deeply as makes sense:

```
workspace/
  acme/
    _meta.yml              ← author, default outputs, sync target
    _pdf-theme.css         ← brand colours and fonts (PDF + Word fallback)
    _docx-theme.css        ← Word-specific overrides (optional)
    _merge_fields.yml      ← available [[fields]] for mail merge
    templates/
      company-header.md    ← reusable header fragment
      legal-footer.md      ← reusable footer fragment
    clients/
      stormfront/
        _meta.yml          ← client, account_manager
        _merge_fields.yml  ← client-specific fields
        proposals/
          q1-proposal.md
    products/
      alpha/
        _meta.yml          ← product, version
        reports/
          may-report.md
```

All `_` prefixed files are config — they cascade down automatically. You never need to repeat a value set in a parent folder.

---

## Three variable types — never mix them up

**`{{ variable }}`** — resolved from `_meta.yml` at build time. Use for values already known when the document is built: `{{ author }}`, `{{ version }}`, `{{ product }}`, `{{ client }}`.

**`[[field_name]]`** — becomes a Word merge field in `.dotx` output. Use for values filled in at send time: `[[contact_name]]`, `[[invoice_total]]`. Only use field names defined in `_merge_fields.yml`.

**`{% include "templates/name.md" %}`** — inserts a shared content block. Only use template names that actually exist in a `templates/` folder at this level or above.

---

## Document frontmatter

Every document starts with a YAML block:

```yaml
---
title: Q1 Project Report
document_type: report
version: "1.0"
status: draft
outputs: [pdf]
cover_page: true
---
```

- **`outputs`** — `pdf`, `docx`, `dotx`, or `pptx`. Multiple: `[pdf, dotx]`. Slide decks (`pptx`) have their own file shape — see `docs/handbook.md#slides` and `docs/handbook.md#slides`
- **`output_filename`** — override the output file name for all formats; Jinja2 variables allowed, extension added automatically
- **`table_col_widths`** — relative column widths for every table, e.g. `[30, 70]` (ignored if the count doesn't match). Per table: put `<!-- col-widths: 30, 70 -->` on the line before it
- **`css_vars`** — per-document CSS custom properties for PDF (`name: value`); a value ending in an image extension is resolved like `header_logo`
- **`output_dir`** — directory to write built outputs into. Cascades from parent `_meta.yml`; override at any folder or document level. CLI `--output` always wins. Supports `~`. Example: `output_dir: /mnt/NAS/Letters/`
- **`cover_page`** — `true` adds a branded cover; `false` starts with the body. Default is `false` — add `cover_page: true` where you want a cover
- **`cover_label`** — text above the title on the cover page. Default: `"Report"`. Set to `"Concept"`, `"Proposal"`, etc.
- **`cover_text_align`** — `left`, `center` or `right`. Default: `"left"`
- **`cover_background`** — cover page background colour. Default: `"white"`
- **`cover_divider`** — show horizontal rule under title. Default: `true`
- **`cover_meta_label`** — label before the author name on cover. Default: `"Prepared by"`
- **`cover_meta_author`** — override the author name shown on cover only. Default: inherits `author`
- **`cover_bar`** — show coloured bar(s) on cover. Default: `true`
- **`cover_bar_position`** — `top`, `bottom`, or `both`. Default: `"top"`
- **`cover_bar_height`** — bar height. Default: `"10mm"`
- **`cover_bar_top_height`** — top bar height (overrides `cover_bar_height`). Default: same as `cover_bar_height`
- **`cover_bar_bottom_height`** — bottom bar height (overrides `cover_bar_height`). Default: same as `cover_bar_height`
- **`cover_bar_logo`** — logo image inside the cover bar (resolved like `header_logo`)
- **`cover_text_on_bar`** — `true` to place cover content inside the top bar. Default: `false`
- **`cover_stripe`** — vertical accent stripe on cover. Default: `false`
- **`cover_stripe_height`** — stripe height. Default: `"120mm"`
- **`cover_stripe_width`** — stripe width. Default: `"6mm"`
- **`cover_footer_text`** — footer text on cover. Default: `"{author} · Confidential"`. Supports `\n` for line breaks
- **`cover_footer_line`** — show border-top line on footer. Default: `true`
- **`cover_footer_color`** — footer text colour
- **`document_type`** — informational label used in the document register
- **`status`** — `draft`, `final`, or `superseded`
- **`header_logo`** — path to a logo image for page headers (resolved from doc dir → ancestors → repo root)
- **`header_logo_position`** — `left`, `center`, or `right`. Default: `right`
- **`header_text`** — text shown in page header on every page
- **`header_text_position`** — `left`, `center`, or `right`. Default: `left`
- **`section_bar`** — `true` to add coloured background bars on H1/H2 headings
- **`section_bar_color`** — bar colour. Default: `"#2563eb"`
- **`section_bar_text_on_bar`** — `true` for white text on coloured bar, `false` for border-top line mode. Default: `true`
- **`section_bar_text_color`** — text colour when text_on_bar is true. Default: `"#ffffff"`
- **`section_bar_headings`** — comma-separated heading tags to style. Default: `"h1,h2"`
- **`page_header_bar`** — `true` to add a solid coloured bar on every content page (not cover)
- **`page_header_bar_color`** — bar colour. Default: `"#2563eb"`
- **`page_header_bar_text_color`** — text colour inside the bar. Default: `"#ffffff"`
- **`page_header_bar_height`** — bar height. Default: `"12mm"`
- **`page_header_bar_padding`** — gap between bar and content. Default: `"6mm"`
- **`page_header_bar_logo`** — single logo in the page header bar (falls back to `header_logo`)
- **`page_header_bar_logo_position`** — `left`, `center`, or `right`. Default: `right`
- **`page_header_bar_logos`** — list of `{path, position}` objects for multi-logo support

PDF-only extras (each optional; full list in `docs/handbook.md#pdf-features`):

- **Document properties** — `description`, `keywords`, `lang` (also drives hyphenation); `pdf_variant: pdf/a-3b` for archival, `pdf/ua-1` for accessible PDFs; `pdf_attach_source: true` embeds the Markdown
- **Navigation** — heading bookmarks are on by default (`pdf_bookmark_depth`); `numbered_headings: true`; `page_footnotes: true`; `[](#heading-id)` links read the heading's text, and `xref_pages: true` adds "(p. N)"
- **Running text** — `header_text` and `footer_*` accept `{title}`, `{chapter}`, `{section}`, `{page}`, `{pages}` (Word too); `header_layout: running` lays logo and text out in one row
- **Layout** — `<!-- columns: 2 -->…<!-- /columns -->` and `<!-- grid: 3 -->…<!-- /grid -->` blocks; `duplex`, `binding_margin`, `chapter_break: recto`; `print_marks`, `bleed`
- **Type and size** — `fonts` (embed brand fonts), `hyphenate`, `tabular_numbers`, `pdf_optimize_images`, `pdf_jpeg_quality`, `pdf_image_dpi`
- **Review marks** — `{++add++}`, `{--delete--}`, `{~~old~>new~~}`, `{==highlight==}{>>comment<<}` in the source; `review_markup: accept` (default) | `reject` | `show` | `simple` | `hybrid`, `review_exports: [clean, simple, hybrid, markup]` for several versions in one build, or `md-doc build --review show` for a review draft (`docs/handbook.md#markdown-review-markup`). Resolve them before marking a document `status: final`
- **Checks** — `pdf_layout_check: true` warns about stranded headings, content past the margin and blank pages

Values already set in a parent `_meta.yml` don't need to be repeated here. Only set what's different or new for this specific document.

---

## Config files

### `_meta.yml`
Set values that apply to everything at this level and below. Only include keys that are new or different from the parent — don't repeat inherited values.

```yaml
# workspace/acme/_meta.yml
author: Acme Corp
outputs: [pdf]

# workspace/acme/clients/stormfront/_meta.yml — only what's new here
client: Stormfront Inc
account_manager: Jane Smith
```

**`brief:`** (with the `llm` plugin, in the default install) says what the documents at this
level are for: audience, tone, house rules, terms to use or avoid. Like any key, the deepest
one wins, so a client folder that sets it replaces the workspace's brief (repeat the house
rules that still apply). **Before writing in a folder, read the `brief` that applies there and
follow it** (`md-doc ai` and the editor's assistant send it with every request). It changes
nothing in the build.

```yaml
# workspace/acme/clients/stormfront/_meta.yml
brief: |
  Fleet insurance for Stormfront. The reader is their CFO: formal and brief.
  UK English; never quote premiums.
```

### `_merge_fields.yml`
Documents the `[[fields]]` available for mail merge at this level. Cascades additively — deeper levels add to parent fields.

```yaml
# workspace/acme/_merge_fields.yml
contact_name: Full name of the primary contact
company: Client company name
sign_off: Closing signatory name

# workspace/acme/clients/stormfront/_merge_fields.yml
client_ref: Client's internal reference number
```

Run `md-doc fields [DIR]` to see all fields available at any folder level.

### `_theme.css`
Optional shared base theme used by **both** PDF and Word. A typical project keeps the brand look here and makes `_pdf-theme.css` a thin file that starts with `@import '_theme.css';`. Pure look defaults (header bar, cover bar, section bar colours and sizes) can be set once as `--mddoc-*` custom properties in `:root`; any YAML key still overrides them (see the root `AGENTS.md`).

### `_pdf-theme.css`
Brand colours and fonts for PDF output. Created by `md-doc theme init` (full theme) or `md-doc theme override` (colour-only override that inherits from a parent theme via `@import`). Commit this file — it is config, not a build output.

Also used as the fallback Word theme when `_docx-theme.css` is absent (see below).

### `_docx-theme.css`
Optional Word-specific CSS overrides for `docx` and `dotx` output. Same format as `_pdf-theme.css`, but only the properties meaningful to python-docx need to be included:

- `body { font-family: ...; font-size: ...pt; }` — body font
- `code { font-family: ...; }` — monospace font
- `h1`–`h4 { color: ...; font-size: ...pt; }` — heading colours and sizes
- `th { background: ...; color: ...; }` — table header shading

**Resolution order:** When building Word output, the pipeline walks from the document directory up to the workspace root. At each level it checks for `_docx-theme.css` first, then the shared `_theme.css`, then `_pdf-theme.css`. The first file found wins — same cascading logic as all other config files. (PDF checks `_pdf-theme.css`, then `_theme.css`.)

**Units:** Word only reads absolute lengths (`pt`, `px`, `mm`, `cm`, `in`) from the rules it consumes. `em`, `rem`, `%` and `calc()` are ignored there and Word falls back to defaults, so use absolute units in body, heading, table, list, form-input and `@page` rules. To bring an older theme up to date, use `docs/theme_upgrade.md`.

If no theme file exists in the hierarchy, Word output uses python-docx default styles.

Commit this file alongside `_pdf-theme.css` — it is config, not a build output.

---

## Commands to use from the repo root

```bash
# Check the environment, then check documents before building
uv run md-doc doctor
uv run md-doc lint workspace/acme/

# Build
uv run md-doc build workspace/acme/
uv run md-doc build workspace/acme/ --format dotx
uv run md-doc build workspace/ --force -j 8   # rebuild everything, 8 in parallel (default is incremental)
uv run md-doc build my-doc/ --theme path/to/_pdf-theme.css  # one-off theme override

# See available merge fields at a folder level
uv run md-doc fields workspace/acme/clients/stormfront/

# Scaffold a new folder or document
uv run md-doc new folder clients/newcorp --in workspace/acme/
uv run md-doc new doc proposal --in workspace/acme/clients/newcorp/

# Create a brand theme
uv run md-doc theme init workspace/acme/
uv run md-doc theme override workspace/acme/products/pulse/
```

---

## Authoring rules

- Use `#` H1 for the document title — this becomes the cover page heading in PDF
- Use `##` H2 for major sections, `###` H3 for subsections
- Recipient-specific data in `.dotx` documents always uses `[[field]]` syntax
- For `.dotx` files, set `cover_page: false` unless the template genuinely needs one
- Run `md-doc lint` before `md-doc build` — it catches broken variables, missing includes, and undefined fields without invoking WeasyPrint

---

## Mermaid Diagrams

Fenced `mermaid` code blocks are automatically rendered to inline SVGs in PDF output. No external tools needed. Diagram colours are auto-themed from the document's `_pdf-theme.css`.

### Flowchart

````markdown
```mermaid
flowchart LR
    A["Step 1"] --> B["Step 2"] -.-> C["Step 3"]
```
````

**Node shapes:** `["rect"]`, `{"diamond"}`, `(["stadium"])`, `("rounded")`, `(("circle"))`, `[("cylinder")]`, `{{"hexagon"}}`, `[["subroutine"]]`

**Edge styles:** `-->` solid, `-.->` dotted, `==>` thick, `---` no arrow

**Labels:** `-- "label" -->` or `-->|"label"|` (pipe syntax)

**Subgraphs:** `subgraph id["Label"]` ... `end`

### Pie Chart

````markdown
```mermaid
pie
    title Budget Breakdown
    "Engineering": 45
    "Marketing": 30
    "Operations": 25
```
````

### Donut Chart

````markdown
```mermaid
donut
    title Time Allocation
    "Coding": 40
    "Meetings": 20
    "Admin": 10
```
````

### Bar Chart

````markdown
```mermaid
bar
    title Monthly Revenue
    x-axis ["Jan", "Feb", "Mar", "Apr"]
    bar [35, 48, 52, 61]
```
````

### Gauge

````markdown
```mermaid
gauge
    title System Health
    value 78
    min 0
    max 100
```
````

### Sequence Diagram

````markdown
```mermaid
sequenceDiagram
    participant Client
    participant API
    Client->>API: Request
    API-->>Client: Response
```
````

### Timeline

````markdown
```mermaid
timeline
    title Product Roadmap
    Q1 2026 : MVP launch
             : User onboarding
    Q2 2026 : API v2
```
````

### Gantt Chart

````markdown
```mermaid
gantt
    title Project Plan
    dateFormat YYYY-MM-DD
    section Design
    Wireframes :a1, 2026-01-06, 10d
    section Dev
    Backend    :b1, after a1, 14d
```
````

### Mind Map

````markdown
```mermaid
mindmap
    root((Central Idea))
        Branch A
            Leaf 1
            Leaf 2
        Branch B
            Leaf 3
```
````

### ER Diagram

````markdown
```mermaid
erDiagram
    USER ||--o{ ORDER : places
    ORDER ||--|{ LINE_ITEM : contains
```
````

### State Diagram

````markdown
```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Review
    Review --> Published
    Published --> [*]
```
````

---

## PDF Forms

Add `pdf_forms: true` to frontmatter to produce an interactive fillable PDF. The output file gets a `-form` suffix automatically: `onboarding.md` → `onboarding-form.pdf`.

```yaml
---
title: Staff Onboarding Form
pdf_forms: true
cover_page: false
---
```

### Field shorthand (preferred)

The `?[...]` shorthand is shorter than HTML, is wrapped in a `<form>` automatically, maps to real Word form fields in `.dotx`, and is checked by `md-doc lint` (unknown types, duplicate names, shorthand without `pdf_forms: true`). Full reference: `docs/handbook.md#forms`.

```markdown
**Full name** ?[text: full_name, required]      (also email, date, number, tel, url)
?[textarea: notes, rows=4]
?[checkbox: agree, required] I agree to the terms
?[yesno: consent]                               (two checkboxes: consent_yes / consent_no)
?[select: department | Engineering | Sales]
?[radio-inline: urgency | Standard | Urgent]
?[signature: applicant_signature]
?[submit Send]

?[box]                                          (bordered application-style grid; cells split on |)
**City** ?[text: city] | **State** ?[text: state]
?[/box]

?[row]                                          (borderless side-by-side cells)
?[signature: sig] | **Date** ?[date: signed_on]
?[/row]
```

Field names must be unique. Form grids and controls take their colours and sizes from the theme (tinted from its primary colour, sized in `em`), so they follow the document's font size. The Word `.docx` keeps the boxes, grids and labels but has no interactive fields or submit button; use `.dotx` for fillable Word.

### Rules for raw HTML fields

- **Wrap raw HTML fields in explicit `<form>` tags.** WeasyPrint does not auto-wrap them — fields outside a `<form>` element will not become interactive. (The `?[...]` shorthand is wrapped for you.)
- **Every field needs a `name` attribute** — it becomes the AcroForm field name in the PDF. Use `snake_case`.
- Set `cover_page: false` for forms — the cover page is rarely useful on a form document.

### Example

```markdown
<form>

**Full name** <input type="text" name="full_name" required>

**Department**
<select name="department">
  <option value="">— Select —</option>
  <option value="engineering">Engineering</option>
  <option value="sales">Sales</option>
</select>

**Notes**
<textarea name="notes" rows="4"></textarea>

**I confirm the above is correct**
<input type="checkbox" name="confirmed"> Yes

</form>
```

### Supported field types

| HTML element | PDF field type |
|---|---|
| `<input type="text">` | Text field (`maxlength`, `required` honoured) |
| `<input type="date">` | Text field with date hint |
| `<input type="number">` | Text field with numeric hint |
| `<input type="checkbox">` | Checkbox |
| `<input type="radio" name="x" value="y">` | Radio group (all same `name` = one group) |
| `<select>` | Dropdown |
| `<textarea>` | Multiline text (`rows` controls height) |
| `<input type="submit">` | Submit button |

### What NOT to do with forms

- Do not use `outputs: [formpdf]` — the output type is still `pdf`. The `pdf_forms: true` flag is what activates interactive fields.
- Do not omit `<form>` tags — fields outside a `<form>` render as static content with no interactivity.
- Do not omit the `name` attribute — WeasyPrint silently ignores nameless fields.

---

## What NOT to do

- Do not modify anything in `md_doc/`, `tests/`, or the root `pyproject.toml` — that is pipeline code
- Do not create files named `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `README.md`, or `CHANGELOG.md` inside workspace projects — the build system skips them and they will confuse future authors
- Do not invent `{{ variable }}` names — only use names confirmed to exist in the `_meta.yml` cascade
- Do not invent `[[field]]` names — only use names defined in a `_merge_fields.yml` file
- Do not invent `{% include %}` paths — only use templates that actually exist
