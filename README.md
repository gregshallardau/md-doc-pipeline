---
title: md-doc-pipeline
outputs: [pdf]
cover_page: false
---

{% raw %}
# md-doc-pipeline

A Markdown → PDF / DOCX / DOTX / PPTX document pipeline with cascading config, Jinja2 template composition, merge field support, and pluggable cloud sync.

Built for document-heavy workflows — proposals, project reports, compliance documents, contracts, and slide decks — where content lives in Markdown, is assembled from reusable fragments, and is published to multiple formats.

---

## Features

- **Cascading `_meta.yml` config** — inherit settings from parent directories, override at any folder or document level
- **Jinja2 renderer** — compose documents from reusable fragments with `{% include %}` and `{{ variable }}` substitution, plus conditions, loops, macros and totals (`{% if %}`, `{% for %}`; [logic in templates](docs/handbook.md#markdown-logic-in-templates))
- **Merge field support** — `[[field_name]]` in Markdown becomes a Word `«MERGEFIELD»` in `.dotx` output for downstream mail merge
- **PDF output** — WeasyPrint builder with branded cover page, headers, footers, and pagination
- **Print-grade PDF** — bookmarks, PDF/A, PDF/UA and PDF/X variants, embedded fonts, files and source, hyphenation, numbered headings, page-bottom footnotes, running chapter titles, columns and grids, facing pages with recto chapter starts, crop marks and bleed, and layout checks ([PDF features](docs/handbook.md#pdf-features))
- **Review markup** — CriticMarkup (`{++add++}`, `{--delete--}`, `{~~old~>new~~}`, `{==highlight==}{>>comment<<}`) in the source; builds accept, reject or show it, with real Word tracked changes and comments, and `md-doc extract` brings Word edits back ([review markup](docs/handbook.md#markdown-review-markup))
- **DOCX output** — python-docx builder for copy-to-email Word documents
- **DOTX output** — Word merge template builder; your other application fills the fields
- **PPTX output** — python-pptx slide builder with a deck-first authoring schema: headings segment into slides, plus layout directives for section dividers, multi-column bodies, big-number stat tiles, pull-quotes, image showcases, per-slide backgrounds, and speaker notes ([slides guide](docs/handbook.md#slides))
- **Cascading themes** — `_pdf-theme.css`, shared `_theme.css` and Word-only `_docx-theme.css` at any folder level; deepest wins. `md-doc theme init` generates a full theme, `md-doc theme override` a colour-only override, and `--mddoc-*` custom properties set brand defaults in CSS ([theming guide](docs/handbook.md#themes))
- **Fillable PDF forms** — `pdf_forms: true` with a `?[text: name]` shorthand, bordered `?[box]` grids, signatures and Yes/No pairs; the same source gives real Word form fields in `.dotx` ([forms guide](docs/handbook.md#forms))
- **Diagrams and maths** — Mermaid flowcharts, charts, Gantt, sequence, mind map, ER and state diagrams, plus LaTeX equations, in PDF and Word ([Markdown reference](docs/handbook.md#markdown))
- **Export and extract** — `md-doc export` builds only the notes marked `export: true` ([export guide](docs/handbook.md#exporting)); `md-doc extract` turns Word, PowerPoint, Excel, HTML or PDF back into Markdown, keeping merge fields as `[[fields]]` ([extraction guide](docs/handbook.md#extracting))
- **Editors** — a browser editor with live preview ([md-doc-web-editor](md-doc-web-editor/README.md), [Filament plugin](https://github.com/gregshallardau/filament-md-doc)) and a [Neovim plugin](nvim-plugin/README.md) that resolves includes and variables inline
- **Merge field schema** — `_merge_fields.yml` at any level defines and documents available `[[fields]]`, cascading upward
- **Document register** — JSON + Markdown index of all built outputs for audit trails
- **Pluggable sync** — push outputs to Azure File Share, AWS S3, or a local path
- **Plugins** — optional features live in `plugins/` and register fenced blocks, config keys and lint checks through a small versioned API (`md_doc.api`); installed from a checkout with `md-doc setup`, `md-doc plugins install` or the editor's Plugins menu ([plugins guide](docs/handbook.md#plugins))
- **CI-ready** — reusable GitHub Actions workflow template

### Screenshots

Markdown source on the left, the generated PDF on the right, in the [browser editor](md-doc-web-editor/README.md). Documents are from [`examples/feature-showcase`](examples/feature-showcase/).

**Branded cover page and repeating header bar, driven by frontmatter**

![Editor showing cover-page frontmatter beside the rendered branded cover](docs/images/editor-cover.png)

**Typography, tables and maths**

![Editor showing Markdown beside a PDF with a quote, lists, a styled table and an equation](docs/images/editor-tables.png)

**Fillable PDF forms from `?[...]` shorthand**

![Editor showing form shorthand beside the rendered fillable form](docs/images/editor-forms.png)

--- | --- |
| ![Branded cover page with logo, title and footer](docs/images/cover-page.png) | ![Page with headings, a quote, lists, a styled table and an equation](docs/images/typography-tables.png) |

![Built-in Mermaid rendering: pie, donut, sequence and mind map diagrams](docs/images/diagrams.png)

---

## Installation

**Prerequisites:**
- Python 3.11+
- [uv](https://docs.astral.sh/uv/getting-started/installation/) package manager
- PDF generation requires WeasyPrint system libraries — see the [WeasyPrint docs](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html#installation) for platform setup.

**Verified on Windows 11 (16 Oct 2026).** Install from a checkout, `md-doc doctor`, and PDF and Word (`.docx`) builds, including Mermaid diagrams in Word via the `[mermaid]` extra, all work on Windows 11. The browser editor (`md-doc-edit`) also works on Windows 11: opening, editing and saving files were confirmed on 17 Oct 2026. On Windows, WeasyPrint needs GTK/Pango (for example MSYS2: `pacman -S mingw-w64-x86_64-pango`) with its `bin` folder in `WEASYPRINT_DLL_DIRECTORIES`. The `[mermaid]` extra also needs Cairo on `PATH`, and `PYTHONUTF8=1` avoids `cp1252` encoding errors.

**Option A: install a release (no clone).** Each [GitHub release](https://github.com/gregshallardau/md-doc-pipeline/releases) carries a wheel. md-doc is not published to PyPI.

```bash
uv tool install https://github.com/gregshallardau/md-doc-pipeline/releases/download/v0.4.0/md_doc_pipeline-0.4.0-py3-none-any.whl
md-doc doctor

# With optional extras (azure, s3, mermaid, charts):
uv tool install "md-doc-pipeline[azure,s3,mermaid,charts] @ https://github.com/gregshallardau/md-doc-pipeline/releases/download/v0.4.0/md_doc_pipeline-0.4.0-py3-none-any.whl"
```

`pip install <wheel URL>` works the same way inside a virtual environment. The released wheel is the core only: the browser editor, the Neovim and Filament plugins and the md-doc plugins under `plugins/`, including the Mermaid diagram renderer, are installed from a checkout (below; a plain `uv sync` installs them). From the wheel alone, `mermaid` blocks stay code blocks.

**Option B: from a checkout** (for development, the editors and the example projects):

```bash
git clone https://github.com/gregshallardau/md-doc-pipeline
cd md-doc-pipeline

# Linux / macOS
./init.sh
source .venv/bin/activate

# Windows
init.bat
.venv\Scripts\activate
```

The init script checks prerequisites, installs uv if needed, creates the virtual environment, installs md-doc with the browser editor and the default plugins, and on Linux offers WeasyPrint's system libraries. Then it hands over to **`md-doc setup`**: a checklist of the plugins and optional features this checkout offers, each with a one-line description and what it installs (size and system libraries). Pick what you want; setup installs it in one `uv sync` and finishes with `md-doc doctor`.

```bash
uv run md-doc setup                      # the checklist again: add or remove items any time
uv run md-doc setup --with mermaid,charts  # no questions (scripts, CI); or --all
uv run md-doc plugins list               # what is offered and what is installed
uv run md-doc plugins install llm        # one at a time; md-doc plugins remove llm
```

Nobody needs to remember `uv sync --group …` or `--extra …` combinations: `md-doc setup` and `md-doc plugins` keep what is already installed and add or remove only what you name ([setup](docs/handbook.md#commands-setup), [plugins](docs/handbook.md#commands-plugins)). Without the init script: `uv sync`, then `uv run md-doc setup`.

### Browser editor

The editor is installed by default (`editor` in `md-doc setup`). Start it from the repository root:

```bash
uv run --offline --no-sync md-doc-edit --no-browser
```

Open http://127.0.0.1:8765/. `--offline --no-sync` launches the installed
environment without dependency downloads or syncing. If you sync by hand with
`--no-default-groups`, include `--group editor` to keep the editor. Its **Plugins** menu (the plug button in the header) installs and removes plugins the same way as `md-doc setup`, while the editor listens on `127.0.0.1`. Activation is optional. For activated commands: `source .venv/bin/activate`
(Linux/macOS), `.\.venv\Scripts\Activate.ps1` (PowerShell), or
`.venv\Scripts\activate.bat` (Command Prompt), then run
`md-doc-edit`. See the [editor guide](md-doc-web-editor/README.md) for details.


---

## Repo layout

```
workspace/                  ← all live client/company projects
  acme/
    _meta.yml
    _theme.css
    _merge_fields.yml
    templates/
    clients/
      stormfront-inc/
        _meta.yml
        _merge_fields.yml
        proposals/
          q1-proposal.md
examples/                   ← reference examples
md_doc/                     ← pipeline source code
tests/
```

All `_` prefixed files (`_meta.yml`, `_theme.css`, `_merge_fields.yml`) are pipeline config — **commit them**. Built outputs (`*.pdf`, `*.docx`, `*.dotx`) are gitignored.

---

## Getting Started

**Author a draft with an agent:** paste the entire [handbook](docs/handbook.md)
into your agent with your draft and the output you want. It includes the rules for documents,
forms, Word templates and decks in one file; project config is optional. Save the returned
Markdown in your project folder, then lint and build it. Or let md-doc drive the model
itself: with the `llm` plugin (`md-doc plugins install llm`), `llm: true` and an endpoint
(OpenAI-compatible, Anthropic, or your Claude Code / Codex login), `md-doc ai draft`, `review`,
`fix`, `ask` and `agent` read your project, write the document, then lint and build it
([LLM integration](docs/handbook.md#llm)). A `brief:` key in `_meta.yml` tells people and the
model what each folder's documents are for. Agents with skills support can use
the [agent skills pack](.agents/skills/README.md) instead: the same handbook split into task
recipes (workspaces, authoring, editing, charts and diagrams, forms and templates, slides,
theming) that load only the part a task needs.

### 1. Set up your first project

```bash
# Create a branded project folder and theme
md-doc theme init workspace/acme/

# Create your first document
md-doc new doc proposal --in workspace/acme/

# Build it
cd workspace/acme/
md-doc build
```

This generates `proposal.pdf` — a branded, professional document with cover page, headers, footers, and pagination.

### 2. Choose your output format

| Format | Best for | Features |
|---|---|---|
| **PDF** | Reports, proposals, final documents | Branded cover pages, custom themes, professional formatting |
| **DOCX** | Documents to email or edit in Word | Editable format, preserves formatting, good for drafts |
| **DOTX** | Fillable templates, mail merge | `[[field_name]]` becomes Word Text Form Field (default) or MERGEFIELD |
| **PPTX** | Slide decks, quarterly reviews, pitches | Deck-first schema: section/columns/stat/quote/image/center layouts, per-slide backgrounds, speaker notes ([guide](docs/handbook.md#slides)) |
| **PDF Forms** | Interactive surveys, intake forms, applications | `<input>`, `<select>`, `<textarea>` become fillable form fields |

See the [handbook](docs/handbook.md) for authoring rules and examples for every format.

### 3. Common commands

```bash
# Build all documents
md-doc build workspace/acme/

# Build only PDFs
md-doc build workspace/acme/ --format pdf

# Check documents before building
md-doc lint workspace/acme/

# Sync to cloud storage
md-doc sync workspace/acme/ --backend azure

# Generate a document register
md-doc register workspace/acme/
```

**→ [md-doc handbook](docs/handbook.md)** — the complete documentation in one file.

---

## Configuration cascade

Every `_meta.yml` from the repo root down to the document is merged — deeper files override shallower ones. Document YAML frontmatter overrides everything.

```
workspace/acme/_meta.yml              author, outputs, sync_target
  clients/stormfront/_meta.yml        client, account_manager
    projects/website/_meta.yml        project, version, status
      q1-report.md  (frontmatter)     title, document_type
```

All merged keys are available as `{{ variable }}` in document bodies.

### Common config keys

```yaml
title: My Document
product: Alpha Initiative
document_type: project_report     # informational — used in register
version: "2.0"
status: draft                     # draft | final | superseded
author: Acme Corp
date: 1 May 2026

outputs: [pdf, dotx]              # pdf | docx | dotx | pptx — default: [pdf]
output_filename: "Alpha-Report"  # override output filename (all formats; extension is added)
output_dotx: Alpha-Template.dotx
output_dir: /path/to/output/      # route built files here (cascades from _meta.yml; CLI --output overrides)
cover_page: false                 # default false — set true to add a branded cover
cover_label: Report               # text above cover title (default: "Report")

header_logo: assets/logo.png      # logo in page header (resolved doc dir → repo root)
header_logo_position: right       # left | center | right (default: right)
header_text: "Acme Corp"          # text in page header
header_text_position: left        # left | center | right (default: left)

pdf_theme: path/to/_theme.css # explicit theme override (optional)
include_md_in_share: false        # sync source .md files too?

sync_target: azure                # azure | s3 | local
sync_config:
  # Azure
  connection_string_env: AZURE_STORAGE_CONNECTION_STRING
  share_name: report-docs
  remote_dir: projects/2026

  # S3
  bucket: my-docs-bucket
  prefix: projects/2026/

  # Local
  path: /mnt/shared/docs/
```

---

## Document authoring

### Build-time variables (Jinja2)

Resolved from `_meta.yml` cascade + frontmatter at build time:

```markdown
---
title: Project Report — {{ product }}
client: Stormfront Inc
report_date: 1 May 2026
---

Dear {{ client }},

Please find the report for **{{ product }}** as at {{ report_date }}.
```

### Word template fields (for `.dotx` output)

`[[field_name]]` passes through Jinja2 untouched and becomes a Word field in the `.dotx` file. The field type is controlled by `dotx_field_type`:

- **`form`** (default) — Word Text Form Field with Bookmark = field name. Open the `.dotx` in Word, tab through fields, fill in values, save. No mail merge required.
- **`merge`** — Classic Word `«MERGEFIELD»`. Supply a data source via Word → Mailings → Start Mail Merge.

```markdown
Dear [[contact_name]],

Thank you for choosing [[company]] for your [[project]] needs.
We have prepared this proposal specifically for [[client]].
```

Both syntaxes can coexist in the same document:

```markdown
This is version {{ version }} of our proposal for [[client]].
```

- `{{ version }}` — resolved from `_meta.yml` at build time
- `[[client]]` — becomes a Word merge field in the `.dotx`

### Including shared fragments

```markdown
{% include "templates/org-header.md" %}

# {{ title }}

Body content here...

{% include "templates/confidentiality-footer.md" %}
```

Fragment search order (deepest match wins):
1. Document's own directory
2. `templates/` next to the document
3. `templates/` in each ancestor directory (deepest first)
4. `templates/` at the repo root

---

## Merge field schema

Define available `[[fields]]` at any directory level in `_merge_fields.yml`. Files cascade upward — deeper levels add to the parent's fields.

```yaml
# workspace/acme/_merge_fields.yml
contact_name: Full name of the primary contact
company: Client company name
sign_off: Closing signatory name

# workspace/acme/clients/stormfront/_merge_fields.yml
account_manager: Assigned account manager
client_ref: Client's internal reference number

# workspace/acme/projects/website/_merge_fields.yml
item_1: First line item description
item_1_price: First line item price
delivery_date: Agreed delivery date
```

A document at the `website` level has all fields from all three files available.

---

## PDF themes

`_theme.css` controls the visual output for PDF. Place one at any directory level — the deepest one wins, mirroring `_meta.yml` cascade.

### Create a full brand theme

```bash
md-doc theme init workspace/acme/
```

Asks for org name, primary colour, accent colour, fonts, and page size. Writes a complete `_theme.css` and a starter `_meta.yml`.

### Create a sub-brand override

```bash
md-doc theme override workspace/acme/products/pulse/
```

Finds the nearest parent `_theme.css` automatically, asks only for the colours that differ, and writes a minimal file using CSS `@import`:

```css
/* Pulse Monitor — brand colour overrides */
@import "../../_theme.css";

.cover-bar    { background: #7d3c00; }
.cover-stripe { background: #e67e22; }
h1            { color: #7d3c00; }
h2            { color: #d06e18; }
/* ... */
```

### Cover page

Controlled per document or folder:

```yaml
cover_page: true   # branded cover with title, author, date
cover_page: false  # default — body only, no cover
```

---

## DOTX Word templates

When `outputs` includes `dotx`, the builder produces a `.dotx` Word Template file. By default, `[[field]]` markers become Word Text Form Fields with Bookmark = field name — directly fillable in Word without a mail merge. Set `dotx_field_type: merge` for classic MERGEFIELDs.

```yaml
# _meta.yml
outputs: [dotx]
```

```markdown
---
title: [[client]] Proposal
outputs: [dotx]
cover_page: false
---

Dear [[contact_name]],

| Service | Description | Price |
|---------|-------------|-------|
| [[item_1]] | [[item_1_desc]] | [[item_1_price]] |

Regards,
[[sign_off]]
[[sign_off_title]]
```

The `.dotx` file is ready to open in Word — tab through the Text Form Fields and fill in values directly. Add `dotx_field_type: merge` to your `_meta.yml` if you need classic MERGEFIELDs for a mail merge data source instead.

---

## CLI reference

| Command | Purpose |
|---------|---------|
| `md-doc build [ROOT]` | Build to PDF / DOCX / DOTX / PPTX (`-o`, `-f`, `-t`, `-j`, `--force`, `--strict`, `--dry-run`, `-w`) |
| `md-doc lint [ROOT]` | Check documents without rendering (`--render`, `--fix`, `-w`) |
| `md-doc fields [DIR]` | List the `[[merge fields]]` available at a folder |
| `md-doc new folder NAME` / `new doc NAME` | Scaffold a folder (with `_meta.yml`) or a document (`--in DIR`) |
| `md-doc theme init [DIR]` / `theme override [DIR]` | Write a full `_pdf-theme.css`, or a colour-only override of the parent theme |
| `md-doc export [SOURCE]` | Build only notes marked `export: true` (`--tag`, `-o`, `-f`, `-w`) |
| `md-doc extract FILE` | Convert a Word, PowerPoint, Excel, HTML or PDF file to Markdown |
| `md-doc sync [ROOT]` | Upload built files to Azure, S3 or a folder (`-b`, `--dry-run`, `-w`) |
| `md-doc register [ROOT]` | Write `register.json`, `.md` and `.csv` |
| `md-doc workspaces` | List named remote workspaces |
| `md-doc doctor` | Check Python, dependencies, WeasyPrint libraries and optional extras |

Global options go before the subcommand: `--debug`, `--quiet`, `--log-level LEVEL`, `--version`.
Every command and option, the remote-workspaces file and the environment variables are in the
[CLI reference](docs/handbook.md#commands).

---

## Documentation

[The md-doc handbook](docs/handbook.md) is the single guide for authoring, Markdown,
forms, slides, themes, configuration, commands, export, extraction and troubleshooting.
Read it directly or paste the entire file into an agent with your draft.

Workspace setup is covered in the handbook. Theme maintenance has its own
[theme upgrade guide](docs/theme_upgrade.md).

### Agent skills pack

[`.agents/skills/`](.agents/skills/README.md) holds seven [Agent Skills](https://agentskills.io)
built from the handbook — `md-doc-workspace`, `md-doc-authoring`, `md-doc-editing`,
`md-doc-charts-diagrams`, `md-doc-forms-templates`, `md-doc-slides` and `md-doc-theming`. Each is
a short recipe plus the handbook sections it needs. They follow the open Agent Skills format
(plain Markdown with `name`/`description` frontmatter), so any agent that supports skills can use
them: agents that read the shared `.agents/skills/` folder pick them up in this repository, and
for any other agent or folder, link them into that agent's skills folder:

```bash
uv run python tools/build_skills.py --install ~/.codex/skills
```

Agents without skills support can be pointed at a `SKILL.md` directly. See
[the pack's README](.agents/skills/README.md) for details.

The `references/` files are generated: edit the handbook, then run
`uv run python tools/build_skills.py` (a test fails while they are stale).

The documentation is also buildable through the pipeline:

```bash
uv run md-doc lint docs/ --render
uv run md-doc build docs/ --force -o /tmp/md-doc-documentation
```

The handbook protects its literal Jinja examples with a raw block. Page-break
and form shorthand inside fenced blocks or inline code stays literal in the output.

---

## Multi-level example

The [`examples/blueshift/`](examples/blueshift/) example demonstrates the full cascade:

```
blueshift/
├── _meta.yml                    # author, outputs, sync
├── _theme.css               # Blueshift navy/blue base theme
├── templates/
│   ├── company-header.md
│   └── legal-footer.md
├── decks/
│   ├── _meta.yml                # outputs: [pptx], slide_size: 16:9
│   └── quarterly-review.md      # deck-first example — every slide layout
├── products/
│   ├── _meta.yml                # document_type, status
│   ├── pulse/
│   │   ├── _meta.yml            # product: Pulse Monitor, version
│   │   ├── _theme.css       # amber/orange override — @import ../../_theme.css
│   │   └── on-call-handbook.md
│   └── nova/
│       ├── _meta.yml            # product: Nova Analytics, version
│       └── integration-guide.md
└── clients/
    └── stormfront-inc/
        ├── _meta.yml            # client, account_manager
        ├── templates/
        │   └── company-header.md  # client-branded, overrides root
        └── onboarding-proposal.md
```

A Pulse document resolves:
- Config: `blueshift/_meta.yml` → `products/_meta.yml` → `products/pulse/_meta.yml` → frontmatter
- Theme: `products/pulse/_theme.css` (amber) → imports `blueshift/_theme.css` (navy base)
- Templates: `products/pulse/templates/` → `products/templates/` → `blueshift/templates/`

The [`decks/quarterly-review.md`](examples/blueshift/decks/quarterly-review.md) deck shows the PPTX
schema end to end — title slide, branded section dividers, stat tiles, two-column comparison, a
Mermaid pipeline diagram, a data table, a pull-quote, and a centred closer. Build it with
`md-doc build examples/blueshift/decks/ --format pptx`.

---

## Development

Requires [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
git clone https://github.com/gregshallardau/md-doc-pipeline
cd md-doc-pipeline
uv sync --group dev
uv run md-doc --help
```

```bash
uv run pytest                         # all tests
uv run pytest tests/test_renderer.py -v  # single file
uv run ruff check .
uv run black --check .
uv run mypy md_doc/
```
## Licence

MIT (`LICENSE`). Third-party notices (Vega and Vega-Lite specs, basemap data, bundled browser libraries):
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

{% endraw %}
