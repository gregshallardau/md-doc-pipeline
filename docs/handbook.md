---
title: md-doc handbook
document_type: Reference handbook
---

{% raw %}
# md-doc handbook

One guide for people and agents: authoring documents, forms, templates and slide decks,
plus the complete configuration, theme and command references. Paste this **entire file**
into an agent with your draft; no separate authoring prompt is needed. For reading, use
the contents below to jump to the task you are working on. Agents that support skills can
load the [agent skills pack](../.agents/skills/README.md) instead: this handbook split into
task recipes, each with only the sections it needs.

## Using this handbook with a draft

Tell the agent the output you want, for example: “Convert the draft below into a PDF report
using this handbook.” Optionally provide the project folder, existing `_meta.yml` values,
merge-field schema, template names and asset paths. Without project context, use a standalone
Markdown file with `outputs: [pdf]` and `cover_page: false`; choose other formats when requested.

Use only the section relevant to the requested task. Workspace setup and theme maintenance
are separate tasks; do not run those procedures when the user only asks to author a draft.

When acting as the authoring agent:

- Return one complete `.md` file in a fenced Markdown block (use a longer outer fence when
  the document contains code fences), or save it when the user requests file edits.
- Preserve source facts, names, figures, dates, caveats and obligations. Improve structure
  without inventing content. Keep known values as text unless a reusable template is requested.
- Use only defined Jinja variables and confirmed includes/assets. New standalone variables
  must be defined in the document frontmatter. Ask for essential missing facts; omit unknown
  optional metadata rather than inserting unfinished placeholders.
- Use `[[fields]]` only for requested Word templates, and `?[...]` for requested forms.
  DOTX fields default to fillable Text Form Fields; classic mail merge requires
  `dotx_field_type: merge`. Do not automatically turn a letter into a blank template.
- Preserve supplied project branding and defaults. Ask a concise question only when a
  material ambiguity prevents a usable result; otherwise use the defaults above.
- For decks, condense slide text while retaining source detail and caveats in speaker notes.
  Do not invent metrics or quotes to fill a layout.
- If the project sets a `brief` (in a `_meta.yml` or the frontmatter, see
  [the brief](#llm-brief)), follow it: it says who reads the documents, the tone and the
  house rules.
- If repository tools are available, inspect project instructions/config, lint and build the
  specific document, and report what was actually checked. Otherwise return the source without
  claiming build validation. Live company documents belong in `workspace/`, not `examples/`.

## Contents

- [Getting started](#getting-started)
- [Authoring documents](#authoring)
- [Markdown syntax](#markdown)
- [Forms](#forms)
- [Slides](#slides)
- [Themes](#themes)
- [Word and PDF](#word-and-pdf)
- [PDF features](#pdf-features)
- [Accessibility](#accessibility)
- [Configuration reference](#configuration)
- [Command reference](#commands)
- [Exporting](#exporting)
- [Extracting](#extracting)
- [Troubleshooting](#troubleshooting)
- [Python API](#python-api)
- [Plugins](#plugins)
- [LLM integration](#llm)
- [Set up a company workspace](#workspace-setup)
- [Upgrade an existing theme](theme_upgrade.md)


<a id="getting-started"></a>

## Getting started

Get up and running with your first document in 10 minutes.

---

<a id="getting-started-installation"></a>

### Installation

**Prerequisites:**
- Python 3.11+
- [uv](https://docs.astral.sh/uv/getting-started/installation/) package manager
- For PDF output: WeasyPrint system libraries. [Installation guide →](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html#installation)

```bash
git clone https://github.com/gregshallardau/md-doc-pipeline
cd md-doc-pipeline
./init.sh          # Windows: init.bat
```

`init.sh` checks Python, installs uv if it is missing, creates `.venv`, installs md-doc with the
browser editor and the default plugins, and on Linux offers to install WeasyPrint's system
libraries. It then hands over to **`md-doc setup`**, a checklist of the
[plugins](#plugins) and optional features the checkout offers (Mermaid, charts, the LLM
assistant, the browser editor, Excel import, S3 and Azure sync), each with a one-line
description and what it installs. Type the numbers to switch items on or off and press
Enter: setup installs your choice in one `uv sync` and finishes with
[`md-doc doctor`](#commands-doctor).

```text
Plugins
  1. [ ] charts    Vega-Lite charts from ```chart blocks (the engine of the built-in charts plugin)
                   installs: vl-convert-python, a 31 MB download
  2. [ ] llm       LLM-assisted authoring (md-doc ai), build-time <!-- ai: --> generation ...
  3. [x] mermaid   Mermaid diagrams (flowcharts, sequence, Gantt, BPMN and more) in pure Python  (installed, default)
  ...
Numbers to switch on or off (e.g. 3 5), a = all, n = none, Enter = apply, q = quit:
```

Run `uv run md-doc setup` again at any time to add or remove items, or use
[`md-doc plugins`](#commands-plugins) for one at a time (`uv run md-doc plugins install llm`).
In scripts and CI, skip the checklist: `uv run md-doc setup --with mermaid,charts` or
`--all`. Without the init script, the same steps are:

```bash
uv sync               # core, the browser editor, the default plugins and dev tools
uv run md-doc setup   # choose the rest, then md-doc doctor
```

<a id="getting-started-browser-editor"></a>

#### Browser editor

The editor is installed by default (`editor` in `md-doc setup`). Start it from the
repository root:

```bash
uv run --offline --no-sync md-doc-edit --no-browser
```

Open http://127.0.0.1:8765/. `--offline --no-sync` launches the installed
environment without dependency downloads or syncing. If you sync by hand with
`--no-default-groups`, include `--group editor` to keep the editor. The plug button in
the header opens the **Plugins** menu: the same list as `md-doc setup`, with **Install** and
**Remove** buttons (only while the editor listens on `127.0.0.1`; see
[md-doc plugins](#commands-plugins)). Activation is optional. For activated commands: `source .venv/bin/activate`
(Linux/macOS), `.\.venv\Scripts\Activate.ps1` (PowerShell), or
`.venv\Scripts\activate.bat` (Command Prompt), then run
`md-doc-edit`. See the [editor guide](../md-doc-web-editor/README.md) for details.

The editor is laid out in dockable panels, like VS Code: Files, Editor, Preview, Inspector,
Problems (workspace lint results) and Output. Drag a panel's tab to dock it beside, below or
on top of another panel, drag the handles between panels to resize them, and double-click a
tab to maximise it. The layout is saved per workspace; **Change layout → Reset layout** puts
everything back. **Move preview to new window** in the preview header opens the preview in its
own window (for a second monitor) until you close it.
**Ctrl/⌘+B** toggles the sidebar (outside the text editor, where it stays Bold),
**Ctrl/⌘+Shift+V** toggles the preview and **F6** moves focus to the next panel. The
[editor guide](../md-doc-web-editor/README.md#panels) has the details.

The Files panel behaves like VS Code's Explorer. New documents and folders are named in the
tree itself: a name field appears, **Enter** creates, **Escape** cancels. A new folder is
empty; right-click it → **Add folder settings** to create its `_meta.yml`. Rename edits the
name in place with only the part before the extension selected, and asks before you change
an extension. Folders rename the same way (the whole name is selected); open files in the
folder follow it, and their history moves with them. Right-click any file or folder for the
same actions as the toolbar. Dialogs close on **Escape**, **Cancel** or a finished action,
never on a click outside them, so nothing you typed is lost.

Nothing you delete or discard is lost straight away:

- **Delete** moves a file, or a folder with everything in it, to the editor's trash after a
  confirmation. The toast's **Undo** puts it back.
- **Show trash** (right-click any file or folder, or the **Trash** command) lists what you
  deleted, newest first, for 30 days. **Restore** puts a file or folder back where it was; if
  something else has taken its name since, move that out of the way first.
- **Discard** when closing an unsaved tab, and **Use disk version** when a file changed on
  disk, both offer **Undo** in a toast: it reopens the file with the discarded text as an
  unsaved change.

A folder that contains links, or that is larger than 128 MiB, cannot go to the trash; delete it
outside the editor. Save or close the files open in a folder before you rename or delete it.

| Shortcut | Action |
| --- | --- |
| Ctrl/⌘+P | Quick open a file |
| Ctrl/⌘+K, Ctrl/⌘+Shift+P or F1 | Commands |
| Ctrl/⌘+S | Save |
| Ctrl/⌘+N | New document: choose a kind, then name it in the tree (Ctrl/⌘+Alt+N where the browser keeps Ctrl+N) |
| F2 *(Files tree)* | Rename the focused file or folder in place |
| Delete *(Files tree)*, ⌘+Backspace on macOS | Move the focused file or folder to the trash; **Undo** in the toast restores it |
| Enter *(Files tree)* | Open the focused file in the editor |
| Shift+F10 or the Menu key *(Files tree)* | Context menu for the focused file or folder |
| ↑ ↓ / ← → *(Files tree)* | Move between rows / collapse and expand a folder |
| Ctrl/⌘+B | Toggle the sidebar (Bold inside the text editor) |
| Ctrl/⌘+Shift+V | Toggle the preview |
| F6 / Shift+F6 | Focus the next / previous panel |
| Escape | Close a dialog or cancel an inline name |

The *(Files tree)* keys act only while a row in the tree has focus (a click on a file keeps
focus there), never while you type in the editor. Use ⌘ instead of Ctrl on macOS.

The editor keeps file history, the trash and your layout in a per-user database outside the
workspace (see [editor-state](#commands-editor-state)); the workspace holds only your documents.


---

<a id="getting-started-your-first-document-5-minutes"></a>

### Your First Document (5 minutes)

<a id="getting-started-1-set-up-a-project"></a>

#### 1. Set up a project

```bash
# Create a company folder and branded theme
md-doc theme init workspace/acme/
```

This creates:
- `workspace/acme/_meta.yml` — company defaults (author, logo, etc.)
- `workspace/acme/_theme.css` — shared brand base (colours, fonts, body styles)

<a id="getting-started-2-create-a-document"></a>

#### 2. Create a document

```bash
md-doc new doc proposal --in workspace/acme/
```

This creates `workspace/acme/proposal.md`:

```markdown
---
title: Q1 Project Proposal
outputs: [pdf]
cover_page: true
---

# Q1 Project Proposal

## Overview

This is the proposal content...

## Timeline

- Week 1: Planning
- Week 2: Execution
```

<a id="getting-started-3-build-it"></a>

#### 3. Build it

```bash
cd workspace/acme/
md-doc build
```

Output: `proposal.pdf` — a branded, professional PDF with:
- Cover page with your company name and theme colours
- Automatic page numbering
- Inherited styling from `_theme.css`

<a id="getting-started-4-customize-the-theme"></a>

#### 4. Customize the theme

Edit `workspace/acme/_theme.css` to change:
- Colours (`#primary`, `#accent`, etc.)
- Fonts
- Spacing and sizing

The theme system has three tiers:
- `_theme.css` — shared brand base (colours, fonts, body text). **Required.**
- `_pdf-theme.css` — PDF-specific overrides (`@page`, cover layout). Optional; imports `_theme.css`.
- `_docx-theme.css` — Word-specific overrides. Optional; imports `_theme.css`.

If only `_theme.css` is present, both PDF and DOCX output use it directly. Add the type-specific files only when you need format-specific rules.

Run `md-doc build` again — changes apply automatically.

---



<a id="authoring"></a>

## Authoring documents

A complete guide to writing documents with md-doc-pipeline — from simple one-pagers to branded multi-section reports with custom cover pages, headers, and interactive forms.

---

<a id="authoring-document-structure"></a>

### Document Structure

Every document is a Markdown file with YAML frontmatter at the top:

```markdown
---
title: My Document Title
author: Jane Smith
date: March 2026
outputs: [pdf]
---

# My Document Title

## First Section

Content goes here...
```

The `# H1` heading becomes the cover page title in PDF output. Use `## H2` for major sections and `### H3` for subsections.

---

<a id="authoring-frontmatter"></a>

### Frontmatter

The YAML block between `---` markers controls how your document is built. Only set keys that are new or different from what's already defined in parent `_meta.yml` files.

<a id="authoring-required-keys"></a>

#### Required keys

None — every key has a sensible default. But most documents should set at least:

```yaml
---
title: The Document Title
---
```

<a id="authoring-common-keys"></a>

#### Common keys

```yaml
---
title: Q1 Project Report
author: Acme Corp
date: April 2026
outputs: [pdf]
cover_page: true
cover_label: Report
---
```

See [configuration reference](#configuration) for the full list of available keys.

---

<a id="authoring-configuration-cascade"></a>

### Configuration Cascade

Settings flow downward through the folder hierarchy:

```
workspace/acme/
  _meta.yml              ← author: "Acme Corp", outputs: [pdf]
  _theme.css         ← shared brand base
  clients/
    stormfront/
      _meta.yml          ← client: "Stormfront Inc"
      proposals/
        q1-proposal.md   ← inherits everything above + its own frontmatter
```

A document at `proposals/q1-proposal.md` automatically inherits `author`, `outputs`, and theme from all parent levels. It only needs to set what's unique to it (like `title`).

<a id="authoring-_metayml"></a>

#### `_meta.yml`

Set defaults that apply to everything at this folder level and below:

```yaml
# workspace/acme/_meta.yml
author: Acme Corp
outputs: [pdf]
cover_page: true
```

<a id="authoring-_themecss"></a>

#### `_theme.css`

Shared brand base — colours, fonts, body text, headings, tables, and code styles that apply to all output formats. A theme can be generated with `md-doc theme init` (which writes `_pdf-theme.css`). The same cascading logic applies — a theme file deeper in the tree overrides the parent.

<a id="authoring-_pdf-themecss-_optional_"></a>

#### `_pdf-theme.css` _(optional)_

PDF-specific overrides. When extending a shared base, start with `@import '_theme.css';` to pull in shared styles, then add rules that only make sense for PDF output (`@page` margins, running headers/footers, cover page layout, `.cover-*` classes). When absent, the builder uses `_theme.css` directly.

<a id="authoring-_docx-themecss-_optional_"></a>

#### `_docx-theme.css` _(optional)_

Word-specific overrides. When extending a shared base, start with `@import '_theme.css';`, then add any Word-specific adjustments. Only properties meaningful to python-docx are applied (body font-family/font-size, h1–h4 colour/font-size, code font-family, table header background/colour). When absent, the builder falls back to `_theme.css`.

<a id="authoring-_merge_fieldsyml"></a>

#### `_merge_fields.yml`

Documents the `[[fields]]` available for mail merge at this level. Cascades additively — deeper levels add to parent fields.

```yaml
contact_name: Full name of the primary contact
company: Client company name
```

---

<a id="authoring-three-variable-types"></a>

### Three Variable Types

These are distinct and must not be mixed:

<a id="authoring--variable---build-time-values"></a>

#### `{{ variable }}` — Build-time values

Resolved from `_meta.yml` at build time. Use for values already known when the document is built.

```markdown
Prepared by {{ author }} on {{ date }}.
Product: {{ product }} v{{ version }}.
```

<a id="authoring-field_name--word-template-fields"></a>

#### `[[field_name]]` — Word template fields

Become Word fields in `.dotx` output. The field type is controlled by `dotx_field_type` in `_meta.yml`:

- **`form`** (default) — Word Text Form Field with Bookmark = field name. Directly fillable in Word — open the template, tab through fields, type values, save. No mail merge needed.
- **`merge`** — Classic Word MERGEFIELD (`«field_name»`). Requires a data source and mail merge run (Word → Mailings → Start Mail Merge).

```markdown
Dear [[contact_name]],

This invoice is for [[company]].
Total: $[[invoice_total]]
```

Only use field names defined in a `_merge_fields.yml` file. Check available fields with:

```bash
md-doc fields workspace/acme/clients/stormfront/
```

<a id="authoring--include----template-fragments"></a>

#### `{% include "..." %}` — Template fragments

Insert shared content blocks from `templates/` directories:

```markdown
{% include "templates/legal-footer.md" %}
```

Template search order: document directory → `templates/` in ancestor dirs → repo root `templates/`.

---

<a id="authoring-latex-equations"></a>

### LaTeX equations

PDF, DOCX and DOTX builds support inline `$x^2$` (or `\(x^2\)`) and display
math in `$$ ... $$` (or `\[ ... \]`) blocks:

```markdown
The result is $x = \frac{-b \pm \sqrt{b^2 - 4ac}}{2a}$.

$$
\sum_{i=1}^{n} i = \frac{n(n+1)}{2}
$$
```

**Rendered example:**

The result is $x = \frac{-b \pm \sqrt{b^2 - 4ac}}{2a}$.

$$
\sum_{i=1}^{n} i = \frac{n(n+1)}{2}
$$

PDF equations are embedded SVGs; Word equations are native, editable Office
Math objects, including equations in table cells. Code blocks, inline code,
and escaped dollar signs stay literal. No TeX installation or JavaScript is
needed. This supports LaTeX **math expressions**, not full LaTeX documents,
external packages or custom macros. Conversion failures stop the build with
the equation in the error message. PPTX math is not supported.

<a id="authoring-incremental-build-inputs"></a>

#### Incremental build inputs

Builds store a hidden `.NAME.EXT.md-doc-state` file beside each output. Workspace
input additions, edits and deletions invalidate that signature, including local
includes and images; explicit external theme imports are tracked too. This is
conservative: editing an unrelated workspace input can rebuild other documents.
Removing a state file simply causes the next build to regenerate that output.
`output_filename` must contain a filename only; configure `output_dir` separately.
Includes stay inside the project root or explicit renderer search roots.


<a id="markdown"></a>

## Markdown syntax

What you can write in a document body and how it renders in each format. Variables, merge
fields and includes are covered in the [authoring guide](#authoring); forms in the
[PDF forms guide](#forms); slides in the [slides guide](#slides).

<a id="markdown-enabled-markdown-features"></a>

### Enabled Markdown features

PDF, Word and slide output share the same Markdown engine (Python-Markdown) with these
extensions:

| Feature | Syntax | Notes |
|---------|--------|-------|
| Tables | pipe tables, `:---`, `:---:`, `---:` alignment | See [Tables](#markdown-tables). |
| Fenced code | ```` ```lang ```` | Code, inline code and escaped `\$` stay literal; never treated as math. |
| Footnotes | `text[^1]` and `[^1]: note` | Collected at the end of the document; `page_footnotes: true` puts them at the foot of the page in PDF and Word. |
| Definition lists | `Term` then `: definition` | |
| Abbreviations | `*[HTML]: Hypertext Markup Language` | |
| Attribute lists | `{: .class #id }` | Use for CSS hooks in PDF. |
| Markdown inside HTML | `<div markdown="1">…</div>` | Needed inside `<form>` and `<div>` blocks. |
| Table of contents | `[TOC]` | |
| Math | `$x^2$`, `\(x^2\)`, `$$…$$`, `\[…\]` | See the authoring guide, *LaTeX equations*. |

HTML you write is passed through to PDF. Word understands the common inline tags (`strong`,
`em`, `code`, `del`, `sup`, `sub`, `a`, `br`, `img`), lists, tables, `pre`, `blockquote`, `hr`
and `div style="text-align: …"`.

### Headings and inline formatting

```markdown
#### Example heading

Use **bold**, *italic*, and `inline code`. Visit the [authoring guide](#authoring).
```

**Rendered example:**

#### Example heading

Use **bold**, *italic*, and `inline code`. Visit the [authoring guide](#authoring).

### Lists and quotes

```markdown
- First item
- Second item

1. Prepare the document.
2. Build the output.

> A quote or callout keeps supporting information separate from the body.
```

**Rendered example:**

- First item
- Second item

1. Prepare the document.
2. Build the output.

> A quote or callout keeps supporting information separate from the body.

A change of marker type starts a new list: a numbered list straight after a bullet list
(or the reverse, at the same indentation) is a list of its own, with or without a blank line
between them. Items of one type stay one list even with blank lines between them (a loose
list), and `-`, `*` and `+` bullets mix freely. Number items with `1.`, `2.`, …: the
`1)` form is not a list marker, and a list numbers from 1 whatever its first number.

### Callout boxes

Use a blockquote for a callout. Keep a quoted blank line before a list and
prefix every line with `>`:

```markdown
> **Remember**
>
> - First item
> - Second item
```

To change one box's background and left border in PDF, DOCX or DOTX, use
`<blockquote markdown="1">` with inline colours. Word supports three- or
six-digit hex colours for `background` / `background-color` and
`border-left-color`:

```markdown
<blockquote markdown="1" style="background-color: #fff3cd; border-left-color: #d99a00">

**Remember**

- First item
- Second item

</blockquote>
```

Separate adjacent callouts with an ordinary paragraph: the Markdown parser
can merge consecutive blockquotes into one box.

The colours apply only to that box. To change the default for all callouts,
set `blockquote { background: #fff3cd; border-left: 3pt solid #d99a00; }`
in your shared `_theme.css` (or the format-specific theme).

### Bullets

```yaml
bullet_style: leaf        # leaf, dot, square or diamond
bullet_color: "#5ab379"
```

Replaces the default disc in unordered lists with a small SVG shape in PDF and
a picture bullet in Word. Set both from a theme with
`--mddoc-bullet-style` and `--mddoc-bullet-color`.

### Table of contents

`[TOC]` lists the headings. Optional keys: `toc_title` adds a heading
(class `.toctitle`), `toc_depth` limits the levels shown, and
`toc_page_numbers: false` turns off the PDF dot leaders and page numbers.
In Word the list becomes a real contents field; Word fills it in when the
document is opened (accept the "update fields" prompt).

### Callouts

A fenced `::: callout` block sets a paragraph or list apart in a ruled, tinted
box. It works in PDF, DOCX and DOTX with no configuration:

```markdown
::: callout
Back up the database before you run the migration.
:::
```

No other kinds are built in. Declare your own with the `callouts` key (in a
`_meta.yml` or frontmatter), one entry per kind, each with an optional label
and colours:

```yaml
callouts:
  warning: {label: WARNING, color: "#c0392b"}
  tip:     {label: Tip, color: "#2e9e5b", background: "#e7f4ec"}
  aside:   {color: "#6b7280"}          # no label
```

```markdown
::: warning
Do not restart the service during business hours.
:::
```

| Option | Default | Meaning |
|---|---|---|
| `label` | none | Text shown in bold above the body (`box` style only). |
| `color` | `#2563eb` | Left rule colour (`#rgb` or `#rrggbb`). |
| `background` | a light tint of `color` | Box fill. |
| `label_color` | `color`, darkened to meet WCAG AA on the fill | Label text colour. |

Names are letters, digits, `-` and `_`, starting with a letter; they cannot reuse
a figure name (`rings`, `flow`, …) or `list-of`. Redeclare `callout` to recolour
the neutral box. Like every config key, `callouts` is merged shallowly: a deeper
`_meta.yml` that sets `callouts` replaces the parent's list, so repeat any kinds
you still need. A theme can restyle the boxes through the `.callout`,
`.callout-label` and `.callout-<kind>` classes (PDF).

Callout text is set upright in the body text colour in every format; ordinary `>` quotes
keep the theme's quote style. A `>` quote written straight after a callout stays a separate
quote.

`callout_style` (config) chooses how every callout looks, in PDF, DOCX and DOTX;
the Markdown stays the same:

| `callout_style` | Look |
|---|---|
| `box` (default) | tinted box, coloured left rule and the kind's label, if it has one |
| `rule` | coloured left rule only: no fill, no label, body text colour |
| `plain` | ordinary body text, no box (the block keeps its `callout` / `callout-plain` classes) |

```yaml
callout_style: plain   # _meta.yml or frontmatter
```

### Concentric rings figure

`::: rings` draws a concentric-ring diagram (a layered framework or model) as
crisp SVG in PDF and an embedded image in Word. Describe it in YAML:

```markdown
::: rings
title: The framework
caption: "Figure 1: Components of the framework"
rings:
  - {label: Context, fill: "#e5e7eb", text: "#1f2937"}
  - {label: Management, fill: "#1f4e79", text: "#ffffff"}
  - {label: Planning, fill: "#9dbbd8", text: "#1f2937"}
  - {label: Environment, fill: "#dbe7f3", text: "#1f2937"}
centre: {label: People, fill: "#1f2937", text: "#ffffff"}
satellites: [Roles, Equipment, Inclusion]
:::
```

`rings` run from the outside in; each has a `label`, a `fill` and a `text`
colour (choose pairs with at least 4.5:1 contrast). `centre` is the middle
circle, `satellites` (up to three) are short labels placed around it, and
`title`, `caption`, `interior` and `font` are optional. With no options the
component draws a neutral four-ring placeholder.

### Diagram components

Each diagram is a fenced `::: name` block with YAML options, drawn as SVG in
PDF and embedded as an image in Word. Every option is optional, every colour
can be overridden, and the default colour pairs meet WCAG AA contrast. Add
`caption: "Figure 1.1: Title"` to any of them (see
[Captions and lists](#captions-and-lists)).

**`::: tiers`** — numbered tiers, each indented further than the last:

```markdown
::: tiers
tiers:
  - {title: The Standard, subtitle: The common foundation, description: Overarching requirements.}
  - {title: Core guide, subtitle: Practice for every activity, description: Practical guidance.}
:::
```

Each tier takes `title`, `subtitle`, `description`, and optional `fill`, `badge` and `accent` colours.
Text never shrinks below a readable minimum however many tiers there are: a tier grows taller to
fit a long subtitle or description, the indent narrows as tiers are added, and a tier without a
`subtitle` has its title centred. Six tiers:

**Rendered example:**

::: tiers
tiers:
  - {title: Standard, subtitle: The common foundation, description: Overarching requirements that apply to everyone.}
  - {title: Core guide, subtitle: Practice for every activity, description: Practical guidance for daily work.}
  - {title: Topic guides, subtitle: Specific activities, description: Detail for particular tasks and risks.}
  - {title: Procedures, subtitle: Step by step, description: How each task is done locally.}
  - {title: Templates, description: Forms and checklists ready to use.}
  - {title: Records, subtitle: Evidence, description: What is kept to show the work was done.}
:::

**`::: cards`** — up to four cards in a row, with arrows down to a banner:

```markdown
::: cards
title: Capability framework
cards:
  - {title: 1 - Context, subtitle: What the environment offers, items: [Supported, Self-reliant]}
  - {title: 2 - Domains, subtitle: Skills required, items: [Nine domains]}
banner: {title: Profile required, subtitle: Verified by the provider}
:::
```

A card title too long for one line wraps, pushes its subtitle and items down, and every card in
the row grows to the tallest. Quote any value with a comma in it, as the banner subtitle below
does (see [Component options](#markdown-component-options)):

```markdown
::: cards
title: Why it matters
cards:
  - {title: Untraceable knowledge, subtitle: Decisions live in inboxes, items: [Lost context, Repeat work]}
  - {title: Disconnected systems, subtitle: Each team keeps its own records, items: [Re-keying]}
  - {title: Handling a complaint, subtitle: Takes weeks and many hand-offs, items: [Delays]}
banner: {title: One shared record, subtitle: "Context, sources and guardrails"}
:::
```

**Rendered example:**

::: cards
title: Why it matters
cards:
  - {title: Untraceable knowledge, subtitle: Decisions live in inboxes, items: [Lost context, Repeat work]}
  - {title: Disconnected systems, subtitle: Each team keeps its own records, items: [Re-keying]}
  - {title: Handling a complaint, subtitle: Takes weeks and many hand-offs, items: [Delays]}
banner: {title: One shared record, subtitle: "Context, sources and guardrails"}
:::

**`::: matrix`** — a heat-map grid (for example a risk matrix). With no options it draws a 5 by 5 likelihood and consequence matrix. Otherwise give `columns`, `rows`, a `grid` of rating names, `levels` (rating to `fill` and `text`), and optionally `x_label`, `y_label` and `legend: false`.

**`::: process`** — a vertical process of `steps` with a `left` and `right` side panel, an optional `right_box` inside the right panel, and a dashed boundary with a `footer` label.

**`::: flow`** — a flowchart with nodes placed on a grid and arrows routed at right angles. Use it where Mermaid's automatic layout is not enough, such as decisions, loops and parallel branches:

```markdown
::: flow
nodes:
  - {id: a, label: Start, shape: pill, at: [0, 0]}
  - {id: b, label: Acceptable?, shape: diamond, at: [0, 1]}
  - {id: c, label: Go ahead, at: [0, 2]}
  - {id: d, label: Reduce the risk, at: [1, 1]}
edges:
  - [a, b]
  - [b, c, "Yes"]
  - {from: b, to: d, label: "No", exit: right}
  - {from: d, to: b, via: right}
:::
```

Nodes take `id`, `label`, `at: [column, row]` (fractions are allowed), and optionally `shape` (`box`, `pill` or `diamond`), `span` (columns wide), `fill` and `text`. An edge is `[from, to, label]` or a mapping with `exit` and `enter` sides (`top`, `bottom`, `left`, `right`) and `via: left | right` to route round the outside.

`groups` draws a tinted, rounded frame with a label behind a set of nodes, sized to their
bounding box plus padding. Each group takes `label`, `nodes` (a list of node ids) and optional
`fill`, `stroke` and `text` (label colour). Frames sit underneath the arrows, so no edge is
hidden, and they work the same in PDF, Word and PowerPoint:

```markdown
::: flow
col_width: 230
nodes:
  - {id: g1, label: Policy, at: [0, 0]}
  - {id: g2, label: Regulation, at: [0, 1]}
  - {id: g3, label: Enforcement, at: [0, 2]}
  - {id: i1, label: Standards, at: [1, 0]}
  - {id: i2, label: Compliance, at: [1, 1]}
  - {id: i3, label: Reporting, at: [1, 2]}
edges:
  - [g1, g2]
  - [g2, g3]
  - [i1, i2]
  - [i2, i3]
  - [g2, i2, regulates]
  - {from: i3, to: i1, via: right}
groups:
  - {label: Government, nodes: [g1, g2, g3], fill: "#dbeafe", stroke: "#1d4ed8", text: "#1e3a8a"}
  - {label: Industry, nodes: [i1, i2, i3], fill: "#ccfbf1", stroke: "#0f766e", text: "#134e4a"}
:::
```

**Rendered example:**

::: flow
col_width: 230
nodes:
  - {id: g1, label: Policy, at: [0, 0]}
  - {id: g2, label: Regulation, at: [0, 1]}
  - {id: g3, label: Enforcement, at: [0, 2]}
  - {id: i1, label: Standards, at: [1, 0]}
  - {id: i2, label: Compliance, at: [1, 1]}
  - {id: i3, label: Reporting, at: [1, 2]}
edges:
  - [g1, g2]
  - [g2, g3]
  - [i1, i2]
  - [i2, i3]
  - [g2, i2, regulates]
  - {from: i3, to: i1, via: right}
groups:
  - {label: Government, nodes: [g1, g2, g3], fill: "#dbeafe", stroke: "#1d4ed8", text: "#1e3a8a"}
  - {label: Industry, nodes: [i1, i2, i3], fill: "#ccfbf1", stroke: "#0f766e", text: "#134e4a"}
:::

<a id="markdown-component-options"></a>

**Text alternative.** Every figure component takes `alt:` (its text for screen readers and the
Word/PowerPoint alt text); without it the diagram's own title or kind is used, and `alt: ""`
marks it decorative. See [Accessibility](#accessibility-text-alternatives).

**Component options.** The options are YAML, so in a `{...}` mapping an unquoted comma starts a
new key: `banner: {title: X, subtitle: Context, sources and guardrails}` silently drops "sources
and guardrails" from the subtitle and adds it as a key of its own. Quote such values
(`subtitle: "Context, sources and guardrails"`). `md-doc lint` warns about any key a component
does not know, which catches this slip as well as typos:

```
warn   proposal.md: line 14: '::: cards': unknown option 'sources and guardrails' in cards.banner
       (a comma inside an unquoted value in {...} starts a new key; quote the value, ...)
warn   proposal.md: line 31: '::: flow': unknown option 'colour' in flow.nodes[2]
```

### Captions and lists

A diagram's `caption:` and any line written as `Table 8.1: Support levels` on its own are captions. They are numbered by you, linked, and styled as captions. Two blocks list them below.

A caption is `Figure` or `Table`, a number, then `:` or `.` and a space, then the title:
`Figure 1.1: Title`, `Figure 1.1. Title`, `Figure 3: Title`, `Table 5.1. Title`,
`Table Q.1: Title`. The separator is required, so body text that starts with a reference,
such as "Table 5.1 shows the ratios." or "Figure 1.1 in the guide …", stays ordinary text.

```markdown
::: list-of
figures
:::

::: list-of
tables
:::
```

In PDF each entry has dot leaders and a page number. In Word the captions get
`Figure Caption` and `Table Caption` styles and each list becomes a contents
field that Word fills in when the document is opened.

### Definition lists and footnotes

```markdown
Source
: The Markdown document you edit.

Output
: The PDF or Word document the pipeline builds.

A statement with a supporting note.[^core-example]

[^core-example]: This is the example footnote.
```

Footnotes are collected at the end of the document. With `page_footnotes: true` each one is
printed at the foot of the page that cites it, in PDF and as real Word footnotes (see
[Page-bottom footnotes](#pdf-features-footnotes)).

**Rendered example:**

Source
: The Markdown document you edit.

Output
: The PDF or Word document the pipeline builds.

A statement with a supporting note.[^core-example]

[^core-example]: This is the example footnote.

<a id="markdown-tables"></a>

### Tables

```markdown
| Item | Description |
|:-----|:------------|
| Short | A long description that wraps across the available width. |
```

**Rendered example:**

| Item | Description |
|:-----|:------------|
| Short | A long description that wraps across the available width. |

**Column widths.** Put `<!-- col-widths: 30, 70 -->` on the line before a table, or set
`table_col_widths: [30, 70]` for every table. The counts must match the column count or the
widths are ignored. PDF, DOCX and DOTX all honour them; without them columns are sized to
their content, as in PDF. A column is never made narrower than its longest word (plus cell
padding), so no word is broken in the middle: a column that needs more room takes it from the
others, which keep the proportions you gave. Very long tokens such as URLs may still wrap
anywhere.

```markdown
<!-- col-widths: 10, 60, 30 -->
| Responsibility | Description | Owner |
|----------------|-------------|-------|
| Interdepartmental | Coordination of the programme across agencies | Commissioner |
| Implementation | Delivery and reporting against the plan | Superintendent |
```

**Rendered example** (the first column widens to fit "Interdepartmental"):

<!-- col-widths: 10, 60, 30 -->
| Responsibility | Description | Owner |
|----------------|-------------|-------|
| Interdepartmental | Coordination of the programme across agencies | Commissioner |
| Implementation | Delivery and reporting against the plan | Superintendent |

**Grouped striping.** Put `<!-- table-striping: group -->` on the line before a table to
alternate the row background by group. Each nonblank first cell starts a new group, even
when its text repeats the previous label; blank first cells continue the group above.
Other tables keep the theme's normal every-other-row striping. This works in PDF, DOCX and
DOTX. The `table-striping` and `col-widths` comments can appear together in either order.

**Wrapping wide content.** PDF table cells wrap long URLs and unbroken text so they
do not force the table beyond the text width. Use column widths above to stop one
column taking most of the available space. For an approximate character width in
a PDF theme, use `ch` units (the width of the font's zero character):

```css
.report-body table { width: 100%; table-layout: fixed; }
.report-body th:first-child, .report-body td:first-child { width: 25ch; }
```

This wraps at the available width, preferably between words; it is not an exact
25-character limit with proportional fonts. The CSS example affects the first
column of every PDF table. Use `col-widths` for per-table control across PDF and Word.

**Headerless tables.** Make every header cell empty and the header row is dropped in every
format. Useful for signature blocks:

```markdown
| | |
| --- | --- |
| Greg Shallard | [[signed_date]] |
```

**Images and equations in cells** work in PDF and Word.

**Page splitting.** A table is kept on one page when it fits; a header row repeats when a long
table does split. Adjacent tables stay separate in Word.
Zebra rows, header colours and padding come from the theme (see the
[theming guide](#themes)).

**Headerless table example:**

```markdown
| | |
| --- | --- |
| Prepared by | Date |
| Document team | 13 October 2026 |
```

**Rendered example:**

| | |
| --- | --- |
| Prepared by | Date |
| Document team | 13 October 2026 |

**Column-width example:**

```markdown
<!-- col-widths: 25, 75 -->
| Item | Description |
| --- | --- |
| Narrow column | This longer description wraps within the wider column. |
```

**Rendered example:**

<!-- col-widths: 25, 75 -->
| Item | Description |
| --- | --- |
| Narrow column | This longer description wraps within the wider column. |

<a id="markdown-images"></a>

### Images

`![alt text](images/logo.png)` resolves relative to the document's folder and is sized to fit
the text width. Use `<!-- pagebreak -->` to move one to a new page. (Logo and cover images set
in config are resolved through the document, ancestors, repo-root cascade instead.)

```markdown
![Example organisation logo](../examples/feature-showcase/logo.png)
```

**Rendered example:**

![Example organisation logo](../examples/feature-showcase/logo.png)

<a id="markdown-review-markup"></a>

### Review markup (CriticMarkup)

Reviewers can mark up the Markdown source with [CriticMarkup](https://criticmarkup.com/)
instead of editing it directly. A build then applies, reverts or shows the marks.

| Mark | Meaning |
|------|---------|
| `{++added++}` | Insertion |
| `{--deleted--}` | Deletion |
| `{~~old~>new~~}` | Substitution |
| `{==highlighted==}` | Highlight |
| `{>>comment<<}` | Comment (usually straight after a highlight) |

```markdown
The deadline is {~~Friday~>Monday~~}. {==Budget approval==}{>>Is this still current?<<}

- {++A bullet the reviewer wants added++}
```

`review_markup` (or `md-doc build --review MODE`) chooses what happens:

| Mode | Result |
|------|--------|
| `accept` (default) | Every change is applied; highlights keep their text; comments disappear. Clean output never leaks edits. |
| `reject` | Every change is reverted; highlights keep their text; comments disappear. |
| `show` | The full markup: every change visible, as below. |
| `simple` | Word's "simple markup": the final text with changes applied, a change bar beside each changed line, and the highlights and comments kept. |
| `hybrid` | The final text with a light highlight and a margin bar on every change, and each change written out in full in a review column beside it (what was deleted, what was added), with the comments. In Word it is the same as `show`. |

In `show` mode:

- **PDF** — insertions are green on a green wash and underlined, deletions red on a red wash and
  struck through, highlights yellow. Comments are not drawn in the document: each is a dark
  colour-coded tint in the text (a coloured highlight, or a small coloured tick where there is no
  text to tint) and a matching note, marked with the same colour, in a **review column** in the right margin,
  level with the line it is about (see below).
- **Word** (`.docx`) — real tracked changes and comments, attributed to `review_author`, that a
  reviewer can accept or reject in Word. Inside table cells Word shows the marks as formatting
  (underline, strike-through, highlight) rather than tracked changes, and cell comments are
  dropped.
- **Slides** treat `show`, `simple` and `hybrid` as `accept`.

Marked-up Word files (`show` and `simple`) also start with a one-line key (reviewer, counts, what
the markup means); `accept` and `reject` files never do.

The markup has its own look, kept apart from the document's: the key, the colour-coded tints and
swatches and the margin notes use neutral grey type, never the theme's callout boxes, colours
or rules, so a comment cannot be mistaken for part of the document.

#### The review column (PDF)

In `hybrid` mode the text carries only a light tint and a bar, and the changes live in the review
column. Every change and comment is colour-coded. Its text is tinted in that colour with a
matching underline (a highlight, or the changed words), or, where there is no text to tint (a
deletion, or a stand-alone comment), marked by a small tick of that colour. In the column the
same colour is a swatch beside its note, written out as `ADDED`, `DELETED` or `CHANGED old → new`.
There are ten colours, used in document order, so neighbours always differ. A deleted line has no
text to tint, so its tick sits at the end of the line above.

Notes are grouped into one card per paragraph, list item, heading or table row and sit level with
the start of that block, so a block's notes are beside it. Where cards would overlap, a stack is
centred on the lines its notes belong to, so each lands as close to its own text as the space
allows. In `show` and `simple` modes the column holds only the comments, when there are any.

To make room, the PDF works the way Word's "all markup" view does. The page gets a 72 mm review
column on its right, the text area stays exactly
as it was, and the whole PDF is scaled back to the paper size, so the sheet is still A4 (or
whatever the theme sets) with the document shrunk to about three quarters. Because the text area
is untouched, every line and page break matches the clean version, so a reviewer can compare the
two page for page. The key sits at the top of the column, and each comment is placed beside its
line; where two would collide the later one moves down. A page with more comments than the column
holds packs them tightly from the top; where a busy paragraph forces its notes down, the colour
and underline still tie each note to its words. Landscape sections are not given a review column. Note text
is set large enough to read after the shrink (about the size of the body text).

In Word, comments are Word's own margin comments, so nothing is shrunk by md-doc: Word's review
pane does that itself.

In `simple` mode the text reads as the finished document, and a red change bar marks every
changed block in the **right-hand page margin**, in one vertical strip down the page, so the
bars line up whatever sits beside them (a paragraph, a list item, a heading, a whole callout, or
a table row). A deleted line leaves no bar, since nothing remains to mark. Highlights and
comments appear as in `show`.

- **PDF** — each bar is drawn from the laid-out position of the changed block, a fixed distance
  beyond the text edge; a block split across pages gets a bar on each page. A change inside a
  callout flags the whole box.
- **Word** — the bar is a red right-hand border on each changed paragraph, with a gap that puts it
  in the margin; a shaded callout's shading stretches to meet it. A changed table row gets a red
  right edge on its last cell, which stays at the table's edge. Highlights are kept and comments
  are real Word comments; no tracked changes are created.

#### One build, several versions

`review_exports` writes a separate file for each version you name, so a reviewed draft can go
out as a clean copy, a quick-read copy and a full markup in one command:

```yaml
review_exports: [clean, simple, hybrid, markup]
```

| Variant | Mode | File |
|---------|------|------|
| `clean` | `accept` | `report-clean.pdf` |
| `original` | `reject` | `report-original.pdf` |
| `simple` | `simple` | `report-simple.pdf` |
| `hybrid` | `hybrid` | `report-hybrid.pdf` |
| `markup` (or `full`) | `show` | `report-markup.pdf` |

Every format in `outputs` is built for every variant (`report-markup.docx` is the tracked-changes
Word file), and each file is skipped when it is up to date. `md-doc build --review MODE` builds
just that one version, ignoring `review_exports`. Slides ignore review marks, so every variant of
a deck is the same.

```yaml
review_markup: show          # in a draft's frontmatter
review_author: Greg Shallard
```

Marks inside code blocks and inline code stay literal, and a mark may span lines, paragraphs, a
list item or a table cell; a removed mark that owned its lines takes them with it. `md-doc lint`
reports a mark that is never closed, and warns when a `status: final` document still has any.
Going the other way, `md-doc extract` turns Word tracked changes and comments in a `.docx` into
the same marks, so a reviewed Word file returns to the Markdown source with its edits intact.

<a id="markdown-page-breaks-and-sections"></a>

### Page breaks and sections

Use section breaks to change page orientation in PDF, DOCX and DOTX. Each marker
starts a new page, and the orientation applies to all subsequent pages until
another section break. Paper dimensions come from the theme; margins stay the same.

```markdown
Normal portrait content.

<!-- sectionbreak: landscape -->

## Wide table section

| Name | Details | Notes |
| --- | --- | --- |
| Example | Details here | Notes here |

<!-- pagebreak -->

This page is still landscape.

<!-- sectionbreak: portrait -->

This section is portrait again.
```

`<!-- sectionbreak -->` without an orientation starts a new section using the
theme's original orientation. `<!-- pagebreak -->` keeps the current orientation.
Place section markers on their own lines between top-level blocks, outside lists,
tables and callouts. Markers inside code examples stay literal. These are flowing
document directives; PPTX uses its own slide boundaries instead.


- `<!-- pagebreak -->` on its own line starts a new page in PDF and Word. The PDF builder enforces this even with a custom theme that has no page-break styling.
- Page-break markers and form shorthand in fenced code blocks or inline code are
  literal examples; they do not insert breaks or fields into the document.
- Headings and APPENDIX subsections do not insert page breaks by default. Use
  `<!-- pagebreak -->` wherever you want a new page. Older custom themes may still
  contain `.report-body h1 { page-break-before: always; break-before: page; }`;
  remove that rule to stop their automatic heading breaks.
- Headings are kept with the content that follows; tables, code blocks and quotes avoid
  splitting.

```markdown
This text appears before the page break.

<!-- pagebreak -->

This text starts on the next page.
```

**Rendered example:**

This text appears before the page break.

<!-- pagebreak -->

This text starts on the next page.

<a id="markdown-alignment-and-layout"></a>

### Alignment and layout

- Extra blank lines add vertical space: each blank line beyond the first becomes one empty line in PDF
  and Word (code blocks are untouched). Set `preserve_blank_lines: false` to collapse them like
  plain Markdown.
- Single line breaks inside a paragraph are joined with a space, as in plain Markdown, so an
  address block written on consecutive lines prints on one line. Three ways to get real line
  breaks:
  - **End the line with a backslash** (`[[Address1]]\`). This is the CommonMark, GitHub and
    Pandoc way, it is visible, and it survives editors that strip trailing spaces. It works in
    PDF, Word, `.dotx` and slides. It is left alone inside code blocks and inline code, in
    display maths and table rows, when doubled (`\\` is a literal backslash), and when it ends a
    paragraph (it prints as a backslash).
  - **End the line with two spaces.** Same result, but invisible.
  - **Set `preserve_line_breaks: true`** (in `_meta.yml` or frontmatter) to keep *every* line
    break in the source, as Obsidian and chat tools do. Use it in a folder of short-line
    documents such as letters; avoid it where you hand-wrap long paragraphs.
- `body_text_align: justify` (config) justifies Word body text.
- Wrap a section in `<div style="text-align: left">…</div>` to override alignment for it; every
  paragraph and heading inside inherits it. PDF uses the CSS directly.

```html
<div markdown="1" style="text-align: center">

This paragraph is centred.

</div>
```

**Rendered example:**

<div markdown="1" style="text-align: center">

This paragraph is centred.

</div>

<a id="markdown-charts-vega"></a>

### Charts (Vega-Lite and Vega)

For data charts, use a fenced `chart` block holding a [Vega-Lite](https://vega.github.io/vega-lite/)
spec written as YAML (or JSON). A full [Vega](https://vega.github.io/vega/) spec works the same way
(it is recognised by its `$schema` or its `marks`). `vega-lite` and `vega` are accepted as the fence
language too.

````markdown
```chart
data: {url: sales.csv}
mark: {type: line, point: true}
encoding:
  x: {field: month, type: ordinal, sort: [Jan, Feb, Mar]}
  y: {field: revenue, type: quantitative}
  color: {field: region, type: nominal}
```
````

- **Don't write the spec by hand.** In the browser editor, **Insert → Chart…** is a step-by-step
  builder (type, data, customize, insert) with a live preview in this document's own theme. It offers
  every chart in the [catalogue](#markdown-charts-catalogue) below, shows a thumbnail drawn from each
  chart's own sample data, lets you paste a table or edit the sample, and inserts the block at the
  cursor. The presentation framework's studio has the same wizard, and its Markdown slides take the
  same block, so a chart is the same in a document and on a slide.
- **Editing a chart again.** Right-click inside a chart block and choose **Edit chart…** (or
  **Insert → Edit chart at cursor**). The wizard reads the block itself: it recognises which upstream
  example the spec is, takes your table out of the data and works out which of your columns stand where the
  example's fields were, then opens on that one chart type with everything filled in (the type cannot be changed;
  insert a new chart for that). **Update chart** replaces the block in place. Nothing is stored in the block, so a
  chart you pasted from the Vega documentation, or edited by hand (a number in the data, a different title), opens
  the same way. A chart that matches none of the wizard's types is left for you to edit by hand, and the
  wizard says so. In the deck studio you can also right-click a chart on the slide.
- **Data.** Inline with `data: {values: [...]}`, or `data: {url: file.csv}` (`.csv`, `.tsv` or `.json`)
  read relative to the document. The file must be inside the project: the path is resolved (symlinks
  followed) and refused if it ends up outside the project root (the folder with `.git` or
  `pyproject.toml`, else the topmost `_meta.yml`), so `../` cannot climb out and an absolute path is
  accepted only when it points inside the project. A refused file fails that chart like any unreadable
  data file, and `md-doc lint` reports it as an error. Full Vega's named datasets (`data: [{name: table, url: file.csv}]`)
  use the same resolution, including built-in maps. Local JSON keeps `format` settings such as
  `property` and TopoJSON `feature`. Remote URLs are not fetched at build time.
- **Built-in maps.** `data: {url: "vega-datasets:world-110m"}` (countries; ISO 3166-1 numeric ids) and
  `vega-datasets:us-10m` (US states and counties; FIPS ids) are bundled with md-doc and never fetched.
  The map charts below match your data to them by name, ISO code or FIPS code.
- **Theme.** The spec holds data and encodings only. Colours, fonts, gridlines and the series palette
  come from the same theme as Mermaid diagrams (`--mddoc-diagram-*` properties and the brand colours;
  the series lead with the brand primary), and anything under the spec's own `config` wins. Fonts
  added with the [`fonts`](#pdf-features-fonts) key are used to measure and draw chart text.
- **Size.** `width` and `height` size the whole chart including axes and legend. The default width is
  the text column (at most 720px) and the default height 320px; `width: container` means the default.
  Charts that carry their own layout (the full-Vega ones, repeats and facets) keep their own size.
- **Axes end on a label.** A Vega-Lite quantitative axis is rounded to the ticks the axis actually draws,
  so values up to 55 give a 0–60 axis labelled every 10 rather than an unlabelled 0–55 axis with the
  tallest bar touching the top edge. A `scale: {nice: …}` or `domain` you set yourself is kept, and
  full Vega specs are drawn as written. (Vega-Lite in the browser rounds for ten ticks, so a short
  browser chart can still end between ticks.)
- **Same chart every time.** A build never uses random numbers, so a chart is identical on every build
  and between a document and a slide. Where Vega-Lite would bootstrap a confidence interval from random
  resamples, the wizard uses mean ± 1.96 standard errors (or standard error, standard deviation, or
  quartiles, as you choose). Jitter is fixed when the chart is inserted.
- **Formats.** PDF gets vector SVG; Word and PowerPoint get a 2x PNG. Interactive features (tooltips,
  selections, bound controls) show only in the presentation framework, which runs the same spec in the
  browser.
- **Install.** Needs the optional `charts` extra: `md-doc plugins install charts` (or `md-doc setup`). Without it, or when a spec is
  invalid (including malformed or unreadable data files), the build warns and leaves the block as a code block.

Use Mermaid for flowcharts, sequences and the other diagrams below, and `chart` for data.

<a id="markdown-charts-catalogue"></a>

#### Chart catalogue

Every chart the wizard builds is an official **Vega-Lite or Vega example, verbatim**, with two things filled
in: your table in place of the example's data, and your column names in place of the example's field names.
Nothing is computed into the block, so what it holds is the upstream spec: copy it into the Vega editor or any
other Vega renderer and it draws the same chart. A few examples carry steps that only made sense for their own
dataset (a filter on one year, a title naming the example's field); those are the *edits* listed after the
tables, each with its reason. The **Upstream example** column names the source file in
[vega-lite](https://github.com/vega/vega-lite/tree/main/examples/specs) or
[vega](https://github.com/vega/vega/tree/main/docs/examples). A chart with no upstream example is written in the
same style from the nearest example's own marks and transforms, and says so. The wizard only offers the
options its upstream example supports (the Labels option on the horizontal bar, for instance, switches to
upstream's own `layer_bar_labels` example).

Two things to know. **Word cloud** and **contour plot** use Vega transforms that need a canvas, which the
renderer md-doc uses for PDF and Word does not have, so they draw in the browser and on slides but not in a PDF
build yet (the wizard warns when you insert them, and a document build leaves the block as a code block and says why
instead of drawing it blank). **Error bars** and the **confidence band** are resampled by
Vega-Lite on every render, so they differ slightly each time; that is upstream's behaviour.

**Compare** — categories side by side

| Chart | Id | Reads these columns | Upstream example |
|-------|----|---------------------|------------------|
| Bar | `bar` | Category, Value | `vega-lite/bar` |
| Horizontal bar | `hbar` | Category, Value | `vega-lite/layer_bar_labels`, `vega-lite/bar_aggregate` |
| Grouped bar | `bar-grouped` | Category, Value, Group | `vega-lite/bar_grouped` |
| Stacked bar | `bar-stacked` | Category, Value, Stack by | `vega-lite/stacked_bar_h` |
| 100% stacked bar | `bar-percent` | Category, Value, Stack by | `vega-lite/stacked_bar_normalize` |
| Slope chart | `slope` | Period, Value, Series | `vega-lite/line_slope` |
| Bump chart | `bump` | Period, Score, Item | `vega-lite/window_rank` |
| Dumbbell | `dumbbell` | Value, Item, Which of the two | `vega-lite/layer_ranged_dot` |
| Waterfall | `waterfall` | Step, Change | `vega-lite/waterfall_chart` |
| Population pyramid | `pyramid` | Category, Value, Side | `vega-lite/bar_diverging_stack_population_pyramid` |
| Mosaic (Marimekko) | `marimekko` | Rows, Columns | `vega-lite/rect_mosaic_labelled_with_offset` |
| Bar with negatives | `bar-posneg` | Category, Value | `vega-lite/bar_negative` |
| Diverging stacked bar | `bar-diverging` | Question, Response, Percentage | `vega-lite/bar_diverging_stack_transform` |
| Radar | `radar` | Spoke, Value, Series | `vega/radar-chart` |
| Lollipop | `lollipop` | Category, Value | none (same style) |
| Dot plot | `dot-plot` | Category, Value | none (same style) |
| Funnel | `funnel` | Stage, Count | none (same style) |
| Pareto | `pareto` | Category, Count | none (same style) |

**Change over time** — trends, ranges and timelines

| Chart | Id | Reads these columns | Upstream example |
|-------|----|---------------------|------------------|
| Line | `line` | Date, Value | `vega-lite/line` |
| Step line | `step` | Date, Value | `vega-lite/line_step` |
| Area | `area` | Date, Value | `vega-lite/area` |
| Stacked area | `area-stacked` | Date, Value, Series | `vega-lite/stacked_area` |
| 100% stacked area | `area-percent` | Date, Value, Series | `vega-lite/stacked_area_normalize` |
| Streamgraph | `streamgraph` | Date, Value, Series | `vega-lite/stacked_area_stream` |
| Gantt | `gantt` | Task, Start, End | `vega-lite/bar_gantt` |
| Rolling average | `moving-average` | Date, Value | `vega-lite/layer_line_rolling_mean_point_raw` |
| Range and line | `combo` | Date, Range top, Range bottom, Line | `vega-lite/layer_dual_axis` |
| Candlestick | `candlestick` | Date, Open, High, Low, Close | `vega-lite/layer_candlestick` |
| Horizon | `horizon` | Position, Value | `vega-lite/area_horizon` |
| Cumulative total | `cumulative` | Values | `vega-lite/area_cumulative_freq` |
| Mean with confidence band | `error-band` | Date, Values | `vega-lite/layer_line_errorband_ci` |
| Range area | `range-area` | Date, Low, High | none (same style) |
| OHLC bars | `ohlc` | Date, Open, High, Low, Close | none (same style) |
| Sparkline | `sparkline` | Date, Value | none (same style) |
| Control chart | `control-chart` | Sample, Measurement | none (same style) |
| Timeline | `timeline` | Date, Event | none (same style) |

**Distribution** — how values are spread

| Chart | Id | Reads these columns | Upstream example |
|-------|----|---------------------|------------------|
| Histogram | `histogram` | Values | `vega-lite/histogram` |
| Histogram by group | `histogram-grouped` | Values, Group | `vega-lite/trellis_bar_histogram` |
| Dot histogram | `dot-histogram` | Values | `vega-lite/circle_wilkinson_dotplot` |
| Density | `density` | Values | `vega-lite/area_density` |
| Density by group | `density-groups` | Values, Group | `vega-lite/area_density_stacked` |
| Ridgeline | `ridgeline` | Values, Group | `vega-lite/area_density_facet` |
| Box plot | `box` | Group, Values | `vega-lite/boxplot_2D_vertical` |
| Strip plot | `strip` | Values, Group | `vega-lite/tick_strip` |
| Mean with error bars | `error-bars` | Group, Values | `vega-lite/layer_point_errorbar_ci` |
| Cumulative distribution | `ecdf` | Values | `vega-lite/area_cumulative_freq` |
| Q-Q plot | `qq-plot` | Values | `vega-lite/point_quantile_quantile` |
| Violin | `violin` | Group, Values | `vega/violin-plot` |

**Relationships** — how measures relate

| Chart | Id | Reads these columns | Upstream example |
|-------|----|---------------------|------------------|
| Scatter | `scatter` | X, Y | `vega-lite/point_2d` |
| Bubble | `bubble` | X, Y, Size | `vega-lite/point_bubble` |
| Scatter with trend | `scatter-trend` | X, Y | `vega-lite/layer_point_line_loess`, `vega-lite/layer_point_line_regression` |
| Connected scatter | `connected-scatter` | X, Y, Order | `vega-lite/connected_scatterplot` |
| Parallel coordinates | `parallel` | Colour by, Measures | `vega-lite/parallel_coordinate` |
| Scatter matrix | `scatter-matrix` | Measures, Colour by (optional) | `vega-lite/interactive_splom` |
| Quadrant | `quadrant` | X, Y, Label (optional) | none (same style) |
| Venn diagram | `venn` | Sets in the region, Items in exactly that region | none (same style) |

**Parts of a whole** — shares and proportions

| Chart | Id | Reads these columns | Upstream example |
|-------|----|---------------------|------------------|
| Pie | `pie` | Slice label, Slice size | `vega-lite/arc_pie` |
| Donut | `donut` | Slice label, Slice size | `vega-lite/arc_donut` |
| Nightingale rose | `rose` | Values | `vega-lite/arc_radial` |
| Radial bar | `radial-bar` | Ring label, Value | none (same style) |
| Waffle | `waffle` | Category, Amount | none (same style) |
| Pictogram | `pictogram` | Category, Amount | none (same style) |

**Heatmaps and matrices** — intensity across two dimensions

| Chart | Id | Reads these columns | Upstream example |
|-------|----|---------------------|------------------|
| Heatmap | `heatmap` | Rows, Columns, Colour | `vega-lite/rect_heatmap` |
| Heatmap with counts | `heatmap-annotated` | Rows, Columns | `vega-lite/layer_text_heatmap` |
| 2D histogram | `hist2d` | X, Y | `vega-lite/rect_binned_heatmap` |
| Calendar | `calendar` | Date, Closing value | `vega/calendar-view` |
| Contour plot | `contour` | X, Y, Group | `vega/contour-plot` |
| Correlation matrix | `correlation` | Measures | none (same style) |

**Progress and KPIs** — single numbers and targets

| Chart | Id | Reads these columns | Upstream example |
|-------|----|---------------------|------------------|
| Bullet chart | `bullet` | Measure, Band 1, Band 2, Band 3, Actual, Comparison, Target | `vega-lite/facet_bullet` |
| Gauge | `gauge` | Label (optional), Value | none (same style) |

**Hierarchies** — nested and tree-shaped data

| Chart | Id | Reads these columns | Upstream example |
|-------|----|---------------------|------------------|
| Treemap | `treemap` | Id, Label (optional), Parent id, Size | `vega/treemap` |
| Sunburst | `sunburst` | Id, Label (optional), Parent id, Size | `vega/sunburst` |
| Circle packing | `circle-pack` | Id, Label (optional), Parent id, Size | `vega/circle-packing` |
| Tree | `tree` | Id, Label (optional), Parent id, Size | `vega/tree-layout` |
| Radial tree | `radial-tree` | Id, Label (optional), Parent id, Size | `vega/radial-tree-layout` |
| Icicle | `icicle` | Id, Label (optional), Parent id, Size | `vega/sunburst` |
| Dendrogram | `dendrogram` | Id, Label (optional), Parent id, Size | `vega/tree-layout` |

**Flows and networks** — connections between things

| Chart | Id | Reads these columns | Upstream example |
|-------|----|---------------------|------------------|
| Arc diagram | `arc-diagram` | From, To, Weight (optional), Group of the “From” item (optional) | `vega/arc-diagram` |
| Force network | `force` | From, To, Weight (optional), Group of the “From” item (optional) | `vega/force-directed-layout` |
| Edge bundling | `edge-bundling` | From, To | `vega/edge-bundling` |
| Chord | `chord` | From, To, Amount (optional) | none (same style) |
| Sankey | `sankey` | From, To, Amount (optional) | none (same style) |

**Text** — words sized by weight

| Chart | Id | Reads these columns | Upstream example |
|-------|----|---------------------|------------------|
| Word cloud | `word-cloud` | Text | `vega/word-cloud` |

**Maps** — values by place

| Chart | Id | Reads these columns | Upstream example |
|-------|----|---------------------|------------------|
| US county map | `map-us` | County FIPS id, Value | `vega-lite/geo_choropleth` |
| US point map | `bubble-map-us` | Latitude, Longitude | `vega-lite/geo_layer` |
| World map | `map-world` | Country, Value | `vega-lite/geo_choropleth` |
| World point map | `bubble-map-world` | Latitude, Longitude | `vega-lite/geo_layer` |

**Edits to upstream specs**

Every other chart is its upstream example with only your data and column names filled in. These are the exceptions, each removing or replacing something that only made sense for the example’s own data:

| Chart | Upstream example | Edit |
|-------|------------------|------|
| `hbar` | `vega-lite/layer_bar_labels` | Its x scale domain [0, 60] fits the example’s three values |
| `hbar` | `vega-lite/bar_aggregate` | It keeps one year (`datum.year == 2000`) of a multi-year file; your table is the data |
| `hbar` | `vega-lite/bar_aggregate` | Its x axis title “population” names the example’s own field |
| `bar-percent` | `vega-lite/stacked_bar_normalize` | It filters one year and derives `gender` from the example’s `sex` code; your table already has the split |
| `bar-percent` | `vega-lite/stacked_bar_normalize` | Its y axis title “population” names the example’s own field |
| `line` | `vega-lite/line` | It plots one stock (`symbol === 'GOOG'`) from a multi-stock file; your table is the series |
| `step` | `vega-lite/line_step` | It plots one stock (`symbol === 'GOOG'`) from a multi-stock file; your table is the series |
| `area` | `vega-lite/area` | Its y axis title “count” names the example’s own field |
| `bump` | `vega-lite/window_rank` | Its chart title names the example’s own data |
| `bump` | `vega-lite/window_rank` | Its ranking breaks ties on a second column (`diff`) your table does not have |
| `bump` | `vega-lite/window_rank` | Its colour scale lists the example’s four teams with fixed colours |
| `dumbbell` | `vega-lite/layer_ranged_dot` | It keeps five named countries and two years of a larger file |
| `dumbbell` | `vega-lite/layer_ranged_dot` | Its axis and legend titles are the example’s own wording |
| `dumbbell` | `vega-lite/layer_ranged_dot` | Its colour scale pins the example’s two years (1955, 2000) |
| `waterfall` | `vega-lite/waterfall_chart` | Its x axis title “Months” is the example’s own wording; here it is your column |
| `waterfall` | `vega-lite/waterfall_chart` | Its y axis title “Amount” is the example’s own wording; here it is your column |
| `pyramid` | `vega-lite/bar_diverging_stack_population_pyramid` | It filters one year and derives `gender` from the example’s `sex` code; your table has Gender (Female / Male) already, which also decides which side a bar is drawn on |
| `pyramid` | `vega-lite/bar_diverging_stack_population_pyramid` | Its x axis title “population” names the example’s own field; here it is your value column |
| `bar-diverging` | `vega-lite/bar_diverging_stack_transform` | Its axis and legend titles (“Question”, “Response”, “Percentage”) are the example’s own wording |
| `moving-average` | `vega-lite/layer_line_rolling_mean_point_raw` | Its layer titles (“Max Temperature”, “Rolling Mean of Max Temperature”) and axis title name the example’s own field; the axis is titled with your column |
| `combo` | `vega-lite/layer_dual_axis` | It keeps one city (`location == "Seattle"`) of a multi-city file |
| `combo` | `vega-lite/layer_dual_axis` | Its range axis is fixed to [0, 30] °C and titled “Avg. Temperature (°C)” / “Precipitation (inches)” for the example’s data |
| `candlestick` | `vega-lite/layer_candlestick` | Its x axis title “Date in 2009” and %m/%d format describe the example’s data |
| `horizon` | `vega-lite/area_horizon` | Its band height 50 (domain [0, 50] and `datum.y - 50`) is half of the example’s largest value; here it is half of yours |
| `density` | `vega-lite/area_density` | Its x axis title “IMDB Rating” names the example’s own field |
| `density-groups` | `vega-lite/area_density_stacked` | Its chart title names the example’s own data |
| `density-groups` | `vega-lite/area_density_stacked` | Its density extent [2500, 6500] is the range of the example’s body masses |
| `density-groups` | `vega-lite/area_density_stacked` | Its x axis title “Body Mass (g)” names the example’s own field |
| `ridgeline` | `vega-lite/area_density_facet` | Its chart title names the example’s own data |
| `ridgeline` | `vega-lite/area_density_facet` | Its density extent [2500, 6500] is the range of the example’s body masses |
| `ridgeline` | `vega-lite/area_density_facet` | Its x axis title “Body Mass (g)” names the example’s own field |
| `error-bars` | `vega-lite/layer_point_errorbar_ci` | Its x axis title “Barley Yield” names the example’s own field |
| `error-band` | `vega-lite/layer_line_errorband_ci` | Its y axis title “Mean of Miles per Gallon (95% CIs)” names the example’s own field |
| `parallel` | `vega-lite/parallel_coordinate` | Its four measures (Beak Length, Beak Depth, Flipper Length, Body Mass) are the example’s columns; they become the columns you choose |
| `scatter-matrix` | `vega-lite/interactive_splom` | Its repeat lists the example’s three columns (Horsepower, Acceleration, Miles_per_Gallon); they become the columns you choose |
| `icicle` | `vega/sunburst` | The partition is laid out in width × height instead of angle × radius, and the arcs become rectangles |
| `dendrogram` | `vega/tree-layout` | Its layout option starts on “cluster” (a choice the upstream spec itself offers) instead of “tidy” |
| `map-world` | `vega-lite/geo_choropleth` | It points at the world countries file with an equal-area world projection, in place of the US states/counties file and the albersUsa projection |
| `bubble-map-world` | `vega-lite/geo_layer` | It points at the world countries file with an equal-area world projection, in place of the US states/counties file and the albersUsa projection |

<a id="markdown-diagrams-mermaid"></a>

### Diagrams (Mermaid)

Fenced `mermaid` blocks render to inline SVG in PDF with no external service, coloured from your
theme. In Word and PowerPoint they are embedded as images (this needs the `[mermaid]` extra,
which installs `cairosvg`; without it the code block stays as text).

Each diagram gets a text alternative for screen readers and Word/PowerPoint alt text: write
Mermaid's `accTitle:` / `accDescr:`, or an `<!-- alt: … -->` comment before the fence; without
either a description is generated ("Pie chart: Sales by region, 4 slices"). See
[Accessibility](#accessibility-text-alternatives).

Diagrams are drawn by the `mermaid` [plugin](#plugins) (`plugins/mermaid`), which a plain
`uv sync` installs. In an install without it (`uv sync --no-default-groups`, or the released
core wheel) a `mermaid` block stays a code block and `md-doc lint` names the plugin to install
(`uv sync --group mermaid`).

| Diagram | Keyword |
|---------|---------|
| Flowchart (13 node shapes, 4 edge styles, labels, classes, subgraphs) | `flowchart` / `graph` |
| Pie and donut | `pie`, `donut` |
| Bar chart | `bar` / `xychart-beta` |
| Gauge | `gauge` |
| Sequence | `sequenceDiagram` |
| Timeline | `timeline` |
| Gantt | `gantt` |
| Mind map | `mindmap` |
| Entity-relationship | `erDiagram` |
| State | `stateDiagram`, `stateDiagram-v2` |
| Class (UML) | `classDiagram` |
| User journey | `journey` |
| Git graph | `gitGraph` |
| Quadrant chart | `quadrantChart` |
| Sankey | `sankey`, `sankey-beta` |
| Radar | `radar-beta` |
| Treemap | `treemap-beta` |
| Packet | `packet`, `packet-beta` |
| Block | `block`, `block-beta` |
| Kanban | `kanban` |
| Architecture | `architecture-beta` |
| C4 | `C4Context`, `C4Container`, `C4Component`, `C4Dynamic`, `C4Deployment` |
| Requirement | `requirementDiagram` |
| ZenUML | `zenuml` |
| Use case (UML) | `usecase-beta` |
| Swimlanes | `swimlane-beta` |
| Agent flow | `agentflow-beta` |
| BPMN 2.0 (ISO/IEC 19510) | `bpmn` |
| Tree view | `treeView-beta` |
| Ishikawa (fishbone) | `ishikawa-beta` |
| Venn | `venn-beta` |
| Cynefin | `cynefin-beta` |
| Wardley map | `wardley-beta` |
| Railroad (syntax) | `railroad-ebnf-beta`, `railroad-abnf-beta`, `railroad-peg-beta`, `railroad-beta` |
| Event modeling | `eventmodeling` |

````markdown
```mermaid
flowchart LR
    A["Submit"] --> B{"Approved?"}
    B -- "yes" --> C["Process"]
    B -- "no" --> D["Request info"]
```
````

**Rendered example:**

```mermaid
flowchart LR
    A["Submit"] --> B{"Approved?"}
    B -- "yes" --> C["Process"]
    B -- "no" --> D["Request info"]
```

Keep labels short. [Every diagram type has a worked example](#markdown-diagram-gallery) at the
end of this section.

**Flowchart syntax.** Everything in the usual Mermaid flowchart grammar that affects the
drawing is supported:

| Syntax | Result |
|--------|--------|
| `A --> B`, `A --- B`, `A -.-> B`, `A ==> B` | solid, plain line, dotted and thick edges (extra dashes are fine) |
| `A -- text --> B`, `A -->\|text\| B`, `A -. text .-> B`, `A == text ==> B` | labelled edges, quoted or not |
| `A --o B`, `A --x B`, `A <--> B`, `A o--o B` | circle and cross ends, two-way arrows |
| `A --> B & C`, `B & C --> D` | fan out and in |
| `A ~~~ B` | invisible link: places `B` after `A` in the layout without drawing a line |
| `A([x])`, `A((x))`, `A[(x)]`, `A{{x}}`, `A[[x]]`, `A>x]`, `A[/x/]`, `A[\x\]`, `A[/x\]`, `A[\x/]` | stadium, circle, cylinder, hexagon, subroutine, flag, parallelograms, trapezoids |
| `classDef name fill:#d4edda,stroke:#28a745,color:#14532d`, `A:::name`, `class A,B name`, `style A fill:#fff` | per-node overrides (`fill`, `stroke`, `stroke-width`, `stroke-dasharray`, `color`) |
| `linkStyle 0,2 stroke:#dc3545,stroke-width:2px`, `linkStyle default ...` | per-edge overrides, numbered in the order edges appear |
| `subgraph id [Title]`, `subgraph "Title"`, nested `subgraph` | framed groups |
| a node listed inside a `subgraph` block (alone or in an edge such as `A --> B`) | joins that group, even if it appeared earlier in the diagram; a node already in a group that closed first (an inner group, or an earlier one listing it too) stays there, as in Mermaid. A group with no nodes is still drawn as an empty frame |
| `direction TB` (or `LR`, `RL`, `BT`) inside a `subgraph` | that group flows its own way, whatever the parent's direction |
| `style GroupId fill:#dbeafe,stroke:#1d4ed8,color:#1e3a8a`, `class GroupId name` | colour a group's frame (`fill`, `stroke`, `stroke-width`, `stroke-dasharray`, `fill-opacity`; `color` sets the title, which otherwise picks dark or white to read on the fill) |
| `A@{ shape: doc, label: "Spec" }` | Mermaid 11 shape names and aliases (`rect`, `rounded`, `stadium`, `diam`, `hex`, `cyl`, `doc`, `circle`, `lean-r`, `subproc`, ...) |
| `A --> Group`, `Group --> B`, `GroupA --> GroupB` | edges to and from a subgraph meet its frame, not a node inside it |

Nodes are laid out in ranks with crossings minimised, long and looping edges run in their own
lanes, and edges leaving one node fan out instead of sharing a line. Override individual nodes
with `classDef` or `style`.

When a group sets its own `direction`, or an edge starts or ends on a group, every group is laid
out as one block: its contents are arranged in the group's direction and the block takes its
place in the parent's flow, so frames never overlap. An edge that leaves its group is routed at
right angles around any frame in its way (and off other lines and frame titles), and edge labels
move apart rather than overprint each other. See the
[coloured groups example](#markdown-gallery-coloured-groups).

**How diagrams look.** Every diagram type shares one design system, so a document's diagrams
read as a set:

- *Size.* A diagram renders at its natural size, with 12px labels that sit beside body text.
  When a flowchart, state, ER or class diagram would be wider than the text column, it is fitted
  without shrinking its text:
  - a single left-to-right chain (`A --> B --> C ...`), or nodes with no links at all, wraps into
    rows that still read left to right, like a line of text
    ([example](#markdown-gallery-wrapped-rows));
  - otherwise long node labels wrap, and if it is still too wide it is laid out in the other
    direction (left-to-right becomes top-down).

  Keep the declared direction for one diagram with
  `%%{init: {"flowchart": {"keepDirection": true}}}%%`, or the equivalent
  `%%{ mddoc: { keep_direction: true } }%%`; the diagram then stays as written and shrinks to
  the column instead. Turn fitting off altogether with
  `%%{init: {"flowchart": {"autoFit": false}}}%%`. Word and PowerPoint use the same sizes.
- *Bundled fans.* When three or more lines leave (or arrive at) one side of a node along a
  channel, they travel together as one trunk (drawn like any other line) on the node's centre
  line and split later. A trunk never runs along another edge's line, and unrelated lines that
  share a channel are kept at least 14px apart so two never read as one. Switch bundling off with
  `%%{ mddoc: { bundle_edges: false } }%%`.
- *Tall diagrams.* A flowchart, state, use case or agent flow diagram taller than the page's
  text area is split across pages, in PDF and in Word: it is cut between ranks (or between
  wrapped rows), never through a node, with extra space opened at each cut. Every line that
  crosses a cut ends in a small lettered circle (an off-page connector) at the bottom of one part
  and starts again from the same letter at the top of the next, so you can follow it over the
  page. A group frame that spans a cut continues in the next part. Each part is a figure of its
  own, so a part that does not fit below the text above it starts on the next page.
  PowerPoint slides are never split (a slide shrinks the diagram to fit). See the
  [example](#markdown-gallery-spans-pages).
- *Checks.* A line md-doc cannot read in a flowchart, sequence, Gantt or pie diagram is left out
  with a warning that quotes it, and a diagram that would draw nothing warns instead of leaving a
  blank space. A diagram still taller than a page, because it cannot be cut (another diagram
  type, a single huge node, or left-to-right columns with no clear gap between rows), warns that
  the PDF and Word output will cut it off; split it into smaller diagrams.
- *Fonts.* Diagrams use the theme's `body` font. Boxes are sized by measuring text with the font
  file that will actually draw it, so wide faces such as DejaVu Sans never overflow. Fonts added
  with the [`fonts`](#configuration) key are used in diagrams too, including the images embedded
  in Word and PowerPoint.
- *Structural diagrams* (flowchart, state, sequence, ER, timeline, mind map) take their colours
  from the theme: light brand-tinted cards with a hairline border, the primary colour for start
  and end shapes and ER headers, and the accent for decisions.
- *Data charts* (pie, donut, bar, Gantt and the other multi-series diagrams) draw eight series
  colours in a fixed order. With a branded theme the series start with the **primary and accent
  colours**, then continue with the built-in colour-blind-safe colours that stay clearly different
  from them; without a brand they are the built-in palette. A theme can set the series itself, or
  switch back to the built-in palette: see [Diagram colours in the theme](#themes-diagram-colours).
  Past eight slices the smallest fold into "Other". Labels and values are always in text colours,
  never the series colour.
- Bars are thin with rounded ends, gridlines are solid hairlines, axis ticks are round numbers
  (0, 50, 100), large numbers are compacted (1.3K, 2.5M), and values are labelled only where
  they fit.

**Other diagram syntax.**

| Diagram | Supported beyond the basics |
|---------|------------------------------|
| Sequence | `participant A as Alice`, `actor`, `autonumber`, `Note left of / right of / over A,B`, `loop` / `alt` / `else` / `opt` / `par` / `and` / `critical` / `break` blocks, `rect rgb(...) ... end` highlight regions in that colour, `box <colour> <Label> ... end` around participant declarations (a tinted band behind their lifelines; `box Label` alone is outlined), `activate` / `deactivate` and `->>+` / `-->>-`, arrows `->>` `-->>` `->` `-->` `-x` `--x` `-)` `--)` `<<->>` |
| Pie / donut | `pie showData title …` on the first line; legend with percentages (and values with `showData`) |
| Bar | `xychart-beta`, `title`, `x-axis "Title" [..]`, `y-axis "Title" 0 --> 200`, several `bar [..]` and `line [..]` series, `horizontal` |
| Gauge | `title`, `value`, `min`, `max`, `label`, written as `value 72` or `value: 72` |
| Gantt | `done`, `active`, `crit` and `milestone` tags, `after id`, durations or end dates; bars coloured by section on a calendar-aligned axis; `classDef name fill:#hex,stroke:#hex,color:#hex` with `section Name:::name`, `Task:::name : ...` or `class taskId,Section name` to set the colours (a task's class beats `crit`, which beats its section's) |
| ER | attribute keys (`int id PK`, `string ref FK`, `PK,FK`), identifying `--` and non-identifying `..` links, crow's-foot ends for every cardinality |
| Timeline | `title`, `section`, several events per period (`2022 : A : B`, or a line starting with `:`) |
| Mind map | node shapes `((x))`, `(x)`, `[x]`, `{{x}}`, `))x((`; branches balanced either side of the root, one colour per branch; `classDef name fill:...,stroke:...,color:...` with `id[Label]:::name`, a `:::name` line under a node, `class id name` or `style id fill:...` (by id or label); a styled node's colour carries on to its branch's links and child borders |
| Class | `class X { ... }` bodies or `X : +member`, visibility `+ - # ~`, static `$` (underlined), abstract `*` (italic), generics `List~int~`, `<<interface>>` and other stereotypes, `direction`, `namespace`, `note for X "..."`, relationships `<\|--` `*--` `o--` `-->` `--` `..>` `..\|>` `..` (either way round) with cardinalities `"1" --> "*"` and `: labels` |
| User journey | `title`, `section`, `Task: score: Actor, Actor` (score 1-5 drawn as a satisfaction curve in good-to-bad status colours, actors as dots with a legend) |
| Git graph | `commit` (`id`, `tag`, `type: HIGHLIGHT \| REVERSE`, `msg`), `branch` (`order`), `checkout` / `switch`, `merge` (`id`, `tag`), `cherry-pick id: "..."`, `gitGraph TB:` for a vertical graph |
| Quadrant | `title`, `x-axis Low --> High`, `y-axis`, `quadrant-1`..`4`, points `Name: [x, y]` with `radius`, `color`, `stroke-color`, `stroke-width` or `:::class` + `classDef`; labels move to stay clear of each other |
| Sankey | CSV rows `source,target,value` (quote names containing commas); config `sankey`: `showValues`, `nodeAlignment`, `linkColor` (`source`, `target` or a hex colour), `nodeWidth`, `nodePadding`, `nodeColors` |
| Radar | `title`, `axis id["Label"], ...`, `curve id["Label"]{1, 2, 3}` or `{axis: value, ...}`, `max`, `min`, `ticks`, `graticule circle \| polygon`, `showLegend` |
| Treemap | quoted section names and `"Leaf": value` lines, nested by indentation; config `treemap.valueFormat` (`,`, `$`, `$,.2f`, `.1%`) |
| Packet | `start-end: "Field"`, `bit: "Flag"`, `+bits: "Field"`, `title`; config `packet`: `bitsPerRow`, `showBits`, `bitOrder: descending` |
| Block | `columns N`, `id:span`, `space` / `space:N`, flowchart node shapes, nested `block:id:span ... end`, block arrows `id<["label"]>(right \| left \| up \| down \| x \| y)`, edges with labels, `style`, `classDef`, `class` |
| Kanban | columns `id[Title]` (or bare titles), indented tasks `id[Text]@{ ticket: ..., assigned: ..., priority: 'Very High' \| 'High' \| 'Low' \| 'Very Low' }` |
| Architecture | `group id(icon)[Title] in parent`, `service id(icon)[Title] in group`, `junction id`, edges `a:R --> L:b` (sides `L R T B`, `<`/`>` arrows, `{group}`), `align row \| column`; icons `cloud`, `database`, `disk`, `internet`, `server` (other icon names show a generic tile) |
| C4 | `Person`, `System`, `Container`, `Component` with `Db` / `Queue` / `_Ext` variants, `Boundary`, `Enterprise_Boundary`, `System_Boundary`, `Container_Boundary`, `Deployment_Node` / `Node` blocks, `Rel`, `BiRel`, `Rel_U/D/L/R`, `Rel_Back`, `RelIndex`, `$named` arguments, `UpdateLayoutConfig($c4ShapeInRow, $c4BoundaryInRow)`; colours follow the C4 roles in your brand primary, grey for external |
| Requirement | `requirement`, `functionalRequirement`, `interfaceRequirement`, `performanceRequirement`, `physicalRequirement`, `designConstraint` and `element` blocks; `a - satisfies -> b` and `b <- satisfies - a` with `contains`, `copies`, `derives`, `satisfies`, `verifies`, `refines`, `traces` |
| Use case | `actor Name`, `Id("Use case")` ellipses, `Id[Label]` boxes, `systemBoundary Name ... end`, `A --> B`, `A ..> : include B` / `: extend B` (drawn as «include» / «extend»), `A --\|> B` generalisation, `direction LR \| TB` |
| Swimlanes | `swimlane-beta LR \| TB`; each top-level `subgraph` is a lane, steps sit in their lane in flow order; full flowchart node and edge syntax |
| Agent flow | `agentflow-beta TB \| LR`, `flow id["Agent"] ... end` groups, `global ... end`, typed shapes `@{ shape: task \| tool \| input \| decision \| refdoc \| action }`, `id@{ view: collapsed }` folds a flow into one node, `--x` failure edges in red |
| BPMN | `bpmn LR \| TB`; elements `id@{ shape: start-event \| intermediate-event \| end-event \| task \| user-task \| service-task \| script-task \| manual-task \| send-task \| receive-task \| business-rule-task \| subprocess \| xor-gateway \| and-gateway \| or-gateway \| event-gateway \| data-object \| data-store, label: "Text", trigger: message \| timer \| error \| signal \| escalation \| terminate }`; `pool Name ... end` and `lane Name ... end`; `-->` sequence flow, `-.->` message flow, `-.-` association |
| Tree view | indented lines or pasted `tree` output (`├──`, `└──`); names ending `/` are folders, `## note` adds a description, `:::highlight` marks a row, `icon(...)`; config `treeView.showIcons` |
| Ishikawa | first line is the effect; indented categories alternate above and below the spine, with causes and sub-causes nested under them |
| Venn | `title`, `set Id["Label"]:size`, `union A,B["Label"]:size` (two or more sets), indented `text Id["Label"]` items, `style Id fill:...,color:...,stroke:...,fill-opacity:...`, `classDef name ...` with `set Id:::name`, `union A,B:::name` or `class A,B name` (a `style` on the same set still wins) |
| Cynefin | `title`, `complex` / `complicated` / `clear` / `chaotic` / `confusion` blocks of quoted items, transitions `complex --> complicated : "Label"`; config `cynefin.showDomainDescriptions`, `cynefin.boundaryAmplitude` |
| Wardley map | `title`, `size [w, h]`, `evolution A -> B -> C` (with `@0.3` widths and `Label / Sub` pairs), `anchor` and `component Name [visibility, evolution]` with `label [dx, dy]` and `(inertia)`, `(build)`, `(buy)`, `(outsource)`, `(market)`; links `->`, `-.->`, `+>`, `+<`, `+<>`, `+'label'>`, `A -> B; label`; `evolve`, `pipeline X { ... }`, `note`, `annotations` / `annotation N,[v, e] "text"`, `accelerator`, `deaccelerator` |
| Railroad | EBNF (`=` or `::=`, `\|`, `,`, `[ ]`, `{ }`, `?`, `*`, `+`, `A - B`, `? special ?`, comments), ABNF (`/`, `*A`, `1*A`, `2*4A`, `%x41-5A`, `;` comments), PEG (`<-`, `/`, `&A`, `!A`, `.`, `#` comments) and IR constructors (`sequence`, `choice`, `optional`, `zeroOrMore`, `oneOrMore`, `terminal`, `nonterminal`, `special`); long rules wrap onto several rows |
| Event modeling | `tf` / `timeframe` and `rf` / `resetframe NN type Name`, types `ui`, `pcr` / `processor`, `cmd` / `command`, `rmo` / `readmodel`, `evt` / `event`; `Namespace.Name` adds a lane, inline `{ data }`, `[[DataBlock]]` with `data Name { ... }`, `->> NN` extra links; flows are inferred frame to frame unless a reset frame breaks them |
| ZenUML | drawn as a sequence diagram: `@Actor` / `@Database` annotators, `A as Alice`, `A->B: msg`, sync calls `A.method(args) { ... }`, `x = A.method()`, `return`, `@return`, `new A()`, `if` / `else if` / `else`, `while` / `for` / `loop`, `opt`, `par`, `try` / `catch` / `finally` |

**Themes, dark mode and titles.** A diagram can carry Mermaid's own configuration, either as
`%%{init: {...}}%%` or as a front-matter `config:` block:

````markdown
```mermaid
---
title: Order flow
config:
  theme: base
  themeVariables:
    primaryColor: "#7a1f5c"
---
flowchart LR
    A --> B
```
````

- `theme: dark` draws the diagram for a dark background, using lifted brand colours and the dark
  steps of the data palette. A theme whose `body` or `@page` background is dark switches every
  diagram to dark mode automatically, and Word/PowerPoint images get the dark background.
- `theme: neutral` (greys) and `theme: forest` (greens) replace the brand colours;
  `theme: default` keeps them.
- `themeVariables`: `primaryColor`, `secondaryColor` (accent), `primaryBorderColor`,
  `primaryTextColor` / `textColor`, `lineColor`, `fontFamily`, `background` and `darkMode`.
- A front-matter `title` is drawn above any diagram.

Every Mermaid diagram type is drawn, including the beta ones listed above. A diagram type
Mermaid adds later is left as an ordinary code block, with a warning in the build log, rather
than drawn incorrectly.

<a id="markdown-diagram-gallery"></a>

#### Gallery: every diagram type

Each example shows the source you type, then the diagram it produces with this handbook's theme.
Structural diagrams, and the lead colours of the data charts, follow the theme (see
[Diagram colours in the theme](#themes-diagram-colours)). The same examples are in
`examples/feature-showcase/diagram-gallery.md`.

##### Flowchart

`flowchart`, `graph`. Nodes, edge styles and labels, classes.

````markdown
```mermaid
flowchart LR
    A([Customer]) -- places order --> B[/Order form/]
    B --> C{Valid?}
    C -->|yes| D[Pick and pack]
    C -->|no| G[Reject]:::bad
    D --> E[(Inventory)]
    D --> I[Ship]
    G -.-> A
    classDef bad fill:#fdecea,stroke:#d03b3b
```
````

```mermaid
flowchart LR
    A([Customer]) -- places order --> B[/Order form/]
    B --> C{Valid?}
    C -->|yes| D[Pick and pack]
    C -->|no| G[Reject]:::bad
    D --> E[(Inventory)]
    D --> I[Ship]
    G -.-> A
    classDef bad fill:#fdecea,stroke:#d03b3b
```

##### Flowchart with groups

`flowchart` with `subgraph`. Framed groups with a decision loop inside.

````markdown
```mermaid
flowchart TD
    S([Start]) --> A[Collect requirements]
    subgraph Build
        A --> B{Approved?}
        B -->|yes| C[Implement]
        B -->|no| A
    end
    C --> D[Release]
    D --> E([Done])
```
````

```mermaid
flowchart TD
    S([Start]) --> A[Collect requirements]
    subgraph Build
        A --> B{Approved?}
        B -->|yes| C[Implement]
        B -->|no| A
    end
    C --> D[Release]
    D --> E([Done])
```

<a id="markdown-gallery-coloured-groups"></a>

##### Flowchart with coloured groups

`flowchart` with `subgraph`, `direction` and `style`. Each group is a coloured column that runs
top to bottom inside a left-to-right flow. `GOV --> REG` joins the frames themselves, and the
dotted `consults` link from one group to another goes round the frame between them.

````markdown
```mermaid
flowchart LR
    subgraph GOV["Government"]
        direction TB
        G1[Minister] --> G2[Department] --> G3[Agency]
    end
    subgraph REG["Regulator"]
        direction TB
        R1[Board] --> R2[Inspectors]
    end
    subgraph IND["Industry"]
        direction TB
        I1[Operators] --> I2[Suppliers] --> I3[Customers]
    end
    GOV -->|funds| REG
    REG -->|licenses| IND
    G2 -.->|consults| I2
    style GOV fill:#dbeafe,stroke:#1d4ed8
    style REG fill:#fef3c7,stroke:#b45309
    style IND fill:#ccfbf1,stroke:#0f766e
```
````

```mermaid
flowchart LR
    subgraph GOV["Government"]
        direction TB
        G1[Minister] --> G2[Department] --> G3[Agency]
    end
    subgraph REG["Regulator"]
        direction TB
        R1[Board] --> R2[Inspectors]
    end
    subgraph IND["Industry"]
        direction TB
        I1[Operators] --> I2[Suppliers] --> I3[Customers]
    end
    GOV -->|funds| REG
    REG -->|licenses| IND
    G2 -.->|consults| I2
    style GOV fill:#dbeafe,stroke:#1d4ed8
    style REG fill:#fef3c7,stroke:#b45309
    style IND fill:#ccfbf1,stroke:#0f766e
```

<a id="markdown-gallery-wrapped-rows"></a>

##### Flowchart that wraps into rows

`flowchart LR` with a chain too long for one line. It wraps into rows that still read left to right, instead of turning top-down.

````markdown
```mermaid
flowchart LR
    A[Receive the complaint] --> B[Log it in the register] --> C[Assign an investigator]
    C --> D[Investigate the issue] --> E[Agree on the remedy] --> F[Close and report back]
```
````

```mermaid
flowchart LR
    A[Receive the complaint] --> B[Log it in the register] --> C[Assign an investigator]
    C --> D[Investigate the issue] --> E[Agree on the remedy] --> F[Close and report back]
```

<a id="markdown-gallery-invisible-links"></a>

##### Flowchart with invisible links

`A ~~~ B` orders nodes without drawing a line, here to set out three themes in a row before the one link that matters.

````markdown
```mermaid
flowchart LR
    P[Policy] ~~~ Q[Process] ~~~ R[People]
    R --> S[Outcomes]
```
````

```mermaid
flowchart LR
    P[Policy] ~~~ Q[Process] ~~~ R[People]
    R --> S[Outcomes]
```

<a id="markdown-gallery-spans-pages"></a>

##### Flowchart that spans pages

`flowchart TD` too tall for one page. It is cut between ranks and each line over the cut
continues from a lettered connector at the top of the next part (the cut may fall on a new
page here, depending on what precedes it).

````markdown
```mermaid
flowchart TD
    S([Complaint received]) --> A1[Acknowledge within 2 days]
    A1 --> A2[Log in the register] --> A3[Assess severity]
    A3 --> A4[Assign an investigator] --> A5[Gather records]
    A5 --> A6[Interview the people involved] --> A7[Draft findings]
    A7 --> D{Findings agreed?}
    D -->|no| A6
    D -->|yes| A8[Agree the remedy] --> A9[Write to the complainant]
    A9 --> A10[Apply the remedy] --> A11[Check it worked]
    A11 --> A12[Record lessons learned] --> A13[Report to the board]
    A13 --> E([Closed])
```
````

```mermaid
flowchart TD
    S([Complaint received]) --> A1[Acknowledge within 2 days]
    A1 --> A2[Log in the register] --> A3[Assess severity]
    A3 --> A4[Assign an investigator] --> A5[Gather records]
    A5 --> A6[Interview the people involved] --> A7[Draft findings]
    A7 --> D{Findings agreed?}
    D -->|no| A6
    D -->|yes| A8[Agree the remedy] --> A9[Write to the complainant]
    A9 --> A10[Apply the remedy] --> A11[Check it worked]
    A11 --> A12[Record lessons learned] --> A13[Report to the board]
    A13 --> E([Closed])
```

##### Sequence

`sequenceDiagram`. Participants, messages, notes and `alt` / `loop` blocks.

````markdown
```mermaid
sequenceDiagram
    autonumber
    actor C as Customer
    participant W as Web app
    participant P as Payments
    participant S as Stock service
    C->>+W: Checkout
    W->>P: Authorise card
    alt card approved
        P-->>W: Approved
        W->>S: Reserve items
        S-->>W: Reserved
    else card declined
        P-->>W: Declined
        W--xC: Payment failed
    end
    Note over W,P: All calls are idempotent
    W-->>-C: Order confirmed
```
````

```mermaid
sequenceDiagram
    autonumber
    actor C as Customer
    participant W as Web app
    participant P as Payments
    participant S as Stock service
    C->>+W: Checkout
    W->>P: Authorise card
    alt card approved
        P-->>W: Approved
        W->>S: Reserve items
        S-->>W: Reserved
    else card declined
        P-->>W: Declined
        W--xC: Payment failed
    end
    Note over W,P: All calls are idempotent
    W-->>-C: Order confirmed
```

<a id="markdown-gallery-sequence-boxes"></a>

##### Sequence with boxes and highlights

`box <colour> <Label> ... end` groups participants on a tinted band; `rect <colour> ... end` highlights a run of messages.

````markdown
```mermaid
sequenceDiagram
    box rgb(219, 234, 254) Government
        participant M as Minister
        participant D as Department
    end
    box rgb(204, 251, 241) Industry
        participant O as Operator
    end
    participant P as Public
    M->>D: Set policy
    rect rgb(254, 243, 199)
        D->>O: Issue licence
        O-->>D: Report
    end
    O->>P: Provide service
```
````

```mermaid
sequenceDiagram
    box rgb(219, 234, 254) Government
        participant M as Minister
        participant D as Department
    end
    box rgb(204, 251, 241) Industry
        participant O as Operator
    end
    participant P as Public
    M->>D: Set policy
    rect rgb(254, 243, 199)
        D->>O: Issue licence
        O-->>D: Report
    end
    O->>P: Provide service
```

##### State

`stateDiagram-v2`. States, transitions, start and end markers.

````markdown
```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Review : submit
    Review --> Draft : changes
    Review --> Approved : approve
    Approved --> [*]
```
````

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Review : submit
    Review --> Draft : changes
    Review --> Approved : approve
    Approved --> [*]
```

##### Entity-relationship

`erDiagram`. Entities with keys and crow's-foot relationships.

````markdown
```mermaid
erDiagram
    CUSTOMER ||--o{ ORDER : places
    ORDER ||--|{ LINE_ITEM : contains
    PRODUCT ||--o{ LINE_ITEM : "appears in"
    CUSTOMER {
        string id PK
        string name
        string email
    }
    ORDER {
        int id PK
        string customer_id FK
        date placed
    }
    LINE_ITEM {
        int order_id PK,FK
        string sku FK
        int quantity
    }
```
````

```mermaid
erDiagram
    CUSTOMER ||--o{ ORDER : places
    ORDER ||--|{ LINE_ITEM : contains
    PRODUCT ||--o{ LINE_ITEM : "appears in"
    CUSTOMER {
        string id PK
        string name
        string email
    }
    ORDER {
        int id PK
        string customer_id FK
        date placed
    }
    LINE_ITEM {
        int order_id PK,FK
        string sku FK
        int quantity
    }
```

##### Mind map

`mindmap`. One colour per branch, balanced either side of the root.

````markdown
```mermaid
mindmap
  root((Strategy))
    Growth
      New markets
      Partnerships
    Efficiency
      Automation
      Cost review
    People
      Hiring
      Training
```
````

```mermaid
mindmap
  root((Strategy))
    Growth
      New markets
      Partnerships
    Efficiency
      Automation
      Cost review
    People
      Hiring
      Training
```

<a id="markdown-gallery-mindmap-colours"></a>

##### Mind map with a colour key

`classDef` and `:::name` give branches a shared colour key; each class colours its node and the links and borders of its branch.

````markdown
```mermaid
mindmap
  root((Regulation))
    gov[Government]:::gov
      Policy
      Funding
    ind[Industry]:::ind
      Operators
      Suppliers
    Public
  classDef gov fill:#dbeafe,stroke:#1d4ed8,color:#1e3a8a
  classDef ind fill:#ccfbf1,stroke:#0f766e,color:#134e4a
```
````

```mermaid
mindmap
  root((Regulation))
    gov[Government]:::gov
      Policy
      Funding
    ind[Industry]:::ind
      Operators
      Suppliers
    Public
  classDef gov fill:#dbeafe,stroke:#1d4ed8,color:#1e3a8a
  classDef ind fill:#ccfbf1,stroke:#0f766e,color:#134e4a
```

##### Timeline

`timeline`. Periods with one or more events.

````markdown
```mermaid
timeline
    title Company history
    section Early days
    2021 : Founded
    2022 : First customer : Seed round
    section Growth
    2023 : Series A
    2024 : 100 staff
```
````

```mermaid
timeline
    title Company history
    section Early days
    2021 : Founded
    2022 : First customer : Seed round
    section Growth
    2023 : Series A
    2024 : 100 staff
```

##### Gantt

`gantt`. Sections, task tags, dependencies; bars take the series palette.

````markdown
```mermaid
gantt
    title Launch plan
    dateFormat YYYY-MM-DD
    section Design
    Research   :done, a1, 2026-01-05, 14d
    Wireframes :active, after a1, 10d
    section Build
    Backend    :b1, 2026-01-26, 30d
    Frontend   :crit, 2026-02-09, 25d
    Launch     :milestone, 2026-03-10, 0d
```
````

```mermaid
gantt
    title Launch plan
    dateFormat YYYY-MM-DD
    section Design
    Research   :done, a1, 2026-01-05, 14d
    Wireframes :active, after a1, 10d
    section Build
    Backend    :b1, 2026-01-26, 30d
    Frontend   :crit, 2026-02-09, 25d
    Launch     :milestone, 2026-03-10, 0d
```

<a id="markdown-gallery-gantt-colours"></a>

##### Gantt with a colour key

`classDef` with `section Name:::name` colours a whole section; `Task:::name` colours one task.

````markdown
```mermaid
gantt
    dateFormat YYYY-MM-DD
    classDef gov fill:#1d4ed8
    classDef ind fill:#0f766e
    classDef risk fill:#b45309,stroke:#78350f
    section Government:::gov
    Draft policy    :p1, 2026-01-05, 20d
    Consult         :p2, after p1, 15d
    section Industry:::ind
    Prepare systems :i1, 2026-01-20, 25d
    Pilot:::risk    :i2, after i1, 10d
    Go live         :milestone, i3, after i2, 0d
```
````

```mermaid
gantt
    dateFormat YYYY-MM-DD
    classDef gov fill:#1d4ed8
    classDef ind fill:#0f766e
    classDef risk fill:#b45309,stroke:#78350f
    section Government:::gov
    Draft policy    :p1, 2026-01-05, 20d
    Consult         :p2, after p1, 15d
    section Industry:::ind
    Prepare systems :i1, 2026-01-20, 25d
    Pilot:::risk    :i2, after i1, 10d
    Go live         :milestone, i3, after i2, 0d
```

##### Pie

`pie`. Slices in the series palette, with a percentage legend.

````markdown
```mermaid
pie title Revenue by region
    "North" : 42
    "South" : 23
    "East" : 18
    "West" : 11
    "Other markets" : 6
```
````

```mermaid
pie title Revenue by region
    "North" : 42
    "South" : 23
    "East" : 18
    "West" : 11
    "Other markets" : 6
```

##### Donut

`donut`. The same data as a pie, with a total in the centre.

````markdown
```mermaid
donut showData
    "Done" : 64
    "In progress" : 24
    "Blocked" : 12
```
````

```mermaid
donut showData
    "Done" : 64
    "In progress" : 24
    "Blocked" : 12
```

##### Bar and line

`xychart-beta`. Bar and line series on round-number axes.

````markdown
```mermaid
xychart-beta
    title "Quarterly revenue"
    x-axis [Q1, Q2, Q3, Q4]
    y-axis "Revenue ($K)"
    bar [120, 145, 160, 190]
    line [110, 140, 150, 170]
```
````

```mermaid
xychart-beta
    title "Quarterly revenue"
    x-axis [Q1, Q2, Q3, Q4]
    y-axis "Revenue ($K)"
    bar [120, 145, 160, 190]
    line [110, 140, 150, 170]
```

##### Gauge

`gauge`. A single value on a dial.

````markdown
```mermaid
gauge
    title Customer satisfaction
    value: 72
    max: 100
```
````

```mermaid
gauge
    title Customer satisfaction
    value: 72
    max: 100
```

##### Class

`classDiagram`. Members, visibility, relationships and cardinalities.

````markdown
```mermaid
classDiagram
    class Animal {
        <<abstract>>
        +String name
        -int age
        +makeSound()* void
        +getCount()$ int
    }
    class Duck {
        +swim()
        +quack()
    }
    class Fish {
        -int sizeInFeet
        -canEat()
    }
    class Pond {
        +List~Duck~ ducks
    }
    Animal <|-- Duck
    Animal <|-- Fish
    Pond "1" *-- "many" Duck : contains
    Duck ..> Fish : eats
```
````

```mermaid
classDiagram
    class Animal {
        <<abstract>>
        +String name
        -int age
        +makeSound()* void
        +getCount()$ int
    }
    class Duck {
        +swim()
        +quack()
    }
    class Fish {
        -int sizeInFeet
        -canEat()
    }
    class Pond {
        +List~Duck~ ducks
    }
    Animal <|-- Duck
    Animal <|-- Fish
    Pond "1" *-- "many" Duck : contains
    Duck ..> Fish : eats
```

##### User journey

`journey`. Task scores drawn as a satisfaction curve.

````markdown
```mermaid
journey
    title My working day
    section Go to work
      Make tea: 5: Me
      Go upstairs: 3: Me
      Do work: 1: Me, Cat
    section Go home
      Go downstairs: 5: Me
      Sit down: 4: Me, Cat
```
````

```mermaid
journey
    title My working day
    section Go to work
      Make tea: 5: Me
      Go upstairs: 3: Me
      Do work: 1: Me, Cat
    section Go home
      Go downstairs: 5: Me
      Sit down: 4: Me, Cat
```

##### Git graph

`gitGraph`. Branches, commits, merges, tags.

````markdown
```mermaid
gitGraph
    commit id: "init"
    commit
    branch develop
    checkout develop
    commit id: "feature-a"
    branch feature
    checkout feature
    commit id: "wip" type: HIGHLIGHT
    checkout main
    merge develop tag: "v1.0"
    checkout feature
    commit
    checkout develop
    merge feature
    checkout main
    commit tag: "v1.1"
```
````

```mermaid
gitGraph
    commit id: "init"
    commit
    branch develop
    checkout develop
    commit id: "feature-a"
    branch feature
    checkout feature
    commit id: "wip" type: HIGHLIGHT
    checkout main
    merge develop tag: "v1.0"
    checkout feature
    commit
    checkout develop
    merge feature
    checkout main
    commit tag: "v1.1"
```

##### Dark diagram

`%%{init: {'theme':'dark'}}%%`. Drawn on its own dark panel so it reads on a light page.

````markdown
```mermaid
%%{init: {'theme': 'dark'}}%%
flowchart LR
    A([Request]) --> B{Cached?}
    B -->|yes| C[Serve cache]
    B -->|no| D[Render page]
    D --> C
```
````

```mermaid
%%{init: {'theme': 'dark'}}%%
flowchart LR
    A([Request]) --> B{Cached?}
    B -->|yes| C[Serve cache]
    B -->|no| D[Render page]
    D --> C
```

##### Quadrant chart

`quadrantChart`. Points on a two-axis grid with quadrant labels.

````markdown
```mermaid
quadrantChart
    title Reach and engagement of campaigns
    x-axis Low Reach --> High Reach
    y-axis Low Engagement --> High Engagement
    quadrant-1 We should expand
    quadrant-2 Need to promote
    quadrant-3 Re-evaluate
    quadrant-4 May be improved
    Campaign A: [0.3, 0.6]
    Campaign B: [0.45, 0.23]
    Campaign C: [0.57, 0.69]
    Campaign D: [0.78, 0.34]
    Campaign E: [0.40, 0.34]
    Campaign F:::hot: [0.35, 0.78]
    classDef hot color: #d03b3b, radius : 7
```
````

```mermaid
quadrantChart
    title Reach and engagement of campaigns
    x-axis Low Reach --> High Reach
    y-axis Low Engagement --> High Engagement
    quadrant-1 We should expand
    quadrant-2 Need to promote
    quadrant-3 Re-evaluate
    quadrant-4 May be improved
    Campaign A: [0.3, 0.6]
    Campaign B: [0.45, 0.23]
    Campaign C: [0.57, 0.69]
    Campaign D: [0.78, 0.34]
    Campaign E: [0.40, 0.34]
    Campaign F:::hot: [0.35, 0.78]
    classDef hot color: #d03b3b, radius : 7
```

##### Sankey

`sankey`. Flow quantities as ribbons.

````markdown
```mermaid
sankey
Electricity grid,Heating and cooling - homes,113.726
Electricity grid,Industry,342.165
Electricity grid,Losses,56.691
Wind,Electricity grid,289.366
Solar,Electricity grid,59.901
Nuclear,Electricity grid,839.978
Gas,Electricity grid,26.861
Gas,Industry,46.477
Electricity grid,"Heating and cooling, commercial",88.14
```
````

```mermaid
sankey
Electricity grid,Heating and cooling - homes,113.726
Electricity grid,Industry,342.165
Electricity grid,Losses,56.691
Wind,Electricity grid,289.366
Solar,Electricity grid,59.901
Nuclear,Electricity grid,839.978
Gas,Electricity grid,26.861
Gas,Industry,46.477
Electricity grid,"Heating and cooling, commercial",88.14
```

##### Radar

`radar-beta`. Several curves over shared axes.

````markdown
```mermaid
radar-beta
  title Restaurant comparison
  axis food["Food"], service["Service"], price["Price"]
  axis ambiance["Ambiance"], wait["Wait time"]
  curve a["Restaurant A"]{4, 3, 2, 4, 3}
  curve b["Restaurant B"]{3, 4, 3, 3, 5}
  max 5
```
````

```mermaid
radar-beta
  title Restaurant comparison
  axis food["Food"], service["Service"], price["Price"]
  axis ambiance["Ambiance"], wait["Wait time"]
  curve a["Restaurant A"]{4, 3, 2, 4, 3}
  curve b["Restaurant B"]{3, 4, 3, 3, 5}
  max 5
```

##### Treemap

`treemap-beta`. Nested areas sized by value.

````markdown
```mermaid
treemap-beta
"Products"
    "Electronics"
        "Phones": 50
        "Computers": 30
        "Accessories": 20
    "Clothing"
        "Men's": 40
        "Women's": 40
"Services"
    "Support": 35
    "Training": 15
```
````

```mermaid
treemap-beta
"Products"
    "Electronics"
        "Phones": 50
        "Computers": 30
        "Accessories": 20
    "Clothing"
        "Men's": 40
        "Women's": 40
"Services"
    "Support": 35
    "Training": 15
```

##### Packet

`packet`. Bit-level protocol layouts.

````markdown
```mermaid
---
title: "TCP Packet"
---
packet
0-15: "Source Port"
16-31: "Destination Port"
32-63: "Sequence Number"
64-95: "Acknowledgment Number"
96-99: "Data Offset"
100-105: "Reserved"
106: "URG"
107: "ACK"
108: "PSH"
109: "RST"
110: "SYN"
111: "FIN"
112-127: "Window"
128-143: "Checksum"
144-159: "Urgent Pointer"
160-191: "(Options and Padding)"
192-255: "Data (variable length)"
```
````

```mermaid
---
title: "TCP Packet"
---
packet
0-15: "Source Port"
16-31: "Destination Port"
32-63: "Sequence Number"
64-95: "Acknowledgment Number"
96-99: "Data Offset"
100-105: "Reserved"
106: "URG"
107: "ACK"
108: "PSH"
109: "RST"
110: "SYN"
111: "FIN"
112-127: "Window"
128-143: "Checksum"
144-159: "Urgent Pointer"
160-191: "(Options and Padding)"
192-255: "Data (variable length)"
```

##### Block

`block`. A grid of blocks with spans, arrows and links.

````markdown
```mermaid
block
columns 1
  db(("DB"))
  blockArrowId6(down)
  block:ID
    A
    B["A wide one in the middle"]
    C
  end
  space
  D
  ID --> D
  C --> D
  style B fill:#e8eefc,stroke:#3c5aa8
```
````

```mermaid
block
columns 1
  db(("DB"))
  blockArrowId6(down)
  block:ID
    A
    B["A wide one in the middle"]
    C
  end
  space
  D
  ID --> D
  C --> D
  style B fill:#e8eefc,stroke:#3c5aa8
```

##### Kanban

`kanban`. Columns of tickets with metadata.

````markdown
```mermaid
kanban
  Todo
    [Create Documentation]
    docs[Create Blog about the new diagram]
  [In progress]
    id6[Create renderer so that it works in all cases]@{ priority: 'High' }
  id9[Ready for deploy]
    id8[Design grammar]@{ assigned: 'knsv' }
  id10[Ready for test]
    id4[Create parsing tests]@{ ticket: MC-2038, assigned: 'K.Sveidqvist', priority: 'High' }
    id66[last item]@{ priority: 'Very Low', assigned: 'knsv' }
  id11[Done]
    id5[define getData]
    id2[Title of diagram is more than 100 chars]@{ ticket: MC-2036, priority: 'Very High'}
```
````

```mermaid
kanban
  Todo
    [Create Documentation]
    docs[Create Blog about the new diagram]
  [In progress]
    id6[Create renderer so that it works in all cases]@{ priority: 'High' }
  id9[Ready for deploy]
    id8[Design grammar]@{ assigned: 'knsv' }
  id10[Ready for test]
    id4[Create parsing tests]@{ ticket: MC-2038, assigned: 'K.Sveidqvist', priority: 'High' }
    id66[last item]@{ priority: 'Very Low', assigned: 'knsv' }
  id11[Done]
    id5[define getData]
    id2[Title of diagram is more than 100 chars]@{ ticket: MC-2036, priority: 'Very High'}
```

##### Architecture

`architecture-beta`. Groups, services and directional connections.

````markdown
```mermaid
architecture-beta
    group api(cloud)[API]
    service db(database)[Database] in api
    service disk1(disk)[Storage] in api
    service disk2(disk)[Storage] in api
    service server(server)[Server] in api
    service web(internet)[Internet]
    db:L -- R:server
    disk1:T -- B:server
    disk2:T -- B:db
    web:R --> L:server
```
````

```mermaid
architecture-beta
    group api(cloud)[API]
    service db(database)[Database] in api
    service disk1(disk)[Storage] in api
    service disk2(disk)[Storage] in api
    service server(server)[Server] in api
    service web(internet)[Internet]
    db:L -- R:server
    disk1:T -- B:server
    disk2:T -- B:db
    web:R --> L:server
```

##### C4 container

`C4Container`. People, systems, containers and relationships in C4 roles.

````markdown
```mermaid
C4Container
    title Container diagram for Internet Banking System
    System_Ext(email_system, "E-Mail System", "The internal Microsoft Exchange system")
    Person(customer, Customer, "A customer of the bank, with personal bank accounts")
    Container_Boundary(c1, "Internet Banking") {
        Container(spa, "Single-Page App", "JavaScript, Angular", "Provides all the Internet banking functionality to customers via their web browser")
        Container_Ext(mobile_app, "Mobile App", "C#, Xamarin", "Provides a limited subset of the Internet banking functionality")
        Container(web_app, "Web Application", "Java, Spring MVC", "Delivers the static content and the SPA")
        ContainerDb(database, "Database", "SQL Database", "Stores user registration information, hashed credentials, access logs")
        ContainerDb_Ext(backend_api, "API Application", "Java, Docker Container", "Provides Internet banking functionality via API")
    }
    System_Ext(banking_system, "Mainframe Banking System", "Stores all of the core banking information")
    Rel(customer, web_app, "Uses", "HTTPS")
    Rel(customer, spa, "Uses", "HTTPS")
    Rel(customer, mobile_app, "Uses")
    Rel_Back(database, backend_api, "Reads from and writes to", "sync, JDBC")
    Rel(email_system, customer, "Sends e-mails to")
    Rel(backend_api, email_system, "Sends e-mails using", "sync, SMTP")
    Rel(backend_api, banking_system, "Uses", "sync/async, XML/HTTPS")
    UpdateLayoutConfig($c4ShapeInRow="3", $c4BoundaryInRow="1")
```
````

```mermaid
C4Container
    title Container diagram for Internet Banking System
    System_Ext(email_system, "E-Mail System", "The internal Microsoft Exchange system")
    Person(customer, Customer, "A customer of the bank, with personal bank accounts")
    Container_Boundary(c1, "Internet Banking") {
        Container(spa, "Single-Page App", "JavaScript, Angular", "Provides all the Internet banking functionality to customers via their web browser")
        Container_Ext(mobile_app, "Mobile App", "C#, Xamarin", "Provides a limited subset of the Internet banking functionality")
        Container(web_app, "Web Application", "Java, Spring MVC", "Delivers the static content and the SPA")
        ContainerDb(database, "Database", "SQL Database", "Stores user registration information, hashed credentials, access logs")
        ContainerDb_Ext(backend_api, "API Application", "Java, Docker Container", "Provides Internet banking functionality via API")
    }
    System_Ext(banking_system, "Mainframe Banking System", "Stores all of the core banking information")
    Rel(customer, web_app, "Uses", "HTTPS")
    Rel(customer, spa, "Uses", "HTTPS")
    Rel(customer, mobile_app, "Uses")
    Rel_Back(database, backend_api, "Reads from and writes to", "sync, JDBC")
    Rel(email_system, customer, "Sends e-mails to")
    Rel(backend_api, email_system, "Sends e-mails using", "sync, SMTP")
    Rel(backend_api, banking_system, "Uses", "sync/async, XML/HTTPS")
    UpdateLayoutConfig($c4ShapeInRow="3", $c4BoundaryInRow="1")
```

##### Requirement

`requirementDiagram`. Requirements, elements and typed relations.

````markdown
```mermaid
requirementDiagram
  requirement checkout_req {
    id: 1
    text: Orders must be payable online.
    risk: high
    verifymethod: test
  }
  functionalRequirement payment_req {
    id: 1.1
    text: Card payments must be authorised.
    risk: high
    verifymethod: test
  }
  element checkout_service {
    type: service
    docref: docs/checkout.md
  }
  checkout_req - contains -> payment_req
  checkout_service - satisfies -> payment_req
```
````

```mermaid
requirementDiagram
  requirement checkout_req {
    id: 1
    text: Orders must be payable online.
    risk: high
    verifymethod: test
  }
  functionalRequirement payment_req {
    id: 1.1
    text: Card payments must be authorised.
    risk: high
    verifymethod: test
  }
  element checkout_service {
    type: service
    docref: docs/checkout.md
  }
  checkout_req - contains -> payment_req
  checkout_service - satisfies -> payment_req
```

##### ZenUML

`zenuml`. Call-style sequence notation.

````markdown
```mermaid
zenuml
    title Order service
    @Actor Client
    @Database DB
    Client->OrderService.create(order) {
      valid = Validator.check(order)
      if(valid) {
        DB.save(order)
        return id
      } else {
        @return
        OrderService->Client: rejected
      }
    }
    par {
      OrderService->Email: confirmation
      OrderService->Analytics: track
    }
```
````

```mermaid
zenuml
    title Order service
    @Actor Client
    @Database DB
    Client->OrderService.create(order) {
      valid = Validator.check(order)
      if(valid) {
        DB.save(order)
        return id
      } else {
        @return
        OrderService->Client: rejected
      }
    }
    par {
      OrderService->Email: confirmation
      OrderService->Analytics: track
    }
```

##### Use case

`usecase-beta`. Actors, use cases, boundaries, includes and extends.

````markdown
```mermaid
usecase-beta
direction LR
actor Customer
actor Support
systemBoundary Storefront
  Browse("Browse catalogue")
  Checkout("Checkout")
end
systemBoundary Fulfilment
  Track("Track delivery")
end
Customer --> Browse
Customer --> Checkout
Customer --> Track
Support --> Track
Checkout ..> : include Browse
```
````

```mermaid
usecase-beta
direction LR
actor Customer
actor Support
systemBoundary Storefront
  Browse("Browse catalogue")
  Checkout("Checkout")
end
systemBoundary Fulfilment
  Track("Track delivery")
end
Customer --> Browse
Customer --> Checkout
Customer --> Track
Support --> Track
Checkout ..> : include Browse
```

##### Swimlanes

`swimlane-beta`. A flow split into lanes by owner.

````markdown
```mermaid
swimlane-beta LR
  subgraph Customer
    request[Request service]
    receive[Receive update]
  end
  subgraph Support
    triage[Triage request]
    answer[Send answer]
  end
  subgraph Engineering
    investigate[Investigate issue]
    fix[Prepare fix]
  end
  request --> triage
  triage -->|Known issue| answer
  triage -->|Needs code| investigate
  investigate --> fix --> answer
  answer --> receive
```
````

```mermaid
swimlane-beta LR
  subgraph Customer
    request[Request service]
    receive[Receive update]
  end
  subgraph Support
    triage[Triage request]
    answer[Send answer]
  end
  subgraph Engineering
    investigate[Investigate issue]
    fix[Prepare fix]
  end
  request --> triage
  triage -->|Known issue| answer
  triage -->|Needs code| investigate
  investigate --> fix --> answer
  answer --> receive
```

##### Agent flow

`agentflow-beta`. Agents, tools and failure paths.

````markdown
```mermaid
agentflow-beta TB
  brief@{ shape: input, label: "Release brief" }
  flow drafting["Drafting Agent"]
    draft@{ shape: task, label: "Draft the notes" }
    search@{ shape: tool, label: "changelog_search" }
    tone@{ shape: refdoc, label: "Tone of voice" }
    draft --> search
    draft -.-> tone
  end
  flow review["Review Agent"]
    check@{ shape: task, label: "Check the claims" }
    ok@{ shape: decision, label: "Accurate?" }
    check --> ok
  end
  publish@{ shape: action, label: "Publish" }
  brief --> draft
  tone --> check
  ok -->|yes| publish
  ok --x|no| draft
```
````

```mermaid
agentflow-beta TB
  brief@{ shape: input, label: "Release brief" }
  flow drafting["Drafting Agent"]
    draft@{ shape: task, label: "Draft the notes" }
    search@{ shape: tool, label: "changelog_search" }
    tone@{ shape: refdoc, label: "Tone of voice" }
    draft --> search
    draft -.-> tone
  end
  flow review["Review Agent"]
    check@{ shape: task, label: "Check the claims" }
    ok@{ shape: decision, label: "Accurate?" }
    check --> ok
  end
  publish@{ shape: action, label: "Publish" }
  brief --> draft
  tone --> check
  ok -->|yes| publish
  ok --x|no| draft
```

##### BPMN

`bpmn`. Business processes drawn with the BPMN 2.0 symbols of ISO/IEC 19510: events (a thin
ring starts, a double ring is intermediate, a thick ring ends), tasks (rounded boxes with a
type marker), gateways (diamonds marked X, +, O or a pentagon), data objects and stores, pools
and lanes. A `-->` line is a sequence flow, `-.->` a message flow (open circle at the sender,
open arrowhead), `-.-` an association.

Every element is typed with `@{ shape: ... }`; `trigger:` adds an event symbol (message,
timer, error, signal, escalation, terminate). `pool` and `lane` open a frame that `end`
closes, nested like flowchart groups.

The renderer also checks the diagram against the standard and logs a warning for each
departure: no start or end event; a start event with an incoming flow or an end event with an
outgoing one; an element with no incoming or outgoing flow; a gateway that neither splits nor
joins; an exclusive or inclusive split with an unlabelled outgoing flow; a sequence flow that
crosses pools or a message flow inside one pool; a data element used in a sequence flow.

````markdown
```mermaid
bpmn LR
  pool Requester
    start@{ shape: start-event, label: "Need identified" }
    raise@{ shape: user-task, label: "Raise request" }
  end
  pool Purchasing
    review@{ shape: user-task, label: "Review request" }
    ok@{ shape: xor-gateway, label: "Approved?" }
    order@{ shape: service-task, label: "Raise order" }
    erp@{ shape: data-store, label: "ERP" }
    placed@{ shape: end-event, label: "Order placed" }
    notify@{ shape: intermediate-event, trigger: message, label: "Tell requester" }
    rejected@{ shape: end-event, trigger: terminate, label: "Rejected" }
  end
  start --> raise
  raise -.-> review
  review --> ok
  ok -->|yes| order
  ok -->|no| notify
  notify --> rejected
  order --> placed
  order -.- erp
```
````

```mermaid
bpmn LR
  pool Requester
    start@{ shape: start-event, label: "Need identified" }
    raise@{ shape: user-task, label: "Raise request" }
  end
  pool Purchasing
    review@{ shape: user-task, label: "Review request" }
    ok@{ shape: xor-gateway, label: "Approved?" }
    order@{ shape: service-task, label: "Raise order" }
    erp@{ shape: data-store, label: "ERP" }
    placed@{ shape: end-event, label: "Order placed" }
    notify@{ shape: intermediate-event, trigger: message, label: "Tell requester" }
    rejected@{ shape: end-event, trigger: terminate, label: "Rejected" }
  end
  start --> raise
  raise -.-> review
  review --> ok
  ok -->|yes| order
  ok -->|no| notify
  notify --> rejected
  order --> placed
  order -.- erp
```

##### Tree view

`treeView-beta`. Folder trees with notes and highlights.

````markdown
```mermaid
treeView-beta
src/
  App.tsx :::highlight ## main component
  index.ts ## entry point
  components/
    Button.tsx
    Card.tsx
.env ## environment variables
package.json
```
````

```mermaid
treeView-beta
src/
  App.tsx :::highlight ## main component
  index.ts ## entry point
  components/
    Button.tsx
    Card.tsx
.env ## environment variables
package.json
```

##### Ishikawa

`ishikawa-beta`. Cause-and-effect fishbone.

````markdown
```mermaid
ishikawa-beta
Blurry photo
  Process
    Out of focus
    Shutter speed too slow
  Equipment
    Lens
      Dirty lens
    Sensor
  User
    Shaky hands
  Environment
    Too dark
    Subject moved
```
````

```mermaid
ishikawa-beta
Blurry photo
  Process
    Out of focus
    Shutter speed too slow
  Equipment
    Lens
      Dirty lens
    Sensor
  User
    Shaky hands
  Environment
    Too dark
    Subject moved
```

##### Venn

`venn-beta`. Overlapping sets with sized unions.

````markdown
```mermaid
venn-beta
  title What makes a good feature
  set Desirable
  set Feasible
  set Viable
  union Desirable,Feasible["Buildable"]
  union Feasible,Viable["Sustainable"]
  union Desirable,Viable["Marketable"]
  union Desirable,Feasible,Viable["Ship it"]
```
````

```mermaid
venn-beta
  title What makes a good feature
  set Desirable
  set Feasible
  set Viable
  union Desirable,Feasible["Buildable"]
  union Feasible,Viable["Sustainable"]
  union Desirable,Viable["Marketable"]
  union Desirable,Feasible,Viable["Ship it"]
```

<a id="markdown-gallery-venn-colours"></a>

##### Venn with a colour key

`classDef` with `set Id:::name` (or `class Id name`) colours the sets from the same key as the other diagrams.

````markdown
```mermaid
venn-beta
  title Shared responsibility
  set GOV["Government"]:::gov
  set IND["Industry"]:::ind
  union GOV,IND["Co-regulation"]
  classDef gov fill:#1d4ed8,stroke:#1d4ed8
  classDef ind fill:#0f766e,stroke:#0f766e
```
````

```mermaid
venn-beta
  title Shared responsibility
  set GOV["Government"]:::gov
  set IND["Industry"]:::ind
  union GOV,IND["Co-regulation"]
  classDef gov fill:#1d4ed8,stroke:#1d4ed8
  classDef ind fill:#0f766e,stroke:#0f766e
```

##### Cynefin

`cynefin-beta`. The five domains with transitions.

````markdown
```mermaid
cynefin-beta
  title Incident response
  complex
    "Investigate root cause"
    "Run chaos experiment"
  complicated
    "Analyse performance data"
  clear
    "Restart service"
    "Apply known fix"
  chaotic
    "Page on-call immediately"
  confusion
    "Unknown failure mode"
  chaotic --> complex : "Stabilised"
  complex --> complicated : "Pattern found"
```
````

```mermaid
cynefin-beta
  title Incident response
  complex
    "Investigate root cause"
    "Run chaos experiment"
  complicated
    "Analyse performance data"
  clear
    "Restart service"
    "Apply known fix"
  chaotic
    "Page on-call immediately"
  confusion
    "Unknown failure mode"
  chaotic --> complex : "Stabilised"
  complex --> complicated : "Pattern found"
```

##### Wardley map

`wardley-beta`. Components by visibility and evolution.

````markdown
```mermaid
wardley-beta
title Tea shop value chain
anchor Business [0.95, 0.63]
component Cup of Tea [0.79, 0.61]
component Tea [0.63, 0.81]
component Hot Water [0.52, 0.80]
component Kettle [0.43, 0.35] (build)
component Power [0.10, 0.70] (outsource)
Business -> Cup of Tea
Cup of Tea -> Tea
Cup of Tea -> Hot Water
Hot Water -> Kettle
Kettle -> Power
evolve Kettle 0.62
note "Standard power lets kettles evolve" [0.28, 0.40]
```
````

```mermaid
wardley-beta
title Tea shop value chain
anchor Business [0.95, 0.63]
component Cup of Tea [0.79, 0.61]
component Tea [0.63, 0.81]
component Hot Water [0.52, 0.80]
component Kettle [0.43, 0.35] (build)
component Power [0.10, 0.70] (outsource)
Business -> Cup of Tea
Cup of Tea -> Tea
Cup of Tea -> Hot Water
Hot Water -> Kettle
Kettle -> Power
evolve Kettle 0.62
note "Standard power lets kettles evolve" [0.28, 0.40]
```

##### Railroad

`railroad-ebnf-beta`. Syntax rules drawn as tracks.

````markdown
```mermaid
railroad-ebnf-beta
title "Arithmetic expressions"
expression = term ( ( "+" | "-" ) term )* ;
term = factor ( ( "*" | "/" ) factor )* ;
factor = number | "(" expression ")" ;
number = digit+ ;
```
````

```mermaid
railroad-ebnf-beta
title "Arithmetic expressions"
expression = term ( ( "+" | "-" ) term )* ;
term = factor ( ( "*" | "/" ) factor )* ;
factor = number | "(" expression ")" ;
number = digit+ ;
```

##### Event modeling

`eventmodeling`. Frames across UI, command, event and read-model lanes.

````markdown
```mermaid
eventmodeling
tf 01 ui CartUI
tf 02 cmd AddItem { description: string, price: number }
tf 03 evt ItemAdded
tf 04 rmo CartItems ->> 03
tf 05 ui CartUI
rf 06 evt External.InventoryChanged
tf 07 pcr InventoryProcessor
tf 08 cmd ChangeInventory
tf 09 evt Cart.InventoryChanged
```
````

```mermaid
eventmodeling
tf 01 ui CartUI
tf 02 cmd AddItem { description: string, price: number }
tf 03 evt ItemAdded
tf 04 rmo CartItems ->> 03
tf 05 ui CartUI
rf 06 evt External.InventoryChanged
tf 07 pcr InventoryProcessor
tf 08 cmd ChangeInventory
tf 09 evt Cart.InventoryChanged
```

<a id="markdown-values-and-placeholders"></a>

### Values and placeholders

| Syntax | Meaning | Where |
|--------|---------|-------|
| `{{ variable }}` | Filled in at build time from `_meta.yml` or frontmatter | all formats |
| `{% include "name.md" %}` | Insert a shared fragment from a `templates/` folder | all formats |
| `{% if %}`, `{% for %}`, `{% set %}`, `{% macro %}` | Conditions, loops, variables and reusable blocks, resolved at build time | all formats; see [Logic in templates](#markdown-logic-in-templates) |
| `[[field]]` | Word merge or form field, declared in `_merge_fields.yml` | `.dotx` |
| `?[type: name]` | Fillable PDF field | `pdf_forms: true` PDF; Word forms in `.dotx` |
| `<!-- notes: … -->`, `<!-- slide … -->` | Speaker notes and slide layouts | `pptx` |

`{{ }}` supports Jinja2 filters (`{{ status | upper }}`, `{{ x | default("n/a") }}`). Fragment
lookup order: the document's folder, a local `templates/`, ancestor `templates/` folders
(deepest first), then the repo-root `templates/`. The first match wins, except for macro
libraries, which are layered (see [Macros](#markdown-logic-macros)).

<a id="markdown-logic-in-templates"></a>

### Logic in templates (Jinja2)

The body of every document is a [Jinja2](https://jinja.palletsprojects.com/) template. It is
rendered once, at build time, with every key of the [config cascade](#configuration) as a
variable, and the result is what the PDF, Word and slide builders see. So a document can show
or hide sections, repeat rows, compute totals and share building blocks without any scripting.

```markdown
{% if tier == "gold" %}Gold terms apply for {{ client }}.{% endif %}

{% for item in items %}
- {{ loop.index }}. {{ item | upper }}
{% endfor %}
```

This page covers what works, how to write it, and the few places that surprise people. For plain
`{{ variable }}` and `{% include %}` see [Values and placeholders](#markdown-values-and-placeholders).

<a id="markdown-logic-variables"></a>

#### Where variables come from

Every key in the merged config is available by name: your own keys (`client`, `tier`, `rates`),
and the built-in ones (`title`, `status`, `author`, `version`, `outputs`, ...). The cascade is the
usual one: repo root `_meta.yml`, then each folder's `_meta.yml` down to the document, then the
document's frontmatter, with the deepest value winning.

```yaml
# workspace/acme/_meta.yml
client: Acme Pty Ltd
tier: gold
rates:
  gold:   {setup: 500, monthly: 90}
  silver: {setup: 250, monthly: 60}
team:
  - {name: Ann, role: Lead,      days: 10, active: true}
  - {name: Bob, role: Developer, days: 20, active: true}
  - {name: Cy,  role: Analyst,   days: 5,  active: false}
```

Things to know about the data:

- **Merging is shallow.** A key in a deeper file *replaces* the shallower value completely. A
  folder that sets `team: [...]` does not add to the parent's `team`, it overrides it. Likewise
  a document that sets `rates:` loses the parent's other rates.
- **YAML types apply.** Numbers and booleans arrive as numbers and booleans, so `days * rate`
  works. Be careful with words YAML reads as booleans: `extra: yes` or `on` becomes `True`.
  Quote a string you mean literally (`extra: "yes"`).
- **Frontmatter values are templated too**, but separately: any string value containing `{{`
  (for example `title: "Proposal for {{ client }}"`) is rendered against the config before the
  builders use it, and an unknown name is left as `{{ name }}` rather than becoming empty. The
  frontmatter block is copied into the document untouched; only the body is rendered as a
  template, so put logic in the body.
- **Includes and macros see them too.** A fragment, an included file and an imported macro all
  read the variables of the document that uses them, so shared templates automatically pick up
  the values of the folder the document lives in (see [Macros](#markdown-logic-macros)).
- **Fillable fields are not variables.** `[[field]]` (Word merge and form fields) and `?[...]`
  (PDF form fields) are left alone by Jinja; they are filled in later, by whoever opens the file.

<a id="markdown-logic-conditions"></a>

#### Conditions

```markdown
{% if status == "final" %}
This version is approved.
{% elif status in ["draft", "review"] %}
**Not final** ({{ status }}).
{% else %}
Status unknown.
{% endif %}
```

- Comparisons: `==`, `!=`, `<`, `>`, `<=`, `>=`. Combine with `and`, `or`, `not`, and group with
  parentheses.
- Membership: `"pdf" in outputs`, `tier in ["gold", "silver"]`.
- Presence: `{% if contact is defined %}`, `{% if contact is none %}`, `{% if team %}` (a list is
  true when it has items). Other tests include `is string`, `is number`, `is even`, `is odd`.
- One-liners: `{{ "Gold" if tier == "gold" else "Standard" }}` and
  `{% set discount = 20 if tier == "gold" else 5 %}`.

Branches can wrap anything, including whole tables, headings, `{% include %}` lines and
`<!-- pagebreak -->`:

```markdown
{% if tier == "gold" %}
{% include "gold-perks.md" %}
{% endif %}
```

<a id="markdown-logic-loops"></a>

#### Loops

```markdown
{% for p in team if p.active %}
- {{ p.name }}, {{ p.role }}
{% endfor %}
```

- Filter inside the loop header with `if` (above), or sort first: `{% for p in team | sort(attribute="days") %}`.
- Inside a loop: `loop.index` (from 1), `loop.index0`, `loop.first`, `loop.last`, `loop.length`.
- Dictionaries: `{% for name, rate in rates.items() %}`.
- `{% else %}` after the body runs when there was nothing to loop over.
- `range` makes counters: `{% for n in range(1, 4) %}`.

**Building a table.** Put the header and separator rows outside the loop and one row inside it,
all on lines of their own so each row is its own line:

```markdown
| Name | Role | Days |
| --- | --- | ---: |
{% for p in team %}
| {{ p.name }} | {{ p.role }} | {{ p.days }} |
{% endfor %}
```

<a id="markdown-logic-variables-set"></a>

#### Setting variables and totals

`{% set %}` creates a variable for the rest of the template:

```markdown
{% set rate = rates[tier] %}
Setup is ${{ rate.setup }} and the monthly fee is ${{ rate.monthly }}.
```

A `set` *inside* a loop is local to that pass, so it cannot add up a total. Use a `namespace`:

```markdown
{% set total = namespace(value=0) %}
{% for p in team if p.active %}
{% set total.value = total.value + p.days * day_rate %}
{% endfor %}
Total: ${{ "{:,}".format(total.value) }}
```

For simple sums a filter is shorter: `{{ team | sum(attribute="days") }}`.

<a id="markdown-logic-filters"></a>

#### Filters

A filter transforms a value: `{{ value | filter(arguments) }}`, and they chain left to right.

- `default`: `{{ phone | default("n/a") }}` prints the value, or `n/a` when it is missing.
- `upper`, `lower`, `title`: change case, `{{ client | lower }}`.
- `replace`: `{{ client | replace("Pty", "Proprietary") }}` substitutes text.
- `join`: `{{ items | join(", ") }}` gives `Alpha, Beta, Gamma`.
- `length`: `{{ team | length }}` is the number of items.
- `sum`: `{{ team | sum(attribute="days") }}` adds up one field (`35`).
- `sort`, `first`, `last`: `{{ team | sort(attribute="days") | map(attribute="name") | first }}`
  is the name with the fewest days.
- `map`, `selectattr`: `{{ team | selectattr("active") | map(attribute="name") | join(", ") }}`
  gives `Ann, Bob`.
- `round`: `{{ 3.14159 | round(2) }}` gives `3.14`.
- `format`: `{{ "%.2f" | format(price) }}` gives `1234.50`, and `{{ "{:,}".format(1234567) }}` gives
  `1,234,567`.
- `trim`, `truncate`: `{{ summary | truncate(80) }}` shortens long text.

The other built-in Jinja2 filters work too. There is no way to add your own filters or functions.

<a id="markdown-logic-macros"></a>

#### Macros: shared building blocks that follow the folder they are used in

A macro is a small template you call like a function. Define your common macros once, in a
`macros.md` under a `templates/` folder, and import them wherever you need them:

```markdown
<!-- templates/macros.md -->
{% macro badge(text, level="info") %}**[{{ level | upper }}]** {{ text }}{% endmacro %}
{% macro sign_off(name) %}Regards, {{ name }}, {{ client }}{% endmacro %}
```

```markdown
{% from "macros.md" import badge, sign_off %}
{{ badge("Check the totals", "warn") }}
{{ sign_off("Greg") }}
```

That prints `**[WARN]** Check the totals` and `Regards, Greg, Acme Pty Ltd`.

**Variables come from where the document is.** Inside a macro, `{{ client }}` and every other
config value is the one resolved for the *document that uses it*: its frontmatter, its folder's
`_meta.yml`, then each parent folder's. The same `sign_off` macro prints "Acme" in
`workspace/acme/` and "Blueshift" in `workspace/blueshift/`, with no copy of the macro and no
arguments to pass. Two limits:

- A macro argument with the same name as a variable wins inside the macro
  (`{% macro m(client) %}` uses the argument).
- Variables the *document itself* creates, with `{% set %}` or a loop, are not visible inside an
  imported macro. Pass them as arguments, or import with
  `{% from "macros.md" import badge with context %}`.

**Macro files layer down the folders.** Put the common macros at the top and let any folder add
to them or replace single ones. For a file named `macros.md`, or ending `-macros.md` or
`_macros.md` (for example `legal-macros.md`), *every* copy found along the usual lookup path is
combined, shallowest first, so a macro defined in a deeper file replaces the shared macro of the
same name and every other shared macro is still available:

```
templates/macros.md                      sign_off, badge          (shared by everyone)
workspace/acme/templates/macros.md       badge                    (Acme's own version)
workspace/acme/proposals/templates/macros.md   extra              (only for proposals)
```

A document in `workspace/acme/proposals/` can import `sign_off` (from the top), `badge` (Acme's
version) and `extra` with a single `{% from "macros.md" import sign_off, badge, extra %}`. A
document in another client's folder gets the shared `sign_off` and `badge`. Ordinary fragments
(anything not named like a macro library) are not layered: the deepest file replaces the shared
one, as described in [Values and placeholders](#markdown-values-and-placeholders).

Because the layers are joined into one file before it is read, a line number in an error from a
macro file counts across all the layers. Keep each layer small and the message names the macro.

<a id="markdown-logic-includes"></a>

#### Includes with logic

A fragment pulled in with `{% include %}` shares the current variables, including loop
variables, so it can be used inside loops and conditions. The lookup order is the one described
in [Values and placeholders](#markdown-values-and-placeholders).

```markdown
{% include "terms-" ~ region ~ ".md" %}              {# terms-au.md or terms-nz.md #}
{% include "optional-appendix.md" ignore missing %}  {# no error if the file is absent #}
```

`~` joins strings. Choosing a fragment from a variable is the usual way to vary clauses by
region, product or customer tier without copying the document.

<a id="markdown-logic-whitespace"></a>

#### Comments, whitespace and blank lines

- `{# like this #}` is a comment and produces nothing.
- The renderer already removes the line a `{% ... %}` tag sits on, so tags on their own lines do
  not leave blank lines behind. Add a minus sign to strip more: `{%- if x %}` removes the space
  before the tag and `{% endif -%}` the space after it.
- Markdown still needs its blank lines. Keep a blank line between a paragraph and a table, and
  between list items you want separated, whether or not they come from a loop.

<a id="markdown-logic-literal-braces"></a>

#### Showing Jinja syntax and literal braces

Jinja runs **everywhere in the body, including fenced code blocks and inline code.** Text such as
`{{ client }}` in a code sample is replaced by the client name unless you escape it. Print the
delimiters from a string expression:

| To print | Write |
|----------|-------|
| `{{` and `}}` | `{{ '{{' }}` and `{{ '}}' }}` |
| `{%` and `%}` | `{{ '{%' }}` and `{{ '%}' }}` |
| `{#` | `{{ '{#' }}` |

so a code sample showing a variable is written:

````markdown
```jinja
{{ '{{' }} client {{ '}}' }}
```
````

and renders as `{{ client }}`. For a longer passage, a **raw block** is easier: open it with the
`raw` tag and close it with the matching `endraw` tag, and everything between is copied through
untouched. (This handbook is wrapped in one, which is why its examples appear as written.) Raw
blocks cannot be nested, and the closing tag cannot appear inside one, so use the string form
above to show the raw tags themselves.

Two other places bite:

- **Heading anchors.** `## Scope {#scope}` fails with *Missing end of comment tag*, because
  `{#` starts a Jinja comment. Write `## Scope {{ '{#scope}' }}`, or leave the explicit id off
  (headings get automatic anchors).
- **LaTeX and other brace-heavy text.** A `{%` or `{{` inside maths or code will be read as
  Jinja. Escape it as above, or wrap the passage in a raw block.

<a id="markdown-logic-errors"></a>

#### Missing values and errors

| Situation | Normal build | `--strict` build, `lint --render` |
|-----------|--------------|-----------------------------------|
| `{{ missing }}` | blank | error: `'missing' is undefined` |
| `{% if missing %}` | false | error |
| `{% if missing is defined %}` | false | false (no error) |
| `{{ team[5].name }}` where item 5 does not exist | error | error |
| Unclosed `{% if %}` or a stray `{#` | error | error |

A `default` filter avoids the error in both modes: `{{ missing | default("x") }}` prints `x`.

Reading a *property of something missing* is an error even in a normal build, so guard it with
`is defined`, or loop instead of indexing.

`md-doc lint` reports Jinja syntax errors, unresolved `{{ variables }}` (a warning), and
unresolvable `{% include %}` targets; add `--render` to also run a strict render of every
document, which turns every blank-where-a-value-should-be into a visible error:

```bash
uv run md-doc lint workspace/acme/ --render
uv run md-doc build workspace/acme/ --strict
```

<a id="markdown-logic-limits"></a>

#### What logic cannot do

- **It runs at build time, once.** The output is fixed text. A `.dotx` cannot branch on a
  `[[field]]` when someone fills it in, because Word has no knowledge of the template. Choose
  the branch from `_meta.yml` or frontmatter, and build one template per variant if the variants
  differ (for example one folder per customer type, each with its own `_meta.yml`).
- **The template does not know which format it is being built for.** The same rendered text
  goes to every builder; `outputs` lists the formats the document declares, not the one running.
  Use [`<!-- pagebreak -->`, section breaks and the format differences](#markdown-differences-between-formats)
  for layout, or keep separate documents for content that must differ per format.
- **It is sandboxed.** Templates cannot read files, run commands or reach Python internals
  (names starting with an underscore are blocked), so a document from someone else cannot run
  code on your machine. Plain data, filters, macros and includes are unaffected.
- **Loops produce text, not structure.** To change layout per row (page breaks, landscape
  sections), emit the marker comments from inside the loop:
  `{% if loop.index % 10 == 0 %}<!-- pagebreak -->{% endif %}`.

<a id="markdown-logic-example"></a>

#### Worked example: a tiered proposal

`workspace/acme/_meta.yml` as above, plus `day_rate: 800` and `region: au`, with fragments
`templates/gold-perks.md`, `templates/terms-au.md` and `templates/terms-nz.md`:

```markdown
---
title: "Proposal for {{ client }}"
status: draft
---
# Proposal for {{ client }}

{% if tier == "gold" %}
{% include "gold-perks.md" %}
{% endif %}
{% set rate = rates[tier] %}
Setup is ${{ "{:,}".format(rate.setup) }} and the monthly fee is ${{ rate.monthly }}.

| Name | Role | Days | Cost |
| --- | --- | ---: | ---: |
{% set total = namespace(value=0) %}
{% for p in team if p.active %}
| {{ p.name }} | {{ p.role }} | {{ p.days }} | ${{ "{:,}".format(p.days * day_rate) }} |
{% set total.value = total.value + p.days * day_rate %}
{% endfor %}
| **Total** | | | **${{ "{:,}".format(total.value) }}** |

{% if contact is none %}Contact to be confirmed.{% else %}Contact: {{ contact }}.{% endif %}

{% include "terms-" ~ region ~ ".md" %}
```

With `tier: gold` and `region: au` this builds to:

```markdown
# Proposal for Acme Pty Ltd

Gold perks: priority support, quarterly review.
Setup is $500 and the monthly fee is $90.

| Name | Role | Days | Cost |
| --- | --- | ---: | ---: |
| Ann | Lead | 10 | $8,000 |
| Bob | Developer | 20 | $16,000 |
| **Total** | | | **$24,000** |

Contact to be confirmed.
Governed by Australian law.
```

Change `tier` to `silver` in a customer folder's `_meta.yml` and the perks vanish and the prices
change; set `region: nz` and the terms switch. Cy is skipped because `active` is false.

<a id="markdown-differences-between-formats"></a>

### Differences between formats

- Interactive fields exist only in PDF (`pdf_forms`) and `.dotx`; plain `.docx` shows bordered
  boxes for print-and-write.
- Cover pages, headers, footers, header bars and section bars render in PDF and Word;
  `cover_background` is PDF only (Word has no per-page fill).
- Math is native and editable in Word, static SVG in PDF, and not supported in PowerPoint.
- `css_vars` and `@page` margin boxes are PDF CSS; Word mirrors the footer boxes and page
  geometry (see the [theming guide](#themes)).


<a id="forms"></a>

## Forms

For interactive PDF output set `pdf_forms: true` and `outputs: [pdf]`. Use
`cover_page: false` for a form without a cover. Shorthand is wrapped in a form
automatically; explicit `<form markdown="1">` tags are needed only for raw HTML.

<a id="forms-the--shorthand-recommended"></a>

### The `?[...]` shorthand (recommended)

Instead of raw HTML you can write fields with a compact marker. The shorthand
produces the same interactive fields, adds insurance-form layout constructs,
gets linted (`md-doc lint` catches typo'd types, duplicate names, and a
missing `pdf_forms: true`), **and maps to fillable Word form fields in
`.dotx` output** — one source, fillable PDF *and* fillable Word template.

<a id="forms-field-types"></a>

#### Field types

```markdown
?[text: full_name, required]            text input (also: email, date, number, tel, url)
?[text: abn, maxlength=14]              maxlength carries into the PDF
?[text: quote_ref, readonly, value=Q-1024]   prefilled + locked
?[text: email, title=Where documents are sent]   title= becomes the hover tooltip
?[textarea: notes, rows=4]              multiline text
?[checkbox: agree, label=I agree]       single checkbox (+ checked to pre-tick)
?[yesno: cover_required]                Yes/No checkbox pair (fields <name>_yes / <name>_no)
?[select: region | -- Select -- | North | South]   dropdown
?[radio-inline: priority | Low | Medium | High]    radio group
?[signature: signed_by]                 signature line
?[submit Send]                          submit button
```

<a id="forms-commas-and-quotation-marks-in-attributes"></a>

#### Commas and quotation marks in attributes

Numeric thousands separators are preserved: `label=$10,000,000` renders the
complete amount. For other comma-containing labels or attributes, quote the
value or escape each comma with a backslash:

```markdown
?[checkbox: amount, label="$10,000,000", checked]
?[checkbox: consent, label="I agree, including the conditions", required]
?[checkbox: consent, label=I agree\, including the conditions]
?[checkbox: consent, label='Say "yes", then continue']
?[text: reference, title="Reference, including prefix", value="ACME, 2026"]
```

Quotes around the value are removed. Within a quoted value, escape a matching
quote with a backslash (`\"` or `\'`); `\\` produces a literal backslash.
Attributes such as `required` and `checked` still follow the closing quote.
This syntax is shared by PDF, DOCX, DOTX and linting.

<a id="forms-layout-constructs"></a>

#### Layout constructs

**Bordered field grid** (`?[box]`) — the insurance-application look: every
line is a row, cells split on `|`, labels and `*hints*` live inside the
bordered cells, and inputs fill the remaining space:

```markdown
?[box]
**Insured Name** *Including any registered business name* ?[text: insured_name]
**City** ?[text: city] | **State** ?[text: state] | **Post Code** ?[text: post_code]
?[/box]

?[box: widths=72,28]
Do you require cover for agistment? *If No, go to Section 8.* | ?[yesno: agistment]
What is the maximum value horse on agistment? | $ ?[number: max_value]
?[textarea: further_details, rows=3]
?[/box]
```

`widths=` fixes column proportions; rows with fewer cells span the full grid.

**Side-by-side fields without borders** (`?[row]`):

```markdown
?[row]
?[signature: applicant] | **Date** ?[date: signed_on]
?[/row]
```

**Labels stay with their field.** A paragraph directly above a
`?[textarea]`, a `?[signature]` or a `?[row]` holding a signature is kept on
the same page as the field, so a page break never leaves the label at the foot
of one page and the signature line on the next (PDF, `.docx` and `.dotx`).

**Fillable cells in ordinary markdown tables** — put a field in a cell and it
renders borderless, filling the cell:

```markdown
| Activity | % of turnover | $ amount |
|:---------|:--------------|:---------|
| Agistment | ?[number: agistment_pct] | ?[number: agistment_amt] |
```

<a id="forms-what-actually-reaches-the-pdf-verified-on-weasyprint-68x"></a>

#### What actually reaches the PDF (verified on WeasyPrint 68.x)

| Attribute | Carried by WeasyPrint | md-doc adds it |
|-----------|----------------------|----------------|
| `name`, `value`, `checked`, `maxlength` | ✅ native | — |
| `required` | ❌ dropped | ✅ `/Ff` Required flag |
| `readonly` | ❌ dropped | ✅ `/Ff` ReadOnly flag |
| `title` (tooltip) | ❌ dropped | ✅ `/TU` (hover text + screen readers) |
| `<option selected>` default | ❌ dropped | ✅ `/V` on the dropdown |

md-doc patches the missing ones into the PDF automatically (for both the
shorthand and raw-HTML forms), so `required`/`readonly`/`title` behave as
documented in any AcroForm viewer.

<a id="forms-word-output"></a>

#### Word output

- **`.dotx`** — `?[...]` fields become real Word form fields: text-ish types →
  Text Form Fields, `checkbox`/`yesno` → legacy checkboxes (FORMCHECKBOX),
  `select`/`radio` → dropdowns (FORMDROPDOWN). A `signature` is a Text Form
  Field on a ruled line with the `SIGNATURE` caption under it, as in the PDF
  and `.docx`. Protect the template for
  filling in Word (Review → Restrict Editing → Filling in forms).
- **`.docx`** — fields render as bordered, PDF-sized boxes (grid cells stay blank, `?[row]` inputs become rules, signatures keep their rule and caption) for print-and-write; the submit button is omitted.


<a id="forms-raw-html-forms"></a>

### Raw HTML forms

A complete guide to building interactive fillable PDF forms with md-doc-pipeline. Covers every field type, layout pattern, and best practice.

<a id="forms-getting-started"></a>

### Getting Started

<a id="forms-minimum-setup"></a>

#### Minimum setup

Add `pdf_forms: true` to your document frontmatter. That's it — the pipeline handles the rest.

```yaml
---
title: My Form
outputs: [pdf]
pdf_forms: true
cover_page: false
---
```

The output file gets an automatic `-form` suffix: `my-form.md` becomes `my-form-form.pdf`.

<a id="forms-the-golden-rule"></a>

#### The golden rule

**Raw HTML form fields must be inside a `<form>` tag.** Fields outside `<form>` render as static, non-interactive content. Open the form tag early, close it at the end.

```markdown
# My Form

<form markdown="1">

## Section One

... fields here ...

## Section Two

... more fields here ...

</form>
```

The `markdown="1"` attribute tells the Markdown processor to keep rendering headings, bold text, lists, and other Markdown syntax inside the HTML block. Without it, everything inside `<form>` becomes raw text.

---

<a id="forms-field-types"></a>

### Field Types

<a id="forms-text-input"></a>

#### Text input

A single-line text field. The most common field type.

```html
<strong>Full name</strong> *
<input type="text" name="full_name" required maxlength="100">
```

Attributes:
- `name` — field name in the PDF (required, use snake_case)
- `required` — field must be filled before submission
- `maxlength` — maximum character count

<a id="forms-email-input"></a>

#### Email input

Identical to text, but hints at email format in some PDF readers.

```html
<strong>Email</strong>
<input type="email" name="email" required>
```

<a id="forms-date-input"></a>

#### Date input

Some PDF readers show a date picker; others treat it as a text field.

```html
<strong>Start date</strong>
<input type="date" name="start_date">
```

<a id="forms-number-input"></a>

#### Number input

Hints at numeric input. `min` and `max` may be honoured by some readers.

```html
<strong>Years of experience</strong>
<input type="number" name="years" min="0" max="50">
```

<a id="forms-dropdown-select"></a>

#### Dropdown (select)

A dropdown menu with predefined options.

```html
<strong>Department</strong>
<select name="department">
  <option value="">— Select —</option>
  <option value="engineering">Engineering</option>
  <option value="sales">Sales</option>
  <option value="marketing">Marketing</option>
</select>
```

Always include a blank/placeholder option as the first choice.

<a id="forms-textarea-multiline-text"></a>

#### Textarea (multiline text)

A multi-line text area. `rows` controls the visible height.

```html
<strong>Comments</strong>
<textarea name="comments" rows="4"></textarea>
```

<a id="forms-checkbox"></a>

#### Checkbox

A single checkbox for yes/no or agreement fields.

```html
<div>
<label><input type="checkbox" name="agree_terms" required> I agree to the terms and conditions</label>
</div>
```

<a id="forms-radio-buttons-single-choice"></a>

#### Radio buttons (single choice)

A group of mutually exclusive options. All radios with the same `name` form one group — selecting one deselects the others.

**Vertical layout** (one per line):

```html
<div>
<label><input type="radio" name="priority" value="high"> High</label><br>
<label><input type="radio" name="priority" value="medium"> Medium</label><br>
<label><input type="radio" name="priority" value="low"> Low</label>
</div>
```

**Horizontal layout** (all on one row):

```html
<div>
<label style="display: inline; margin-right: 12pt;"><input type="radio" name="priority" value="high"> High</label>
<label style="display: inline; margin-right: 12pt;"><input type="radio" name="priority" value="medium"> Medium</label>
<label style="display: inline;"><input type="radio" name="priority" value="low"> Low</label>
</div>
```

<a id="forms-submit-button"></a>

#### Submit button

Optional — adds a submit action to the form.

```html
<input type="submit" value="Submit Form">
```

---

<a id="forms-layout-patterns"></a>

### Layout Patterns

<a id="forms-single-column-default"></a>

#### Single column (default)

Fields stack vertically, each taking the full width. This is the default and works for most forms.

```html
<strong>First name</strong>
<input type="text" name="first_name">

<strong>Last name</strong>
<input type="text" name="last_name">

<strong>Email</strong>
<input type="email" name="email">
```

<a id="forms-two-columns"></a>

#### Two columns

Use an HTML table with invisible borders to place fields side by side.

```html
<table style="border: none; width: 100%;">
<tr style="background: none;">
<td style="border: none; width: 50%; padding: 0 8pt 0 0; vertical-align: top;">
<strong>First name</strong><br>
<input type="text" name="first_name">
</td>
<td style="border: none; width: 50%; padding: 0 0 0 8pt; vertical-align: top;">
<strong>Last name</strong><br>
<input type="text" name="last_name">
</td>
</tr>
</table>
```

<a id="forms-three-columns"></a>

#### Three columns

Same pattern, with `width: 33%` on each cell.

```html
<table style="border: none; width: 100%;">
<tr style="background: none;">
<td style="border: none; width: 33%; padding: 0 8pt 0 0; vertical-align: top;">
<strong>Account name</strong><br>
<input type="text" name="account_name">
</td>
<td style="border: none; width: 33%; padding: 0 8pt; vertical-align: top;">
<strong>BSB</strong><br>
<input type="text" name="bsb" maxlength="7">
</td>
<td style="border: none; width: 33%; padding: 0 0 0 8pt; vertical-align: top;">
<strong>Account number</strong><br>
<input type="text" name="account_number" maxlength="12">
</td>
</tr>
</table>
```

<a id="forms-mixed-widths"></a>

#### Mixed widths

Vary the `width` percentages for unequal columns.

```html
<table style="border: none; width: 100%;">
<tr style="background: none;">
<td style="border: none; width: 70%; padding: 0 8pt 0 0; vertical-align: top;">
<strong>Street address</strong><br>
<input type="text" name="street">
</td>
<td style="border: none; width: 30%; padding: 0 0 0 8pt; vertical-align: top;">
<strong>Postcode</strong><br>
<input type="text" name="postcode" maxlength="4">
</td>
</tr>
</table>
```

<a id="forms-multiple-rows-in-a-grid"></a>

#### Multiple rows in a grid

Add more `<tr>` rows for a full grid of fields.

```html
<table style="border: none; width: 100%;">
<tr style="background: none;">
<td style="border: none; width: 50%; padding: 0 8pt 4pt 0; vertical-align: top;">
<strong>First name</strong><br>
<input type="text" name="first_name">
</td>
<td style="border: none; width: 50%; padding: 0 0 4pt 8pt; vertical-align: top;">
<strong>Last name</strong><br>
<input type="text" name="last_name">
</td>
</tr>
<tr style="background: none;">
<td style="border: none; width: 50%; padding: 4pt 8pt 0 0; vertical-align: top;">
<strong>Email</strong><br>
<input type="email" name="email">
</td>
<td style="border: none; width: 50%; padding: 4pt 0 0 8pt; vertical-align: top;">
<strong>Phone</strong><br>
<input type="text" name="phone">
</td>
</tr>
</table>
```

<a id="forms-horizontal-checkboxes"></a>

#### Horizontal checkboxes

Same inline pattern as horizontal radios.

```html
<div>
<label style="display: inline; margin-right: 12pt;"><input type="checkbox" name="skill_python"> Python</label>
<label style="display: inline; margin-right: 12pt;"><input type="checkbox" name="skill_js"> JavaScript</label>
<label style="display: inline; margin-right: 12pt;"><input type="checkbox" name="skill_go"> Go</label>
<label style="display: inline;"><input type="checkbox" name="skill_rust"> Rust</label>
</div>
```

---

<a id="forms-sections-and-visual-structure"></a>

### Sections and Visual Structure

<a id="forms-section-headings"></a>

#### Section headings

Use standard Markdown headings — they render normally inside `<form markdown="1">`.

```markdown
<form markdown="1">

## Personal Details

... fields ...

## Employment Details

... fields ...

</form>
```

<a id="forms-horizontal-rules"></a>

#### Horizontal rules

Use `---` between sections for visual separation.

```markdown
## Personal Details

... fields ...

---

## Employment Details

... fields ...
```

<a id="forms-field-labels"></a>

#### Field labels

Use `<strong>` tags for field labels. Add `*` to indicate required fields.

```html
<strong>Full name</strong> *
<input type="text" name="full_name" required>
```

<a id="forms-help-text"></a>

#### Help text

Add small explanatory text below a label using a paragraph or `<small>` tag.

```html
<strong>Tax File Number</strong>
<small style="display: block; color: #7f8c9a; font-size: 8pt;">Optional — provide if you want tax withheld at the standard rate</small>
<input type="text" name="tfn" maxlength="11">
```

---

<a id="forms-best-practices"></a>

### Best Practices

1. **Always open `<form markdown="1">` early** — right after any intro text, before the first field.
2. **Every field needs a `name` attribute** — it becomes the PDF field name. Use `snake_case`.
3. **Set `cover_page: false`** for most forms — forms rarely need a cover page.
4. **Use `required` on mandatory fields** — PDF readers will flag unfilled required fields.
5. **Wrap radio and checkbox groups in `<div>`** — prevents Markdown from wrapping them in `<p>` tags which can break rendering.
6. **Use `<label>` tags around radio/checkbox options** — improves clickability in PDF readers.
7. **Include a blank first option in dropdowns** — `<option value="">— Select —</option>` prevents accidental pre-selection.
8. **Test in multiple PDF readers** — Adobe Acrobat, Preview (macOS), Chrome's built-in viewer, and Firefox all handle forms slightly differently.
9. **Use tables for multi-column layouts** — `display: flex` and `display: grid` are not reliable in WeasyPrint. Tables with invisible borders are the safest approach.
10. **Keep forms on one page when possible** — if the form is long, WeasyPrint handles page breaks well, but test the output to make sure fields aren't split awkwardly.

---

<a id="forms-common-issues"></a>

### Common Issues

<a id="forms-fields-arent-interactive"></a>

#### Fields aren't interactive

- Check that all fields are inside `<form>` tags
- Check that `pdf_forms: true` is in the frontmatter
- Check that every field has a `name` attribute

<a id="forms-markdown-not-rendering-inside-form"></a>

#### Markdown not rendering inside form

- Add `markdown="1"` to the `<form>` tag: `<form markdown="1">`
- For inline elements (bold, italic), use HTML tags (`<strong>`, `<em>`) as a fallback

<a id="forms-radio-buttons-rendering-as-text-fields"></a>

#### Radio buttons rendering as text fields

- Wrap in `<div>` and `<label>` tags
- Ensure the CSS has explicit sizing for radio/checkbox:
  ```css
  input[type="radio"], input[type="checkbox"] {
    appearance: auto;
    width: 12pt;
    height: 12pt;
    display: inline-block;
  }
  ```

<a id="forms-fields-stretching-to-full-width"></a>

#### Fields stretching to full width

- For radio/checkbox: ensure the CSS sets `width: 12pt` not `width: auto` or `width: 100%`
- For text fields in multi-column layouts: the `width: 100%` is correct — it fills the table cell

<a id="forms-multi-column-layout-not-working"></a>

#### Multi-column layout not working

- Use `<table>` with inline styles, not CSS flex/grid
- Set `style="border: none;"` on the table, tr, and each td
- Set `style="background: none;"` on `<tr>` to prevent zebra striping from the theme

---

<a id="forms-field-reference"></a>

### Field Reference

| HTML | PDF Field | Key Attributes |
|------|-----------|----------------|
| `<input type="text">` | Text field | `name`, `required`, `maxlength`, `readonly` |
| `<input type="email">` | Text field | `name`, `required` |
| `<input type="date">` | Date field | `name`, `required` |
| `<input type="number">` | Numeric field | `name`, `min`, `max`, `required` |
| `<input type="checkbox">` | Checkbox | `name`, `required` |
| `<input type="radio">` | Radio group | `name`, `value`, `required` (same name = one group) |
| `<select>` | Dropdown | `name`, `required` |
| `<textarea>` | Multiline text | `name`, `rows`, `required` |
| `<input type="submit">` | Submit button | `value` (button text) |

---



<a id="slides"></a>

## Slides

md-doc turns Markdown into PowerPoint decks. You can push any document
through it, but decks read best when they're **written as decks** — short
bullets, one idea per slide, and the layout directives below. A complete
worked example lives at `examples/blueshift/decks/quarterly-review.md`.

> **Authoring with an LLM?** The `md-doc-slides` agent skill
> (`.agents/skills/md-doc-slides/SKILL.md`) is a ready-made recipe: give an agent
> that recipe plus your raw content and it produces a valid deck file in this schema.

<a id="slides-setup"></a>

### Setup

```yaml
# _meta.yml (or document frontmatter)
outputs: [pptx]
slide_size: "16:9"       # or "4:3" — quote it
slide_split: h2          # h2 (default) | h1 | marker
pptx_template: templates/brand.pptx   # optional brand master
```

```bash
md-doc build decks/ --format pptx
```

<a id="slides-how-markdown-becomes-slides"></a>

### How Markdown becomes slides

| Markdown | Slide |
|----------|-------|
| first `# H1` (or `title`) | title slide (with `product` / `author` / `date`) |
| later `# H1`s | section-divider slides |
| each `## H2` | content slide (H2 → slide title) |
| `<!-- slide -->` | force a new slide anywhere |
| `<!-- notes: … -->` | speaker notes on the current slide |

Bullets (with nesting), tables, images, fenced code, blockquotes, and Mermaid
diagrams all render. Body text is set at slide sizes (18pt body / 14pt code)
using the colours and fonts from your CSS theme cascade — the same
`_pdf-theme.css` / `_theme.css` the other formats use. If a slide holds more
text than fits, it shrinks to fit rather than spilling off the canvas — but
that's a smell: split the slide instead.

<a id="slides-layout-directives"></a>

### Layout directives

A directive starts a new slide with a specific layout. Put it on its own
line, with blank lines around it. The **next heading names that slide**
instead of starting another one:

```markdown
<!-- slide: stat -->

## Q2 Highlights

- **47%** revenue growth YoY
- **12.4k** active workspaces
```

<a id="slides-section--forced-divider"></a>

#### `section` — forced divider

```markdown
<!-- slide: section background=#1b4f72 -->

# Part Two
```

You get section slides automatically from later `# H1`s; the directive is for
forcing one from an `## H2` (or adding a `background`).

<a id="slides-columns--side-by-side-content"></a>

#### `columns` — side-by-side content

`<!-- col -->` divides the columns (2–4). Text, bullets, code, tables, and
images all obey the divider:

```markdown
<!-- slide: columns -->

## Wins vs. Watch-outs

**Shipped**

- Streaming ingestion

<!-- col -->

**Needs attention**

- Support backlog
```

<a id="slides-stat--big-number-tiles"></a>

#### `stat` — big-number tiles

Each bullet becomes a tile (up to 4): the **bold** text is the big number,
the rest is the caption below it.

```markdown
<!-- slide: stat -->

## The Numbers

- **47%** YoY growth
- **99.98%** uptime
```

<a id="slides-quote--centred-pull-quote"></a>

#### `quote` — centred pull-quote

The blockquote renders large and centred; a paragraph starting with `—`
becomes the attribution:

```markdown
<!-- slide: quote -->

> Nova cut our weekly reporting from two days to twenty minutes.

— VP Data, Stormfront Inc.
```

<a id="slides-image--picture-showcase"></a>

#### `image` — picture showcase

Pictures (including Mermaid diagrams) fill the body area, centred; multiple
pictures sit side by side; any text becomes a small centred caption:

````markdown
<!-- slide: image -->

## Ingestion Pipeline

```mermaid
flowchart LR
    A[Events] --> B[Metrics]
```
````

<a id="slides-center--centred-statement"></a>

#### `center` — centred statement

Content is vertically and horizontally centred — good for closers:

```markdown
<!-- slide: center background=#1b4f72 -->

**Next quarter: self-serve onboarding.**
```

<a id="slides-background--solid-fill-on-any-layout"></a>

#### `background=` — solid fill on any layout

`background=#hex` works on every directive. Dark fills automatically flip
the slide's text to white.

<a id="slides-tips"></a>

### Tips

- **Write deck-first.** Don't reuse a print document; letterheads and legal
  disclaimers make bad slides. Keep decks in their own folder with
  `outputs: [pptx]` in `_meta.yml`.
- **One idea per slide.** If the autofit shrink kicks in, split the slide.
- **Brand masters**: point `pptx_template` at a `.pptx`/`.potx` whose
  "Title Slide", "Section Header", and "Title Only" layouts carry your brand.
- Unknown layout names degrade to the default content layout with a warning —
  a typo won't break the build.
- **The same file as a web deck.**
  [presentation-framework](https://github.com/gregshallardau/presentation-framework)'s
  `npm run deck -- import <deck.md>` reads this dialect and turns each slide into a reveal.js
  slide:
  - the directives map onto its layouts, with backgrounds, notes and Mermaid kept;
  - `{{ variables }}` are resolved from the file's own front matter only, not parent
    `_meta.yml` files;
  - `deck theme import` brings the theme's colours and font across.


<a id="themes"></a>

## Themes

How md-doc looks is controlled by plain CSS files that cascade down your folder tree, plus a
small set of config keys. This guide covers the theme files, how they are found, brand custom
properties, what Word reads from them, and how forms are styled. For the config keys themselves
see the [config reference](#configuration).

<a id="themes-theme-files"></a>

### Theme files

| File | Used by | Purpose |
|------|---------|---------|
| `_pdf-theme.css` | PDF | The PDF theme. `md-doc theme init` writes a complete one. |
| `_theme.css` | PDF and Word | Optional shared base. A typical project keeps the brand here and makes `_pdf-theme.css` start with `@import '_theme.css';`. |
| `_docx-theme.css` | Word (docx, dotx, pptx colours and fonts) | Optional Word-only overrides. Only create it where Word must differ. |

Commit these files; they are configuration, not build output.

<a id="themes-how-a-theme-is-found"></a>

#### How a theme is found

For each document the pipeline looks at every folder from the document up to the repo root. The
deepest folder that has a match wins.

- **PDF:** `_pdf-theme.css`, then `_theme.css`.
- **Word:** `_docx-theme.css`, then `_theme.css`, then `_pdf-theme.css`.
- A `pdf_theme: path/to/file.css` config key, or the `--theme` command-line flag, overrides the
  search for **all** formats (a path relative to the repo root, or absolute; `..` is refused).
- If no theme exists anywhere, `_pdf-theme.css` is generated at the repo root on the first
  build (it is git-ignored there).

`@import 'file.css';` is followed in every theme file (relative to the importing file), with
the importing file's rules winning. This is how a sub-folder inherits a parent theme.

<a id="themes-creating-themes"></a>

#### Creating themes

```bash
md-doc theme init workspace/acme/                       # full brand theme (interactive)
md-doc theme override workspace/acme/products/pulse/    # colour-only override of the nearest parent
```

`init` asks for organisation name, primary, accent, body-text and muted colours, body and
monospace fonts, page size and whether covers are on by default. `override` writes a small file
that `@import`s the parent and changes colours only.

<a id="themes-brand-defaults-in-css---mddoc-"></a>

### Brand defaults in CSS: `--mddoc-*`

The pure *look* values of covers, header bars and section bars can live in the theme as CSS
custom properties on `:root`. They become defaults for the matching config keys; **any YAML key
at any level still wins**. Feature switches (`page_header_bar`, `cover_page`, `section_bar`) and
content (texts, logo files) stay in YAML.

```css
:root {
  --mddoc-header-bar-color: #002a5b;        /* page_header_bar_color */
  --mddoc-header-bar-text-color: #ffffff;   /* page_header_bar_text_color */
  --mddoc-header-bar-height: 24mm;          /* page_header_bar_height */
  --mddoc-header-bar-padding: 8mm;          /* page_header_bar_padding */
  --mddoc-header-logo-height: 10mm;         /* header_logo_height */
  --mddoc-cover-bar-height: 132mm;          /* cover_bar_height */
  --mddoc-cover-bar-top-height: 20mm;       /* cover_bar_top_height */
  --mddoc-cover-bar-bottom-height: 132mm;   /* cover_bar_bottom_height */
  --mddoc-cover-stripe-height: 120mm;       /* cover_stripe_height */
  --mddoc-cover-stripe-width: 6mm;          /* cover_stripe_width */
  --mddoc-cover-stripe-color: #1e4632;      /* cover_stripe_color */
  --mddoc-cover-footer-color: "#ffffff";    /* cover_footer_color */
  --mddoc-section-bar-color: #2563eb;       /* section_bar_color */
  --mddoc-section-bar-text-color: #ffffff;  /* section_bar_text_color */
  --mddoc-bullet-style: leaf;               /* bullet_style */
  --mddoc-bullet-color: #5ab379;            /* bullet_color */
}
```

They are read from whichever theme file the builder resolves (PDF and Word each use their own
order above), including the files it `@import`s, so put them in the shared `_theme.css` unless
the formats should differ.

<a id="themes-per-document-assets-and-values-css_vars"></a>

### Per-document assets and values: `css_vars`

`css_vars` (PDF only) injects `:root { --name: value }` per document, so one theme can serve
documents that differ in an image or colour:

```css
/* theme */
.cover-bar-bottom::after { background: var(--cover-watermark) no-repeat center; }
```

```yaml
# frontmatter or any _meta.yml
css_vars:
  cover-watermark: assets/client-logo.png   # an image path: resolved doc folder, ancestors, repo root
  accent: "#e67e22"                          # anything else is inserted as written
```

A value ending in `.png`, `.jpg`, `.jpeg`, `.svg`, `.webp` or `.gif` is resolved through the
asset cascade and becomes `url("file://…")`.

<a id="themes-what-the-theme-colours-also-drive"></a>

### What the theme colours also drive

- **Mermaid diagrams** take their colours from the theme; see
  [Diagram colours in the theme](#themes-diagram-colours) for what is read and how to control it.
- **PDF form grids** use the same primary colour (see [Forms](#themes-forms)).

<a id="themes-diagram-colours"></a>

### Diagram colours in the theme

Mermaid diagrams are drawn from the theme CSS the PDF builder uses, and Word and PowerPoint use
that same theme, so a diagram has the same colours in every format. Nothing needs configuring:
a branded theme gives branded diagrams. To control them, describe the palette in the theme.

The core reads these colours (`md_doc.api.diagram_theme` and `theme_tokens`), so the Mermaid
plugin, charts, tables and any other [plugin](#plugins) that draws a figure share one palette,
one type scale and one set of measured fonts.

**What is read.** Where a theme has several layers (a client theme that `@import`s the brand
theme), the declaration that comes last wins, so a client override changes its diagrams too. A
colour can be hex, `rgb()`, `hsl()`, a name such as `crimson`, or `var(--your-variable)`.

| Diagram colour | Read from, in order |
|----------------|---------------------|
| Primary (start and end shapes, ER headers, first series) | `--mddoc-diagram-primary`, else the last of `.cover-title { color }`, `h1 { color }` and `th { background }` |
| Accent (decisions, second series) | `--mddoc-diagram-accent`, else the last of `h2`, `a` and `.cover-label` `{ color }` |
| Text | `--mddoc-diagram-text`, else `body { color }` |
| Muted text | `--mddoc-diagram-muted`, else `h3` or `em` `{ color }` |
| Font | `--mddoc-diagram-font`, else `body { font-family }` |
| Surface and mode | `--mddoc-diagram-surface` and `--mddoc-diagram-mode: light \| dark`, else a dark `body` or `@page` background switches to dark mode |

Card fills, borders, edges and frames are tints derived from the primary and accent, so
changing those two recolours the whole diagram.

**Chart series.** Pie, donut, bar, Gantt, mind map, class, user journey, quadrant, Sankey, radar, tree view,
Ishikawa and Venn diagrams colour their series from eight slots. By default the slots are the primary
colour, the accent colour, then the built-in colour-blind-safe colours that stay clearly
different from those two (and from each other). Set `--mddoc-diagram-palette` to choose the
series yourself:

```css
:root {
  /* the brand, and what diagrams should use */
  --brand: #7a1f5c;
  --brand-2: #0f766e;

  --mddoc-diagram-primary: var(--brand);
  --mddoc-diagram-accent: var(--brand-2);
  --mddoc-diagram-text: #1f2328;
  --mddoc-diagram-font: "Inter", sans-serif;

  /* series 1..8, in order (fewer than eight are topped up from the built-in colours) */
  --mddoc-diagram-palette: var(--brand), var(--brand-2), #d97706, #2563eb, #9ca3af;
}
```

- `--mddoc-diagram-palette: default` keeps the built-in palette whatever the brand colours are.
- The listed colours are used exactly as written, so pick ones that are distinguishable for
  colour-blind readers and that suit the surface. In dark mode the primary and accent are lifted
  until they read on the dark surface, but an explicit palette is not changed.
- Put these properties in the shared `_theme.css` so the PDF, Word and PowerPoint builds agree.
- A diagram's own `themeVariables` (`primaryColor`, `secondaryColor`, ...) still override the
  theme for that one diagram.
- The same brand drives a reveal.js deck built with
  [presentation-framework](https://github.com/gregshallardau/presentation-framework):
  `npm run deck -- theme import <path/to/_theme.css> --name <skin>` reads this theme with the
  rules above (the `--mddoc-diagram-*` properties first, then the heading, link and body
  colours and the body font), and writes a deck skin. Re-run it after a brand change, so the
  documents, their diagrams and the deck stay one brand.

<a id="themes-page-setup"></a>

### Page setup

An `@page` rule sets paper size and margins for PDF **and** Word. Footer boxes
(`@bottom-left`, `@bottom-center`, `@bottom-right`) with `content: "…"`, `counter(page)`,
`counter(pages)` or `string(running-date)` are mirrored into the Word footer with live page
fields. `footer_left`, `footer_center` and `footer_right` config keys override those boxes
(and an empty string hides one).

Word-only header and footer distances go in the same `@page` block as custom properties, which
WeasyPrint ignores:

```css
@page {
  margin: 24mm 20mm 20mm 25mm;
  --docx-header-distance: 8mm;   /* header text 8mm from the top edge */
  --docx-footer-distance: 6mm;   /* footer 6mm from the bottom edge */
}
```

Header and footer paragraphs never inherit the body line-height or paragraph spacing.

<a id="themes-what-word-reads"></a>

### What Word reads

Word output is built with python-docx, not a browser, so it reads a defined subset of the CSS:

- **Absolute lengths only.** `pt`, `px`, `mm`, `cm` and `in` are converted. `em`, `rem`, `%`
  and `calc()` are ignored in the rules below and Word falls back to its defaults. Unitless
  `line-height` is fine.
- **Simple selectors.** `body`, `h1`–`h4`, `a`, `strong`, `em`, `code`, `pre`, `blockquote`
  (and `blockquote p`), `hr`, `li` (also `ul li`, `ol li`), `table`, `th`, `td`,
  `tr:nth-child(even) td`, `tr:last-child td`, `label`, text inputs, `textarea`, `select`,
  single-class `display: flex` rows, `p.class` paragraph styles and `p + p` (both also under
  `.report-body`), `.md-footnote`, the cover's `.cover-meta`, `.cover-meta strong` and
  `.cover-footer`, and `@page`. Other descendant chains such as
  `.report-body td` are PDF-only.
- **Properties:** fonts and sizes, heading colours and sizes, the table font
  (`table`/`td { font-family }`), table header colours, cell padding and borders, zebra and
  last-row rules, code and `pre` box model, blockquote border and background, `hr` margins,
  list spacing (`li { margin; line-height }`), body `line-height`, and the form-input box
  (below).
- **Paragraph classes.** Each `p.name` rule becomes a Word paragraph style called `name`,
  applied to paragraphs given that class (with an attribute list, `{: .name }`, on the line
  after the paragraph). Word takes its `font-family`, `font-size`, `font-weight`,
  `font-style`, `color`, `margin-top`/`margin-bottom`, `text-indent`, unitless
  `line-height` and `text-align`. `p.caption` updates Word's built-in Caption style.
- **Book-style indents.** `p + p { text-indent: 1em }`-style rules in absolute units
  (for example `10pt`) give a body paragraph that directly follows another one a first-line
  indent, as in the PDF. Paragraphs after headings, lists, quotes and tables are not indented.
- **Header and footer rules.** A `border-bottom` on an `@top-left`, `@top-center` or
  `@top-right` box draws the same rule across the Word header, its `margin-bottom` above the
  text. The rule above the Word footer follows the `border-top` of the `@bottom-*` boxes; a
  theme with footer boxes but no `border-top` gets no rule.
- **Cover "Prepared by" block and footer.** `.cover-meta` gives the metadata lines' `font-size`,
  `color` and `line-height`; `.cover-meta strong` the label's `color` and `font-weight` (it
  inherits the `.cover-meta` colour when unset). `.cover-footer` gives the footer's
  `font-size`, `font-family`, `color`, `line-height`, `left`, `right`, `bottom`, `border-top`
  and `padding-top`; `cover_footer_color` still wins over its colour. A footer that wraps grows
  upward from `bottom` in both formats.
- **Hidden cover parts.** `display: none` or `visibility: hidden` on `.cover-footer`,
  `.cover-meta`, `.cover-label`, `.cover-subtitle`, `.cover-divider`, `.cover-version`,
  `.cover-logo` or `.cover-bar-logo` leaves that part off the Word cover too.

Cell and list spacing example, applied to both formats:

```css
li { margin: 0 0 2pt 0; line-height: 1.2; }
td { padding: 5pt 9pt; }
```

`body_text_align: justify` (config) justifies Word body text; wrap a section in
`<div style="text-align: left">…</div>` to override it for that section. PDF uses native CSS.

<a id="themes-pdf-to-word-parity"></a>

#### PDF to Word parity

Both builders insert the same page breaks (`<!-- pagebreak -->` and any explicitly configured
page-break rules in a custom theme), the same cover geometry, header bars, section bars
and footers, and a spacer between adjacent tables and between adjacent quotes or callouts.
Exact line-for-line pagination is not
guaranteed because WeasyPrint and Word lay text out differently. The
[Word and PDF parity](#word-and-pdf) page lists the known differences.

In PDF output, H2–H4 headings followed by a table (including a short introductory
paragraph before it) stay with the start of the table. The table can continue
across pages, with header rows repeated and individual rows kept together,
instead of moving the entire heading and table onto a fresh page.

<a id="themes-forms"></a>

### Forms

For documents with `pdf_forms: true` the PDF builder adds form CSS **after** your theme. It is
sized in `em`, so it follows your font size, and tinted from your primary colour:

- `?[box]` grids: outer rule 45 % toward white from the primary, inner rules 70 %, uppercase
  primary-coloured labels, cell padding from your `td` rule.
- Checkboxes and radios `1.1em`, centred on the label's cap height; `.form-group` inputs and
  selects `2em`; signature field `2.6em` with a ruled caption.
- Ordinary Markdown tables keep your normal table styling.

What you control in your theme: the layout classes of raw HTML forms (`.form-section`,
`.form-row`, `.form-group`, `.form-group label`), and the appearance of text inputs, selects and
textareas (border, background, padding, `font-size`, `margin`, `border-radius`). Word reads the
text-input rule (first of `input[type="text"]`, `input[type="email"]`, `input[type="date"]`,
`textarea`, `select`) to size its field boxes, so use absolute units there. Include `tel` and
`url` in the selector list if you use them.

Because the built-in form CSS loads after the theme, an equal-specificity theme rule loses; use
a more specific selector or `!important` to override it. Form documents hide `.running-date`.

To modernise an older theme, use [Upgrade an existing theme](theme_upgrade.md).

<a id="themes-quick-recipes"></a>

### Quick recipes

- **Different colour for one product:** `md-doc theme override workspace/acme/products/pulse/`.
- **Tight bullets everywhere:** `li { margin: 0 0 2pt 0; line-height: 1.2; }` in `_theme.css`.
- **Word needs a different font:** put `body { font-family: …; }` in `_docx-theme.css` only.
- **Brand bar colours once:** set `--mddoc-header-bar-color` and friends in `_theme.css`.
- **One-off look:** `md-doc build doc/ --theme path/to/_pdf-theme.css`.


<a id="word-and-pdf"></a>

## Word and PDF

The PDF and Word builders lay text out with different engines (WeasyPrint and Word), so the two
formats are built to *agree on the things that decide how a document reads* rather than to be
identical line for line. This page says what is kept in step, how that is checked, and what is
known to differ.

<a id="word-and-pdf-what-is-kept-in-step"></a>

### What is kept in step

- **Page geometry and breaks.** Paper size and margins come from the theme's `@page` rule;
  explicit `<!-- pagebreak -->` and custom theme page-break rules are applied
  identically; headings stay with the content that follows.
- **Covers, header bars, section bars and footers**, including logos, cover bands, running date
  and live `Page N of M` fields. Form documents hide the running date in both formats.
- **Typography.** Fonts resolve through the same matcher; heading, table, list, code, quote and
  `hr` spacing follow the theme (CSS margin collapsing is emulated in Word).
- **Tables.** Column widths come from the PDF's own layout (or `col-widths`), zebra rows follow
  CSS counting, header rows repeat, adjacent tables stay separate.
- **Quotes and callouts.** Back-to-back blockquotes or `:::` callouts stay separate boxes in
  Word (it would otherwise join paragraphs with the same border and fill into one box), with
  the same gap as the PDF.
- **Forms.** `?[box]` and `?[row]` grids take their row heights from the PDF layout of the same
  markup; input boxes, choice lines, signatures and captions scale with the theme's font sizes
  and use the same theme-tinted colours.
- **Math and diagrams.** Equations are native Office Math in Word; diagrams are embedded images.
- **Accessibility.** Pictures, diagrams and charts carry the same text alternative in both
  formats (alt text in Word, `alt`/`/Alt` in the PDF); decorative ones are marked so; the
  language and title are set in both. See [Accessibility](#accessibility).

See the [theming guide](#themes) for what Word reads from a theme and the
[Markdown reference](#markdown) for per-feature differences.

<a id="word-and-pdf-how-it-is-checked"></a>

### How it is checked

- `tests/test_docx_parity.py` and the form tests assert structure (breaks, fields, spacing).
- `tests/parity/` renders controlled fixtures with LibreOffice and asserts physical geometry
  (page size, bands, footers, fonts) against the PDF within stated tolerances. It runs in CI as
  *Rendered Word/PDF parity*.
- `tests/test_golden.py` builds reference documents to PDF and DOCX and compares them with
  approved outputs, so a change that moves something elsewhere is caught (see
  [Golden-output tests](#word-and-pdf-golden-outputs)). It runs in the normal test job.
- `tools/build_sample_gallery.py` and `tools/inspect_sample_gallery.py` build every sample in
  `examples/` as PDF and DOCX and record page counts and vertical drift for review.

```sh
uv sync --group dev --group parity
MD_DOC_PARITY=1 uv run --group parity pytest tests/parity --no-cov
uv run --group parity python tools/build_sample_gallery.py --output build/sample-gallery
uv run --group parity python tools/inspect_sample_gallery.py --output build/sample-gallery
```

Install LibreOffice Writer (and its Math component for equations) and the fonts first. A gallery
run does not label samples pass or fail; it is a review aid.

<a id="word-and-pdf-golden-outputs"></a>

#### Golden-output tests

`tests/golden/documents/` holds a few reference documents with a small `_meta.yml` and theme
cascade: a report (cover page, header bar, section bars, lists, callouts, footnotes, adjacent and
headerless tables, maths, page and section breaks), Mermaid diagrams and Mermaid charts,
Vega-Lite charts, a fillable form, a reviewed draft built in all five review variants, and a client
folder with an override theme. `tests/test_golden.py` builds them with `md-doc build` and
compares every output with its approved copy in `tests/golden/approved/`:

- **PDF**, by structure rather than bytes: page count and size, and per page every text run with
  its font, size, colour and position, every rectangle (fills and rules), image, link and form
  field. Positions are rounded to 0.5pt and may move by 1pt; text, fonts, colours and sizes must
  match. Each page is also rendered at 36 DPI, and no more than 0.1% of its pixels may differ
  (after a 1px blur) from the approved PNG, which catches diagrams and other drawings.
- **DOCX**, by the XML of the body, styles (only those the document uses), headers, footers,
  footnotes and comments, with rsids and dates removed, plus `summary.txt`, an outline of
  paragraphs and styles, tables, sections, headers, footers and embedded images.

When a change alters the output on purpose, approve the new output and commit it with the change,
so the reviewer sees exactly what moved in the pull request:

```sh
uv run pytest tests/test_golden.py               # compare (part of the normal test run)
uv run pytest tests/test_golden.py --update-golden   # rewrite the approved outputs
git diff --stat tests/golden/approved/           # review what changed before committing
MD_DOC_GOLDEN_ARTIFACTS=build/golden uv run pytest tests/test_golden.py  # keep actual outputs
```

A failure lists the differences beyond the tolerances and a diff of the summary. With
`MD_DOC_GOLDEN_ARTIFACTS` set, the actual PDFs, Word files, summaries, page PNGs and a
`page-N-difference.png` (changed pixels in red) are written there; CI uploads them when the
test job fails. To add a fixture, add the document (or its output) under
`tests/golden/documents/`, list its outputs in `OUTPUTS` in `tests/test_golden.py`, and approve it.

The outputs are deterministic: the fixtures fix `date` and `author`, the test sets
`SOURCE_DATE_EPOCH`, and every font in the fixture theme is `Golden Sans`, which the `fonts` key
binds to the Liberation Sans files (SIL Open Font License) that ship with the browser editor's
pdf.js, copied into the build at test time. The Word builder also looks fonts up on the machine (it
resolves CSS fallback lists such as `'Golden Sans', sans-serif` and sizes table columns, code lines
and form rows with the installed fonts), so the test builds under a fontconfig file whose only
installed font is the same Liberation Sans renamed `Golden Sans`, and registers it with Vega-Lite
too; otherwise the `.docx` would name the machine's default sans (Inter on one system, DejaVu Sans
on another). `test_word_fonts_are_pinned` fails if any other font reaches the Word output. Two
builds produce byte-identical approved files. Machine fonts are therefore never used; a glyph
missing from Liberation Sans has no fallback in the test and draws as a missing-glyph box, so keep
fixture text to Latin characters. The text layout itself comes from the system's Pango and HarfBuzz:
the approved files are made on Ubuntu 24.04, the same as CI, and the position and pixel tolerances
absorb sub-point shaping differences on other systems. On a very different system, run the suite
before changing anything; if it already fails, compare against CI rather than approving local
output. The Vega-Lite document needs the `charts` extra (`uv sync --group dev --extra charts`) and
is skipped without it.

<a id="word-and-pdf-known-differences"></a>

### Known differences

- **Submit buttons** have no Word equivalent and are omitted, so content after one sits one
  button-height higher in Word.
- **Checkboxes and radios** are drawn as `☐` / `○` glyphs in plain `.docx`; Yes/No text in grid
  cells sits at the bottom of its cell rather than centred. Use `.dotx` for fillable Word fields.
- **Page-boundary cases.** Where WeasyPrint moves a label and its box to the next page together,
  Word can fit them by a few points.
- **Header text** is offset about 5pt when a header bar has logos, and a right-aligned cover
  logo differs by about 9pt horizontally.
- **Tables** that overflow the right margin in the PDF (for example with oversized
  `col-widths`) are clamped to the text width in Word.
- **Class-based styles** other than `p.class` paragraph styles (for example `.section-note`)
  are not translated to Word.
- **Cover styling.** The Word cover follows the cover config keys, the theme's heading colours,
  the theme's `.cover-meta`, `.cover-meta strong` and `.cover-footer` rules, and any cover
  part the theme hides (see
  [What Word reads](#themes-what-word-reads)). Other `.cover-*` rules (label, title, subtitle, version) are not
  read, so their fonts and sizes can differ from a custom PDF cover.
- **Footnote content** in Word keeps bold, italic, code and line breaks; links become plain text.
- **Renderer artifacts.** LibreOffice keeps heading space-before at automatic page breaks (Word
  and the PDF drop it); this shows up only when checking with LibreOffice.
- **Review marks.** `review_markup: show` gives real tracked changes and comments in Word but
  coloured text and comment footnotes in the PDF; `simple` draws a margin bar in the PDF and a
  right-hand paragraph border in Word (Word draws its own change bars only for real tracked
  changes), with table rows marked at the table edge in Word;
  slides never show them.
- **PDF-only features.** Bookmarks, PDF/A/UA/X variants, embedded files, numbered headings,
  page-bottom footnotes, `<!-- columns -->` and `<!-- grid -->` blocks, duplex pages, chapter
  breaks, print marks and bleed have no Word equivalent; Word flows the content normally (see
  [PDF features](#pdf-features)). Word does take the `description` and `keywords` metadata and
  the `{chapter}`, `{section}` and `{title}` header and footer tokens.
- **Accessibility gaps.** A decorative image is *Mark as decorative* in Word but a figure with no
  text in a tagged PDF; the Word cover title is formatted text while the PDF tags it `H1`; the
  PDF's language defaults to `en` while Word keeps its own default until `lang` is set (see
  [What is not covered](#accessibility-not-covered)).
- **Fonts and emoji.** Unsupported emoji glyphs, and fonts that are not installed on the viewing
  machine, fall back differently per application. A family added with the
  [`fonts`](#pdf-features-fonts) key counts as available when the Word file is built: Word gets
  that family name and its tables are laid out with those files, as in the PDF.


<a id="pdf-features"></a>

## PDF features

PDF output is produced by WeasyPrint. This page lists everything the pipeline exposes from it,
each switched by a config key (all in the [key index](#configuration-key-index)). Nothing here
changes a document that does not set the key, except bookmarks, which are on by default. These
features are **PDF only**; Word builds ignore them unless a note says otherwise. A worked
example is `examples/feature-showcase/print-features.md`.

<a id="pdf-features-outline"></a>

### Bookmarks and the document outline

Every heading becomes an entry in the PDF viewer's outline pane (the cover title too). Choose how
deep it goes, or switch it off:

```yaml
pdf_bookmark_depth: 2     # H1 and H2 only (default 3)
pdf_bookmarks: false      # no outline at all
```

<a id="pdf-features-metadata"></a>

### Metadata, standards and accessibility

The PDF carries the document's `title`, `author`, `description` (Subject), `keywords` (falling
back to `tags`), a creation date (the document's [date](#configuration-default-date)) and the generator. With `pdf_custom_metadata` (on by default)
`version`, `status`, `product` and `document_type` are written as custom properties too. Word
output receives the same Subject and Keywords.

```yaml
description: Annual financial statements for FY2026
keywords: [finance, annual, audited]
lang: en-GB                 # document language; also drives hyphenation
pdf_variant: pdf/a-3b       # archival PDF/A (see the list below)
pdf_identifier: true        # file identifier (PDF/A turns this on by itself)
```

| `pdf_variant` | Use it for |
|---------------|------------|
| `pdf/a-1b`, `pdf/a-2b`, `pdf/a-3b` | Long-term archiving; `a-3b` also allows attachments. |
| `pdf/a-2u`, `pdf/a-3u`, `pdf/a-4u`, `pdf/a-4e`, `pdf/a-4f` | Archiving with Unicode text (`u`), engineering (`e`) and embedded-file (`f`) profiles. |
| `pdf/a-1a`, `pdf/a-2a`, `pdf/a-3a` | Archiving with a tagged structure (accessible). |
| `pdf/ua-1`, `pdf/ua-2` | Accessibility (screen readers); implies `pdf_tags: true`. |
| `pdf/x-1a`, `pdf/x-3`, `pdf/x-4`, `pdf/x-5g` | Print production. |

`pdf_tags: true` adds the tag structure that screen readers use without claiming a full
standard (see [Accessibility](#accessibility-tagged-pdf) for what is tagged and what each build
does regardless). Every PDF with a `title` asks the viewer to show it in place of the file name
(*DisplayDocTitle*). `pdf_version` pins the PDF version (for example `2.0`). A standard variant normally
sets the version and identifier itself.

<a id="pdf-features-attachments"></a>

### Embedded files

```yaml
pdf_attach_source: true            # the rendered Markdown travels inside the PDF
pdf_attachments:                   # project files, found like logos
  - data/budget.xlsx
  - assets/terms.pdf
pdf_xmp: [metadata/rights.xml]     # extra XMP metadata packets
```

`pdf_attach_source` embeds the Markdown after variables and includes are resolved, named after
the document. Attachments must live inside the project; paths with `..` or absolute paths are
ignored. The PDF/A standard limits attachments: `pdf/a-1*` drops all of them and `pdf/a-2*`
keeps only PDF files, so use `pdf/a-3b` or later to carry the source or data files.

<a id="pdf-features-size"></a>

### File size and quality

```yaml
pdf_optimize_images: true   # lossless re-compression
pdf_jpeg_quality: 80        # 0-95
pdf_image_dpi: 150          # downsample images above 150 dpi
```

`pdf_full_fonts` embeds whole fonts instead of subsets, `pdf_hinting` keeps hinting,
`pdf_srgb` embeds the sRGB profile, `pdf_uncompressed` writes a readable, uncompressed file for
debugging, and `pdf_zoom` scales everything (physical units included, so it is rarely wanted).
`pdf_presentational_hints` makes raw-HTML attributes such as `align="center"` or `width="50%"`
count.

<a id="pdf-features-fonts"></a>

### Fonts and typography

Embed brand fonts without installing them. Paths are found like logos; formats `ttf`, `otf`,
`woff` and `woff2` work.

```yaml
fonts:
  - family: Inter
    regular: assets/fonts/Inter-Regular.ttf
    bold: assets/fonts/Inter-Bold.ttf
    italic: assets/fonts/Inter-Italic.ttf
  - family: Plex Mono
    path: assets/fonts/PlexMono-Medium.otf
    weight: 500
```

Then refer to the family in the theme (`font-family: "Inter", sans-serif`). The PDF always has
the font. Word output names the family too, whatever fonts the build machine has installed, and
table column widths, code line spacing and form row heights are measured with these files, so
the same source gives the same `.docx` on every machine. Charts are measured and drawn with
them as well. Word cannot embed fonts, so the font must be installed where the `.docx` is
opened for Word to draw it.

```yaml
lang: de                              # hyphenation dictionary and PDF language
hyphenate: true                       # automatic hyphenation of body text
tabular_numbers: true                 # equal-width digits in tables
font_features: '"liga", "onum"'       # OpenType features (CSS font-feature-settings)
```

<a id="pdf-features-headers"></a>

### Running titles and running headers

`header_text` and every `footer_*` slot accept tokens that WeasyPrint fills per page:

| Token | Value |
|-------|-------|
| `{page}`, `{pages}` | Current page and page count. |
| `{chapter}` | Title of the H1 the page is in (first one starting on the page). |
| `{section}` | Title of the last H2 on the page, empty before the first H2 of a chapter. |
| `{title}` | The document title. |

Word headers and footers understand the same tokens: `{page}` and `{pages}` are live page-number
fields, `{chapter}` and `{section}` are `STYLEREF "Heading 1"` / `"Heading 2"` fields that Word
fills per page (LibreOffice shows them blank), and `{title}` is plain text.

```yaml
header_text: "{title} — {chapter}"
footer_right: "{section} · {page}/{pages}"
```

By default the header and footer are three separate margin boxes. `header_layout: running`
(and `footer_layout: running`) instead lay the logo, text and tokens out as one flex row spanning
the page, with the logo and the live titles in the same line:

```yaml
header_layout: running
header_logo: assets/logo.png
header_logo_position: right
header_text: "{chapter}"
```

The running layout is ignored while `page_header_bar` is on (the bar has its own layout).
`header_first_page: false` hides the header on the first page of a document without a cover.

<a id="pdf-features-numbering"></a>

### Numbered headings

```yaml
numbered_headings: true
numbered_headings_depth: 3          # 1, 1.1, 1.1.1 (maximum 4)
heading_number_style: upper-roman   # I, I.1, I.1.1
```

Numbering starts at the first heading level that structures the document: when the only H1 is
the title at the top, the H2s are numbered 1, 2, 3 …, otherwise the H1s are. The `[TOC]` entries
show the same numbers.

<a id="pdf-features-footnotes"></a>

### Page-bottom footnotes and cross-references

```yaml
page_footnotes: true   # footnotes at the foot of the page that cites them
xref_pages: true       # "see Results (p. 12)"
```

Footnotes use the normal Markdown syntax (`text[^1]` … `[^1]: note`); without
`page_footnotes` they are collected at the end of the document as before. Word output gets real
Word footnotes, numbered by Word; their text keeps bold, italic, code and line breaks, and takes
its `font-family` and `font-size` from the theme's `.md-footnote` rule. In PDF, style the notes
with `.md-footnote`, `::footnote-call`, `::footnote-marker` and `@page { @footnote { … } }`.

An internal link with **no text** takes the heading's text: `[](#results)` renders as the
heading "Results". With `xref_pages`, every internal link outside the contents list is followed
by "(p. N)". Heading ids are the lower-cased heading text with hyphens (`## Key results` →
`#key-results`).

<a id="pdf-features-layout"></a>

### Columns and grids

Flow a section in columns or lay blocks out as cards. Both are Markdown comments, so Word builds
ignore them and flow the content normally.

```markdown
<!-- columns: 2, gap=8mm, rule=0.5pt solid #ccc -->
Text that flows from the first column into the second …

More text.
<!-- /columns -->

<!-- grid: 3, gap=6mm -->
**Plan A** — fast

**Plan B** — cheap

**Plan C** — balanced
<!-- /grid -->
```

Each paragraph, list or table directly inside a `grid` block is one cell. `columns: 3` in
config flows the whole body instead (with `column_gap` and `column_rule`); H1 headings span all
columns. `md-doc lint` reports a block that is never closed.

<a id="pdf-features-facing"></a>

### Facing pages and chapter starts

```yaml
duplex: true            # left/right pages with mirrored margins and slots
binding_margin: 8mm     # extra inner margin for binding
chapter_break: recto    # each H1 starts on a right-hand page (blank page inserted if needed)
```

Left-hand pages get the outer margin on the left and the inner (binding) margin on the right,
and the left and right header/footer slots swap, so what you put in the `right` slot stays on
the outside edge of the sheet; the theme's own footer boxes swap too. `chapter_break` accepts
`page`, `recto`, `verso`, `left` and `right`. The first heading of the document never forces a
break, and the blank pages inserted by `recto`/`verso` carry no header or footer.

`duplex` is ignored (with a warning) while `page_header_bar` is on, because the bar's full-bleed
offsets assume identical margins on every page.

<a id="pdf-features-print"></a>

### Print production

```yaml
print_marks: crop cross   # crop marks / registration crosses
bleed: 3mm                # artwork extends past the trim edge
pdf_variant: pdf/x-4
pdf_color_profile: assets/cmyk.icc   # registered as device-cmyk
```

With a profile, a theme can use `device-cmyk(0 0.8 1 0)` colours. Marks and bleed enlarge the
PDF's media box beyond the paper size. Cover bars, the header bar and other coloured boxes stop
at the trim edge; if a design must bleed, extend those boxes in the theme with negative margins
of the same size.

<a id="pdf-features-images"></a>

### Images

`image_fit` (`contain`, `cover`, `fill`, `scale-down`, `none`) controls how an image with a fixed
width and height fills its box (`![](a.png){ style="width: 60mm; height: 40mm" }`). `image_resolution`
(for example `150dpi` or `2x`) sets the size a bitmap prints at.

<a id="pdf-features-checks"></a>

### Layout checks

`pdf_layout_check: true` inspects the laid-out pages before the PDF is written and prints a
warning for each problem: a heading stranded at the foot of a page, content running past the
right margin (a wide table or image) and pages with no body content. Run `md-doc --debug build`
to see the page count of every document.

<a id="pdf-features-unsupported"></a>

### What WeasyPrint cannot do

`text-wrap: balance` (balanced heading lines) is not supported by the WeasyPrint version this
pipeline uses, so it has no key. Theme CSS may use anything WeasyPrint does accept, with no key
needed: `@counter-style`, `@page :nth()` and `@page :blank` selectors, `float: footnote`,
`position: running()`, `string-set`, `font-variant-*` and `display: grid`.


<a id="accessibility"></a>

## Accessibility

Every build gives assistive technology what it needs without the author knowing the rules:
real headings, header rows on tables, the document's language and title, and a text
alternative for every picture, diagram and chart. What only the author can fix (a missing
description, a skipped heading level, low-contrast theme colours) is reported by
[`md-doc lint`](#accessibility-lint). The reference document
`tests/fixtures/accessibility/reference.md` is built to PDF/UA-1 in CI and checked with
veraPDF (see [How it is checked](#accessibility-checking)).

<a id="accessibility-what-every-build-does"></a>

### What every build does

| | PDF | Word (`docx`, `dotx`) | PowerPoint |
|---|---|---|---|
| **Headings** | Heading outline (bookmarks) on by default; tagged as `H1`-`H6` in a [tagged PDF](#accessibility-tagged-pdf), the cover title as `H1`. | Real *Heading 1-6* styles, section-bar headings included. | Every slide has a title. A slide with no heading gets "*previous title* (continued)", placed just above the visible slide so it is read but not seen. |
| **Pictures** | `![alt](file)` becomes the image's `alt`, the `/Alt` of its figure when tagged. | Alt text (*Description*). | Alt text. |
| **Decorative pictures** | `![](file)` or `<img alt="">`: no text alternative. | *Mark as decorative*. | *Mark as decorative*. |
| **Diagrams and charts** | SVG with `role="img"`, `<title>` and `<desc>`; a figure with `/Alt` when tagged. | Alt text on the picture. | Alt text on the picture. |
| **Logos, bands, rules** | Logos get the alt text "Logo". Cover bars, stripes, backgrounds and rules are drawn as backgrounds and borders, which a tagged PDF marks as artifacts. | Logos: "Logo". Cover bands and page background: decorative. | (none) |
| **Tables** | Header cells are `<th>` (`TH` with header references when tagged). | The header row is marked *Repeat as header row* (only when it has text: a [headerless table](#markdown-tables) has none). | Header row styled as such. |
| **Language** | `lang` in `/Lang` (default `en`). | `lang`, when set, becomes the proofing language and `dc:language`. | (none) |
| **Title** | `title` in the metadata, shown in the viewer's title bar (*DisplayDocTitle*). | *Title* property. | Title slide. |
| **Form fields** | Each fillable field has an accessible name (`/TU`): its `title=`, else a checkbox's label text, else the field name in words (`contact_email` → "Contact email"). | `.dotx` form fields keep their names. | (none) |

<a id="accessibility-text-alternatives"></a>

### Text alternatives for diagrams and charts

A diagram or chart gets its text from the first of these that is present:

1. An `<!-- alt: … -->` comment on the line before the fence. An empty `<!-- alt: -->` marks
   the figure decorative.
2. The source's own accessibility text: Mermaid's `accTitle:` (short text) and `accDescr:` or
   `accDescr { … }` (longer description); a chart spec's `title` and `description`; the `alt:`
   option of a [`:::` figure](#markdown-component-options).
3. A generated description of the figure's kind, title and size, such as
   "Pie chart: Sales by region, 4 slices", "Flowchart: 6 steps" or "Bar chart: Revenue".
   Generated text is English; write `accTitle` or an `alt` comment for another language.

````markdown
<!-- alt: Orders move from cart to delivery in four steps -->
```mermaid
flowchart LR
  Cart --> Checkout --> Payment --> Delivery
```

```mermaid
pie title Revenue by region
  accTitle: Revenue by region
  accDescr: North 45%, South 30%, West 25%
  "North": 45
  "South": 30
  "West": 25
```
````

The short text is the SVG's `<title>` and the picture's alt text; the long description is the
SVG's `<desc>` and is appended to the alt text in Word, PowerPoint and the PDF's `/Alt`. A
diagram split across pages adds "(part 2 of 3)" to each part.

<a id="accessibility-tagged-pdf"></a>

### Tagged PDF and PDF/UA

A tagged PDF carries the structure (headings, paragraphs, lists, tables, figures with their
text) that screen readers and reflow use. It is opt-in, because it changes every PDF:

```yaml
pdf_tags: true          # tagged PDF
pdf_variant: pdf/ua-1   # or claim PDF/UA-1 conformance (implies pdf_tags)
```

Tagging costs little: on the golden fixtures and `examples/` the difference in PDF build time
was within measurement noise (a few percent either way). In a tagged PDF every inline SVG (Mermaid, charts, `:::` figures)
is a *Figure* with its text alternative; WeasyPrint on its own tags only `<img>` that way.
Running headers and footers made with `header_*` / `footer_*` are page-margin content and are
left out of the structure, as PDF/UA asks.

<a id="accessibility-lint"></a>

### Lint checks

`md-doc lint` reports these as warnings, each with its line where it has one:

- an image with no alt text (`![](file)` is read as decorative, so describe it if it carries
  information; write `<img src="file" alt="">` for a purely decorative image), and an `<img>`
  with no `alt` attribute at all;
- a skipped heading level (`#` followed by `###`);
- a link with no text (except `[](#heading)`, whose text the build fills in) or with text that
  does not say where it goes ("click here", "here", "read more", "link", "more");
- a table whose header row is empty (fine for a layout table such as a signature block);
- no `lang` at any level of the cascade, or a `lang` that is not a language tag;
- theme colours below the WCAG 2.2 AA contrast minimum: body text on the page background
  (4.5:1), `h1`-`h4` (3:1, large text), the page header bar's text on its bar (4.5:1) and the
  section bar's text on its bar (3:1), each read from the theme CSS and the config.

```yaml
accessibility: strict   # warn (default) | strict (report as errors) | off
```

`strict` makes them errors, so `md-doc lint` exits non-zero; a CI job can hold documents to it.
In the browser editor, the **Accessibility** button in the Problems panel shows only these
findings; select one to jump to its line.

<a id="accessibility-checking"></a>

### How it is checked

- `tests/test_accessibility.py` builds the reference document to PDF/UA-1, Word and
  PowerPoint and checks that every figure, picture and slide has its text, the language and
  title are set, and table headers repeat. With veraPDF installed it also validates the PDF
  against the PDF/UA-1 profile; set `VERAPDF` to the command (for example
  `VERAPDF="java -cp '/opt/verapdf/lib/*' org.verapdf.apps.GreenfieldCliWrapper"`) or put
  `verapdf` on `PATH`. CI's *Accessibility (veraPDF)* job installs veraPDF from Maven Central
  and runs it.
- `tests/test_golden.py` checks that every picture in the golden Word outputs has alt text or
  is decorative and that headings never skip a level.
- To check your own PDF: `verapdf -f ua1 document.pdf`, or Adobe Acrobat's accessibility
  checker. For Word, *Review → Check Accessibility*.

<a id="accessibility-not-covered"></a>

### What is not covered

- **Decorative images in a tagged PDF.** WeasyPrint cannot mark an image as an artifact, so
  `![](file)` becomes a figure with no text, which PDF/UA validators reject. Describe the
  image, or move a purely decorative one into the theme as a background.
- **Fillable forms under PDF/UA.** WeasyPrint does not nest form widgets in *Form* structure
  elements, so a `pdf_forms` document is not PDF/UA-conformant even though every field has an
  accessible name.
- **The page header bar** (`page_header_bar`) is fixed-position content, so a tagged PDF reads
  its text and logo on every page instead of treating it as a running header.
- **The Word cover title** is formatted text, not a heading (a heading would also appear in the
  Word table of contents, which the PDF's does not list); the PDF tags it as `H1`.
- **Reading order** follows the Markdown: the cover, then the body, `<!-- columns -->` column
  by column, a review margin note after the paragraph it belongs to.
- **Colour alone.** Chart and diagram palettes come from the theme; series are labelled in the
  legend and on slices and bars where they fit, but md-doc does not add patterns. Check custom
  palettes yourself.


<a id="configuration"></a>

## Configuration reference

Complete reference for all configuration keys available in `_meta.yml` files and document YAML frontmatter.

Configuration cascades: repo root → parent folders → document frontmatter. Deeper values override shallower ones. You only need to set what's new or different at each level.

---

<a id="configuration-general"></a>

### General

```yaml
title: Q1 Strategy Report
author: Jane Smith
date: April 2026
outputs: [pdf]
```

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `title` | string | First H1 in document | Document title. Used on cover page and in metadata. |
| `author` | string | `"Document Producer"` | Author name. Shown on cover page and page footer. |
| `date` | string | When the content last changed ([default date](#configuration-default-date)) | Date string for the cover page and running date (free-form, e.g. `"April 2026"`). |
| `outputs` | list | `[pdf]` | Output formats to generate. Values: `pdf`, `docx`, `dotx`, `pptx`. |
| `output_filename` | string | `<source name>` | Override the output file name for every format. Jinja2 variables are allowed (`"{{ product }}-proposal"`); the extension is added automatically. |
| `output_dir` | string | *(alongside source)* | Directory to write built outputs into. Set at any `_meta.yml` level — cascades down, overridden by deeper levels or document frontmatter. CLI `--output` always takes precedence. Supports `~` expansion. |
| `pdf_theme` | string | Auto-resolved | Path to a custom theme file (absolute or relative to repo root). Point to `_theme.css` (shared base, used for all formats) or `_pdf-theme.css` (PDF-specific overrides that `@import '_theme.css'`). For Word output, place a `_docx-theme.css` alongside `_pdf-theme.css` — the builder picks it up automatically. |
| `css_vars` | mapping | *(none)* | PDF only. Inject CSS custom properties on `:root` so a theme can keep its styling in CSS while the asset/value is overridden per-document. A value ending in an image extension is resolved via the asset cascade and wrapped as `url("file://…")`; other values are injected literally. E.g. theme has `background: var(--cover-watermark)`, document sets `css_vars: {cover-watermark: assets/logo.png}`. |
| `pdf_forms` | boolean | `false` | Enable interactive form fields in PDF output. Output gets a `-form` suffix. |
| `dotx_field_type` | string | `"form"` | `.dotx` field type: `"form"` (Word Text Form Fields, directly fillable in Word) or `"merge"` (classic MERGEFIELDs, require a mail merge data source). |
| `slide_split` | string | `"h2"` | Slide boundaries for `pptx` output: `"h2"` (each H2 → a slide), `"h1"` (only H1s), or `"marker"` (only `<!-- slide -->`). |
| `slide_size` | string | `"16:9"` | Slide aspect for `pptx`: `"16:9"` or `"4:3"`. Quote it so YAML doesn't read `16:9` as a number. |
| `pptx_template` | string | *(built-in)* | Path to a `.pptx`/`.potx` used as the base for `pptx` output (brand master slides/layouts). Resolved doc dir → ancestors → repo root. |

<a id="configuration-default-date"></a>

#### Default date

Without a `date`, a document is dated by when its **content** last changed, not by the day you
build it, so rebuilding an unchanged document keeps its date. PDF and Word (cover, running date,
PDF metadata creation date) use one rule, in this order:

1. An explicit `date` in frontmatter or any `_meta.yml` always wins, shown as written.
2. `SOURCE_DATE_EPOCH` (seconds since 1970, UTC), if set, for reproducible builds.
3. Otherwise, the latest change across the document's content inputs:
   - the document's body (frontmatter excluded; its keys count as below);
   - every template fragment it actually includes or imports, including fragments those
     include, so changing a shared template re-dates every document that uses it;
   - each config key the content actually reads (`{{ client_name }}`, names used in
     `output_filename`, and keys those values reference). A key counts from the day its
     *resolved* value changed: moving a key to another `_meta.yml` level with the same value
     does not re-date anything, and keys the content never reads (cover options, colours,
     `outputs`) never do.

   For each input, an uncommitted change means today; otherwise the date of the last git commit
   that changed it; an untracked file, or a folder outside git, uses the file's modification
   time. Themes and `[[fields]]` never count.

The date is displayed as `20 December 2026`. In a shallow clone (CI with `fetch-depth: 1`)
inputs whose history stops at the clone boundary fall back to their modification time; use
`fetch-depth: 0` or set `date` / `SOURCE_DATE_EPOCH` for stable dates there. Slide decks show a
date on the title slide only when `date` is set. Editor previews are dated from the real
project, so they match a build; unsaved edits to the document or its inputs date them today.

**Slides (`pptx`):** the first `# H1` (or `title`) becomes a title slide, later `# H1`s become section slides, and each `## H2` a content slide. Use `<!-- slide -->` to force a break and `<!-- notes: … -->` to add speaker notes. Mermaid diagrams embed as images (needs the `[mermaid]` extra / `cairosvg`).

**Slide layout directives:** `<!-- slide: LAYOUT [background=#hex] -->` starts a new slide with a layout; the next heading titles it. Layouts: `section` (forced divider), `columns` (side-by-side body, divided by `<!-- col -->`), `stat` (big-number tiles from bullets — bold text is the number), `quote` (centred pull-quote, `— Name` paragraph = attribution), `image` (pictures fill the body, text becomes the caption), `center` (vertically centred). `background=#hex` gives any slide a solid fill; dark fills flip text to white. See `the Slides section`.

---

<a id="configuration-cover-page"></a>

### Cover Page

<a id="configuration-turning-the-cover-onoff"></a>

#### Turning the cover on/off

```yaml
cover_page: true
```

> **What it does:** When `true`, a full-bleed cover page is generated as page 1 of the PDF. The first `# H1` heading in your Markdown becomes the cover title and is removed from the body. The default is `false` — the document starts directly with your content; add `cover_page: true` (in the document's frontmatter or a parent `_meta.yml`) to opt into a cover.

<a id="configuration-cover-label"></a>

#### Cover label

```yaml
cover_label: Concept
```

> **What it does:** Renders small uppercase text above the title on the cover page. Appears in the theme's accent colour (or white when `cover_text_on_bar` is active). Use it to categorise the document — `"Report"`, `"Proposal"`, `"Draft"`, `"Concept"`, `"Strategy"`.
>
> **Default:** `"Report"`

<a id="configuration-cover-subtitle"></a>

#### Cover subtitle, version and meta lines

```yaml
cover_subtitle: Key requirements for preparing and delivering activities.
cover_version: Version 2.0 Updated • September 2026
cover_date: false
cover_meta: false
```

> **What it does:** `cover_subtitle` adds a line under the title (class `.cover-subtitle`); `cover_version` adds a line below the divider (class `.cover-version`). Both are optional, styled by the theme, and appear in PDF and Word. `cover_date: false` removes the "Date" line and `cover_meta: false` removes the whole "Prepared by / Date" block.
>
> **Defaults:** no subtitle, no version, `cover_date: true`, `cover_meta: true`

<a id="configuration-cover-meta-detail"></a>

#### Cover detail line

```yaml
cover_meta_label: ""
cover_meta_detail: "Submitted in fulfilment of the requirements\nfor the degree of Doctor of Philosophy"
```

> **What it does:** adds one or more lines between the author and the date (PDF class
> `.cover-meta-detail`); use `\n` for line breaks. With `cover_meta_label: ""` the author's name
> shows without a label. Works in PDF and Word, and is hidden with the rest of the block by
> `cover_meta: false`.

<a id="configuration-text-alignment"></a>

#### Text alignment

```yaml
cover_text_align: center
```

> **What it does:** Controls the horizontal alignment of all text on the cover — the label, title, divider, author/date metadata, and footer. The divider line and logo also reposition to match.
>
> **Values:** `left` (default), `center`, `right`
>
> **Visual:**
> - `left` — text starts from the left margin, divider line anchored left
> - `center` — everything centered on the page, divider centered
> - `right` — text right-aligned, divider anchored right

<a id="configuration-background-colour"></a>

#### Background colour

```yaml
cover_background: "#2563eb"
```

> **What it does:** Sets a full-bleed background colour on the entire cover page. When set to a dark colour, the title, label, metadata, and divider automatically appear in white (via the theme's `.cover-text-on-bar` styles if `cover_text_on_bar` is also set, or via custom CSS for the background variant).
>
> **Default:** `"white"`
>
> **Visual:** The entire A4 page fills with the specified colour. All text elements sit on top of it.

<a id="configuration-divider"></a>

#### Divider

```yaml
cover_divider: true
```

> **What it does:** Renders a short horizontal rule (3pt, theme accent colour) between the title and the author/date metadata. Helps visually separate the title block from the details.
>
> **Default:** `true`
>
> **Visual:** A 40mm-wide coloured line below the title. When centered, it's centered too. When text-on-bar is active, the line becomes semi-transparent white.

<a id="configuration-cover-logo"></a>

#### Cover logo

```yaml
cover_logo: assets/company-logo.png
```

> **What it does:** Places a logo image above the label on the cover page. The image is sized to max 50mm wide × 20mm tall. When centered, it's centered. When right-aligned, it's right-aligned.
>
> **Path resolution:** The pipeline searches for the file starting from the document's directory, then each parent directory up to the repo root. So `assets/logo.png` placed in the project root works for all documents.

---

<a id="configuration-cover-bar"></a>

### Cover Bar

A coloured horizontal band at the top and/or bottom of the cover page. The bar uses the theme's primary colour (`#2563eb` by default).

<a id="configuration-basic-bar"></a>

#### Basic bar

```yaml
cover_bar: true
cover_bar_position: top
cover_bar_height: 10mm
```

> **What it does:** Renders a solid-colour horizontal band across the full width of the page. At `10mm` height (default), it's a thin accent stripe at the top.
>
> **Visual:** A blue rectangle spanning the full 210mm page width, 10mm tall, at the very top of the cover.

<a id="configuration-top-and-bottom-bars"></a>

#### Top and bottom bars

```yaml
cover_bar: true
cover_bar_position: both
cover_bar_top_height: 130mm
cover_bar_bottom_height: 20mm
```

> **What it does:** Renders two independent bars — one at the top, one at the bottom. Each has its own height. The top bar height defines how much of the page is covered in colour from the top down. The bottom bar sits flush against the page bottom.
>
> **Visual:**
> ```
> ┌──────────────────────────┐
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│ ← top bar (130mm of blue)
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│
> │                          │ ← white gap
> │                          │
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│ ← bottom bar (20mm of blue)
> └──────────────────────────┘
> ```

<a id="configuration-bottom-bar-only"></a>

#### Bottom bar only

```yaml
cover_bar: true
cover_bar_position: bottom
cover_bar_height: 8mm
```

> **What it does:** A thin accent bar at the very bottom of the page. Good for a subtle branded touch without a heavy visual at the top.

<a id="configuration-text-on-bar"></a>

#### Text on bar

```yaml
cover_bar: true
cover_bar_position: both
cover_bar_top_height: 130mm
cover_text_on_bar: true
```

> **What it does:** Instead of the bar being a separate band above the content, the top bar becomes a blue background wrapper around the title content. The label, title, divider, and metadata all render in white on top of the blue band.
>
> **Visual:**
> ```
> ┌──────────────────────────┐
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│
> │▓▓▓▓▓  CONCEPT  ▓▓▓▓▓▓▓▓▓│ ← white label on blue
> │▓▓  Document Title  ▓▓▓▓▓│ ← white title on blue
> │▓▓▓▓▓  ─────────  ▓▓▓▓▓▓▓│ ← semi-transparent divider
> │▓▓▓  Author · Date  ▓▓▓▓▓│ ← white metadata on blue
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│
> │                          │
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│ ← bottom bar
> └──────────────────────────┘
> ```
>
> **Requires:** `cover_bar: true` and `cover_bar_position` set to `top` or `both`.

| Key | Type | Default |
|-----|------|---------|
| `cover_bar` | boolean | `true` |
| `cover_bar_position` | string | `"top"` — values: `top`, `bottom`, `both` |
| `cover_bar_height` | string | `"10mm"` — default for both bars |
| `cover_bar_top_height` | string | Falls back to `cover_bar_height` |
| `cover_bar_bottom_height` | string | Falls back to `cover_bar_height` |
| `cover_text_on_bar` | boolean | `false` |

---

<a id="configuration-cover-stripe"></a>

### Cover Stripe

A narrow vertical accent stripe on the left edge of the cover page.

```yaml
cover_stripe: true
cover_stripe_height: 120mm
cover_stripe_width: 6mm
```

> **What it does:** Renders a narrow vertical bar in the theme's dark accent colour, starting just below the top bar (or from the top edge if there's no bar). Gives a subtle structural accent without overwhelming the page.
>
> **Visual:**
> ```
> ┌──────────────────────────┐
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│ ← top bar
> │█                         │
> │█  REPORT                 │ ← 6mm-wide dark stripe
> │█  Document Title         │   runs 120mm down the
> │█  ─────────              │   left edge
> │█  Author · Date          │
> │█                         │
> │                          │
> │                          │
> └──────────────────────────┘
> ```

| Key | Type | Default |
|-----|------|---------|
| `cover_stripe` | boolean | `false` |
| `cover_stripe_height` | string | `"120mm"` |
| `cover_stripe_width` | string | `"6mm"` |
| `cover_stripe_color` | string | theme accent |
| `cover_stripe_text` | string | — |

`cover_stripe_color` sets the stripe colour (hex) for PDF and Word; the theme can set it
with `--mddoc-cover-stripe-color`. `cover_stripe_text` writes text up the stripe, read from
bottom to top and starting 30mm above the foot of the stripe; style it in PDF with
`.cover-stripe-text`. A full-height spine is `cover_stripe_height: 297mm` with
`cover_bar: false`.

---

<a id="configuration-cover-footer"></a>

### Cover Footer

Footer text at the bottom of the cover page.

<a id="configuration-standard-footer-above-bottom-bar"></a>

#### Standard footer (above bottom bar)

```yaml
cover_footer: true
cover_footer_text: "Acme Corp  ·  Confidential"
cover_footer_line: true
```

> **What it does:** Renders a line of small text near the bottom of the cover page. By default it shows `"Author  ·  Confidential"`. A thin horizontal line separates it from the content above.
>
> **Visual:**
> ```
> │                          │
> │  ────────────────────    │ ← footer line
> │  Acme Corp · Confidential│ ← 8pt grey text
> └──────────────────────────┘
> ```

<a id="configuration-footer-inside-bottom-bar"></a>

#### Footer inside bottom bar

```yaml
cover_bar: true
cover_bar_position: both
cover_bar_bottom_height: 20mm
cover_footer: true
cover_footer_line: false
cover_footer_color: "#ffffff"
```

> **What it does:** When a bottom bar exists, the footer text moves inside it and is vertically centered. Set `cover_footer_color` to white so the text is visible on the blue bar. The footer line is typically turned off in this configuration since the bar itself provides visual separation.
>
> **Visual:**
> ```
> │                          │
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│
> │▓▓  Acme Corp · Conf  ▓▓▓│ ← white text centered in blue bar
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│
> └──────────────────────────┘
> ```

| Key | Type | Default |
|-----|------|---------|
| `cover_footer` | boolean | `true` |
| `cover_footer_text` | string | `"<author>  ·  Confidential"` |
| `cover_footer_line` | boolean | `true` |
| `cover_footer_color` | string | `"#7f8c9a"` (grey) |

---

<a id="configuration-section-heading-bars"></a>

### Section Heading Bars

Coloured background bars on section headings within the document body.

<a id="configuration-text-on-bar-white-text-coloured-background"></a>

#### Text on bar (white text, coloured background)

```yaml
section_bar: true
section_bar_color: "#2563eb"
section_bar_text_on_bar: true
section_bar_text_color: "#ffffff"
```

> **What it does:** Applies a solid coloured background to H1 and H2 headings in the report body, with white text on top. Creates strong visual hierarchy and a professional, branded look.
>
> **Visual:**
> ```
> ┌──────────────────────────┐
> │▓▓ Executive Summary ▓▓▓▓▓│ ← white text on blue bar
> │                          │
> │  Content below heading...│
> ```

<a id="configuration-border-top-mode-coloured-line-above-heading"></a>

#### Border-top mode (coloured line above heading)

```yaml
section_bar: true
section_bar_text_on_bar: false
```

> **What it does:** Instead of a full background, renders a 4pt coloured line above each H1/H2 heading. The heading text stays in its normal colour. Subtler than text-on-bar mode.
>
> **Visual:**
> ```
> ┌──────────────────────────┐
> │  ────────────────────    │ ← 4pt blue line
> │  Executive Summary       │ ← normal heading text
> │                          │
> │  Content below heading...│
> ```

<a id="configuration-custom-heading-levels"></a>

#### Custom heading levels

```yaml
section_bar: true
section_bar_headings: "h1,h2,h3"
```

> **What it does:** Controls which heading levels get the bar treatment. Default is `"h1,h2"`. Add `h3` for deeper visual structure, or use `"h1"` alone for top-level sections only.

| Key | Type | Default |
|-----|------|---------|
| `section_bar` | boolean | `false` |
| `section_bar_color` | string | `"#2563eb"` |
| `section_bar_text_on_bar` | boolean | `true` |
| `section_bar_text_color` | string | `"#ffffff"` |
| `section_bar_headings` | string | `"h1,h2"` — comma-separated heading tags |

---

<a id="configuration-page-header-bar"></a>

### Page Header Bar

A solid coloured bar across the top of every content page (not the cover). Supports text and multiple logos positioned in left/center/right slots. Uses `position: fixed` for reliable full-bleed rendering.

<a id="configuration-basic-bar-with-text"></a>

#### Basic bar with text

```yaml
page_header_bar: true
page_header_bar_color: "#2563eb"
page_header_bar_text_color: "#ffffff"
page_header_bar_height: "12mm"
header_text: "Acme Corp — Confidential"
header_text_position: left
```

> **What it does:** Renders a full-width coloured bar at the top of every content page. Text and logos from the standard `header_text` / `header_logo` keys are placed inside the bar instead of in the margin boxes.
>
> **Visual:**
> ```
> ┌──────────────────────────┐
> │▓▓ Acme Corp — Conf ▓▓▓▓▓│ ← white text on blue bar
> │                          │
> │  Page content...         │
> ```

<a id="configuration-bar-with-logos"></a>

#### Bar with logos

```yaml
page_header_bar: true
page_header_bar_height: "24mm"
header_text: "Acme Corp"
header_text_position: left
header_logo: assets/logo.png
header_logo_position: right
```

> **What it does:** The standard `header_logo` and `header_text` fields are rendered inside the bar. The bar height should be increased (e.g. `24mm`) to accommodate logos comfortably.

<a id="configuration-multiple-logos"></a>

#### Multiple logos

```yaml
page_header_bar: true
page_header_bar_height: "24mm"
page_header_bar_logos:
  - path: assets/logo-left.png
    position: left
  - path: assets/logo-center.png
    position: center
  - path: assets/logo-right.png
    position: right
```

> **What it does:** Places up to three logos in left/center/right slots within the bar. Can be combined with `header_text` for text + multi-logo layouts.

<a id="configuration-padding-after-bar"></a>

#### Padding after bar

```yaml
page_header_bar: true
page_header_bar_padding: "8mm"
```

> **What it does:** Controls the gap between the bottom of the header bar and the start of the page content. Default is `6mm`. Increase if content feels too close to the bar.

<a id="configuration-footer-line-removal"></a>

#### Footer line removal

When `page_header_bar` is enabled, the thin grey line above the page footer is automatically removed for a cleaner look. The bar itself provides sufficient visual structure.

| Key | Type | Default |
|-----|------|---------|
| `page_header_bar` | boolean | `false` |
| `page_header_bar_color` | string | `"#2563eb"` |
| `page_header_bar_text_color` | string | `"#ffffff"` |
| `page_header_bar_height` | string | `"12mm"` |
| `page_header_bar_offset` | string | `"0mm"` — distance from the physical page top to the bar; e.g. `"2cm"` places it 20mm down in PDF and Word |
| `page_header_bar_padding` | string | `"6mm"` — gap between bar and content |
| `page_header_bar_logo` | string | — single logo path (falls back to `header_logo`) |
| `page_header_bar_logo_position` | string | `"right"` |
| `page_header_bar_logos` | list | — list of `{path, position}` objects for multi-logo |

---

<a id="configuration-page-headers"></a>

### Page Headers

Headers appear on every page except the cover. Logo and text can be placed independently in the left, center, or right margin box. When `page_header_bar` is enabled, these values are rendered inside the bar instead of in margin boxes.

<a id="configuration-logo-only"></a>

#### Logo only

```yaml
header_logo: assets/company-logo.png
header_logo_position: right
```

> **What it does:** Places a small logo image in the specified position on every content page. The logo sits in the page margin area above the content, separated by a thin border line (defined in the theme CSS).
>
> **Visual:**
> ```
> ┌──────────────────────────┐
> │                    [LOGO]│ ← right-aligned logo
> │──────────────────────────│ ← border line
> │                          │
> │  Page content...         │
> ```

<a id="configuration-text-only"></a>

#### Text only

```yaml
header_text: "Acme Corp — Confidential"
header_text_position: left
```

> **What it does:** Places small text (8pt, grey) in the specified position on every content page.
>
> **Visual:**
> ```
> ┌──────────────────────────┐
> │Acme Corp — Confidential  │ ← left-aligned text
> │──────────────────────────│
> │                          │
> │  Page content...         │
> ```

<a id="configuration-logo--text-combined"></a>

#### Logo + text combined

```yaml
header_logo: assets/logo.png
header_logo_position: right
header_text: "Acme Corp — Confidential"
header_text_position: left
```

> **What it does:** Both elements on every page — text on one side, logo on the other.
>
> **Visual:**
> ```
> ┌──────────────────────────┐
> │Acme Corp — Conf    [LOGO]│
> │──────────────────────────│
> │                          │
> │  Page content...         │
> ```

| Key | Type | Default |
|-----|------|---------|
| `header_logo` | string | — (no logo) |
| `header_logo_position` | string | `"right"` — values: `left`, `center`, `right` |
| `header_logo_height` | string | *(intrinsic, ≤8mm)* | Exact header-logo height (e.g. `"10mm"`). Default renders the logo at its natural size capped at 8mm tall (inside a `page_header_bar` the cap is 70% of the bar height instead) — identical rule in PDF and Word, so the logo matches across formats. |
| `header_text` | string | — (no text) |
| `header_text_position` | string | `"left"` — values: `left`, `center`, `right` |

---

<a id="configuration-sync--registry"></a>

### Sync & Registry

```yaml
include_md_in_share: false
sync_target: azure
sync_config:
  connection_string: "${AZURE_CONN_STRING}"
  share_name: documents
```

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `include_md_in_share` | boolean | `false` | Include source `.md` files when syncing. |
| `sync_target` | string | — | Sync backend. Values: `azure`, `s3`, `local`. |
| `sync_config` | object | — | Backend-specific connection parameters. |

---

<a id="configuration-complete-example"></a>

### Complete Example

A single document using every available cover option:

```yaml
---
title: Q1 Strategy Report
author: Jane Smith
date: April 2026

# Output
outputs: [pdf]
pdf_theme: assets/custom-theme.css

# Cover page
cover_page: true
cover_label: Strategy
cover_text_align: center
cover_background: white
cover_logo: assets/company-logo.png
cover_divider: true

# Cover bar — solid blue band top half, thin bar at bottom
cover_bar: true
cover_bar_position: both
cover_bar_top_height: 130mm
cover_bar_bottom_height: 20mm
cover_text_on_bar: true

# Cover stripe (off for this layout)
cover_stripe: false

# Cover footer — white text inside the bottom bar
cover_footer: true
cover_footer_text: "Jane Smith  ·  Confidential  ·  Q1 2026"
cover_footer_line: false
cover_footer_color: "#ffffff"

# Page headers — logo right, company name left
header_logo: assets/company-logo.png
header_logo_position: right
header_text: "Acme Corp — Confidential"
header_text_position: left
---

# Q1 Strategy Report

## Executive Summary

Content goes here...
```

> **What this produces:**
> ```
> COVER PAGE                    CONTENT PAGES
> ┌──────────────────────┐     ┌──────────────────────┐
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│     │Acme Corp       [LOGO]│
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│     │─────────────────────│
> │▓▓   STRATEGY   ▓▓▓▓▓│     │                      │
> │▓  Q1 Strategy  ▓▓▓▓▓│     │  Executive Summary   │
> │▓▓    Report    ▓▓▓▓▓│     │                      │
> │▓▓  ──────────  ▓▓▓▓▓│     │  Content goes here...│
> │▓▓  Jane · Apr  ▓▓▓▓▓│     │                      │
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│     │                      │
> │                      │     │─────────────────────│
> │▓▓ Jane · Conf  ▓▓▓▓▓│     │Jane Smith  Page 1│
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│     └──────────────────────┘
> └──────────────────────┘
> ```

---

<a id="configuration-cover-layout-recipes"></a>

### Cover Layout Recipes

<a id="configuration-classic-default"></a>

#### Classic (default)

Bar at top, left-aligned text, stripe accent.

```yaml
cover_bar: true
cover_bar_position: top
cover_stripe: true
cover_text_align: left
cover_divider: true
```

> ```
> ┌──────────────────────────┐
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│ ← 10mm blue bar
> │█                         │
> │█  REPORT                 │ ← stripe + left-aligned text
> │█  Document Title         │
> │█  ─────────              │
> │█  Author · Date          │
> │█                         │
> │                          │
> │  ────────────────────    │
> │  Author · Confidential   │
> └──────────────────────────┘
> ```

<a id="configuration-minimal"></a>

#### Minimal

No bar, no stripe, centered text.

```yaml
cover_bar: false
cover_stripe: false
cover_text_align: center
cover_divider: true
```

> ```
> ┌──────────────────────────┐
> │                          │
> │                          │
> │       REPORT             │
> │    Document Title        │ ← centered, clean
> │      ─────────           │
> │    Author · Date         │
> │                          │
> │                          │
> │    ────────────────      │
> │    Author · Confidential │
> └──────────────────────────┘
> ```

<a id="configuration-branded"></a>

#### Branded

Bottom bar, centered text, logo-first.

```yaml
cover_bar: true
cover_bar_position: bottom
cover_bar_height: 8mm
cover_stripe: false
cover_text_align: center
cover_divider: true
cover_logo: assets/logo.png
```

> ```
> ┌──────────────────────────┐
> │                          │
> │        [LOGO]            │
> │       REPORT             │ ← centered, logo above
> │    Document Title        │
> │      ─────────           │
> │    Author · Date         │
> │                          │
> │    ────────────────      │
> │    Author · Confidential │
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│ ← 8mm bottom bar
> └──────────────────────────┘
> ```

<a id="configuration-bold"></a>

#### Bold

Full-bleed colour background, white text.

```yaml
cover_bar: false
cover_stripe: false
cover_background: "#2563eb"
cover_text_align: center
cover_divider: true
```

> ```
> ┌──────────────────────────┐
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│
> │▓▓▓   REPORT   ▓▓▓▓▓▓▓▓▓│ ← entire page is blue
> │▓▓  Document Title  ▓▓▓▓▓│   all text in white
> │▓▓▓  ──────────  ▓▓▓▓▓▓▓▓│
> │▓▓▓  Author · Date  ▓▓▓▓▓│
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│
> │▓▓  Author · Conf  ▓▓▓▓▓▓│
> └──────────────────────────┘
> ```

<a id="configuration-executive-dual-bar-text-on-bar"></a>

#### Executive (dual bar, text on bar)

Solid blue band with white title text, thick bottom bar with white footer.

```yaml
cover_bar: true
cover_bar_position: both
cover_bar_top_height: 130mm
cover_bar_bottom_height: 20mm
cover_text_on_bar: true
cover_footer: true
cover_footer_line: false
cover_footer_color: "#ffffff"
```

> ```
> ┌──────────────────────────┐
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│
> │▓▓▓  CONCEPT  ▓▓▓▓▓▓▓▓▓▓▓│ ← white text on 130mm blue band
> │▓▓  Document Title  ▓▓▓▓▓│
> │▓▓▓  ──────────  ▓▓▓▓▓▓▓▓│
> │▓▓▓  Author · Date  ▓▓▓▓▓│
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│
> │                          │ ← white gap
> │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│
> │▓▓  Author · Conf  ▓▓▓▓▓▓│ ← white footer in 20mm blue bar
> └──────────────────────────┘
> ```

<a id="configuration-output-path-base"></a>

#### Output path base

Relative `output_dir` values are resolved against the detected project root
(`.git` / `pyproject.toml`, or the topmost `_meta.yml` in a project without Git).
Both `output_dir` and CLI `--output` mirror paths relative to that root, even
when building just one document or a subfolder. For example, `clients/acme/doc.md`
with `output_dir: build` writes `build/clients/acme/doc.pdf` in every build mode.
CLI `--output` still takes precedence; its directory is resolved relative to the
current working directory. With neither setting, outputs stay beside the source.

---

<a id="configuration-key-index"></a>

### Key index

Every recognised key in one table. Any other key you add is allowed and becomes a
`{{ variable }}`; `md-doc lint` warns only when a key is a near-miss of one below (a likely typo),
with a "did you mean …?" hint. Keys can be set in document frontmatter or any `_meta.yml`; deeper levels
override shallower ones. Lengths are CSS lengths (`mm`, `pt`, `cm`, `in`, `px`).

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `title` | string | first H1 | Document title (cover page, metadata). |
| `author` | string | `"Document Producer"` | Author name for the cover and footer. |
| `date` | string | last content change | Date shown on the cover and as the running date. Unset: when the content last changed (git, else file times; `SOURCE_DATE_EPOCH` overrides). See [Default date](#configuration-default-date). |
| `product` | string | — | Free metadata; available as `{{ product }}`. |
| `document_type` | string | — | Informational label used in the document register. |
| `version` | string | — | Free metadata; available as `{{ version }}`. |
| `status` | string | — | `draft`, `final` or `superseded`; shown in the register. |
| `outputs` | list | `[pdf]` | Formats to build: `pdf`, `docx`, `dotx`, `pptx`. |
| `output_filename` | string | source name | Output file name for every format; Jinja2 allowed; extension added. |
| `imported_from` | string | — | Informational: the file this document was imported from (set by the editor import; builders ignore it). |
| `imported_on` | string | — | Informational: the date of that import, `YYYY-MM-DD` (quote it). |
| `output_dir` | string | next to source | Directory for outputs, mirroring the source tree; `--output` wins. |
| `pdf_forms` | boolean | `false` | Interactive PDF form fields; output gets a `-form` suffix. |
| `include_md_in_share` | boolean | `false` | Include `.md` sources when syncing. |
| `pdf_theme` | string | cascade | Theme file overriding the normal search for all formats. |
| `dotx_field_type` | enum | `form` | `form` (fillable Word fields) or `merge` (MERGEFIELDs). |
| `body_text_align` | enum | theme | Word body alignment: `justify`, `left`, `center`, `right`. |
| `callout_style` | enum | `box` | How `:::` callouts look (PDF/Word): `box`, `rule` or `plain`. |
| `callouts` | mapping | — | Callout kinds: name → `{label, color, background, label_color}`; `::: callout` is the only built-in. |
| `preserve_blank_lines` | boolean | `true` | Each blank line beyond the first adds one line of vertical space (PDF/Word); `false` collapses them like plain Markdown. Code blocks are untouched. |
| `preserve_line_breaks` | boolean | `false` | Keep single line breaks inside a paragraph or list item as line breaks (PDF/Word); off, Markdown joins them with a space (end a line with a backslash or two spaces for one break). |
| `table_col_widths` | list | auto | Relative column widths for every table, e.g. `[30, 70]`; per table use `<!-- col-widths: 30, 70 -->`. |
| `css_vars` | mapping | — | PDF only: per-document CSS custom properties; image paths resolved by the asset cascade. |
| `pptx_template` | string | built-in | `.pptx`/`.potx` base for slide output. |
| `slide_size` | enum | `16:9` | `16:9` or `4:3` (quote it). |
| `slide_split` | enum | `h2` | Slide boundaries: `h1`, `h2` or `marker`. |
| `cover_page` | boolean | `false` | Add a branded cover page. |
| `cover_label` | string | `Report` | Text above the cover title. |
| `cover_text_align` | enum | `left` | Cover content alignment: `left`, `center` or `right`. |
| `cover_background` | string | `white` | Cover page background (PDF only). |
| `cover_divider` | boolean | `true` | Rule under the cover title. |
| `cover_meta_label` | string | `Prepared by` | Label before the author on the cover. |
| `cover_meta_author` | string | `author` | Author shown on the cover only. |
| `cover_meta` | boolean | `true` | Show the "Prepared by / Date" block on the cover. |
| `cover_date` | boolean | `true` | Show the "Date" line on the cover. |
| `cover_subtitle` | string | — | Subtitle line under the cover title. |
| `cover_version` | string | — | Version line on the cover. |
| `cover_footer` | boolean | `true` | Show the cover footer. |
| `cover_footer_text` | string | `{author} · Confidential` | Cover footer text; `\n` for line breaks. |
| `cover_footer_line` | boolean | `true` | Rule above the cover footer. |
| `cover_footer_color` | string | theme | Cover footer text colour. |
| `cover_logo` | path | — | Logo on the cover (resolved like `header_logo`). |
| `cover_bar` | boolean | `true` | Coloured bar(s) on the cover. |
| `cover_bar_position` | enum | `top` | `top`, `bottom` or `both`. |
| `cover_bar_height` | length | `10mm` | Bar height for both bars. |
| `cover_bar_top_height` | length | `cover_bar_height` | Top bar height. |
| `cover_bar_bottom_height` | length | `cover_bar_height` | Bottom bar height. |
| `cover_bar_logo` | path | — | Logo inside the cover bar. |
| `cover_text_on_bar` | boolean | `false` | Place the cover text inside the top bar. |
| `cover_stripe` | boolean | `false` | Vertical accent stripe on the cover. |
| `cover_stripe_height` | length | `120mm` | Stripe height. |
| `cover_stripe_width` | length | `6mm` | Stripe width. |
| `cover_stripe_color` | string | theme accent | Stripe colour (hex). |
| `cover_stripe_text` | string | — | Text running up the stripe, read bottom to top. |
| `cover_meta_detail` | string | — | Line(s) between the author and the date on the cover; `\n` for line breaks. |
| `header_logo` | path | — | Logo in the page header (document folder, ancestors, repo root). |
| `header_logo_position` | enum | `right` | `left`, `center` or `right`. |
| `header_logo_height` | length | intrinsic, max 8mm | Exact logo height. |
| `header_text` | string | — | Text in the page header; accepts the same `{page}`, `{pages}`, `{chapter}`, `{section}` and `{title}` tokens as the footer. |
| `header_text_position` | enum | `left` | `left`, `center` or `right`. |
| `footer_left` | string | theme | Left footer slot; `{page}` and `{pages}` insert live page numbers, `{chapter}`/`{section}` the running H1/H2 title (PDF), `{title}` the document title; empty string hides it. |
| `footer_center` | string | theme | Centre footer slot. |
| `footer_right` | string | theme | Right footer slot. |
| `page_header_bar` | boolean | `false` | Solid coloured bar on every content page. |
| `page_header_bar_color` | string | `#2563eb` | Bar colour. |
| `page_header_bar_text_color` | string | `#ffffff` | Text colour in the bar. |
| `page_header_bar_height` | length | `12mm` | Bar height. |
| `page_header_bar_padding` | length | `6mm` | Gap between bar and content. |
| `page_header_bar_offset` | length | `0mm` | Distance from the physical page top to the bar. |
| `page_header_bar_logo` | path | `header_logo` | Single logo in the bar. |
| `page_header_bar_logo_position` | enum | `right` | `left`, `center` or `right`. |
| `page_header_bar_logos` | list | — | Several logos: list of `{path, position}`. |
| `section_bar` | boolean | `false` | Coloured bars behind headings. |
| `section_bar_color` | string | `#2563eb` | Bar colour. |
| `section_bar_text_on_bar` | boolean | `true` | Text on the bar (`true`) or a rule above the heading (`false`). |
| `section_bar_text_color` | string | `#ffffff` | Text colour when on the bar. |
| `bullet_style` | `leaf` / `dot` / `square` / `diamond` | — | Custom bullet for unordered lists (PDF and Word). |
| `bullet_color` | string | `#2563eb` | Colour of the custom bullet (six-digit hex). |
| `toc_title` | string | — | Heading shown above a `[TOC]` list. |
| `toc_depth` | integer | all levels | Deepest heading level listed in the contents (1-6). |
| `toc_page_numbers` | boolean | `true` | PDF contents lines end in dot leaders and page numbers. |
| `section_bar_headings` | string | `h1,h2` | Which headings get bars. |
| `description` | string | — | One-line summary written to the PDF Subject (and Word Subject) property. |
| `keywords` | list | `tags` | PDF Keywords (and Word Keywords); a list or comma-separated string, falling back to `tags`. |
| `lang` | string | `en` (PDF) | Document language (BCP 47, e.g. `en-GB`, `de`) for hyphenation, screen readers and PDF metadata; when set, also Word's proofing language. `md-doc lint` warns when no level sets it ([Accessibility](#accessibility-lint)). |
| `accessibility` | `warn` / `strict` / `off` | `warn` | How `md-doc lint` reports [accessibility checks](#accessibility-lint): warnings, errors, or not at all. |
| `pdf_variant` | enum | — | PDF standard: `pdf/a-1b`…`pdf/a-4f` (archival), `pdf/ua-1`/`pdf/ua-2` (accessible), `pdf/x-1a`…`pdf/x-5g` (print). |
| `pdf_version` | string | variant's | PDF version such as `1.7` or `2.0`. |
| `pdf_identifier` | boolean or string | — | `true` writes an automatic file identifier; a string sets it. PDF/A variants always get one. |
| `pdf_tags` | boolean | `false` | Tagged PDF for screen readers (implied by `pdf/ua-*`). |
| `pdf_custom_metadata` | boolean | `true` | Also write `version`, `status`, `product` and `document_type` into the PDF properties. |
| `pdf_bookmarks` | boolean | `true` | Heading outline in the PDF viewer's sidebar. |
| `pdf_bookmark_depth` | integer | `3` | Deepest heading level in the outline (1-6). |
| `pdf_attach_source` | boolean | `false` | Embed the rendered Markdown inside the PDF. |
| `pdf_attachments` | list | — | Project files embedded in the PDF (resolved like logos). |
| `pdf_xmp` | list | — | Files of extra XMP metadata (XML) merged into the PDF. |
| `pdf_optimize_images` | boolean | `false` | Re-compress embedded images without quality loss. |
| `pdf_jpeg_quality` | integer | — | JPEG quality, 0 (smallest) to 95 (best). |
| `pdf_image_dpi` | integer | — | Downsample embedded images to at most this resolution. |
| `pdf_uncompressed` | boolean | `false` | Leave the PDF uncompressed (debugging). |
| `pdf_srgb` | boolean | `false` | Embed the sRGB profile and use it for untagged RGB colours. |
| `pdf_full_fonts` | boolean | `false` | Embed whole font files instead of subsets. |
| `pdf_hinting` | boolean | `false` | Keep hinting data in embedded fonts. |
| `pdf_presentational_hints` | boolean | `false` | Honour legacy HTML attributes (`align`, `width`, `border`) in raw HTML. |
| `pdf_zoom` | number | `1` | Scale the whole PDF (physical units are scaled too; rarely wanted). |
| `pdf_color_profile` | path | — | ICC file registered as `device-cmyk` for print colours. |
| `pdf_layout_check` | boolean | `false` | Warn about stranded headings, content past the margin and blank pages. |
| `fonts` | list | — | Fonts to embed: `{family, path}` entries or `{family, regular, bold, italic, bold_italic}`. |
| `font_features` | string | — | OpenType features, e.g. `"liga", "onum"` (CSS `font-feature-settings`). |
| `tabular_numbers` | boolean | `false` | Equal-width digits in tables so figures line up. |
| `hyphenate` | boolean | `false` | Automatic hyphenation of body text (uses `lang`). |
| `numbered_headings` | boolean | `false` | Number headings 1, 1.1, 1.1.1 (and the contents entries). |
| `numbered_headings_depth` | integer | `3` | Deepest numbered level (1-4). |
| `heading_number_style` | enum | `decimal` | Top-level style: `decimal`, `decimal-leading-zero`, `upper-roman`, `lower-roman`, `upper-alpha`, `lower-alpha`. |
| `page_footnotes` | boolean | `false` | Markdown footnotes appear at the foot of the page that cites them (PDF, and real Word footnotes in DOCX/DOTX). |
| `xref_pages` | boolean | `false` | Internal links read "(p. N)" after the link text. |
| `header_layout` | enum | `box` | `box` (margin boxes) or `running` (one flex row with logo, text and live titles). |
| `footer_layout` | enum | `box` | Same choice for the footer. |
| `header_first_page` | boolean | `true` | `false` hides the header on the first page of a document without a cover. |
| `duplex` | boolean | `false` | Facing pages: mirrored margins and header/footer slots. |
| `binding_margin` | length | `0mm` | Extra inner margin on facing pages. |
| `chapter_break` | enum | — | Start each H1 on a new `page`, or on a `recto` (right-hand) / `verso` (left-hand) page. |
| `columns` | integer | — | Flow the whole body in 2-6 columns. |
| `column_gap` | length | `8mm` | Gap between columns. |
| `column_rule` | string | — | Rule between columns, e.g. `0.5pt solid #ccc`. |
| `image_fit` | enum | — | How images fill their box: `contain`, `cover`, `fill`, `scale-down`, `none`. |
| `image_resolution` | string | — | Intrinsic image resolution, e.g. `150dpi`, `2x` or `from-image`. |
| `print_marks` | enum | — | Printer's marks: `crop`, `cross` or `crop cross`. |
| `bleed` | length | — | Bleed beyond the trim edge, e.g. `3mm`. |
| `review_markup` | enum | `accept` | What a build does with CriticMarkup review marks: `accept` every change, `reject` every change, `show` them (PDF colours and comment footnotes, Word tracked changes and comments), `simple` (final text with change bars, highlights and comments), or `hybrid` (final text with a light highlight and bars, the changes and comments written out in a margin column). |
| `review_author` | string | `Reviewer` | Author name on Word tracked changes and comments (`show` and `simple` modes). |
| `review_exports` | list | — | Build several review versions at once, one file each: `clean`, `original`, `simple`, `hybrid`, `markup` (alias `full`). Files get a `-clean`, `-original`, `-simple`, `-hybrid` or `-markup` suffix. |
| `build_hooks` | mapping | none | [Build hooks](#commands-build-hooks): event → hook name → `true` (a plugin hook), `false` (off) or `{hook: NAME}` / `{run: COMMAND, shell, timeout, required}`. **Merges** per event and per hook name. Command hooks run only in workspaces you trust in `~/.config/md-doc/hooks.yml`. |
| `build_stages` | mapping | all on | Turn [build stages](#commands-build-stages) on or off: stage → `true`/`false`, e.g. `{lint: false, diagrams: false}`. Only `lint` and `diagrams` can be turned off. **Merges** down the cascade entry by entry. `md-doc build --skip` adds to it. |
| `sync_target` | enum | — | `azure`, `s3` or `local`. |
| `sync_config` | mapping | — | Backend settings; `${NAME}` is replaced from the environment. |
| `export` | boolean | `false` | Mark a note for `md-doc export` (inheritable from `_meta.yml`). |
| `export_format` | enum | `pdf` | Format an exported note is built to. |
| `export_path` | string | mirrors source | Sub-folder inside the export destination. |
| `export_filename` | string | source name | Output name for an exported note. |
| `export_folder` | string | `SOURCE/Exports` | Default export destination (in `_meta.yml`); relative paths resolve against the source. |
| `tags` | list | — | Tags for `md-doc export --tag`. |
| `swatch_size` | int | `40` | [swatches plugin](#plugins-the-swatches-example-plugin): side of each swatch in px (16–96). |
| `swatch_brand` | list | — | [swatches plugin](#plugins-the-swatches-example-plugin): swatch lines shown first in every block. **Appends** down the cascade: each folder level adds its own. |
| `draft` | boolean | `false` | Skip this note when exporting. |
| `brief` | string | — | [llm plugin](#llm-brief): what the documents are for (audience, tone, house rules). Sent with every LLM request about the document or folder; the deepest one wins. |
| `llm` | boolean | `false` | [llm plugin](#llm): turn on `md-doc ai` and build-time `<!-- ai: … -->` generation. |
| `llm_provider` | enum | `openai` | [llm plugin](#llm-setup): `openai` (any OpenAI-compatible API), `anthropic`, `claude-code` or `codex`. **User-level only** (`~/.config/md-doc/llm.yml`, env, CLI). |
| `llm_base_url` | string | per provider | [llm plugin](#llm-setup): endpoint, e.g. `https://openrouter.ai/api/v1`. **User-level only.** |
| `llm_api_key_env` | string | `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` | [llm plugin](#llm-setup): *name* of the environment variable holding the API key. **User-level only.** |
| `llm_model` | string | — (required for `openai` and `anthropic`; the CLI's default for `claude-code`/`codex`) | [llm plugin](#llm-setup): model id. |
| `llm_temperature` | number | provider default | [llm plugin](#llm-setup): sampling temperature, 0–2. |
| `llm_max_tokens` | integer | `8192` | [llm plugin](#llm-setup): longest reply per request. |
| `llm_timeout` | integer | `300` | [llm plugin](#llm-setup): seconds to wait for one request. |
| `llm_cache` | boolean | `true` | [llm plugin](#llm-generation): save build-time generations in `.md-doc/ai-cache/`. |
| `llm_agent_max_steps` | integer | `30` | [llm plugin](#llm-commands): most tool rounds the agent takes before stopping. |

Details and examples for each group are in the sections above, the [authoring guide](#authoring), the [theming guide](#themes), the [slides guide](#slides), the [PDF forms guide](#forms) and the [export guide](#exporting).


<a id="commands"></a>

## Command reference

Every `md-doc` command, option, environment variable and the file that defines remote
workspaces. Run any command with `--help` for the same information in your terminal.

```bash
uv run md-doc <command> [options]      # from a checkout
md-doc <command> [options]             # when installed on PATH
python -m md_doc <command> [options]   # with the current Python environment
```

<a id="commands-global-options"></a>

### Global options

Place these **before** the subcommand: `md-doc --debug build workspace/`.

| Option | Description |
|--------|-------------|
| `--version` | Show the version and exit. |
| `--log-level [debug\|info\|warning\|error]` | Logging verbosity (default `warning`). |
| `--debug` | Shortcut for `--log-level debug`: sync retries, config and theme warnings, per-document and per-[stage](#commands-build-stages) timing. |
| `--quiet` | Shortcut for `--log-level error`: errors only. |

<a id="commands-commands-at-a-glance"></a>

### Commands at a glance

| Command | Purpose |
|---------|---------|
| [`build`](#commands-build) | Build Markdown documents to PDF, DOCX, DOTX and/or PPTX. |
| [`lint`](#commands-lint) | Check documents for build errors without rendering. |
| [`fields`](#commands-fields) | List the `[[merge fields]]` available at a folder. |
| [`refactor`](#commands-refactor) | Move text repeated across documents into a shared template. |
| [`new`](#commands-new) | Scaffold a folder or a document. |
| [`theme`](#commands-theme) | Create a brand theme or a colour override. |
| [`export`](#commands-export) | Build only notes marked `export: true` and collect the outputs. |
| [`extract`](#commands-extract) | Convert Word, PowerPoint, Excel, HTML or PDF back to Markdown. |
| [`sync`](#commands-sync) | Upload built files to Azure, S3 or a local folder. |
| [`register`](#commands-register) | Write a document register (JSON, Markdown, CSV). |
| [`workspaces`](#commands-workspaces) | List named remote workspaces. |
| [`setup`](#commands-setup) | Choose plugins and optional features from a checklist, install them, then run `doctor`. |
| [`plugins`](#commands-plugins) | List, install and remove plugins and optional features one at a time. |
| [`doctor`](#commands-doctor) | Check that the environment can build documents. |
| [`editor-state`](#commands-editor-state) | Inspect, prune and migrate the browser editor's state database. |
| [`ai`](#commands-ai) | LLM-assisted authoring: draft, review, fix, ask, agent. From the [llm plugin](#llm); needs `llm: true`. |

Installed [plugins](#plugins-cli-commands) can add commands of their own (for example
`md-doc ai …`); `md-doc --help` lists them after the core commands. A plugin cannot replace a
core command: the core command runs and the plugin's is refused with a warning, which
`md-doc doctor` repeats.

<a id="commands-build"></a>

### build

```
md-doc build [ROOT] [options]
```

Builds every document under `ROOT` (default: the current directory) to the formats named by its
`outputs` config. A pre-flight lint runs first; lint errors abort the build.

Build, lint and `register` never look inside hidden folders (any folder below `ROOT` whose name
starts with `.`, such as the `.editor-history/` and `.editor-trash/` folders older web editors
wrote) or tooling
folders (`node_modules`, `venv`, `build`, `dist`, `__pycache__`, `site-packages`). Files named
`_*.md`, `README.md`, `AGENTS.md` and similar, and anything under `templates/` or `themes/`, are
not built as documents.

| Option | Description |
|--------|-------------|
| `-o, --output DIRECTORY` | Write outputs under this directory, mirroring the source tree. Wins over the `output_dir` config key. Default: next to each source file. |
| `-w, --workspace NAME` | Build a named [remote workspace](#commands-remote-workspaces-file). Overrides `ROOT`. |
| `-f, --format [pdf\|docx\|dotx\|pptx\|all]` | Force the output format(s), overriding each document's `outputs`. |
| `-t, --theme FILE` | Use this `_pdf-theme.css` instead of the normal cascade for this build. |
| `--strict` | Fail on undefined Jinja2 variables instead of rendering them empty. |
| `--no-lint` | Skip the pre-flight lint (to build anyway while iterating). Same as `--skip lint`. |
| `--skip STAGE` | Turn a [build stage](#commands-build-stages) off for this run; repeatable. Only `lint` and `diagrams` can be skipped; asking to skip any other stage is refused with an error. Adds to the `build_stages` config key. |
| `--stages` | Print each document's [build stages](#commands-build-stages) after its outputs: status, time, the plugin that ran it and its warnings. |
| `--dry-run` | Print what would be built without building. |
| `--force` | Rebuild everything. By default a document is skipped when its outputs are newer than its source, config, theme, templates and the md-doc code itself. |
| `--review [accept\|reject\|show\|simple\|hybrid]` | What to do with CriticMarkup review marks for this build, overriding `review_markup` and `review_exports` (see [review markup](#markdown-review-markup)). |
| `-j, --jobs N` | Build up to N documents in parallel (process pool). Default 1. |
| `--allow-command-hooks` | Run the command hooks in [`build_hooks`](#commands-build-hooks) for this run, even in a workspace you have not trusted. Without it, command hooks in an untrusted workspace are skipped with a warning. |
| `-v, --verbose` | Print full tracebacks on errors. |

```bash
md-doc build workspace/acme/                       # one company
md-doc build workspace/ --force -j 8               # everything, ignoring freshness, 8 in parallel
md-doc build workspace/acme/ --format dotx         # only the Word templates
md-doc build my-doc/ --theme brand/_pdf-theme.css  # one-off theme
md-doc build -w acme                               # a named remote workspace
```

PDF forms (`pdf_forms: true`) are written with a `-form` suffix: `intake.md` becomes
`intake-form.pdf`.

**Plugin options.** Installed plugins can add options to `build` (and most of them to
`export`), for example `--ai-refresh`; `md-doc build --help` lists them after the core
options. See [build options](#plugins-build-options).

| Plugin option | Description |
|--------|-------------|
| `--ai-refresh` | ([llm plugin](#llm)) Regenerate every `<!-- ai: … -->` directive and `{{ ai() }}` call instead of reusing [cached results](#llm-generation) (needs `llm: true`). Implies `--force`. Also on `export`. |

<a id="commands-build-stages"></a>

#### Build stages

A build is a sequence of named stages. Every stage reports when it starts and ends, how long it
took, its status (`ok`, `warning`, `failed` or `skipped`), the warnings md-doc logged while it
ran, and the plugin that ran it (`core` for md-doc itself):

| Stage | What it does |
|-------|--------------|
| `config` | Resolves the `_meta.yml` cascade and frontmatter, the output paths and the freshness check. Once per document. |
| `lint` | The pre-flight lint. Once per build, before any document. |
| `render` | Jinja2: variables, includes, macros, then plugin [directives](#plugins-directives). Once per document. Each plugin's directives and [Jinja functions](#plugins-jinja-functions) are also reported as a `render` entry under the plugin's name. |
| `review` | CriticMarkup review marks (`review_markup`). |
| `directives` | Page and section breaks, `<!-- columns -->`/`<!-- grid -->` blocks, `?[…]` form fields, `:::` components, slide markers. |
| `diagrams` | Fenced blocks a plugin draws (Mermaid, charts, …). One entry per plugin; when a plugin drew more than one block the view shows how many. |
| `html` | Markdown to HTML and the HTML clean-up (tables, footnotes, review notes), then the page itself. Diagrams are drawn from the converted HTML, so `html` is timed on both sides of `diagrams` and shown as one total. |
| `layout` | PDF: WeasyPrint lays out the pages and builds the PDF objects (including the measuring pass for margin notes). Word: building the document (page setup, header and footer, cover, body). Slides: splitting the content into slides and placing it. |
| `finish` | PDF: form-field metadata, change bars and the layout check. Word: change bars, contents and caption fields, schema order. Slides have no `finish`. |
| `write` | Writing the file (Word: and its theme and compatibility patches). |

`md-doc build --stages` prints them under each document, in that order (`render` and `config` once,
then one block per format):

```
  report.md  →  pdf
    ✓ wrote report.pdf
      ✓ config                           0.9 ms
      ✓ render                           1.0 ms
      ✓ pdf/review                       0.1 ms
      ✓ pdf/directives                   0.4 ms
      ! pdf/diagrams [mermaid]          42.1 ms  1 warning(s)
          Mermaid flowchart: could not read 'graph TD; A' …
      ✓ pdf/html                        29.9 ms
      ✓ pdf/layout                     109.6 ms
      ✓ pdf/finish                       0.1 ms
      ✓ pdf/write                        1.3 ms
```

`✓` is ok, `!` a warning, `✗` failed (with the error) and `–` skipped. A document that is already
up to date shows only `config`. `--debug` prints the same lines in the log, with each document's
total time. The `lint` line appears once, above the documents.

**Turning stages off.** `lint` and `diagrams` can be turned off; every other stage is needed to
produce the output, and asking to skip one is refused with an error that lists the stages you can
skip. With `diagrams` off, fenced diagram blocks stay code blocks, which is quicker while you are
editing text. Use `--skip` for one run, or the `build_stages` config key in frontmatter or any
`_meta.yml`:

```yaml
build_stages:
  lint: false       # this folder's drafts build without the pre-flight lint
  diagrams: false   # leave diagram blocks as code
```

`build_stages` cascades **entry by entry**: a deeper level that sets `diagrams: false` keeps its
parent's `lint: false`, and `lint: true` turns lint back on below a folder that turned it off.
`--skip` adds to what the config turns off. A required stage set to `false` (for example
`html: false`) is an error in `md-doc lint` and stops that document's build.

The pre-flight lint skips documents whose `build_stages` turns lint off; templates and `_meta.yml`
files are still linted.

**Watching the stream from Python.** `md_doc.api.subscribe_stages(callback)` calls `callback`
with every stage event in the process (a `StageEvent`: `kind` `start` or `end`, `stage`,
`plugin`, `doc`, `fmt`, `duration`, `status`, `warnings`, `error`) and returns a function that
unsubscribes. `md_doc.api.STAGES` lists the stages in order. See
[the plugin API](#plugins-writing-a-plugin).

<a id="commands-build-hooks"></a>

#### Build hooks

Build hooks run something of your own before or after a stage of a document's build: stamp a
version, run a spell check, copy the PDF to a share, tell someone it is ready. They are set with
the `build_hooks` config key, in frontmatter or any `_meta.yml`, and cascade like other keys.

```yaml
# workspace/acme/_meta.yml
build_hooks:
  pre_build:
    stamp: true                 # the plugin hook named "stamp"
  after_write:
    copy-to-share:              # a command hook
      run: cp "$MD_DOC_OUTPUT" /srv/share/acme/
      shell: true
      required: true            # a failure fails the document
  post_build:
    notify:
      run: [notify-send, "md-doc", "built"]
```

**Events.** Hooks run per document, in this order:

| Event | When | A plugin hook may change |
|-------|------|--------------------------|
| `pre_build` | The document is about to be built (after `config`). | the config and the source |
| `before_render`, `after_render` | Around Jinja. `after_render` sees the rendered Markdown. | `before_render`: the config and the source |
| `before_<stage>`, `after_<stage>` | Around each format stage: `review`, `directives`, `diagrams`, `html`, `layout`, `finish`, `write`. Once per output format. | `after_html`: the HTML, for PDF and Word |
| `post_build` | Every format built. Sees every output file. | nothing |

`config` and `lint` take no hooks (hooks are read from the config, and lint runs once per build,
not per document); an unknown event is an error. Diagrams are drawn from the converted HTML, so
`before_diagrams` and `after_diagrams` run between `before_html` and `after_html`. A hook on a
stage that does not run is reported as skipped: a stage turned off with `--skip` or
`build_stages`, a stage the format does not have (slides have no `finish`), or `diagrams` in a
document without diagram blocks. A document that is already up to date runs no hooks.

**Two kinds of hook.** Each entry is a name and either `true`, `false` or settings:

| Setting | Meaning |
|---------|---------|
| `name: true` | Run the [plugin hook](#plugins-build-hooks) called `name`. |
| `hook: NAME` | Run the plugin hook called `NAME` (when the entry's own name differs). |
| `run: COMMAND` | A command hook: a command line, split like a shell would split it but run **without** a shell, or a list of arguments. |
| `shell: true` | Run `run` through the shell (`sh -c` on Linux and macOS), for pipes, `>` and `$VARIABLES`. Command hooks only. |
| `timeout: SECONDS` | Stop a command hook after this long. Default 60. |
| `required: true` | A failing `after_*` or `post_build` hook fails the document instead of warning. |
| `name: false` | Turn off a hook inherited from a parent folder. |

Plugin hooks run only when the config names them; installing a plugin never changes a build on
its own. At each event plugin hooks run first, in plugin load order, then command hooks in
cascade order (the repository root's first). `build_hooks` cascades **per event and per name**: a
deeper level adds its hooks after its parent's, replaces a hook of the same name in place, and
`name: false` turns one off. `build_hooks: null` drops everything inherited.

**Failures.** A failing `pre_build` or `before_*` hook fails that document: nothing after it
runs and no output is recorded as up to date. A failing `after_*` or `post_build` hook is a
warning (the output already exists) unless it sets `required: true`. A command hook fails when
it exits non-zero, cannot start, or runs past its timeout; the last line it printed to stderr is
in the message. `md-doc lint` reports an invalid `build_hooks` value or a plugin hook no
installed plugin provides.

**Command hooks and trust.** A command hook runs any program, so command hooks are off until you
trust the workspace. Trust is yours, never the project's: list the workspace folders in your own
settings file, `~/.config/md-doc/hooks.yml` (or the file `MD_DOC_HOOKS_CONFIG` names):

```yaml
# ~/.config/md-doc/hooks.yml
trusted_workspaces:
  - ~/work/acme-docs
  - /srv/docs/blueshift
```

A document inside one of those folders runs its command hooks. Elsewhere they are skipped with a
warning naming the file, and the build carries on; `md-doc build --allow-command-hooks` runs them
for one run. `trusted_workspaces` or `allow_command_hooks` in a `_meta.yml` or frontmatter is an
error, so a workspace you cloned or synced can never trust itself. Command hooks run only in a
build (`md-doc build`, and the editor's **Export workspace**); previews and in-editor exports
never run them, and they are reported as skipped there. The editor does not yet show or confirm a
workspace's hooks.

A command hook runs in the document's folder and only observes the build. It is told what is
happening through environment variables:

| Variable | Value |
|----------|-------|
| `MD_DOC_HOOK` | The entry's name. |
| `MD_DOC_EVENT` | The event, e.g. `after_write`. |
| `MD_DOC_STAGE` | The stage (`write`), empty for `pre_build` and `post_build`. |
| `MD_DOC_FORMAT` | `pdf`, `docx`, `dotx` or `pptx`; empty for the document-wide events. |
| `MD_DOC_MODE` | `build`. |
| `MD_DOC_DOCUMENT` | The source file's absolute path. |
| `MD_DOC_ROOT` | The repository root. |
| `MD_DOC_OUTPUT` | `after_write`: the file just written. |
| `MD_DOC_OUTPUTS` | The files written so far, separated by `:` (`;` on Windows); every output at `post_build`. |
| `MD_DOC_TITLE`, `MD_DOC_VERSION` | The document's `title` and `version`. |

**In the build view.** Each hook is a stage called `hook:<event>`, under the plugin's name or
`command`, so `md-doc build --stages` and `--debug` show what ran, how long it took and what
failed:

```
      ✓ config                           0.9 ms
      ✓ hook:pre_build [tools]           0.2 ms
      ✓ render                           1.0 ms
      …
      ✓ pdf/write                        1.3 ms
      – pdf/hook:after_write [command] skipped
      – hook:post_build [command]    skipped
```

A workspace you have not trusted gets one warning per document, above its stages.

Hooks run in the process that builds the document, so with `-j` they run in parallel, one
document per worker. `md-doc export` does not run hooks yet.

<a id="commands-lint"></a>

### lint

```
md-doc lint [ROOT] [options]
```

Checks, without invoking WeasyPrint: frontmatter YAML is valid; `outputs` are recognised
formats; Jinja2 syntax is valid; `{{ variables }}` (body and frontmatter strings) exist in the
config cascade (warning); `{% include %}` targets resolve (error); `[[fields]]` exist in the
`_merge_fields.yml` cascade (warning, when a schema is present); config keys are known and well
typed; PDF form fields have valid types and unique names; CriticMarkup marks are closed, and a
`status: final` document has none left (warning); `::: figure` component options (`cards`,
`tiers`, `flow`, `rings`, `matrix`, `process`) are valid YAML with known keys (warning, naming
the component, the key and its line; see [Component options](#markdown-component-options));
`chart` data files stay inside the project (error; see
[Charts](#markdown-charts-vega)); accessibility: images without alt text, skipped heading
levels, empty or vague link text, tables without a header row, a missing `lang` and low-contrast
theme colours (warning, or error with `accessibility: strict`; see
[Lint checks](#accessibility-lint)); a paragraph, list or quote of 80 characters or more that
repeats, or is at least 90% similar to, a paragraph of a template the document can include (a
`templates/` folder on its include path) is named with its line and the template (warning:
include the template instead, or see [refactor](#commands-refactor)).
Exits non-zero on errors; warnings do not affect the exit code.

| Option | Description |
|--------|-------------|
| `-w, --workspace NAME` | Lint a named remote workspace. |
| `--render` | Also run a strict Jinja2 render of every document so a missing variable is an error. |
| `--fix` | Repair fixable issues in place (currently CRLF to LF line endings). |

<a id="commands-fields"></a>

### fields

```
md-doc fields [DIRECTORY] [-w NAME]
```

Lists every `[[merge field]]` available at `DIRECTORY` (default: current folder), grouped by the
`_merge_fields.yml` file that defines it, shallowest first. Deeper files add to their parents.

<a id="commands-ai"></a>

### ai

```
md-doc ai ping [PATH]
md-doc ai agent [PATH] [INSTRUCTION] [--read-only]
md-doc ai draft SOURCE… -o FILE.md [--as report|letter|deck|form|template] [-i TEXT]
md-doc ai review DOCUMENT [-o FILE.md] [--focus TEXT]
md-doc ai fix [PATH] [-i TEXT]
md-doc ai ask PATH QUESTION
md-doc ai cache list [PATH]
md-doc ai cache clear [PATH] [--yes]
```

The [LLM integration](#llm) commands, added by the `llm` plugin (install it with `md-doc plugins install llm`). All
but `cache` need `llm: true` and fail with a hint otherwise. Every request carries the
[brief](#llm-brief) that applies at `PATH`.

| Command | What it does |
|---|---|
| `ai ping` | Prints the resolved provider, model, endpoint and whether the key variable is set, then sends one short request. |
| `ai agent` | Runs the authoring agent on `PATH` with `INSTRUCTION`; with no instruction it starts an interactive session (`exit` to leave). `--read-only` offers no tools that change files. |
| `ai draft` | Turns `SOURCE` files (notes, `.docx`, `.pdf`, `.pptx`, …) into a new document at `-o, --output` (required), shaped by `--as` (default `report`); `-i, --instructions` adds guidance. Sources outside the project are read by md-doc and passed to the model. |
| `ai review` | Proofreads `DOCUMENT` and writes CriticMarkup suggestions into it, or into `-o, --output`. `--focus` names what to look at. |
| `ai fix` | Lints `PATH` (default: current folder), fixes the issues and lints again until clean. `-i, --instructions` adds guidance. |
| `ai ask` | Answers `QUESTION` about the documents or settings at `PATH`. Read-only. |
| `ai cache list` | Lists cached build-time generations for documents under `PATH`. |
| `ai cache clear` | Deletes them (they regenerate at the next build); `-y, --yes` skips the confirmation. |

Options shared by the commands that talk to the model:

| Option | Description |
|---|---|
| `--provider [openai\|anthropic\|claude-code\|codex]` | Provider for this run, overriding `llm_provider`. |
| `-m, --model NAME` | Model for this run, overriding `llm_model`. |
| `--base-url URL` | Endpoint for this run, overriding `llm_base_url`. |
| `-y, --yes` | (`agent`, `draft`, `review`, `fix`) Write changes without asking. |
| `--dry-run` | (`agent`, `draft`, `review`, `fix`) Show the proposed changes; write nothing. |

<a id="commands-new"></a>

### new

```
md-doc new folder NAME [--in DIRECTORY]
md-doc new doc NAME [--in DIRECTORY]
```

- `new folder` creates `NAME` (nested paths allowed) with an empty `_meta.yml` and prints the
  keys it inherits. It refuses to overwrite an existing folder.
- `new doc` creates `NAME.md` with starter frontmatter. It prompts for the output format
  (`pdf`, `docx` or `dotx`) and whether to include a cover page. Answers can be piped:
  `printf 'pdf\nn\n' | md-doc new doc proposal --in clients/acme/`.

<a id="commands-theme"></a>

### theme

```
md-doc theme init [DIRECTORY] [--force]
md-doc theme override [DIRECTORY] [--force]
```

- `init` writes a complete `_pdf-theme.css` (and a starter `_meta.yml` if there is none). It
  prompts, in order, for: organisation name, primary, accent, body-text and muted colours, body
  font, monospace font, page size (A4 or Letter), and whether covers are on by default. An empty
  answer accepts the default; answers can be piped on stdin.
- `override` writes a minimal `_pdf-theme.css` in a sub-folder that `@import`s the nearest parent
  theme and overrides only colours.
- Both refuse to overwrite without `--force`. See the [theming guide](#themes).

<a id="commands-export"></a>

### export

```
md-doc export [SOURCE] [options]
```

Scans `SOURCE` for Markdown files with `export: true`, builds them and collects the outputs. See
the [export guide](#exporting) for the frontmatter keys and destination rules.

| Option | Description |
|--------|-------------|
| `-w, --workspace NAME` | Export a named remote workspace. Overrides `SOURCE`. |
| `-o, --output DIRECTORY` | Destination. Default: the `export_folder` config key, else `SOURCE/Exports/`. |
| `-f, --format [pdf\|docx\|dotx\|pptx\|all]` | Force the format. Default: each note's `export_format`, else `pdf`. |
| `-t, --tag TEXT` | Only export notes with this tag. Repeatable. |
| `--no-symlinks` | Copy the notes into the staging area instead of symlinking them (use when the source is on a filesystem that does not support symlinks). |
| `--dry-run` | Show what would be exported. |
| `-v, --verbose` | Full tracebacks on errors. |

<a id="commands-extract"></a>

### extract

```
md-doc extract FILE_PATH [--dest DESTINATION] [--force]
```

Converts a Word, PowerPoint, Excel, HTML or PDF file to Markdown, written to `DESTINATION` (default `templates/`) with the
source name and a `.md` extension. `--force` overwrites without prompting. See the
[extraction guide](#extracting).

<a id="commands-refactor"></a>

### refactor

```
md-doc refactor [DIRECTORY] [options]
```

Finds text repeated across the documents under `DIRECTORY` (a company profile, an "about us"
blurb, legal wording) and moves it into shared templates. Without `--apply` it only reports.

**What counts as a match.** Documents are compared as normalised Markdown, so copies that are
written differently but render the same still match: `-`, `*` and `+` bullets, list numbers,
`**` and `__`, curly and straight quotes, and soft line wraps inside a paragraph. A match can be:

- a run of whole blocks (paragraphs, headings, lists, tables, fenced code), the longest shared run
  first;
- a run that is shared apart from one paragraph inserted in some copies. It is applied as two
  fragments, the parts before and after the inserted paragraph, which stays where it is;
- part of a block: consecutive list items, table rows (under any header), or sentences at the
  start or end of a paragraph (a copy with one extra sentence still shares the rest);
- a near-duplicate: copies that differ in a few words, such as a client name or an amount. Each
  match has a score (1 is identical once normalised).

Files starting with `_` and `templates/` folders are skipped as sources, but their fragments are
compared with the documents: text that duplicates an existing template (even in a single document)
is reported as matching it, and `--apply` replaces it with an include of that template without
creating a new file.

With `--apply`, each match is saved as a fragment in a `templates/` folder in the documents'
closest shared parent folder (named after its first heading) and every copy is replaced by
`{% include "name.md" %}`. Sentence fragments have no trailing newline and are included inline.
A near-duplicate becomes one fragment with a `{{ variable }}` for each span where the copies
differ. When every copy's value is exactly what an existing config key holds for that document
(say `client_name` from each client's `_meta.yml`), the fragment reads that key. Otherwise the
value is passed where the include is used:

```markdown
{% with days = "30" %}{% include "payment.md" %}{% endwith %}
```

Copies only count as near-duplicates when they differ in a few short spans (a name, a date, an
amount), never a whole sentence or a list marker.

**Scope.** `DIRECTORY` is compared with every document in the project (or `--within`), so text
it shares with a sibling folder is found too; a match is reported when at least one copy is under
`DIRECTORY`, and its template goes to the `templates/` folder of the closest folder all the copies
share.

**Reviewing and applying.** Matches are listed largest first (characters times copies), each with
an id in brackets, its score, where each copy is (file and lines), the values each copy passes,
and why it cannot be applied if it cannot. `--preview` adds the template that would be written and
a diff of every file that would change, and for near-duplicates how each copy differs from the
first. `--match ID` limits the report, the preview and `--apply` to chosen matches, and `--name
ID=NAME` names the template (the suggestion comes from its first heading).

**Undo and inline.** `--apply` records the change in your per-user state database (the same one
the editor uses, never the workspace) and prints `md-doc refactor --undo <id>`. Undo puts every
file back and deletes the templates it created; it refuses if any of those files changed since,
unless you add `--force`. `--inline FILE` replaces an include in one document with the template's
text, so that document can diverge on purpose; values passed with `{% with %}` are written in,
variables read from config stay `{{ variables }}`, and the output must not change. It can be
undone the same way. Recorded refactors are kept for 30 days.

`md-doc lint` points at copies the scan would find one by one: a paragraph that repeats or is at
least 90% similar to a paragraph of a template the document can already include is reported as a
warning, for example `line 12: this paragraph is 93% similar to templates/about.md`.

**Frontmatter.** A frontmatter key with the same value in every document under a folder is
suggested for that folder's `_meta.yml` (the highest folder where it holds). When at least 75% of
the documents agree and the others set their own value, it moves *with overrides*: those documents
keep their key, which still wins over `_meta.yml`. A key that any document lacks is never
suggested, and `export_path`, `export_filename` and `export_format` stay in frontmatter because
`md-doc export` reads them there. Applying it also checks that the resolved config of every
document under the folder is unchanged.
Every affected document is rendered to HTML before and after; if any output differs, all files
are restored. A match whose copies would render differently (curly against straight quotes,
different heading levels or list numbering) is reported with the reason but never applied.
See [`{% include %}`](#authoring--include----template-fragments).
The web editor has the same tool in its **Shared content** panel. There you can also pick a higher `templates/` folder for the template, and hide matches you don't want to be shown again.

```
md-doc refactor workspace/acme/                       # report
md-doc refactor workspace/acme/ --preview --match 1a2b3c4d
md-doc refactor workspace/acme/ --apply --match 1a2b3c4d --name 1a2b3c4d=about-us
md-doc refactor --undo last
md-doc refactor --inline workspace/acme/proposal.md --fragment about-us.md
```

| Option | Description |
|--------|-------------|
| `-w, --workspace NAME` | Scan a named remote workspace. Overrides `DIRECTORY`. |
| `--within DIRECTORY` | Compare with every document under this folder. Default: the project root (with `-w`, the workspace). |
| `--min-docs N` | Only report text found in at least `N` documents. Default: 2. |
| `--min-chars N` | Ignore shared text shorter than `N` characters. Default: 80. |
| `--similarity S` | Lowest score (0.5 to 1) for near-duplicates. Default: 0.9; `1` matches identical text only. |
| `--heading-levels` | Match headings of any level. Such matches are reported but never applied, since the output differs. |
| `--no-frontmatter` | Don't suggest frontmatter keys for a folder's `_meta.yml`. |
| `--templates-dir DIRECTORY` | Write fragments here instead of a `templates/` folder beside the documents. |
| `--match ID` | Only this match (the id in brackets); repeat for several. |
| `--name ID=NAME` | Name the new template of match `ID` (a second part gets `NAME-2`). |
| `--preview` | Show each template that would be written and a diff of every file that would change. |
| `--apply` | Write the templates and replace the repeated text. |
| `--undo ID` | Undo an applied refactor: the id `--apply` printed, or `last`. |
| `--force` | With `--undo`, also restore files that changed since the refactor. |
| `--inline FILE` | Replace an include in `FILE` with the template's text (the reverse refactor). |
| `--fragment NAME` | With `--inline`, the template to inline when `FILE` includes several. |

<a id="commands-sync"></a>

### sync

```
md-doc sync [ROOT] [-b, --backend azure|s3|local] [--dry-run] [-w, --workspace NAME]
```

Uploads built `.pdf`, `.docx`, `.dotx`, `.pptx` (and, with `include_md_in_share: true`, `.md`) files,
preserving the folder structure under `ROOT`. The backend comes from `-b` or the `sync_target`
config key; its settings come from `sync_config`. Uploads are retried; failures are reported at
the end.

`${NAME}` references anywhere in `sync_config` are replaced from the environment, so secrets stay
out of `_meta.yml`. An unset variable is an error (a `--dry-run` leaves it unexpanded).

| Backend | `sync_config` keys | Notes |
|---------|--------------------|-------|
| `azure` | `share_name` (required), `connection_string`, `directory` | Needs the `azure` extra (`md-doc plugins install azure`, or see [Installation](../README.md#installation)). `connection_string` falls back to the `AZURE_STORAGE_CONNECTION_STRING` environment variable. |
| `s3` | `bucket` (required), `prefix`, `region` | Needs the `s3` extra (`md-doc plugins install s3`, or see [Installation](../README.md#installation)). `region` falls back to `AWS_DEFAULT_REGION`; credentials come from boto3's normal chain (environment, profile, role). |
| `local` | `path` (required) | Copies atomically to a folder; the destination must differ from the source. |

```yaml
sync_target: azure
sync_config:
  connection_string: "${AZURE_CONN_STRING}"
  share_name: documents
  directory: acme/outgoing
```

<a id="commands-register"></a>

### register

```
md-doc register [ROOT] [-o FILE] [--md|--no-md] [-w NAME]
```

Scans built documents and their resolved config and writes `register.json` (default
`ROOT/register.json`), plus `register.md` unless `--no-md`, and `register.csv`. `README.md`,
`AGENTS.md`, `CLAUDE.md` and `GEMINI.md` are never listed.

<a id="commands-workspaces"></a>

### workspaces

```
md-doc workspaces
```

Lists the names in `workspace/remote-workspaces.yml` with their resolved path and whether it
exists (for example a share that is not mounted).

<a id="commands-setup"></a>

### setup

```
md-doc setup [--with NAMES] [--without NAMES] [--all] [--dry-run] [--yes] [--no-doctor]
```

Shows a checklist of every plugin and optional feature the checkout offers (the list
[`md-doc plugins list`](#commands-plugins) prints), marks what is installed, and asks which to
have. Type numbers to switch items on or off (`3 5`), `a` for all, `n` for none, Enter to
apply or `q` to quit. It prints the `uv sync` it will run and asks before running it, then
runs [`md-doc doctor`](#commands-doctor) in a fresh process and exits with doctor's status.
Re-run it to add or remove items. `init.sh` / `init.bat` end with it.

| Option | Description |
|--------|-------------|
| `--with NAMES` | Install these (comma-separated, repeatable) without the checklist, e.g. `--with mermaid,charts`. |
| `--without NAMES` | Remove these without the checklist. |
| `--all` | Install everything offered. |
| `--dry-run` | Print the `uv sync` command only; change nothing and skip doctor. |
| `--yes`, `-y` | Do not ask before running `uv sync`. `--with`, `--without` and `--all` never ask. |
| `--no-doctor` | Do not run `md-doc doctor` at the end. |

When standard input is not a terminal and no option is given, `setup` only prints the list
and runs doctor. Outside a checkout (an installed wheel), it explains that plugins are
installed from a clone and still runs doctor.

<a id="commands-plugins"></a>

### plugins

```
md-doc plugins list [--json]
md-doc plugins status
md-doc plugins install NAME... [--dry-run]
md-doc plugins remove NAME... [--dry-run]
```

The engine behind `md-doc setup` and the browser editor's **Plugins** menu.

- **`md-doc plugins list`** prints every plugin (Mermaid, swatches, the LLM assistant, the
  charts engine) and optional feature (the browser editor, Excel import, S3 and Azure sync)
  with a one-line description, what it installs (size, system libraries) and whether it is
  installed, partly installed or a default. `--json` prints the same for tools, plus each
  plugin's status in the registry (`loaded`, `failed`, `disabled` or `absent`) and
  installed plugins that are not part of the checkout.
- **`md-doc plugins status`** says where installs go (the checkout, the Python environment,
  the `uv` found) and whether installing works here, then prints the Plugins list from
  [`md-doc doctor`](#commands-doctor).
- **`md-doc plugins install NAME...`** and **`md-doc plugins remove NAME...`** run one
  `uv sync` in the checkout. `--dry-run` prints it without running it.

Nothing keeps a record of your choice: `md-doc plugins` reads what is installed from the
Python environment and runs `uv sync --no-default-groups` with every dependency group and
extra the environment already has in full, plus (or minus) the ones the named items need.
An install adds `--inexact`, so it never uninstalls anything. A removal is an exact sync:
it also removes packages you installed by hand outside `uv sync`. The sync targets the
environment md-doc is running in (it sets `UV_PROJECT_ENVIRONMENT`). A later plain
`uv sync` goes back to the defaults (the editor and the default plugins), so run
`md-doc setup` again after one, or pass the groups yourself.

What is offered comes from the checkout, never a list in md-doc: each plugin under
`plugins/` describes itself in its own `pyproject.toml` (see
[Writing a plugin](#plugins-writing-a-plugin)), and the other features are
`[tool.md-doc.setup.<name>]` tables in the root `pyproject.toml`.

Installing needs a repository checkout (md-doc installed from it with `uv sync`), `uv`
(`$UV` or on `PATH`) and a virtual environment; otherwise `install`, `remove` and `setup`
say which is missing. Plugins are not published, so the released wheel cannot install
them. A running browser editor uses a change in its next preview; restart it to load a new
plugin's editor panels.

<a id="commands-doctor"></a>

### doctor

```
md-doc doctor
```

Verifies the Python version, core dependencies and WeasyPrint's system libraries (with a tiny
in-memory render), and reports which optional extras (S3, Azure, Mermaid-in-Word) are installed.
It also shows where the browser editor's state database lives and how big it is, and the preview
cache folder (see [editor-state](#commands-editor-state)).
A **Plugins** list shows each loaded [plugin](#plugins) with its fences and config keys, any
plugin that failed to load (and why), plugins switched off with `MD_DOC_PLUGINS_DISABLE`, and
first-party plugins that are not installed with the command that installs them. Each entry
also names the plugin's commands, build options, Jinja functions, directives and editor
extension, and a plugin can add its own lines and sections (see
[doctor checks](#plugins-doctor-checks)); the [llm plugin](#llm-setup), for example, adds an
**LLM** section (off, or the provider, endpoint and whether its key variable or CLI is present)
without making a request. Plugin problems never fail `doctor`. Exits non-zero if
a required check fails, so it can gate CI.

<a id="commands-editor-state"></a>

### editor-state

```
md-doc editor-state info
md-doc editor-state prune [--trash-days N] [--no-vacuum]
md-doc editor-state history FILE [--revision HASH]
md-doc editor-state migrate [ROOT] [--delete-old] [--yes]
```

The browser editor keeps its convenience data in **one SQLite database per user**, never in a
workspace: the revision history of every saved file, the trash, the shared-content matches you
hid, and UI preferences (layout, preview delay, recent choices). Workspace folders hold only
content, so nothing hidden ends up next to your documents or in Git.

- **Where:** `editor-state.sqlite3` in the user data folder
  (`platformdirs.user_data_dir("md-doc")`, for example `~/.local/share/md-doc/` on Linux,
  `~/Library/Application Support/md-doc/` on macOS, `%LOCALAPPDATA%\md-doc\` on Windows).
  Preview scratch PDFs go to the user cache folder (`platformdirs.user_cache_dir("md-doc")`).
  `md-doc doctor` prints both. `MD_DOC_DATA_DIR` and `MD_DOC_CACHE_DIR` override them.
- **What losing it costs:** only convenience (history, trash, hidden matches, layout). Your
  documents are never stored only in the database. Deleting the file is a safe way to start
  over; the editor creates a new one.
- **Retention:** every revision is kept for 7 days, then the newest per day up to 30 days,
  then the newest per week. A file's newest revision is always kept. Identical content is stored
  once, compressed. Trash items are purged after 30 days. The editor applies this once a day.
- **Several writers:** the database runs in WAL mode with a busy timeout, so the editor, its
  preview workers and these commands can use it at the same time.

`info` shows the location, size and what each workspace holds. `prune` applies the retention
rules now, empties trash older than `--trash-days` (default 30) and compacts the file with
`VACUUM` (skip that with `--no-vacuum`). `history` lists the saved revisions of `FILE`, or prints
one with `--revision` (a hash or a unique prefix), for recovery without the editor:
`md-doc editor-state history doc.md --revision 3fa2 > recovered.md`.

`migrate` imports the state older editors wrote into workspaces (`.editor-history/` folders,
`.editor-trash/` and `.editor-ignored-matches.json`) for the project containing `ROOT`. The
editor does the same automatically the first time it opens a workspace, and then deletes the
old files too (the first-run clean-up pass). Each copy is read back and compared before it
counts as verified, and only verified copies that have not changed since the import are
removed; anything else stays and is offered again as a one-click prompt. The command line never
deletes unless you pass `--delete-old` and confirm (`--yes` skips the question). For one more
release the editor and build still skip those old names and read them as a fallback.

<a id="commands-remote-workspaces-file"></a>

### Remote workspaces file

`workspace/remote-workspaces.yml` (at the repo root) gives names to document folders that live
elsewhere, such as a mounted share, so any command can use `-w NAME` instead of a path. Each
entry is either a path or a mapping:

```yaml
acme: /mnt/NAS/Documents/Acme
blueshift:
  path: ~/Documents/Blueshift
  description: Blueshift Labs client documents
```

`~` is expanded. A name that is not defined, or a path that does not exist, is a usage error that
lists the defined names. With `-w`, a positional `ROOT` is read as a path *relative to the
workspace*: `md-doc build -w acme products/nova`.

<a id="commands-environment-variables"></a>

### Environment variables

| Variable | Used by | Effect |
|----------|---------|--------|
| `MD_DOC_NO_COLOR` | all commands | Any non-empty value disables coloured output. |
| `MD_DOC_DATA_DIR` | browser editor, `doctor`, `editor-state` | Folder for the editor state database instead of the user data folder. |
| `MD_DOC_CACHE_DIR` | browser editor, `doctor` | Folder for preview scratch files instead of the user cache folder. |
| `MD_DOC_HOOKS_CONFIG` | `build` | Path of the user settings file that lists [trusted workspaces](#commands-build-hooks) for command hooks (default `~/.config/md-doc/hooks.yml`). |
| `UV` | `setup`, `plugins` | The `uv` executable to run (`uv run` sets it); otherwise `uv` on `PATH`. |
| `MD_DOC_PLUGINS_DISABLE` | all commands | Comma-separated [plugin](#plugins) names to skip, built-in ones included (`charts,mermaid,swatches`). Their fences stay code blocks. |
| `AZURE_STORAGE_CONNECTION_STRING` | `sync` (azure) | Connection string when `sync_config.connection_string` is not set. |
| `AWS_DEFAULT_REGION` | `sync` (s3) | Region when `sync_config.region` is not set. |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_PROFILE`, … | `sync` (s3) | Standard boto3 credentials. |
| anything you name | `sync_config` | Referenced as `"${NAME}"`. |
| `MD_DOC_LLM_CONFIG` | [llm plugin](#llm-setup) | Path of the user LLM settings file (default `~/.config/md-doc/llm.yml`). |
| `MD_DOC_LLM`, `MD_DOC_LLM_PROVIDER`, `MD_DOC_LLM_MODEL`, `MD_DOC_LLM_BASE_URL`, `MD_DOC_LLM_API_KEY_ENV`, `MD_DOC_LLM_TEMPERATURE`, `MD_DOC_LLM_MAX_TOKENS`, `MD_DOC_LLM_TIMEOUT`, `MD_DOC_LLM_CACHE`, `MD_DOC_LLM_AGENT_MAX_STEPS` | [llm plugin](#llm-setup) | Same as the `llm*` keys; win over every config file. |
| `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` (or the name in `llm_api_key_env`) | [llm plugin](#llm-setup) | The API key, sent only to the configured endpoint. |
| `MD_DOC_HANDBOOK` | [llm plugin](#llm-commands) | Another copy of `docs/handbook.md` for the agent to read (default: the checkout the plugin is installed from). |

<a id="commands-exit-codes"></a>

### Exit codes

`0` on success. Non-zero when `lint` finds errors, `doctor` finds a failed required check, a
build or sync fails, or a command is misused.


<a id="exporting"></a>

## Exporting

`md-doc export` turns a folder of notes, such as an Obsidian vault, into published documents
without building everything. Only notes that opt in with `export: true` are built.

```bash
md-doc export /path/to/vault                 # scan, build, collect into vault/Exports/
md-doc export -w acme                        # a named remote workspace
md-doc export /path/to/vault --tag cheatsheet --format pdf
md-doc export /path/to/vault -o /mnt/NAS/Exports
md-doc export . --dry-run                    # show what would be exported
```

<a id="exporting-marking-a-note-for-export"></a>

### Marking a note for export

Put these keys in a note's frontmatter, or in any `_meta.yml` above it (a parent folder's
`export: true` is inherited by every note below):

```yaml
---
export: true                  # required: opts this note in
export_format: pdf            # pdf, docx, dotx or pptx (default: pdf)
export_path: Cheat Sheets     # sub-folder inside the destination (default: mirrors the source tree)
export_filename: Git Cheats   # output name; the extension is added for you
draft: true                   # skip this note even though export is true
tags: [cheatsheet, cli]       # used by --tag
---
```

Notes inside folders whose name starts with `.` are ignored. A note whose `export_path` would
land outside the destination is skipped with a warning.

<a id="exporting-what-happens"></a>

### What happens

1. The command finds every note with `export: true` and not `draft: true`. With `--tag`
   (repeatable) it keeps only notes that carry at least one of the tags.
2. The notes are staged into an internal workspace, by default as symlinks to the originals
   (`--no-symlinks` copies them), so your vault is never modified. Symlinks that resolve outside
   the source tree are refused.
3. The staged notes are built like any other documents, with the normal config cascade and
   themes. `--format` overrides each note's `export_format`.
4. The outputs are copied to the destination, honouring `export_path` and `export_filename`.

<a id="exporting-where-the-files-go"></a>

### Where the files go

In order of precedence:

1. `-o, --output DIRECTORY`
2. `export_folder` in the nearest `_meta.yml` at or above the source (a relative path is
   resolved against the source folder; `~` is expanded)
3. `SOURCE/Exports/`

```yaml
# vault/_meta.yml
export_folder: /mnt/NAS/Published
```

<a id="exporting-tips"></a>

### Tips

- Run with `--dry-run` first to confirm which notes match.
- Put brand defaults (`author`, `outputs`, theme) in the vault's `_meta.yml` so exported notes
  look consistent without per-note frontmatter.
- Combine with `md-doc sync` if outputs should also be uploaded.

See the [CLI reference](#commands) for every option and the
[config reference](#configuration) for the export keys.


<a id="extracting"></a>

## Extracting

The `md-doc extract` command converts Word, PowerPoint, Excel, HTML and PDF files to Markdown snippets, perfect for:
- Extracting reusable content from external documents
- Converting proposals into template fragments
- Breaking down multi-page contracts into manageable sections
- Building a library of common text blocks

---

<a id="extracting-basic-usage"></a>

### Basic Usage

```bash
md-doc extract <FILE> [OPTIONS]
```

Word tracked changes and comments in a `.docx` come out as [review markup](#markdown-review-markup)
(`{++added++}`, `{--deleted--}`, `{~~old~>new~~}`, `{==text==}{>>comment<<}`), so a reviewed
document keeps its edits.

<a id="extracting-merge-fields"></a>

#### Merge fields come back as `[[fields]]`

Extracting a `.docx` or `.dotx` reverses what the `.dotx` builder does: Word merge fields
(`MERGEFIELD`), text form fields (`FORMTEXT`, named in the field's properties) and plain-text
content controls (named by their tag, else their title) come out as `[[field_name]]`, ready
to rebuild as a fillable `.dotx`. Names with spaces become underscores (`First Name` →
`First_Name`). A form field with no name, and checkbox, dropdown and date controls, stay as
the text Word shows. `md-doc extract` lists the fields it found, and the editor can add them to
`_merge_fields.yml` (see [Importing in the web editor](#extracting-importing-in-the-web-editor)).

<a id="extracting-minimal-example"></a>

#### Minimal example

```bash
md-doc extract my-proposal.docx
```

Output: `templates/my-proposal.md` (default destination)

<a id="extracting-custom-destination"></a>

#### Custom destination

```bash
md-doc extract integration-guide.pdf --dest snippets/
```

Output: `snippets/integration-guide.md`

---

<a id="extracting-examples"></a>

### Examples

<a id="extracting-extract-a-docx-proposal-into-templates"></a>

#### Extract a DOCX proposal into templates

```bash
md-doc extract workspace/acme/proposals/vendor-proposal.docx --dest workspace/acme/templates/
```

Result: `workspace/acme/templates/vendor-proposal.md` is created with all the proposal content extracted and ready to include in other documents.

Use it in other documents with the include directive in your Markdown.

<a id="extracting-extract-pdf-form-into-snippets-folder"></a>

#### Extract PDF form into snippets folder

```bash
md-doc extract /downloads/intake-form.pdf --dest workspace/acme/snippets/
```

Result: `workspace/acme/snippets/intake-form.md` — reusable form content.

<a id="extracting-extract-contract-and-customize"></a>

#### Extract contract and customize

```bash
md-doc extract contract-template.docx --dest workspace/acme/legal/
# Edit workspace/acme/legal/contract-template.md as needed
# Include in DOTX merge templates with an include directive
```

---

<a id="extracting-workflow-build-a-reusable-template-library"></a>

### Workflow: Build a reusable template library

1. Collect source documents (PDFs, Word docs from clients, vendors, etc.)
2. Extract each one to a destination folder:
   ```bash
   md-doc extract client-proposal.docx --dest workspace/acme/clients/stormfront/snippets/
   md-doc extract legal-disclaimer.pdf --dest workspace/acme/templates/legal/
   ```
3. Edit the extracted Markdown as needed (clean up formatting, fix lists, etc.)
4. Use the include directive to compose larger documents. Create a Markdown file with include statements to reference:
   - `clients/stormfront/snippets/client-proposal.md`
   - `templates/legal/legal-disclaimer.md`
5. Build the final document:
   ```bash
   md-doc build workspace/acme/
   ```

---

<a id="extracting-supported-formats"></a>

### Supported Formats

| Format | Supported | Notes |
|---|---|---|
| **PDF** | ✅ Yes | Text extraction; images and complex layouts convert to text descriptions |
| **DOCX / DOTX** | ✅ Yes | Full content including tables, lists, formatting; merge fields, form fields, tracked changes and comments are kept |
| **PPTX** | ✅ Yes | One section per slide; the starter frontmatter sets `slide_split: h1` |
| **XLSX** | ✅ Yes | Sheets become tables. Needs the optional extra: `md-doc plugins install xlsx` |
| **HTML** | ✅ Yes | Headings, lists, tables and links |
| **Other** | ❌ No | Convert RTF, ODT and similar to one of the formats above first |

---

<a id="extracting-output-behavior"></a>

### Output Behavior

<a id="extracting-filename"></a>

#### Filename

Source file name is preserved with `.md` extension:

| Source | Destination | Output file |
|---|---|---|
| `proposal.docx` | `templates/` | `templates/proposal.md` |
| `form.pdf` | `snippets/` | `snippets/form.md` |
| `contract.docx` | `.` (current dir) | `contract.md` |

<a id="extracting-folder-creation"></a>

#### Folder creation

If the destination folder doesn't exist, it is created automatically:

```bash
md-doc extract report.pdf --dest workspace/acme/reports/
# Creates workspace/acme/reports/ if missing, then saves to workspace/acme/reports/report.md
```

---

<a id="extracting-tips"></a>

### Tips

- **Extract in bulk:** Run multiple extracts in a loop:
  ```bash
  for file in downloads/*.pdf; do
    md-doc extract "$file" --dest workspace/acme/snippets/
  done
  ```

- **Clean up extracted content:** Extraction converts PDFs and Word docs to Markdown, but you may need to:
  - Fix table formatting (WeasyPrint may render tables differently)
  - Remove extraneous whitespace
  - Add frontmatter metadata if intended for `_meta.yml` cascade
  - Adjust heading levels to match your hierarchy

- **Use in Jinja2 templates:** Extracted Markdown can include Jinja2 variables like `{{ product }}` or `{{ version }}` that resolve from your config cascade.

---

<a id="extracting-future-interactive-extraction-ui"></a>

<a id="extracting-importing-in-the-web-editor"></a>

### Importing in the web editor

Importing has no dialogs. Pick files and they are converted and saved straight away with the
same converter as `md-doc extract`; the first one opens in the editor and a toast reports what
happened, with an **Undo**. Start an import any of these ways:

- the upload button above the file tree,
- **right-click a folder** (or the workspace root) → **Import documents here**,
- **drag files onto a folder** in the tree,
- the command palette (`Ctrl K`) → **Import documents**.

To put the converted text into the document you are editing instead, use the command palette →
**Import into this document**, or drop the files onto the editor. It is inserted at the cursor
(`Ctrl Z` undoes it).

**Where it goes:** new documents land in the folder you last clicked in the file tree (it is
highlighted), or in the open document's folder if you opened a file more recently. The same
folder is used by the **+** button (a menu of report, fillable form, slide deck and blank
document; a name field then appears in the tree with `untitled.md`, or the next free name,
and **Enter** creates and opens it) and the folder right-click menu (**New document…**,
**New folder**).

**Name clashes:** a file name that is already taken gets the next free one (`client-letter-2.md`)
and the toast says so. Nothing is overwritten.

**Undo** moves everything the import wrote (documents, images, a newly created
`_merge_fields.yml`) to the editor's trash (right-click → **Show trash**, or command bar → **Trash**). Lines appended to an existing `_merge_fields.yml` stay.

What each import adds is set under **Settings → When importing documents**; all three are on by
default:

- **Starter frontmatter** (new documents): `title` and `output_filename` from the source file
  name, so rebuilding gives `Client Proposal.dotx` again rather than a slugged name;
  `imported_from` and `imported_on` record the source file name and the date (a browser
  never reveals the folder a file came from, so only the name is recorded); plus `outputs`
  for the kind of file (`[pdf, docx]`; `[dotx]` with `dotx_field_type: form` for a template or
  anything with merge fields; `[pptx]` with `slide_split: h1` for a deck). The new file name
  itself comes from the source name, lower-cased with hyphens.
- **Images** embedded in a Word file are saved into an `assets/` folder next to the document
  and linked with relative paths. A numeric suffix avoids overwriting existing images.
- **Merge fields** found in a Word file are added to `_merge_fields.yml` in the document's
  folder (created if missing). Fields already described there are left alone.

PDF conversion is approximate, especially for tables and multi-column layouts, so check the
result in the editor.

---

<a id="extracting-troubleshooting"></a>

### Troubleshooting

**"File not found"**
- Check that the file path is correct and the file exists
- Use absolute paths if relative paths don't work

**"Unsupported file type"**
- Supported: `.docx`, `.dotx`, `.pptx`, `.xlsx`, `.html`, `.htm` and `.pdf`
- Convert other formats (RTF, ODT, etc.) to one of these first

**Extracted Markdown looks wrong**
- Some formatting is lost in PDF→Markdown conversion (images, complex layout, embedded fonts)
- Edit the extracted Markdown as needed before using it in documents
- This is expected; the extract feature aims for usability, not pixel-perfect conversion

---

<a id="extracting-help"></a>

### Help

For issues or feature requests, see the main project README or file an issue on GitHub.


<a id="troubleshooting"></a>

## Troubleshooting

Start with the built-in preflight — it checks your Python version, the core
dependencies, WeasyPrint's system libraries, and the optional extras, and prints
an install hint for anything missing:

```bash
md-doc doctor
```

For more detail on any command, raise the log level (place the flag *before* the
subcommand):

```bash
md-doc --debug build workspace/acme/     # show config/theme warnings + timing
md-doc --quiet build workspace/          # errors only
```

<a id="troubleshooting-pdf-build-fails-with-a-libpango--libcairo--gobject-error"></a>

### PDF build fails with a `libpango` / `libcairo` / `gobject` error

WeasyPrint needs native libraries that aren't Python packages. `md-doc doctor`
reports this as a failed "render a test PDF" check.

- **Debian / Ubuntu**
  ```bash
  sudo apt-get install -y \
    libpango-1.0-0 libpangoft2-1.0-0 libpangocairo-1.0-0 \
    libgdk-pixbuf2.0-0 libcairo2 libffi-dev shared-mime-info
  ```
- **macOS (Homebrew)**
  ```bash
  brew install pango gdk-pixbuf libffi
  ```
- **Other platforms**: see the
  [WeasyPrint install guide](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html).

<a id="troubleshooting-a-fenced-block-shows-as-source-code-and-lint-says-it-needs-a-plugin"></a>

### A fenced block shows as source code and lint says it needs a plugin

`md-doc lint` reports ``line N: ```swatches block needs the swatches plugin (uv sync --group
swatches)`` when a document uses a fence whose [plugin](#plugins) is not installed (or is
switched off with `MD_DOC_PLUGINS_DISABLE`). The build does not fail: the block is printed as
a plain code block and the build log warns once. Run the command in the message, then
`md-doc doctor` to confirm the plugin is listed.

<a id="troubleshooting-mermaid-diagrams-show-as-source-code-in-word-docx--dotx"></a>

### Mermaid diagrams show as source code in Word (.docx / .dotx)

Rasterizing diagrams for Word needs the optional `cairosvg` dependency (which in
turn needs `libcairo2`):

```bash
md-doc plugins install mermaid   # the plugin and cairosvg; + libcairo2 on Linux
```

Without it, diagrams still work in PDF; in Word they fall back to a code block
rather than breaking the build. PDF diagrams never require `cairosvg`.

If diagrams show as source code in the PDF too, the `mermaid` plugin is not installed:
`md-doc lint` says so, and `md-doc plugins install mermaid` (or a plain `uv sync`) installs it. See
[A fenced block shows as source code](#troubleshooting-a-fenced-block-shows-as-source-code-and-lint-says-it-needs-a-plugin).

<a id="troubleshooting-chart-blocks-show-as-source-code"></a>

### Chart blocks show as source code

`chart`, `vega-lite` and `vega` blocks are drawn with the optional `vl-convert-python`
dependency:

```bash
md-doc plugins install charts   # the charts extra
```

The build log names the problem when a spec is invalid (for example a missing data file) and
leaves that one block as code.

<a id="troubleshooting-s3--azure-sync-says-the-backend-isnt-available"></a>

### S3 / Azure sync says the backend isn't available

Install the matching extra:

```bash
md-doc plugins install s3      # boto3 (the s3 extra)
md-doc plugins install azure   # azure-storage-file-share (the azure extra)
```

Credentials come from the standard chains (env vars, `~/.aws/credentials`,
`AZURE_STORAGE_CONNECTION_STRING`) or `sync_config` in `_meta.yml`. A sync now
retries each file and reports an uploaded/failed summary; run with `--debug` to
see retry attempts.

<a id="troubleshooting-my-_metayml-change-had-no-effect"></a>

### My `_meta.yml` change had no effect

- Run `md-doc lint` — it now flags likely typos of reserved keys (e.g.
  `cover_bard` → `cover_bar`) and wrong-typed values.
- Remember the cascade is **shallow-merged**: a nested key set deeper fully
  replaces the parent's value for that key.
- Note that config keys double as Jinja variables, so an unrecognised key is
  only warned about when it closely resembles a reserved one — arbitrary custom
  variables are intentionally allowed.

<a id="troubleshooting-a-build-didnt-regenerate-an-output"></a>

### A build didn't regenerate an output

Builds are incremental: an output newer than its source, config, theme, and
`templates/` fragments is skipped. Force a full rebuild with:

```bash
md-doc build workspace/ --force
```

Forced builds skip the preliminary freshness checks and record dependencies after
each output is built. For batches of independent documents, use `-j 4` to build
with four worker processes. Each worker needs memory for its document's layout;
choose a worker count that fits your machine. Use `--debug` before `build` to see
per-document timing for sequential builds.

The browser editor also supports incremental PDF preview for inline Markdown
edits, with early updates to the visible page. It keeps layout checkpoints in
isolated workers and uses a full-render fallback for global changes or unsupported
layouts. See the [editor preview guide](../md-doc-web-editor/README.md#editing-and-preview)
for its supported WeasyPrint version and preview limitations. CLI builds and
exports continue to produce complete documents.


<a id="python-api"></a>

## Python API

The CLI is a thin wrapper around a small set of functions you can call directly
when embedding the pipeline in another tool or service.

<a id="python-api-build-a-single-document"></a>

### Build a single document

```python
from pathlib import Path

from md_doc.config import load_config
from md_doc.renderer import render
from md_doc.builders.pdf import build as build_pdf
from md_doc.builders.docx import build as build_docx  # docx / dotx
from md_doc.builders.pptx import build as build_pptx  # slide deck

doc = Path("workspace/acme/proposal.md")

config = load_config(doc)              # merged _meta.yml cascade + frontmatter
rendered_md = render(doc)             # Jinja2 (sandboxed) → Markdown string

build_pdf(rendered_md, config, Path("out/proposal.pdf"), doc_path=doc)
build_docx(rendered_md, config, Path("out/proposal.docx"), doc_path=doc)
# For a Word template, pass output_format="dotx":
build_docx(rendered_md, config, Path("out/proposal.dotx"), doc_path=doc,
           output_format="dotx")

# Slide deck (see the Slides section for the deck-first authoring schema):
deck = Path("workspace/acme/decks/review.md")
build_pptx(render(deck), load_config(deck), Path("out/review.pptx"), doc_path=deck)
```

`doc_path` lets the builders resolve the theme / asset / template cascade
relative to the document; pass `repo_root=` to pin the cascade root explicitly.

<a id="python-api-validate-config"></a>

### Validate config

```python
from md_doc.config_schema import validate_config

for severity, message in validate_config({"cover_page": "yes"}):
    print(severity, message)          # error 'cover_page' must be true or false, got str
```

<a id="python-api-sync-built-outputs"></a>

### Sync built outputs

```python
from pathlib import Path
from md_doc.sync import run as sync_run, SyncError

try:
    summary = sync_run(Path("workspace/acme/"), backend="local")
    print(summary["uploaded"], summary["failed"])
except SyncError as exc:
    ...  # at least one file failed after retries
```

<a id="python-api-render-a-mermaid-diagram-to-svg"></a>

### Render a Mermaid diagram to SVG

The renderer is the `mermaid` plugin's `md_doc_mermaid.render` module (installed by `uv sync`):

```python
from md_doc_mermaid.render import render_to_svg, render_to_svgs

svg = render_to_svg("flowchart LR\n  A --> B")

# Page-sized parts of a diagram too tall for one page (one SVG when it fits).
# page_px and column_px are the text area's height and width in CSS pixels.
parts = render_to_svgs(source, {"page_px": "945", "column_px": "640"})
```

`from md_doc.mermaid import ...` still works for one minor release and emits a
`DeprecationWarning`. The theme and text-measurement names (`diagram_theme`,
`extract_theme_from_css`, `register_fonts`, ...) resolve from core even without the plugin;
use `md_doc.api` for them. The renderer names raise `ImportError` naming
`uv sync --group mermaid` when the plugin is not installed.

<a id="python-api-the-plugin-api"></a>

### The plugin API

`md_doc.api` is the stable, versioned surface for plugins and other tools that build on
md-doc: rendering to HTML, theme and diagram colours, text measurement, asset resolution,
config access and lint. It is described with the plugin hooks in
[Writing a plugin](#plugins-writing-a-plugin). The other modules shown above work, but they
are internal and may change in any release; prefer `md_doc.api` in new code.

<a id="python-api-logging"></a>

### Logging

The package logs under the `md_doc` namespace. Configure it as you would any
logger; the CLI's `--debug` / `--quiet` flags simply set this logger's level.

```python
import logging
logging.getLogger("md_doc").setLevel(logging.DEBUG)
```

<a id="plugins"></a>

## Plugins

md-doc is a lean core (the `md-doc` command and the PDF and Word pipeline) plus optional
**plugins** under `plugins/` in the repository. A plugin can draw a fenced code block (for
example ```` ```mermaid ````), add config keys to `_meta.yml` and frontmatter, and add
`md-doc lint` checks. It can also add `md-doc` commands, `build` options, Jinja functions,
comment directives, `md-doc doctor` lines and browser editor panels
([extension points](#plugins-extension-points)). Plugins depend on the core; the core never
depends on a plugin.

<a id="plugins-installing-plugins"></a>

### Installing plugins

Python plugins are workspace members of the repository, installed from a checkout with `uv`.
They are not published, so a plugin is never an *extra* of the core package.

The easy way is [`md-doc setup`](#commands-setup) (a checklist),
[`md-doc plugins install NAME`](#commands-plugins) or the browser editor's **Plugins** menu:
all three run the right `uv sync` for you and keep what you already have. By hand:

```bash
uv sync                                    # core, the editor and the default plugins
uv sync --group llm                        # also the opt-in llm plugin
uv sync --group mermaid                    # add one plugin to a custom install
uv sync --no-default-groups --group dev    # core only (no plugins, no editor)
```

`md-doc doctor` lists the plugins it found. To switch plugins off for one run, built-in ones
included, set `MD_DOC_PLUGINS_DISABLE=mermaid,swatches`.

| Plugin | Fences | Install | Notes |
|--------|--------|---------|-------|
| `mermaid` | `mermaid` | default; `md-doc plugins install mermaid` | [Mermaid diagrams](#markdown-diagrams-mermaid), BPMN included. `plugins/mermaid`; in the default `uv sync`, so nothing changes for existing installs. Word and PowerPoint pictures also need cairosvg (the `mermaid` extra), which `md-doc plugins install mermaid` adds. |
| `charts` | `chart`, `vega-lite`, `vega` | built in; engine: `md-doc plugins install charts` | [Charts](#markdown-charts-vega). Still part of the core package. |
| `swatches` | `swatches` | default; `md-doc plugins install swatches` | [The example plugin](#plugins-the-swatches-example-plugin). |
| `llm` | — | `md-doc plugins install llm` (opt-in) | [LLM integration](#llm): `md-doc ai`, `<!-- ai: … -->` generation, the `brief` key and the editor's AI assistant. Off until `llm: true`. `plugins/llm`; adds no dependency. Not in the default `uv sync`. |

**The released wheel is core only.** The wheel attached to a GitHub release names no plugin
distribution, so `pip install` of it works anywhere, but it has only the built-in plugins
(charts): Mermaid diagrams stay code blocks. Plugins that live under `plugins/`, Mermaid
included, need a repository checkout and `uv sync` until plugins are published.

**When a plugin is missing**, a fence that needs it is printed as a plain code block, the
build log warns once per fence language, and `md-doc lint` reports each such fence with the
plugin to install, for example
``line 12: ```swatches block needs the swatches plugin (uv sync --group swatches)``.
A plugin that fails to load, or was written for another plugin API version, is skipped with
a warning; the build carries on.

Installing a plugin means trusting it: plugins run with your permissions, like any Python
package.

<a id="plugins-the-swatches-example-plugin"></a>

### The swatches example plugin

`plugins/swatches` is a small, complete plugin: copy it to start your own. A ```` ```swatches ````
block draws a strip of colour swatches in PDF, Word and PowerPoint. Each line is
`[colour] label`; a line with no colour takes the document's next series colour, and the
words `primary`, `accent` and `ink` name the theme's own colours:

````markdown
```swatches
primary
accent
#e67e22 Warning orange
rgb(46, 134, 193) Link blue
A series colour
```
````

| Key | Merge | Effect |
|-----|-------|--------|
| `swatch_size` | replace | Side of each swatch in px, 16–96 (default 40). |
| `swatch_brand` | append | Lines shown first in every block. A workspace `_meta.yml` lists the brand colours and a client folder adds its own; each level appends to the one above. |

`md-doc lint` warns about an empty block and about a colour it cannot read (`#zz`).

<a id="plugins-writing-a-plugin"></a>

### Writing a plugin

A plugin is a Python distribution that publishes an `md_doc.api.Plugin` under the
`md_doc.plugins` entry-point group, and imports nothing from `md_doc` except `md_doc.api`:

```toml
# plugins/myplugin/pyproject.toml
[project]
name = "md-doc-myplugin"
dependencies = ["md-doc-pipeline"]

[project.entry-points."md_doc.plugins"]
myplugin = "md_doc_myplugin:plugin"

# What md-doc setup, md-doc plugins and the editor's Plugins menu show (optional).
[tool.md-doc.setup]
installs = "Pure Python, no download"   # what it adds: packages, size, system libraries
extras = []                              # root extras to install with it, e.g. ["mermaid"]

[tool.uv.sources]
md-doc-pipeline = { workspace = true }
```

```python
# plugins/myplugin/md_doc_myplugin/__init__.py
from md_doc.api import API_VERSION, ConfigKey, Figure, LintMessage, Plugin, iter_fences


def render(source, ctx):           # one fence -> figures, or None to keep the code block
    from .draw import to_svg       # import heavy code here, not at module level
    return [Figure(svg=to_svg(source, ctx.theme, ctx.config))]


def check(ctx):                    # one document -> findings
    for language, source, line in iter_fences(ctx.body, ctx.body_start_line):
        if language == "myfence" and not source.strip():
            yield LintMessage("warning", "myfence block is empty", line)


plugin = Plugin(
    name="myplugin",
    api=API_VERSION,
    fences={"myfence": render},
    config_keys=(ConfigKey("myplugin_size", type="int", range=(1, 10)),),
    lint=(check,),
)
```

Then list it in the root `pyproject.toml` (`[tool.uv.workspace] members`, a dependency group
named after it, added to the `plugins` group unless it should be opt-in, and a `[tool.uv.sources]` entry), add it to the
import-linter contracts and the CI plugin matrix, and run `uv sync`. `md-doc setup` and
`md-doc plugins list` then offer it, with `project.description` (minus a leading
`md-doc plugin:`) as its one-line description. Discovery is lazy: the
module that defines `plugin` is imported the first time md-doc looks up a fence, config key or
lint rule, so keep it light.

**Hooks (phase 1).**

- **Fences** (`Plugin.fences`): `{language: render}`. `render(source, ctx)` gets the block's
  text and a `RenderContext` (`fmt`, `theme`, `config`, `doc_path`, `repo_root`, `base_dir`,
  `resolve_asset(name)`) and returns a list of `Figure`s (`svg`, `png` as
  `(bytes, width_px, height_px)`, or PDF-only `html`), or `None` to leave the code block.
  Give each figure its text alternative: `alt` (short, e.g. "Pie chart: Sales, 4 slices") and
  optionally `long_desc`. The core writes them into the SVG's `<title>`/`<desc>`, the tagged
  PDF and the Word/PowerPoint alt text; an author's `<!-- alt: … -->` comment wins, and a figure
  with neither gets "*Language* diagram" (see [Accessibility](#accessibility-text-alternatives)).
  The core places them: an SVG inline in the PDF at its natural width, a PNG picture in Word
  and PowerPoint (SVGs are rasterised for you). A later plugin that registers the same
  language replaces the earlier renderer.
- **Config keys** (`Plugin.config_keys`): `ConfigKey(name, type, merge, choices, range, doc)`.
  `type` is `any`, `bool`, `int`, `float`, `enum`, `str`, `list` or `map`; `md-doc lint`
  checks values against it. `merge` is `replace` (the deepest level wins, like every core key)
  or `append` (lists are joined, text is joined with a blank line, mappings are merged, root
  first; `null` at a level drops what came from above). A plugin cannot redefine a core key.
  Document every key in the [key index](#configuration-key-index).
- **Lint rules** (`Plugin.lint`): `rule(ctx)` gets a `LintContext` (`doc_path`, `repo_root`,
  `body`, `body_start_line`, `config`, `frontmatter`) and yields `LintMessage(severity,
  message, line)`.

**The API (`md_doc.api`, `API_VERSION = 1`).** A plugin declares the version it was written
for; any other version is refused at load time. Everything else in `md_doc` is private.

| Area | Names |
|------|-------|
| Plugin contract | `Plugin`, `Figure`, `RenderContext`, `ConfigKey`, `LintContext`, `LintMessage`, `FenceRenderer`, `LintRule`, `API_VERSION` |
| Extension points | `BuildOption`, `DocumentContext`, `JinjaFunction`, `Directive`, `DirectiveCall`, `DirectiveExpander`, `DirectiveError`, `find_directives`, `RenderMode`, `DoctorReport`, `DoctorHook`, `EditorExtension`, `EditorContext` |
| Rendering | `render_document(doc_path, mode=, options=, plugin_state=)` (Jinja and plugin directives), `render_html(markdown, config, doc_path=, repo_root=)` (the page the PDF builder prints), `build_document(doc_path, repo_root=, fmt=, options=)` (one document as `md-doc build --force` builds it; returns `{"errored", "events"}`), `extract_markdown(path)` (what `md-doc extract` makes of a `.docx`, `.pdf`, `.pptx`, …) |
| Theme and diagram colours | `resolve_theme_css`, `diagram_theme`, `extract_theme_from_css`, `theme_tokens`, `dark_surface`, `series_colours`, `css_color_to_hex`, `mix`, `luminance`, `lighten`, `DEFAULT_THEME`, `CATEGORICAL`, `CATEGORICAL_DARK`, `EDGE_COLOUR`, `OTHER_COLOUR`, `CRITICAL_COLOUR` |
| Text measurement | `text_width(text, size, weight, font=)`, `register_fonts`, `font_generation`, `svg_natural_width`, `FONT_SIZE`, `FONT_SIZE_SMALL`, `FONT_SIZE_TITLE` |
| Assets | `resolve_asset(name, doc_path, repo_root)`, `svg_to_png(svg)` |
| Config | `load_config`, `find_repo_root`, `coerce_bool`, `load_merge_fields` |
| Lint | `LintIssue`, `lint_file`, `lint_directory`, `iter_fences(body, first_line)` |
| Build stages | `STAGES` (in order), `StageEvent`, `subscribe_stages(callback)` (returns an unsubscribe function; see [build stages](#commands-build-stages)) |

**Boundaries CI enforces.** The core never imports a plugin, and a plugin imports only
`md_doc.api` (import-linter contracts in `pyproject.toml`, run as `uv run lint-imports`, and
`tests/test_plugin_boundary.py`). The core test suite runs with no plugin installed, and each
plugin's own tests run in a job of their own. Put a plugin's tests in `plugins/<name>/tests/`
and run them with `uv run pytest plugins/<name>/tests`. `plugins/mermaid` is the large,
real-world example: a 13,000-line renderer that reaches the theme, the type scale and text
measurement only through `md_doc.api`.

<a id="plugins-extension-points"></a>

### Extension points

These `Plugin` fields are optional additions to plugin API 1, so a plugin written for the
phase 1 hooks keeps working. Each is imported from `md_doc.api`. The examples below build one
plugin, `notes`; a plugin uses only the fields it needs.

```python
plugin = Plugin(
    name="notes",
    api=API_VERSION,
    commands={"notes": load_commands},                  # md-doc notes …
    build_options=(BuildOption("--notes-refresh", forces_rebuild=True),),
    jinja_globals={"shout": shout},                     # {{ shout("hi") }}
    directives={"todo": Directive(todo, block=True)},   # <!-- todo: … -->
    doctor=doctor,                                      # lines in md-doc doctor
    build_hooks={"stamp": stamp},                       # build_hooks: {pre_build: {stamp: true}}
    editor=EditorExtension(...),                        # browser editor panel and routes
)
```

**Names are first come, first served.** Plugins load in entry-point name order. A command,
build option, Jinja function, directive or build hook that an earlier plugin registered is refused with a
warning, and so is one that clashes with the core: a core command or `build` option, Jinja's own
globals (`range`, `dict`, `lipsum`, `cycler`, `joiner`, `namespace`) and the core's comment
directives (`pagebreak`, `sectionbreak`, `slide`, `notes`, `columns`, `col`, `grid`,
`col-widths`, `alt`, `callout`, `table-striping`, `md-doc-blank`, `slidebreak`). In every clash
the core keeps the name.

<a id="plugins-render-modes"></a>

#### Render modes and the document context

Jinja functions and directives run while a document renders, and they are told why it is
rendering. `DocumentContext.mode` is one of:

| Mode | When | What a plugin may do |
|------|------|----------------------|
| `build` | `md-doc build`, `md-doc export`, and the editor's **Export workspace** (which runs `md-doc build`) | Network calls, writing a cache, anything with side effects. `ctx.allow_side_effects` is `True`. |
| `preview` | Editor previews and single-document exports from the editor (built from its unsaved snapshot), `md_doc.api.render_document()` (the default) | Cached results only: no network, no writes. |
| `lint` | `md-doc lint --render` | Cached results only. Plain `md-doc lint` runs no plugin code. |

The `DocumentContext` (`ctx`) also carries `plugin`, `doc_path`, `repo_root`, `config` (the
merged cascade), `options` (build option values, read with `ctx.option("notes_refresh")`) and
`state`, a dict that lives for one render. One context is made per plugin per render, so a
plugin's Jinja function and its directive can share a client or a list of results through
`ctx.state`. A program that renders with `render_document(doc, mode="build",
options={...}, plugin_state=out)` gets each used plugin's `state` back in `out`, keyed by plugin
name.

Nothing a plugin registers runs until a document uses it: a Jinja function is called only
when a template calls it, and a directive's code runs only when its comment appears outside
fenced code. Import heavy libraries inside those functions, not at module level.

<a id="plugins-cli-commands"></a>

#### CLI commands

`Plugin.commands` maps a name to a [Click](https://click.palletsprojects.com/) command or group,
mounted under `md-doc`. Give a zero-argument function instead of the command to delay importing
the command's module until someone runs it (or asks `md-doc --help`):

```python
def load_commands():
    from .commands import notes_group   # a click.Group with its subcommands
    return notes_group

plugin = Plugin(name="notes", commands={"notes": load_commands})
```

```bash
md-doc notes hello sam
```

A command that fails to load is reported once and the rest of `md-doc` keeps working. A command
named like a core command (`build`, `lint`, …) is refused: the core command runs.

<a id="plugins-build-options"></a>

#### Build options

`BuildOption` adds an option to `md-doc build` and, unless `export=False`, to `md-doc export`.
Its value reaches the plugin as `ctx.options[name]`, where `name` is the flag without the dashes
and with `-` turned to `_` (`--notes-refresh` becomes `notes_refresh`); the option is never
passed to the command function itself, and parallel builds (`-j`) pass it to every worker.

| Field | Meaning |
|-------|---------|
| `flag` | The long option, e.g. `"--notes-refresh"`. |
| `help` | Shown by `md-doc build --help`. |
| `is_flag` | `True` (default): an on/off switch. `False`: the option takes a value. |
| `default`, `choices`, `metavar` | For value options; `choices` limits the values. |
| `export` | Also add it to `md-doc export` (default `True`). |
| `forces_rebuild` | When the option is set, rebuild every document as `--force` does (a refresh option needs this, or up-to-date documents are skipped). |

```python
BuildOption("--notes-refresh", help="Regenerate every note.", forces_rebuild=True)
BuildOption("--notes-tone", is_flag=False, choices=("plain", "formal"), export=False)
```

An option whose flag or name `build` or `export` already has (`--force`, `--format`, …) is
refused with a warning.

<a id="plugins-jinja-functions"></a>

#### Jinja functions

`Plugin.jinja_globals` maps a name to a function that every document, included fragment and
imported macro can call. The function receives the `DocumentContext` first; the template does
not pass it:

```python
def shout(ctx, text=""):
    ctx.state.setdefault("shouted", []).append(text)
    return str(text).upper()

plugin = Plugin(name="notes", jinja_globals={"shout": shout})
```

```markdown
{{ shout("final draft") }}
```

**A config key with the same name keeps its value.** If a document's cascade defines `shout:`,
`{{ shout }}` is that value and the plugin's function is not installed for the document.
`md-doc lint` knows plugin functions, so it does not report them as undefined variables.

<a id="plugins-directives"></a>

#### Directives

A directive is an HTML comment that a plugin replaces with Markdown. It is expanded after Jinja
(so `{{ variables }}` inside it are already filled in, and `{% include %}`d fragments can use it)
and before Markdown, PDF and Word building. Each comment sits on lines of its own:

```markdown
<!-- todo owner=sam: write the plan -->

<!-- todo: tighten this paragraph -->
The draft paragraph the plugin receives as `call.body`.
<!-- /todo -->
```

```python
def todo(call, ctx):
    owner = call.options.get("owner", "nobody")
    return f"**TODO ({owner}):** {call.argument}"

plugin = Plugin(name="notes", directives={"todo": Directive(todo, block=True)})
```

The expander gets a `DirectiveCall` and the `DocumentContext`, and returns the Markdown to put
in place of the directive, or `None` to keep a block's text (and drop a single comment).
`DirectiveCall` has `name`, `argument` (the text after the colon), `options` (the `key=value`
words before the colon), `body` (a block's text, or `None`), `line` (in the rendered document),
`document` (the rendered document without this name's single directives) and `section` (the
heading section the directive is in).

`Directive(expand, block=False)` accepts only single comments; `block=True` also accepts the
paired form, which runs to the next `<!-- /name -->` before another `<!-- name`. Directives in
fenced code are left alone. A malformed directive, or an expander that raises, fails the
document's render with a `DirectiveError` that names the line and the plugin: a build reports
it and carries on with the next document. Expansions and Jinja function calls are timed in the
`render` [build stage](#commands-build-stages) under the plugin's name (`render [notes]` in
`md-doc build --stages`), with any warnings the plugin logged. `md-doc lint` reports malformed directives without
running plugin code; a plugin's own lint rules can parse its directives with
`find_directives(body, "todo", block=True, first_line=ctx.body_start_line)`.

<a id="plugins-doctor-checks"></a>

#### Doctor checks

`Plugin.doctor` is called by `md-doc doctor` with a `DoctorReport`. Lines written with `ok`,
`warn` and `info` appear under the plugin's entry in the **Plugins** list; after `section(title,
note)` they go under a heading of their own, printed after the list:

```python
def doctor(report):
    report.ok("notes engine 2.1")
    report.section("Notes service", "optional")
    report.warn("NOTES_API_KEY is not set")
    report.info("settings: ~/.config/notes.yml")
```

A doctor hook that raises is shown as a warning. Plugin lines never make `doctor` fail.

<a id="plugins-build-hooks"></a>

#### Build hooks

`Plugin.build_hooks` maps a name to a function, or to a `BuildHook` that also says where it may
be used. A document runs it only when its [`build_hooks`](#commands-build-hooks) config names it:

```python
from md_doc.api import BuildHook, HookContext, Plugin

def stamp(ctx: HookContext) -> None:
    ctx.set_config("version", ctx.config.get("version", "draft") + "+review")
    ctx.set_source(ctx.source.replace("DRAFT", "REVIEW"))

def announce(ctx: HookContext) -> None:
    if ctx.allow_side_effects:           # a build, not an editor preview
        send_message(f"{ctx.doc_path.name} built: {[str(p) for p in ctx.outputs]}")

plugin = Plugin(
    name="notes",
    build_hooks={
        "stamp": BuildHook(stamp, events=frozenset({"pre_build"}), doc="Stamp the version"),
        "announce": announce,            # any event
    },
)
```

The function gets a `HookContext`, which is a `DocumentContext` (`plugin`, `doc_path`,
`repo_root`, `config`, `mode`, `options`, `state`) plus `event`, `stage`, `fmt`, `outputs`
(the file at `after_write`, every file at `post_build`), `source` (at `pre_build` and
`before_render`), `markdown` (the Markdown after Jinja, from `after_render` on) and `html` (at
`after_html`). `md_doc.api.HOOK_EVENTS` lists the events in order.

Only three events may change the build, and `ctx.changes` says what:

- `pre_build` and `before_render`: `ctx.set_config(key, value)` and `ctx.set_source(text)`. The
  change is for this build only: the file on disk is not touched, and the document's up-to-date
  check still uses the config as written.
- `after_html`: `ctx.set_html(html)` for PDF (the whole page WeasyPrint lays out) and Word (the
  HTML the Word builder reads). Slides can only read it.

Anywhere else `set_*` raises `HookError`, which counts as the hook failing. Raising any exception
fails the hook, with the [failure rules](#commands-build-hooks) of its event. Plugin hooks run in
every [render mode](#plugins-render-modes), editor previews included, so a hook with side effects
checks `ctx.allow_side_effects`. `ctx.state` is shared by the plugin's hooks, Jinja functions and
directives for one document, so a `pre_build` hook can leave something for `post_build`. Hooks
run in the worker that builds the document (`-j`), and each is reported as a `hook:<event>` build
stage under the plugin's name. `md-doc doctor` lists them as `hook NAME`.

<a id="plugins-editor-extensions"></a>

#### Editor extensions

`Plugin.editor` is an `EditorExtension` for the browser editor (`md-doc-edit`). The editor
finds it through the same plugin registry, so installing the plugin is enough.

```python
from pathlib import Path
from md_doc.api import EditorExtension

def routes(ctx):                       # ctx: EditorContext
    from fastapi import APIRouter, HTTPException
    router = APIRouter()

    @router.get("/words")
    def words(path: str):
        try:
            target = ctx.resolve(path)  # a file inside the workspace, never outside
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        return {"words": len(target.read_text().split())}

    return router

editor = EditorExtension(
    routes=routes,
    static_dir=Path(__file__).parent / "static",
    scripts=("notes.js",),
    styles=("notes.css",),
    preview_files=(".notes-cache/*.json",),
)
```

| Field | What the editor does with it |
|-------|------------------------------|
| `routes(ctx)` | Calls it once per workspace and mounts the returned FastAPI `APIRouter` at `/api/plugins/<name>/`. `ctx` is an `EditorContext`: `plugin`, `workspace`, `project_root`, `prefix`, `resolve(path)`, `write_lock` (hold it while writing files) and `snapshot(destination, buffers)` (copy the project, with the browser's unsaved buffers `{path: text}` applied, into the empty folder `destination` and return the copy's project root — for work that must not touch the author's files). |
| `static_dir` | Serves the folder at `/static/plugins/<name>/`. |
| `scripts`, `styles` | Files in `static_dir` the editor page loads, after it connects and before it restores the panel layout. |
| `preview_files` | Glob patterns, relative to the project root, copied into preview snapshots, hidden folders included (for example a result cache). |

**Security.** Plugin routes run with the editor's own checks and one more: every request,
whatever its method, needs the editor session token (core routes need it only for writes), and
cross-site requests are refused. Scripts are served from the editor's own origin under its
Content Security Policy, so they cannot load code from elsewhere. A plugin whose `routes` raise
is listed with its error at `/api/plugins` and left out; the editor keeps working.

**The JavaScript API.** Scripts use `window.MdDocEditor` (version 1):

```javascript
MdDocEditor.addTokens({                       // colour the directive in the source editor
  rules: [[/<!--\s*todo\b.*?-->/, "directive.todo"]],
  colors: [{ token: "directive.todo", foreground: "0e7490", fontStyle: "bold" }],
});

MdDocEditor.plugin("notes", (host) => {
  const root = host.el("div", "notes-panel");
  const button = host.el("button", "button", "Count words");
  const result = host.el("p");
  button.onclick = async () => {
    const data = await host.fetch("words?path=" + encodeURIComponent(host.activeFile()));
    result.textContent = `${data.words} words`;
  };
  root.append(button, result);
  const panel = host.registerPanel({ id: "words", title: "Word count", element: root });
  host.registerCommand({ title: "Count words", run: () => panel.show() });
  host.on("preview", () => button.click());
});
```

| `host.` | Does |
|---------|------|
| `fetch(path, { method, json, headers })` | Calls the plugin's route `/api/plugins/<name>/<path>` with the session token and the current workspace, and returns the parsed JSON (throws with the server's `detail` on an error). |
| `registerPanel({ id, title, element, placement, size })` | Adds a dock panel (`placement`: `right`, the default, `left` or `bottom`), closed until shown, and a **Show *title*** command. Returns `{ show, hide, isShown }`. An open panel is restored with the saved layout. |
| `registerCommand({ title, run })` | Adds an entry to the command palette (**F1**, or **Ctrl+Shift+P**). |
| `addTokens({ rules, colors })` | Monarch tokenizer rules for Markdown files (tried before the built-in ones) and theme colours for their tokens (light theme). |
| `on("file" \| "preview" \| "editor", handler)` | Called with the path when another file becomes active, with `{ path }` after each preview update, and with the Monaco source editor once it exists (at once if it already does: add editor actions here). |
| `activeFile()`, `source()` | The open file's path and its current (possibly unsaved) text. |
| `editor()`, `buffers()`, `lintIssues()` | The Monaco source editor (or `null`), every unsaved file as `{ path: text }`, and the last **Check workspace** results. |
| `readFile(path)`, `openFile(path)` | A file's text (its unsaved buffer, else the saved file; `null` if there is none), and opening a file in the editor. |
| `replaceSource(path, text)`, `createFile(path, text)` | Open a file and replace its text as one undoable, unsaved edit; create a new workspace file and open it. |
| `dialog(title, body, actions, wide)`, `refreshPreview()` | The editor's modal dialog (`actions`: `{ label, run(dialog), primary, danger }`; returns the `<dialog>`), and re-rendering the preview now. |
| `toast(message, isError)`, `el(tag, className, text)`, `icon(name)` | The editor's notification and DOM helpers. |

A script that throws, or fails to load, is reported in a toast; the editor carries on.
`md-doc-web-editor/tests/demo_plugin` is a complete example, exercised by
`tests/browser/plugins.cjs`.

<a id="llm"></a>

## LLM integration

The `llm` [plugin](#plugins) lets md-doc use a language model to draft, review and fix
documents, answer questions about them, and fill parts of a document at build time. It is
**off by default**: nothing is sent anywhere until `llm: true` is set, and builds without it
behave exactly as before.

It is installed on request: `md-doc plugins install llm`, `md-doc setup`, or by hand
`uv sync --group llm` (a plain `uv sync` leaves it out).
It needs no extra dependency. Without the plugin, `md-doc ai` does not exist, an
`<!-- ai: … -->` directive is an ordinary HTML comment, `{{ ai("…") }}` is an undefined
variable, and the `llm*` and `brief` keys are unvalidated values like any other unknown key.

Four kinds of endpoint are supported:

| `llm_provider` | Talks to | Credentials |
|---|---|---|
| `openai` | `POST {llm_base_url}/chat/completions`: OpenAI, OpenRouter, Azure OpenAI, or any self-hosted server with the same API | key in the variable named by `llm_api_key_env` (default `OPENAI_API_KEY`); optional for servers that need none |
| `anthropic` | the Anthropic Messages API (`{llm_base_url}/v1/messages`) | `ANTHROPIC_API_KEY` (or `llm_api_key_env`) |
| `claude-code` | your installed `claude` command | your existing Claude Code login; no key in md-doc |
| `codex` | your installed `codex` command | your existing Codex login; no key in md-doc |

<a id="llm-setup"></a>

### Setup

Put the connection in your **user** settings file, `~/.config/md-doc/llm.yml`
(`$XDG_CONFIG_HOME/md-doc/llm.yml`; another path with `MD_DOC_LLM_CONFIG`). It uses the same
keys as `_meta.yml`:

```yaml
# OpenAI
llm: true
llm_provider: openai
llm_model: <model id>
```

```yaml
# Any OpenAI-compatible server (self-hosted or a gateway)
llm: true
llm_provider: openai
llm_base_url: http://gpu-box.internal:8000/v1
llm_model: my-model
llm_api_key_env: GATEWAY_TOKEN   # omit if the server needs no key
```

```yaml
# Anthropic API
llm: true
llm_provider: anthropic
llm_model: <model id>
```

```yaml
# Your Claude Code or Codex login
llm: true
llm_provider: claude-code       # or: codex
# llm_model: <model id>         # optional; the CLI's default otherwise
```

The `openai` and `anthropic` providers need `llm_model`; md-doc does not choose a model for
you. Check the setup with `md-doc ai ping` (and `md-doc doctor`, which reports the settings
without making a request).

**Where settings come from** (later wins): built-in defaults → the user file → the project
`_meta.yml` cascade and frontmatter → `MD_DOC_LLM_*` [environment variables](#commands-environment-variables)
→ the `--provider`, `--model` and `--base-url` flags of an `md-doc ai` command.

**Connection keys are user-level only.** `llm_provider`, `llm_base_url` and `llm_api_key_env`
are ignored (with a warning, and a lint warning) when they appear in a `_meta.yml` or
frontmatter. A workspace you cloned could otherwise send your API key to its own server, or
make a build start a command-line agent. A project may set `llm`, `llm_model`, the generation
limits and `llm_cache`. API keys are never written in any config file, only the *name* of the
environment variable that holds one; a key named `api_key` or `…_api_key` is a lint error.

<a id="llm-brief"></a>

### The brief

`brief` is a config key that says what the documents are for: who reads them, the tone,
house rules, terminology, and what must never be said. Set it in any `_meta.yml` or in a
document's frontmatter; like every key, the deepest one wins, so a client folder can replace
its workspace's brief and a document can replace its folder's:

```yaml
# workspace/acme/_meta.yml
brief: Acme is an insurance broker. UK English. Never quote premiums.
```

```yaml
# workspace/acme/clients/stormfront/_meta.yml
brief: |
  Fleet insurance for Stormfront. The reader is their CFO: formal and brief.
  Acme house rules apply: UK English, never quote premiums.
```

The brief never changes how a document builds. Every LLM request about a document or folder
carries the brief that applies there (`md-doc ai`, build-time generation and the editor's
assistant), and it is part of the cache key of [generated content](#llm-generation), so
editing it regenerates. `md-doc lint` reports a brief that is not text. Keep it short: a
paragraph or two.

<a id="llm-commands"></a>

### Commands

All of them are under [`md-doc ai`](#commands-ai):

```bash
md-doc ai ping                                   # is the endpoint answering?
md-doc ai draft notes.txt -o workspace/acme/q3-report.md           # notes → a finished document
md-doc ai draft call.txt old.docx -o workspace/acme/kickoff.md --as deck
md-doc ai review workspace/acme/proposal.md      # proofread → CriticMarkup suggestions
md-doc ai fix workspace/acme/                    # fix what md-doc lint reports
md-doc ai ask workspace/acme/contract.md "What are the termination terms?"
md-doc ai agent workspace/acme "Write a renewal letter for Stormfront from notes/renewal.txt"
md-doc ai agent workspace/acme/clients/stormfront   # interactive session
```

**The agent.** Every command above runs the same authoring agent with a different task. It
reads the [brief](#llm-brief), the authoring rules at the top of this handbook and the
sections of it that the task needs, then works through tools: list and read files (Word, PDF,
PowerPoint, Excel and HTML are read as Markdown), read the merged config, the brief and merge
fields, write or edit files, and run `lint` and `build` on what it wrote, fixing what lint
reports. Its limits:

- It reads anywhere in the project but **writes only inside the folder you name** (for `draft`,
  the output's folder), only `.md`, `.yml`, `.yaml`, `.css`, `.txt`, `.csv` and `.json` files,
  and never in hidden folders or `.env` files.
- It shows a diff and **asks before every write** (`y`es, `n`o, `a`ll); `--yes` writes without
  asking and `--dry-run` shows the diffs and writes nothing. `ask` and `agent --read-only` offer
  no write tools at all.
- It stops after `llm_agent_max_steps` tool rounds (default 30).

With `claude-code` or `codex` the CLI is the agent: md-doc starts it in the target folder with
the same rules and brief, allows edits there (Claude Code: `Read`, `Edit`, `Write`, `Glob`,
`Grep` and `md-doc` shell commands only; Codex: its `workspace-write` sandbox, or `read-only`
for `ask`, `--read-only` and `--dry-run`) and asks once before starting unless `--yes` is given.

**Review.** `md-doc ai review` writes its suggestions as [CriticMarkup](#markdown-review-markup)
(`{~~old~>new~~}`, `{++added++}`, `{--removed--}`, `{==text==}{>>comment<<}`) into the document,
or into `--output`. Build with `--review show` to see them as coloured marks in the PDF and
tracked changes in Word, or accept them all with a normal build.

<a id="llm-generation"></a>

### Generating content at build time

A document can ask the model for part of its text. The result is generated during
`md-doc build` and inserted before the Markdown is converted, so every format gets the same
text.

```markdown
<!-- ai: Write a two-sentence executive summary of this document. -->

<!-- ai context=section: List the three biggest risks in this section as bullets. -->

<!-- ai: Rewrite for a non-technical reader, keeping every figure. -->
The cohort exhibited a statistically significant 12% reduction in churn (p < 0.01) …
<!-- /ai -->

Tagline: {{ ai("A one-line tagline for " ~ product) }}
```

- A one-line directive is replaced by the result. `context=` chooses what the model sees with
  the prompt: `document` (default: the whole rendered document), `section` (the heading section
  the directive sits in) or `none`.
- A **block** (a directive followed by text and `<!-- /ai -->`) sends the enclosed text and is
  replaced by the result.
- `{{ ai("…") }}` returns a short inline result; Jinja variables can build the prompt. An
  optional second argument is literal context text. A config key named `ai` keeps its value
  and hides the function.
- The model also gets the [brief](#llm-brief) and the document's `title`, `product`,
  `document_type`, `author` and `audience`. It is told to use only the facts it was given.
- Directives inside code blocks are left alone. The prompt can span several lines inside the
  comment. These are [plugin directives](#plugins-directives), expanded after Jinja and before
  Markdown.

**Cache.** Each result is saved in `.md-doc/ai-cache/` at the repo root, keyed on the prompt,
its context, the brief and that metadata, not on the model. Rebuilding reuses it, so output is
stable; change the prompt or the source text and that one directive regenerates. Commit the
folder to let teammates without LLM access (or CI) build identical documents. `md-doc build
--ai-refresh` (also on `export`) regenerates everything; `md-doc ai cache list` and
`md-doc ai cache clear` inspect and remove entries; `llm_cache: false` stops saving new results.

**When the LLM is off** (or unreachable from where you build), cached results are still used. A
directive with nothing cached renders empty (a block keeps its original text), the build log
warns, and `md-doc lint` warns about the document. A generation that *fails* while the LLM is on
(bad key, endpoint down) fails that document's build with the provider's error. Only `build` and
`export` call the model ([render mode](#plugins-render-modes) `build`); `md-doc lint`, the web
editor's previews and `render_document()` only ever read the cache.

<a id="llm-editor"></a>

### In the web editor

The [web editor](../md-doc-web-editor/README.md#ai-assistant) gets an **AI assistant** panel
(command palette: *Show AI assistant*) with the same settings. It shows where requests go, the
connection status with **Test connection**, the [brief](#llm-brief) for the open document (also
with AI off), and the status of the document's build-time `ai` parts with **Generate**. With AI
on it adds a conversation (ask, draft, review, fix lint) and inline actions on a selection
(shorten, proofread as suggestions, rewrite, explain). The editor never lets the model write
your files: each request runs in a snapshot that includes your unsaved buffers, and its changes
come back as diffs you accept into the editor and then save as usual.

<a id="llm-python"></a>

### From Python

```python
from pathlib import Path

from md_doc import api
from md_doc_llm.providers import get_provider
from md_doc_llm.settings import resolve_settings

settings = resolve_settings(api.load_config(Path("report.md")))  # user file + project + env
reply = get_provider(settings.require_enabled()).complete(
    "You are terse.", [{"role": "user", "content": "Say hello"}]
)
markdown = api.render_document(Path("report.md"), mode="build")  # generate ai parts
```

<a id="workspace-setup"></a>

## Set up a company workspace

Use this procedure when creating a new company library. It applies to people and agents
with file and shell access. Establish the company name and target path first; the usual
location is `workspace/<company-slug>/`. Do not overwrite an existing project.

### Gather the project settings

Collect the organisation/author name, desired output formats, default cover choice, supplied
brand colours/fonts, page size, logo paths, header/footer wording, document types, client or
product grouping, template wording and any Word field names. If remote sync is requested,
collect non-secret backend settings and environment-variable names for credentials.

An agent should ask for missing essential settings together and reuse information already
provided. Omit optional assets, template text and metadata that have not been supplied.
Do not manufacture brand values, legal wording, addresses or contact details. Generic theme
defaults may be used when the user has requested them. Do not leave unfinished task markers
in generated documents or configuration.

### Check the environment

```bash
uv run md-doc doctor
```

Resolve build dependency failures before claiming successful output. Check whether the target
folder already exists and whether named workspaces are configured. Install dependencies only
when setup is requested and installation is within the authorised scope.

### Create the company theme and config

```bash
uv run md-doc theme init workspace/acme/
```

The command asks for organisation name, primary/accent/body/muted colours, body and monospace
fonts, page size and default cover choice. Use the collected values. It creates a complete
`_pdf-theme.css` and, if absent, a starter `_meta.yml`. Word can use the PDF theme as fallback.
If an existing brand stylesheet was supplied, preserve it and follow the theme upgrade
procedure below when needed.

Keep only company-wide defaults in the root `_meta.yml`, for example:

```yaml
author: "Acme Corp"
outputs: [pdf]
cover_page: false
status: draft
include_md_in_share: false
```

Add supplied logo, footer and header-bar settings only when requested. Place logo assets
inside the project and reference those paths. Shared visual defaults may live in theme
`--mddoc-*` properties; feature toggles and content belong in YAML. Credentials stay in
environment variables, referenced by `${NAME}` rather than copied into config.

### Add reusable content and folders

Create `templates/company-header.md` or `templates/legal-footer.md` only when exact shared
wording is supplied. Use only defined Jinja variables. If reusable Word fields are requested,
create `_merge_fields.yml` with `field_name: description` entries; deeper files add fields or
override descriptions.

```bash
uv run md-doc new folder clients/stormfront --in workspace/acme/
uv run md-doc new folder products/pulse --in workspace/acme/
uv run md-doc new doc proposal --in workspace/acme/clients/stormfront/
```

Use the grouping the user needs. Folder `_meta.yml` files contain only new values or
overrides, such as client, account manager or product. Fill starter documents using the
Authoring, Forms or Slides sections of this handbook; keep examples clearly generic and
preserve supplied company facts. Do not edit pipeline source to set up a document library.

### Validate and hand over

```bash
uv run md-doc fields workspace/acme/clients/stormfront/
uv run md-doc lint --render workspace/acme/
uv run md-doc build workspace/acme/ --force
```

Inspect generated pages for brand, page furniture and layout, and verify interactive fields
when forms are requested. If available, a LibreOffice conversion can help inspect Word
output. Report the folder structure, settings and their locations, defaults used, checks
actually performed, and exact build commands. A company library can have its own Git
repository; initialise or commit only when requested, and do not push without instruction.
{% endraw %}
