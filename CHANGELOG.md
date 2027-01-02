# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- **Build hooks** (#93, part 2). A new `build_hooks` config key runs plugin hooks or commands
  at `pre_build`, `before_<stage>` / `after_<stage>` (from `render` to `write`) and
  `post_build`, once per document, cascading per event and per hook name (`name: false` turns an
  inherited hook off). Plugins register hooks with `Plugin.build_hooks` (`BuildHook`,
  `HookContext`, `HookError` and `HOOK_EVENTS` in `md_doc.api`); they run only when the config
  names them. `pre_build` and `before_render` may change the config and the source, and
  `after_html` the HTML of a PDF or Word build; every other hook only observes. A failing
  `pre_build`/`before_*` hook fails the document; a failing `after_*`/`post_build` hook warns
  unless `required: true`. Command hooks (`run:`, with `MD_DOC_*` environment variables, a 60 s
  default timeout and no shell unless `shell: true`) run only in builds, and only in workspaces
  trusted in `~/.config/md-doc/hooks.yml` or with the new `md-doc build --allow-command-hooks`;
  trust settings in a project's config are an error. Each hook shows as a `hook:<event>` build
  stage. Guide: docs/handbook.md#commands-build-hooks.
- **Guided setup: `md-doc setup`, `md-doc plugins` and the editor's Plugins menu** (#102).
  `md-doc plugins list|status|install|remove` lists every plugin and optional feature the
  checkout offers (from `plugins/*/pyproject.toml` and `[tool.md-doc.setup]` in the root
  `pyproject.toml`) with what each installs, and installs or removes them with one
  `uv sync` that keeps the groups and extras already installed. `md-doc setup` shows them
  as a checklist (or takes `--with`, `--without`, `--all`), applies the choice and runs
  `md-doc doctor`; `init.sh` / `init.bat` now end with it. The browser editor's **Plugins**
  menu (plug button, or Commands → Plugins) lists the same items and installs through
  `md-doc plugins` when the editor listens on 127.0.0.1 (`md-doc-edit --allow-plugin-install`
  allows it on other addresses), then restarts its preview workers. README and handbook
  install steps are rewritten around `md-doc setup`.
- **LLM integration, as the `llm` plugin** (#143, part 2 of #141; installed on request with
  `uv sync --group llm`, off until `llm: true`). `llm: true` plus a connection in `~/.config/md-doc/llm.yml`
  (OpenAI-compatible API, Anthropic API, or the `claude` / `codex` CLI login) enables
  `md-doc ai ping|draft|review|fix|ask|agent|cache`. The agent reads the project, writes files
  (diff and confirmation per write, writes confined to the target folder), then lints and
  builds. Build-time `<!-- ai: … -->` directives, `<!-- /ai -->` blocks and `{{ ai("…") }}` are
  generated during `md-doc build` and cached in `.md-doc/ai-cache/`; `--ai-refresh` (on `build`
  and `export`) regenerates; previews and lint only read the cache. Connection settings are
  read only from user-level sources, never a project `_meta.yml`. A new `brief:` config key
  says what the documents are for (audience, tone, house rules); every request carries it. The
  browser editor gains an **AI assistant** panel (status, brief, the document's AI parts with
  **Generate**, and a conversation to ask, draft, review and fix lint) and inline actions on a
  selection; every change runs in a snapshot and comes back as a diff accepted into unsaved
  buffers. Guide: docs/handbook.md#llm.
- **Plugin API additions for the llm plugin** (#143). `md_doc.api.build_document()` and
  `md_doc.api.extract_markdown()`; `EditorContext.snapshot(destination, buffers)`; editor
  host methods `editor()`, `buffers()`, `readFile()`, `openFile()`, `replaceSource()`,
  `createFile()`, `dialog()`, `refreshPreview()`, `lintIssues()` and the `editor` event.
  Additive to plugin API 1.
- **Plugin extension points** (#142, part 1 of #141). Plugins can now add `md-doc` commands
  and groups (`Plugin.commands`), options on `md-doc build` and `md-doc export`
  (`BuildOption`, e.g. `--ai-refresh`; `forces_rebuild` rebuilds up-to-date documents), Jinja
  functions available in every document (`Plugin.jinja_globals`; a config key of the same name
  keeps its value), Markdown comment directives such as `<!-- todo: … -->` expanded after Jinja
  and before Markdown (`Directive`, with an optional `<!-- /todo -->` block form), and lines and
  sections in `md-doc doctor` (`DoctorReport`). Functions and directives get a
  `DocumentContext` that says whether the render may make network calls (`build`) or must use
  cached results (`preview`, `lint`), plus the build option values, and are reported in the
  `render` build stage under the plugin's name. A name that clashes with
  the core (or with another plugin) is refused with a warning and the core keeps it. The
  browser editor gains a general extension API: a plugin's `EditorExtension` adds server routes
  under `/api/plugins/<name>/` (session token required on every request), scripts and styles
  served from the plugin package, and files previews need; scripts use `window.MdDocEditor` to
  add dock panels, command palette entries and syntax colouring. `md_doc.api.render_document`
  gains `mode`, `options` and `plugin_state`. All additive to plugin API 1; the swatches and
  Mermaid plugins are unchanged. Guide: docs/handbook.md#plugins-extension-points.
- **Build stages** (part of #93). A build is now a sequence of named stages (`config`, `lint`,
  `render`, `review`, `directives`, `diagrams`, `html`, `layout`, `finish`, `write`), each
  reporting start and end, duration, status (ok, warning, failed, skipped), its warnings and the
  plugin that ran it (`diagrams` has one entry per plugin) through one event stream
  (`md_doc.api.subscribe_stages`). `md-doc build --stages` prints the per-stage view;
  `--skip STAGE` (repeatable) turns off `lint` or `diagrams` and refuses stages the output needs;
  `--no-lint` is now the same as `--skip lint`. The new `build_stages` config key toggles stages
  and cascades entry by entry. `--debug` per-document timing now comes from the same stream and
  adds a line per stage.
- **Accessible output by default** (#98). Every picture, diagram and chart now has a text
  alternative in every format: Markdown alt text, an `<!-- alt: … -->` comment before a fence,
  Mermaid's `accTitle`/`accDescr`, a chart's `title`/`description`, a component's new `alt:`
  option, or a generated English description ("Pie chart: Sales by region, 4 slices"). SVGs
  get `role="img"`, `<title>` and `<desc>`; Word and PowerPoint pictures get alt text, and
  decorative ones (`![](file)`, cover bands, page backgrounds) are *Mark as decorative*; logos
  get "Logo". In a tagged PDF (`pdf_tags`, still opt-in, or `pdf_variant: pdf/ua-*`) inline
  SVGs are tagged as figures with their text; every titled PDF asks viewers to show its title
  (*DisplayDocTitle*); fillable PDF fields get an accessible name (title, label text or field
  name). Word takes `lang` as its proofing language and `dc:language`. A PowerPoint slide with
  no heading gets an off-slide "*previous title* (continued)" title. `md-doc lint` warns about
  images without alt text, skipped heading levels, empty or vague link text, tables without a
  header row, a missing `lang` and low-contrast theme colours (WCAG AA); the new
  `accessibility` key (`warn` | `strict` | `off`) makes them errors or turns them off. The
  editor's Problems panel gains an **Accessibility** filter. A reference document is validated
  as PDF/UA-1 with veraPDF in a new CI job. Plugin API: `Figure` gains optional `alt` and
  `long_desc`. Guide: docs/handbook.md#accessibility.
- **Editor: rename and delete folders, a trash view, and Undo for Discard** (#88). The Files
  panel now renames folders in place (**F2** or right-click → **Rename**); open files follow and
  their history moves with them. **Delete** (or right-click → **Move to trash**) moves a folder
  and everything in it to the editor trash as one item, with **Undo** in the toast. **Show
  trash**, on every Files right-click menu, lists deleted files and folders and restores them
  where they were. **Discard** on an unsaved tab and **Use disk version** after an external edit
  can be undone from their toasts. The editor state database moves to schema 2 (trash items gain
  a `kind`); an older md-doc refuses to open it once a newer one has upgraded it.

- Mermaid flowcharts: fans of three or more lines leaving or entering one node share one trunk (drawn like any
  other line) that branches later; the trunk lines up with a branch so merges don't hook, and unrelated lines
  sharing a channel stay 14px apart (`%%{ mddoc: { bundle_edges: false } }%%` turns it off).
- Mermaid flowcharts: edges meet node sides straight when both ends have room, a loop-back with no open side
  leaves upward, and a label repeated on several edges into one target is shown once.
- **`bpmn` diagrams.** A new diagram type that draws BPMN 2.0 (ISO/IEC 19510): typed events, tasks, gateways,
  data objects, pools and lanes, sequence/message/association flows, and a check that logs each departure from
  the standard.
- **Editor state moves out of workspaces into a per-user SQLite database.** The browser editor's
  revision history, trash, hidden shared-content matches and UI preferences now live in
  `editor-state.sqlite3` in the user data folder (WAL mode; revisions stored once, compressed,
  with 7-day/daily/weekly retention; trash purged after 30 days). Preview scratch files go to the
  user cache folder. Workspaces hold only content. New `md-doc editor-state` command
  (`info`, `prune`, `history`, `migrate`); `md-doc doctor` shows the database location and size.
  The editor gains *File history* and *Trash* commands. Old `.editor-history/`, `.editor-trash/`
  and `.editor-ignored-matches.json` are imported and verified the first time the editor opens a workspace, and the verified,
  unchanged originals are then cleaned up automatically (the CLI `migrate` still needs
  `--delete-old`); for one release anything left is still read as a fallback.
- **Plugin architecture, phase 1** (#101). A versioned plugin API, `md_doc.api`
  (`API_VERSION = 1`): rendering to HTML, theme and diagram colours, text measurement, asset
  resolution, config access and lint. A registry, `md_doc.plugins`, finds plugins through the
  `md_doc.plugins` entry-point group on first use; plugins can render fenced blocks in every
  format, add config keys (with a `replace` or `append` cascade) and add lint rules. Mermaid
  and charts now go through it as built-in plugins, with unchanged output. A fence whose plugin
  is missing stays a code block and `md-doc lint` names the plugin to install;
  `md-doc doctor` lists plugins; `MD_DOC_PLUGINS_DISABLE` switches them off. The repository is
  a uv workspace, with `plugins/swatches` (```` ```swatches ```` colour strips, `swatch_size`,
  `swatch_brand`) as the example plugin, installed by `uv sync`. The released wheel stays core
  only. The diagram theme, design tokens and text measurement moved from `md_doc/mermaid.py`
  to the core module `md_doc/diagram_theme.py` (the old names still import from
  `md_doc.mermaid`). See [handbook › Plugins](docs/handbook.md#plugins).

- **Golden-output tests.** `tests/test_golden.py` builds reference documents (cover, header and
  section bars, tables, lists, callouts, footnotes, Mermaid, charts, maths, forms, review
  markup, breaks, a client override theme) to PDF and DOCX and compares them with approved
  outputs: PDF by per-page text, fonts, sizes, positions and a low-resolution visual diff, DOCX by
  normalised XML and an outline. `pytest --update-golden` approves intended changes.

- **`callouts` and `callout_style`.** Callout kinds are now yours to declare: `::: callout` is a
  neutral box that needs no config, and the `callouts` key adds any others with their own
  label and colours (the label colour defaults to one that meets WCAG AA on the fill).
  `callout_style` chooses how every callout looks in PDF and Word: `box` (default), `rule`
  (coloured left rule only) or `plain` (body text, no box). Word callouts are now upright like
  the PDF, and an unfilled blockquote keeps its paragraphs and list items tightly spaced.

- **`::: flow` groups.** A new `groups` option draws a tinted, rounded, labelled frame behind a
  set of nodes (`label`, `nodes`, `fill`, `stroke`, `text`), under the arrows so no edge is
  hidden. Works in PDF, Word and PowerPoint.
- **Mermaid subgraphs laid out as blocks.** `direction TB|LR|RL|BT` inside a `subgraph` now
  sets that group's own flow, independently of the parent; `style <groupId> fill:…,stroke:…,color:…`
  and `class <groupId> <classDef>` colour the group's frame; edges to and from a group id
  (`GOV --> IND`) meet the frame instead of an inner node; sibling frames never overlap; edges that
  leave their group are routed at right angles around frames in the way (and off other lines and
  frame titles); and edge labels move apart instead of overprinting.
- **Flowcharts keep their direction.** A left-to-right chain, or a set of unlinked nodes, too
  wide for the column now wraps into rows that still read left to right instead of flipping to
  top-down. `%%{init: {"flowchart": {"keepDirection": true}}}%%` (or
  `%%{ mddoc: { keep_direction: true } }%%`) keeps any diagram's declared direction.
- **Invisible links.** `A ~~~ B` places nodes in the layout without drawing a line.
- **Sequence `box` groups and coloured `rect` regions.** `box <colour> <Label> ... end` draws a
  tinted band behind a group of lifelines; `rect rgb(...) ... end` now fills in that colour.
- **Colour keys for Gantt, mind map and Venn.** `classDef` with `class` and `:::name` (and
  `style` in mind maps) set section and task colours in Gantt charts and node and set colours in
  mind maps and Venn diagrams, so they can follow a document-wide colour key.
- Diagram warnings: an unreadable flowchart, sequence, Gantt or pie line is logged with the line
  quoted, a diagram that draws nothing warns, and so does one taller than the page's text area.
- **Tall diagrams split across pages.** A flowchart, state, use case or agent flow diagram taller
  than the page's text area is cut between ranks (or wrapped rows) into page-sized parts in PDF
  and Word, instead of being cut off at the bottom margin. Lines over a cut end and restart at
  matching lettered off-page connectors. `md_doc.mermaid.render_to_svgs` returns the parts.
- **Component option lint.** `md-doc lint` warns about unknown keys in `::: cards`, `tiers`,
  `flow`, `rings`, `matrix` and `process` options (and options that are not valid YAML), naming
  the component, key and line. This catches an unquoted comma in a `{...}` value, which silently
  created a junk key and truncated the text.
- PowerPoint output now draws `::: name` component figures (`flow`, `cards`, `tiers`, `rings`,
  `matrix`, `process`) as pictures; they were previously left as raw text.
- **Real Word footnotes.** With `page_footnotes: true`, DOCX/DOTX output now gets real Word
  footnotes at the foot of the page, as the PDF does; the theme's `.md-footnote` rule sets their
  font and size.
- Cover keys `cover_meta_detail` (lines between author and date), `cover_stripe_text` (text
  running up the stripe) and `cover_stripe_color` (also `--mddoc-cover-stripe-color`), in PDF
  and Word. An empty `cover_meta_label` no longer leaves a stray label in Word.
- Word reads more of the theme: `p.class` rules become Word paragraph styles for
  `{: .class }` paragraphs; `p + p { text-indent }` gives book-style first-line indents;
  `table`/`td { font-family }` sets the table font; an `@top-*` `border-bottom` draws the same
  rule in the Word header; and the rule above the Word footer follows the `@bottom-*` boxes'
  `border-top` (none when the theme's footer boxes have no border).
- **Backslash line breaks.** A backslash at the end of a line is now a hard line break in PDF,
  Word, `.dotx` and slides, as in CommonMark, GitHub and Pandoc (it printed a literal `\`
  before). Code, display maths, table rows, an escaped `\\` and a paragraph-ending backslash are
  left alone. Two trailing spaces and `preserve_line_breaks: true` work as before.
- **Editor: separate Documents and Templates areas in the file tree.** Workspaces with `templates/`
  folders show two collapsible areas with sticky headings and counts; *Only* focuses one area and
  *Show all* restores both. Templates keep their folder path so you can see where each level's
  templates live.
- **Shared macros inherit the folder they are used in.** Imported macros now see the config
  variables of the document that uses them (previously `{{ client }}` was blank inside a macro
  imported from another file), and macro libraries (`macros.md`, `*-macros.md`, `*_macros.md`)
  layer along the `templates/` cascade instead of the deepest file hiding the shared one, so a
  folder can add or replace single macros and inherit the rest.
- **Handbook: logic in templates.** A full guide to Jinja2 in documents: conditions, loops, tables
  from data, `set` and totals, filters, macros, includes with logic, whitespace, escaping literal
  braces (code blocks are rendered too), strict mode and errors, and what build-time logic cannot do
  (`docs/handbook.md#markdown-logic-in-templates`).
- **Popup menus instead of dialogs in the editor.** The **+** button opens a scaffold menu and
  creates the document straight away; right-clicking a folder (or the root) offers import and
  new-document/folder actions, and right-clicking a file offers rename, move, duplicate and
  trash. The last folder clicked is highlighted and is where new files go.
- **Import in the web editor, without dialogs.** Pick files from the upload button, a folder's
  right-click menu, a drag onto a folder, or the command palette; they are converted and saved
  at once, the first opens, and a toast offers Undo. *Import into this document* (palette, or
  drop on the editor) inserts at the cursor. Embedded Word images go under `assets/`, merge
  fields are added to `_merge_fields.yml`, new documents get starter frontmatter (title,
  original output name, `imported_from`, `imported_on`), and taken names get `-2`. The three
  options are under Settings.
- **`md-doc extract` reads more.** `.dotx`, `.pptx`, `.html` and (with `uv sync --extra xlsx`)
  `.xlsx`, and Word merge fields, text form fields and plain-text content controls come
  back as `[[field]]`; the command lists the fields it found.
- **CriticMarkup review marks.** `{++add++}`, `{--delete--}`, `{~~old~>new~~}`,
  `{==highlight==}{>>comment<<}` in Markdown. `review_markup: accept | reject | show` (default
  `accept`; also `md-doc build --review`) applies, reverts or shows them: coloured marks and
  comment footnotes in PDF, real Word tracked changes and comments (`review_author`) in `.docx`,
  slides always accept. `md-doc extract` turns Word tracked changes and comments back into the
  marks; `md-doc lint` reports unclosed marks and warns about marks left in a `status: final`
  document; the browser editor highlights them. Guide: `docs/handbook.md#markdown-review-markup`.
- **Review markup is easier to read, and kept apart from the document's own styling.**
  Marked-up PDFs and Word files start with a key (reviewer, counts, what the colours and bars
  mean); PDF insertions and deletions have a coloured wash. PDF comments are notes in a review column in the
  right margin, level with their line, in neutral grey type that cannot be mistaken for a
  callout; each is colour-matched to a light tint and underline on its text (no numbers; ten colours). Notes are grouped into one card per paragraph, list item or table row, level with that block, and colliding stacks are centred on their anchors. The page gets the
  column by widening, then the PDF is scaled back to paper size (the document shrinks, as in
  Word's all-markup view) with the text area
  unchanged, so line and page breaks match the clean version.
- **Hybrid markup.** `review_markup: hybrid` (also `--review hybrid` and a `review_exports`
  variant) shows the final text with a light highlight and a margin bar on each change, and writes
  every change out in the review column (`ADDED` / `DELETED` / `CHANGED old → new`) beside its line,
  with the comments. Word treats it as `show`. Review-column text is larger (11 pt before the
  shrink) and the column wider (72 mm).
- **Simple markup and multi-version review exports.** `review_markup: simple` gives the final
  text with a change bar in the right-hand margin beside each changed block (one aligned strip;
  a Word paragraph border, or a PDF bar drawn from the laid-out block) and the highlights and
  comments kept. `review_exports: [clean, original, simple, markup]` builds
  one file per version in a single run (`-clean`, `-original`, `-simple`, `-markup` suffixes).
- **PDF features.** Everything WeasyPrint offers beyond a plain HTML → PDF call is now a config
  key (full guide: `docs/handbook.md#pdf-features`):
  - *Container:* `pdf_variant` (PDF/A, PDF/UA, PDF/X), `pdf_tags`, `pdf_identifier`,
    `pdf_version`, `pdf_custom_metadata`, `pdf_xmp`, `pdf_attach_source`, `pdf_attachments`,
    `pdf_optimize_images`, `pdf_jpeg_quality`, `pdf_image_dpi`, `pdf_uncompressed`, `pdf_srgb`,
    `pdf_full_fonts`, `pdf_hinting`, `pdf_presentational_hints`, `pdf_zoom`, `pdf_color_profile`.
    `description` and `keywords` fill the PDF (and Word) Subject and Keywords; `version`,
    `status`, `product` and `document_type` become custom PDF properties.
  - *Navigation:* heading bookmarks (`pdf_bookmarks`, `pdf_bookmark_depth`), empty links such as
    `[](#results)` that read the target heading, `xref_pages`, `numbered_headings` (with
    matching contents entries), `page_footnotes`.
  - *Typography:* `fonts` (`@font-face`), `font_features`, `tabular_numbers`, `hyphenate`, `lang`.
  - *Headers and footers:* `{chapter}`, `{section}` and `{title}` tokens (PDF and Word, the latter
    through `STYLEREF` fields), `header_layout` / `footer_layout: running`, `header_first_page`.
  - *Layout:* `<!-- columns: N -->` and `<!-- grid: N -->` blocks, `columns`, `duplex` with
    `binding_margin`, `chapter_break` (`page`, `recto`, `verso`), `image_fit`, `image_resolution`,
    `print_marks`, `bleed`.
  - `pdf_layout_check` inspects the laid-out pages (through the WeasyPrint `Document` API) for
    stranded headings, content past the margin and blank pages.
- `md-doc build` shares one decoded-image cache across a run, so logos used by many documents
  are read once.
- `md-doc lint` reports unclosed `columns` / `grid` blocks and config files (fonts, attachments,
  ICC profiles) that cannot be found.

### Changed
- **Mermaid is now a plugin** (#101). The renderer, BPMN included, moved from `md_doc/mermaid.py`
  to `plugins/mermaid` (`md_doc_mermaid`), registered through the `md_doc.plugins` entry point and
  reaching the theme and text measurement only through `md_doc.api` (which gained
  `dark_surface`, `EDGE_COLOUR`, `OTHER_COLOUR` and `CRITICAL_COLOUR`). A plain `uv sync` still
  installs it (it is in the default `plugins` group; `uv sync --group mermaid` adds it to a custom
  install), and diagrams render exactly as before in PDF, Word and PowerPoint. Without it (core
  only, or the released core wheel) a `mermaid` block stays a code block, the build warns once
  and `md-doc lint` names `uv sync --group mermaid`. `md-doc doctor` lists it as a plugin rather
  than a built-in. Its tests run in their own CI job.

### Deprecated
- **`md_doc.mermaid`.** The old import path still works for one minor release and emits a
  `DeprecationWarning`: theme and text-measurement names (`diagram_theme`,
  `extract_theme_from_css`, `register_fonts`, `_text_w`, ...) resolve from core (use
  `md_doc.api`), the renderer names (`render_to_svg`, `render_to_svgs`, `process_html`, ...)
  from the plugin (use `md_doc_mermaid.render`), with an `ImportError` naming the install command
  when the plugin is missing. The private `md_doc.builders._assets._render_mermaid_to_images`
  helper is gone; builders use the fence dispatcher (`md_doc.fences`).

### Removed
- **Built-in `::: must` / `should` / `may` callouts.** They were specific to one kind of
  document. To keep them, declare them in your `_meta.yml`:
  `callouts: {must: {label: MUST, color: "#c0392b"}, should: {label: SHOULD, color: "#e07b00"}, may: {label: MAY, color: "#2e9e5b"}}`.

### Fixed
- Editor: `md-doc-edit` rejects requests whose `Host` header is not the address it listens on
  (or `localhost` / `127.0.0.1`), which blocks DNS-rebinding pages from reading the session token
  and the workspace. Listening on all interfaces (`--host 0.0.0.0`) prints a warning that the
  editor has no sign-in (#74, by Tim Lok).
- `md-doc refactor` and the editor's Shared content panel ignore a document that is a link to a
  file outside the scanned folder. Before, its text was read in as if it were part of the folder,
  and applying a match would replace the link with a file (#77, by Tim Lok).
- Editor: **Reset layout** no longer widens the sidebar when an installed plugin registers a
  dock panel. Plugin panels are no longer part of the default layout (adding one there and
  hiding it resized its neighbours); they are added the first time they are shown.
- Editor: a layout or preference changed just before a reload or close is what the next load
  shows (#134). The reloaded page's read could overtake the write sent on unload, and that write
  could overtake an older one still in flight, so the old layout came back. Unconfirmed UI-state
  writes are now journaled in local storage, laid over the server's values and resent on the next
  load, and each write carries a per-browser sequence number so the server drops one that arrives
  after a newer write.
- Running the CLI in-process (`CliRunner`, the web editor, the Python API) no longer leaves the
  `md_doc` logger changed afterwards (#138). The `--debug`/`--quiet`/`--log-level` setup set the
  level, added a stream handler bound to that run's stderr and turned off propagation for good,
  so later `caplog` tests and the caller's own log handlers saw nothing from md-doc. The logger's
  level, handlers and propagation are now put back when the command finishes.
- The Pulse example theme (`examples/blueshift/products/pulse/`) uses `#d06e18` for `h2`
  headings in PDF and Word instead of `#e67e22`, which was 2.85:1 on white, below the WCAG AA
  3:1 minimum for headings (#140). The new shade is 3.54:1, with the same hue. `md-doc lint
  examples/` no longer reports a contrast warning, and a test keeps it that way.
- PowerPoint: a top-down flowchart that would be tiny on a slide is also laid out left to right,
  and the version that fills the slide better is used.

- Mermaid flowcharts: a long edge label with no clear spot beside its line wraps onto two lines
  instead of sitting on a neighbouring line.

- Mermaid flowcharts: a drifting one-to-one chain snaps onto one line as a whole, pushing row neighbours (and lane markers) aside only as far as needed.

- Mermaid flowcharts: lane markers beside a row can give way when a node needs to straighten its link, and the room check no longer fails on a float rounding at exactly-tight spacing.

- Mermaid flowcharts: a short first run followed by a small sidestep (a loop leaving the top of a node) is straightened too.

- Mermaid flowcharts: the alignment pass can also move a node while its row neighbours give way only as far as they must, so a tight row no longer blocks a straightening move.

- Mermaid flowcharts: a line running down a lane just beside its node leaves close to the middle of the node side, so it no longer hairpins back from a far slot.

- PDF: a heading directly followed by another heading (`##` then `###`) now travels with it and the content below, so the upper one is no longer stranded at the foot of a page.

- Mermaid quadrant charts: long quadrant and axis names wrap instead of overlapping, and crowded point labels move out with a leader line instead of printing over each other.

- Mermaid flowcharts: plain `---` links between members of one group pull the members into a column, so a stack of channels no longer staircases.

- Mermaid flowcharts: tidying a route never slides a line into a node (a Web→BFF line ran through the iOS box in the layered example).

- Mermaid charts: a title wider than the chart widens the canvas instead of being clipped.

- Mermaid flowcharts: a decision only leaves by its corner when every branch toward that side can; otherwise the branches fan from the bottom in nested channels, so they never cross each other. Wide edge labels also try spots further off their line.

- Mermaid flowcharts: a group frame too narrow to hold its title beside a line widens (and its parents with it) instead of hiding the line behind a title pill.

- Mermaid flowcharts: a straight chain is straightened as one unit (no more small drifts down a long chain); `A(((label)))` double circles are supported; boxes with several labelled parallel edges grow so each label has its own line.

- Mermaid flowcharts: circle/stadium nodes given a light `classDef`/`style` fill no longer keep the white terminal label colour (unreadable); the label now contrasts with the custom fill. Near-parallel edge runs are pushed apart.
- Mermaid flowcharts: a line may cross another group's frame at a cost instead of being forced round the whole diagram (Curated zone → Consumption no longer wraps the right-hand side); decisions' branches leave by the diamond's corners and middle, and arrive in their own slots.
- Mermaid flowcharts: the branch whose target sits straight across a node leaves its middle (a decision's "Yes" drops dead straight, the others fan either side); a long edge's lane no longer steps a few pixels from rank to rank; small sidesteps and stray jogs in routes are straightened; group titles that no line can avoid sit on a pill.
- Mermaid flowcharts: loop-back edges leave one side of a node and enter the other side up the margin; lane nodes of long/back edges no longer pull real nodes out of line, so a simple chain with a loop stays in one column; the router passes through narrow gaps between nodes and is about twice as fast on dense charts.
- Mermaid flowcharts: edges sharing a node side get evenly spaced slots (centre-out comb); fan-ins and fan-outs run in nested channels so they never cross; group titles move clear of lines; pixel-sized jogs are snapped flat; group layouts are relaxed and hill-climbed so nodes line up with their neighbours.

- Mermaid flowcharts with subgraphs get a final polish: groups and their members are slid and swapped, keeping a change only when an estimate of the drawn lines improves (crossings first, then lines through unrelated nodes, bends, length). Rows of different lengths line up with the nodes they connect to and most lines run straight.

- Mermaid flowcharts with subgraphs: a group whose members have no order of their own slides along its row so each member sits directly under (or over) the node it connects to — a row of four under a row of five leaves gaps where needed, and the lines between them run straight.

- Mermaid flowcharts: an edge that is alone at both ends meets each node at the point where the two overlap, so it runs dead straight instead of jogging; detours prefer the middle of a side (or that straight-through point) and use a flank only when it avoids a clash.

- Mermaid flowcharts with subgraphs: a detoured edge can meet a node at either flank of a side as well as its middle, so several edges into one node each arrive on their own line instead of sharing one corridor and wrapping round the node.

- Mermaid flowcharts with subgraphs: group members are arranged jointly to minimise crossings (every order is tried for groups of up to six), free nodes line up with the middle of their neighbours so runs are straight instead of dog-legged, and detours are rerouted once all lines are known, keeping the path with fewer crossings, then fewer bends. Crossing another line now costs far more than a longer, cleaner path.

- Mermaid flowcharts with subgraphs: members of a group are ordered by where their neighbours in earlier groups sit, so lines between groups stop crossing over (e.g. two sources feeding two targets in the opposite order).

- Mermaid flowcharts: edges that detour around subgraph frames no longer leave or enter a node by its side (or the far face) when a top/bottom exit is available, and a group's title no longer blocks the way into its first node.

- Mermaid flowcharts with subgraphs build several times faster (the detour router now searches toward its goal and caches obstacle checks); a dense 40-node diagram dropped from ~18s to ~3s.

- Mermaid flowcharts: edges leave diamonds, circles and hexagons across a wider stretch of the outline, and nodes are placed by merging crowded neighbours into one block centred on what they want — a parent now sits over its branches instead of being pushed to one side.

- Mermaid flowcharts: an edge from a node to itself (`B -->|retry| B`) is now drawn as a small loop beside the node, with its label; it used to vanish.
- **Tall sequence, Gantt, timeline and other diagrams are no longer cut off.** A diagram that cannot be
  split between ranks is scaled to fit one page when that keeps it readable (down to 55%), in the PDF
  and in the pictures embedded in Word and PowerPoint. A sequence diagram too tall even for that is cut
  between messages — never inside an `alt`/`loop` block or while a lifeline is activated — with every
  participant repeated on each part and `autonumber` carrying on. Only a diagram that can be neither
  split nor shrunk readably (a very tall class diagram) is still warned about.
- **Split Mermaid diagrams no longer leave a blank page.** A diagram too tall for one page is cut
  into parts sized to leave room for the heading and margins beside them (not a full page each), the
  cuts are balanced so the last part is not a sliver, and a heading is kept with the first part only —
  grouping every part under the heading made a block too big for any page, which jumped ahead and left
  an empty page behind.
- **Mermaid hexagon nodes survive templating.** `id{{label}}` was read as a Jinja expression, so
  `MQ{{Message queue}}` aborted the build with a syntax error and `h{{Hex}}` drew as a plain box. Inside
  `mermaid` fences a `{{ … }}` written straight after a node id is now the hexagon shape; a standalone
  `{{ variable }}` is still a variable, in both the build and `md-doc lint`.
- **Mermaid subgraphs no longer swallow strangers.** Every diagram with a `subgraph` is now laid
  out block by block (each group arranged on its own, then the groups arranged as units), not just
  those with a group `direction` or an edge to a group. Frames can no longer overlap, hold nodes
  that are not theirs or leave their own members outside. Edges that run along the same corridor
  are fanned a few pixels apart, and a gap between ranks widens with the number of edges crossing
  it so each gets a lane.
- **Mermaid flowchart edges and labels.** Edges meeting a decision diamond, circle, hexagon or
  other non-rectangular node now each get their own entry point on its outline instead of all
  converging on one vertex; staggered lanes are spaced further apart (8px, shrinking to fit);
  a node with many edges grows along that side so every edge gets its own lane; and every edge
  label is placed by scoring spots on and beside its own line against all nodes, all other lines
  and all other labels, so a label no longer sits on a neighbour's trunk or runs off the edge of
  the drawing.

- **The default document date is when the content last changed, not today.** Without a `date`,
  PDF and Word (cover, running date, PDF metadata) now use the latest change across the
  document's body, the templates it includes and the config keys it reads: an uncommitted
  change is today, a committed one its commit date, an untracked file (or no git) its
  modification time. `SOURCE_DATE_EPOCH` still overrides; themes and `[[fields]]` never count.
  Editor previews use the real project's date. (#95)
- **A numbered list after a bullet list stays numbered.** Markdown joined a numbered list
  written straight after a bullet list (or the reverse) onto the first list, so it rendered
  as bullets. A change of marker type at the same indentation now starts a new list in PDF,
  Word, PowerPoint and the editor outline; a loose list of one type is still one list.
- **Word output no longer depends on the build machine's fonts.** A family supplied by the
  `fonts` key now counts as available to Word, as it does to the PDF: the `.docx` names that
  family instead of the machine's fallback, table column widths, code line spacing and form row
  heights are measured with those files, and charts are measured and drawn in them.
- **A quote after a callout stays outside it.** A `>` quote written straight after a `:::`
  callout was pulled into the callout's box (PDF and Word), because Markdown continues the
  previous blockquote.
- **PDF callouts match Word.** Callout text inherited the theme's italic, muted quote style in
  the PDF but was upright body text in Word; both are now upright in the body text colour.
- **Body text is no longer taken for a caption.** A paragraph that starts with a dotted
  reference, such as "Table 5.1 shows the ratios." or "Figure 1.1 in the guide …", was styled
  as a caption in Word (and listed in the List of Figures / Tables), and in the PDF a table one
  became a `table-caption` listed by `::: list-of`: the `.` inside the number counted as the
  separator. A caption now needs `:` or `.` and a space after the complete number. A caption
  written without one (`Figure 1.2 Components of …`) was only caught by accident before; add
  the separator (`Figure 1.2: Components of …`).
- **Adjacent callouts and quotes stay separate in Word.** Two `:::` callouts (or `>` quotes) in a
  row printed as one box in DOCX/DOTX, because Word joins paragraphs with the same border and
  fill. A spacer now separates them, with the PDF's gap, and a change bar stays in its own box.
- **Word honours class-qualified heading breaks.** Theme rules such as
  `.report-body h2.frontmatter { break-before: auto }` or `h3.chapter { break-before: page }`
  now apply in Word as in the PDF; before, every such heading followed the plain `h2` rule.
- **Word TOC title stays with the contents.** The page break after the cover moves onto the
  `toc_title` paragraph, which also takes the theme's `p.toctitle` style when there is one.
- **`text-transform: uppercase`** in a `p.class` rule sets Word all-caps.
- A diagram taller than a page no longer loses everything past the bottom margin (it pushed to a
  new page, leaving the one before blank, and was clipped there without a warning).
- `::: cards`: a title that wraps no longer overprints the subtitle; it pushes the subtitle and
  items down and the card grows to fit.
- `::: tiers`: text keeps a minimum size with six or more tiers (tiers grow taller to fit
  instead), and a tier with no `subtitle` has its title centred vertically.
- Tables with `<!-- col-widths -->` or `table_col_widths` never break a word in the middle: each
  column is at least as wide as its longest word, in PDF, DOCX and DOTX.
- Mermaid flowcharts no longer flip from left-to-right to top-down without a way to stop it
  (see `keepDirection` above), and long chains wrap into rows instead.
- A Mermaid `~~~` link no longer swallows the line it is on (the diagram came out missing its
  nodes, with no warning).
- A `flowchart LR` with nodes but no links lays them out in a row instead of a column.
- A sequence `rect rgb(...)` block is filled in its colour instead of a fixed tint.
- A straight flowchart edge that leaves a node off-centre has its label on the line, not beside it.
- `\bar`, `\vec`, `\overbrace` and other stretchy accents no longer fail the Word build
  (mathml2omml writes a malformed `m:groupChrPr`, now repaired).
- A page footnote that fits is no longer moved to the next page when `@footnote` uses
  fractional border, padding or margin values (a WeasyPrint rounding error, now tolerated).
- Word now finds `--mddoc-*` defaults in a shared `_theme.css` that `_docx-theme.css` imports.
- Contents page numbers (`toc_page_numbers`, list of figures/tables) were hidden by the default
  theme's `a[href^="#"]::after { content: "" }` rule; the contents selectors are now specific
  enough to win.

## [0.4.0] — 2026-10-08

### Added
- **The browser editor finds your workspaces by itself.** `md-doc-edit` with no arguments, run
  from the project, offers every folder under `workspace/` plus each remote workspace in
  `workspace/remote-workspaces.yml` (an unmounted share is shown greyed out), re-scanned on every
  load so nothing needs configuring or restarting. Each workspace is a top-level folder in the file
  tree; `md-doc-edit serve DIR` still edits a single directory. It was already fully offline: no
  CDN, with Monaco and marked served from the package.
- Documentation for every feature: new CLI reference, theming guide, Markdown reference and
  export guide; a complete key index in the config reference; and `tests/test_docs_coverage.py`,
  which fails when a config key, CLI command or option, or `--mddoc-*` property is undocumented.
- `${NAME}` references in `sync_config` are now expanded from the environment (as the docs
  already described), so credentials can stay out of `_meta.yml`.

- Deterministic rendered Word/PDF parity checks for A4 page size, header position,
  colored geometry, tables, images and short/wrapped title pages. CI retains
  measurements, generated files, page rasters, overlays and difference images.
- LaTeX math in PDF (static SVG) and DOCX/DOTX (editable Office Math),
  including inline, display and table-cell equations.
- Python, browser, PHP and Neovim regressions for the application review findings;
  clean-wheel server startup/build smoke checks and expanded CI.
- **PDF forms build-out** (insurance-application grade; full guide in
  `docs/handbook.md#forms`):
  - `?[box] … ?[/box]` — bordered field-grid construct (labels + `*hints*`
    inside cells, `|` column splits, `widths=72,28`, colspan for short rows)
    and `?[yesno: name]` Yes/No checkbox pairs.
  - `**bold**`/`*italic*` labels now render inside `?[row]`/`?[box]` cells;
    fields inside ordinary markdown tables render borderless, filling the cell.
  - `required`, `readonly`, `title` (tooltip) and `<option selected>` now
    **actually reach the PDF** — WeasyPrint drops them; md-doc patches the
    AcroForm via a `finisher` hook. `checked`, `value`, `maxlength` verified
    native. New input types `tel`/`url`; event-handler attributes rejected.
  - **`.dotx` gets real Word form fields from the same source**: text-ish
    `?[...]` → Text Form Fields, `checkbox`/`yesno` → FORMCHECKBOX,
    `select`/`radio` → FORMDROPDOWN (options included). Plain docx renders
    escaped `________` fill-ins (previously mangled by markdown bold parsing).
  - **Form linting**: unknown field types, duplicate field names (AcroForm
    links same-named fields), and `?[…]` without `pdf_forms: true`.
  - Signature fields render as a clean rule (was a dark filled bar) and stay
    on one page. Example: `examples/blueshift/clients/stormfront-inc/liability-application.md`.
- **Headerless tables.** An all-empty markdown header row (`| | |`) now
  renders as a table without a header band in every format — markdown
  requires a header row syntactically, so this is the opt-out idiom
  (previously the empty row still rendered as a theme-shaded band).
- **List spacing from CSS in Word.** `li { margin / line-height }` in the
  theme now sets Word's *List Bullet*/*List Number* style spacing — the same
  rules the PDF already reads, so tight lists can be tuned once for both
  formats (previously bullets inherited Normal's paragraph spacing and line
  height and couldn't be tightened).
- **Brand defaults from theme CSS (`--mddoc-*` custom properties).** The
  look-related config keys (header-bar colour/height/padding, cover bar and
  stripe sizes, cover footer colour, section bar colours, header logo height)
  can now be set once in the theme CSS — `:root { --mddoc-header-bar-color:
  #002a5b; … }` — instead of the base `_meta.yml`. YAML keys still win at any
  cascade level, so per-folder/per-document overrides work unchanged. Feature
  toggles and content stay YAML-only by design.
- **Word header/footer distance from CSS.** `@page { --docx-header-distance:
  8mm; --docx-footer-distance: 6mm; }` in the Word theme cascade sets Word's
  header/footer-from-edge (python-docx defaulted both to 12.7mm). Custom
  properties, so WeasyPrint ignores them and the PDF is unaffected.

- **Deck-first slide authoring schema** for `pptx` output. New layout
  directives extend the existing marker style: `<!-- slide: section -->`
  (forced divider), `<!-- slide: columns -->` with `<!-- col -->` dividers
  (2–4 columns of text/bullets/code/tables/images), `<!-- slide: stat -->`
  (big-number tiles from bullets — the bold text is the number),
  `<!-- slide: quote -->` (centred pull-quote with `— Name` attribution),
  `<!-- slide: image -->` (pictures/Mermaid fill the body, text becomes the
  caption), and `<!-- slide: center -->` (vertically centred statement).
  `background=#hex` on any directive gives the slide a solid fill, and dark
  fills flip the text to white automatically. A directive starts a new slide
  and the next heading titles it; unknown layout names degrade to the default
  content layout with a warning. Overlong slides now **shrink text to fit**
  instead of spilling off the canvas. New guide: `docs/handbook.md#slides`;
  worked example: `examples/blueshift/decks/quarterly-review.md`.

### Changed
- **Distribution.** Releases are published as GitHub Releases carrying a wheel and source
  archive (built by `.github/workflows/release.yml` when a `v*` tag is pushed); the package is not
  uploaded to PyPI. The README documents installing from a release wheel. Python 3.13 and 3.14 are
  now listed as supported, and the source archive no longer bundles the editor plugins.
- Agent instructions are now tool-neutral: `CLAUDE.md` is renamed `AGENTS.md` (root and
  `workspace/`), with a one-line `CLAUDE.md` shim that imports it so Claude Code still
  loads the same guidance. The build and the register skip `AGENTS.md`, `CLAUDE.md` and
  `GEMINI.md`, and `.gitignore` no longer hides `AGENTS.md`/`GEMINI.md`.

- Word form tables take their row heights from the PDF: the PDF builder's own table
  markup is laid out with the real theme CSS and each Word row is given that
  height as a minimum, so row pitch follows theme padding, input display and font
  sizes. Empty-input spacing follows the body font; signature fields (standalone
  and in `?[row]`) get the PDF's rule, caption and em-scaled height.
- Form PDFs: every form-control dimension is now em-based, so controls, grids,
  labels and signature rows scale with the theme's font size. Grids use the
  theme's primary colour (tinted rules, uppercase labels) and ordinary tables
  keep the report styling. A size/weight sweep test guards control alignment.
- Word export: form geometry (input line, descent relief, choice lines, cell
  input heights) scales with the theme's input/table/body font sizes and uses
  the theme's input margins; form grids follow the new PDF styling, cells that
  are blank in the PDF stay blank, page-number fields take the footer style,
  and form documents omit the running date like the PDF.

- Word export parity: CSS-measured table column widths, form controls as sized
  boxes/grids (incl. flex rows, colspans, textareas), collapsed paragraph margins,
  code line pitch, hr/blockquote/pre box models, cover z-order, header-bar slot
  widths, section-bar padding, and valid square roots in Office Math. PDF:
  multi-line `<select>` and keep-with-next wrappers no longer corrupt markup.
- **`cover_page` now defaults to `false`.** Previously a cover page was added
  unless you set `cover_page: false`; now the document starts with your content
  unless you opt in with `cover_page: true` (in the document's frontmatter or a
  parent `_meta.yml`). **Migration:** add `cover_page: true` at the folder or
  document level wherever you want the branded cover — the example projects do
  this at their `_meta.yml` root. Applies to PDF and DOCX/DOTX; `pptx` is
  unaffected.

- **DOCX cover page now mirrors the PDF cover.** The Word cover previously used
  the built-in serif *Title*/*Subtitle* styles (nothing like the PDF), a
  full-width divider, colon'd metadata, and an inline footer. It now renders an
  explicit large bold title in the theme's `$primary` colour and body font, an
  accent uppercase "REPORT" label, a short accent divider rule, colon-free
  metadata (`Prepared by {author}` / `Date {date}` with a bold body-coloured
  label + muted value), and a confidentiality footer anchored to the bottom of
  the page — matching the PDF's `_build_cover` layout.
- **PDF↔DOCX page-break & structural parity.** The docx builder now injects the
  same page breaks as the PDF builder (APPENDIX-section H2s and explicit
  `<!-- pagebreak -->`), sets *keep-with-next* on headings so they don't strand
  at a page bottom, and reads the paper **size and margins from the theme's
  `@page`** rule (A4/Letter/Legal/A3, incl. landscape) instead of hardcoding A4 —
  so both formats share the same text width and break at the same points.
  Definition lists (`term`/`:`)
  now render in docx too (bold term + indented definition). Note: exact
  page-for-page identity isn't guaranteed (WeasyPrint and Word are different
  layout engines), but declared breaks and structure now line up.

### Fixed
- **PDF builds crashed on a fresh install.** WeasyPrint 70 replaced `default_url_fetcher` with a
  `URLFetcher` class, so a clean `pip install` (which resolved the newest WeasyPrint) failed with
  `'function' object has no attribute '_fail_on_errors'` while the locked development environment
  (WeasyPrint 68.1) hid it. The offline fetcher now supports both APIs, `weasyprint` is bounded to
  `>=68,<71` (the versions exercised; fillable forms need 68+), the suite and the rendered parity
  tests pass on 68.1 and 70.0, and the CI install smoke test now builds real PDF, Word, `.dotx` and
  fillable-form documents from the installed wheel.
- `cover_text_align: center` is valid (both builders and the docs support it) but `md-doc lint`
  rejected it; the validator now accepts `left`, `center` and `right`.
- Browser editors (standalone and Filament): the CSS preview now uses the PDF theme order
  (`_pdf-theme.css`, then `_theme.css`; the Word-only `_docx-theme.css` is ignored) and inlines
  workspace-local `@import`s, so themes written as `@import '_theme.css';` preview styled. Their
  config-key highlighters gained the eight keys they were missing, and a test keeps them complete.
  The standalone editor serves `.dotx` builds with the Word template media type.
- Neovim plugin README: documented `show_winbar`, every keymap, the `_meta.yml` project-root
  fallback and the plugin's flat-YAML limitation; "four" display modes.
- `output_pdf` was documented and used in examples but ignored; the documented key is
  `output_filename`, and the examples use it.
- `md-doc lint` no longer warns about a variable used as `{{ var | default(...) }}`.

- Cover pages follow physical page dimensions in landscape and custom themes;
  bottom bands sit against the page edge. Word cover spacing and indents no
  longer inherit body layout, and PDF assets resolve from the source folder.
- Header bars support a physical `page_header_bar_offset` in both formats.
  Word reads absolute CSS spacing units and preserves image line heights.
- Workspace boundary checks reject traversal, sibling-prefix bypasses and escaping
  symlinks; HTML previews run in script-disabled sandbox frames.
- Editor saves preserve the current Monaco snapshot, reject expired/missing locks,
  and update file-switch state consistently. The standalone editor guards unsaved
  changes and keeps in-flight builds tied to their original document.
- YAML dates serialize correctly in editor config responses. Temporary builds are
  removed on failure, expiry and standalone-server shutdown.
- Incremental builds track workspace input membership, assets and external theme
  imports, including deletions. Export copies retain source config/includes/assets,
  staging names cannot collide, and local sync excludes its destination subtree.
- Word table cells retain images and missing-image alt text. Neovim uses the same
  topmost metadata root for context, single-file and workspace builds.
- Output paths use the detected project root consistently for single-file,
  subfolder and workspace builds, including relative `output_dir` settings.
- Neovim saves the current file before building it and all modified workspace
  file buffers before a workspace build; save failures cancel the build.
- Editor declares its pipeline dependency and builds with its own Python.
  Install guides document uv virtual environment setup and source installs.
- **The PDF header bar now follows the theme's side margins.** The full-bleed
  bar hardcoded the default 25/20mm left/right margins for its edge offsets
  and content padding — a theme with different `@page` side margins got a bar
  that overhung or fell short of the page edges and misaligned bar content.
- **Theme-level justify no longer fissures PDF table cells.** The
  justify-in-cells guard covered the `body_text_align` config key but not a
  theme's `body { text-align: justify }` — PDF cells still inherited justify
  while Word pinned them left. Both formats now agree for both sources.
- **Word now reads `@page` margins declared after nested margin boxes.**
  WeasyPrint themes nest `@top-*`/`@bottom-*` boxes inside `@page`; a
  `margin`/`size` declared *after* a nested box was silently dropped by the
  Word geometry parser (it truncated at the first inner brace) and Word fell
  back to the default 25/20/22/25mm margins while the PDF honoured the theme.
- **Word header/footer containers no longer inherit body typography.** The
  header/footer paragraphs picked up the theme's body line-height and
  paragraph spacing from the Normal style — a 1.6 line height + 10pt
  space-after turned a 6pt footer line into a ~30pt-tall container. Both are
  pinned to single spacing with zero before/after.
- **`<!-- col-widths -->` comments now work in PDF output.** The per-table
  column-width comment was honoured by the Word builders only; the PDF now
  applies it to the next table with the same precedence as Word (comment >
  `table_col_widths` config > untouched). The config key is also applied
  per table with a column-count check — previously its CSS hit every table
  regardless of shape, crushing the extra columns of a wider table.
  `md-doc lint` warns when a comment's width count doesn't match the next
  table's column count (both were silently ignored before).
- **Page-level justify no longer reaches into table cells.** With
  `body_text_align: justify` (or a theme's `body { text-align: justify }`),
  wrapped cell text in narrow columns stretched into rivers of whitespace.
  Table cells now default to left in both PDF and Word when the page-level
  alignment is justify; a column's own markdown alignment (`:--:` / `--:`),
  a `<div style="text-align: …">` wrapper, and left/center/right
  `body_text_align` values still cascade into cells as before.
- **Word footers/headers no longer inherit justified body text.** A theme
  with `body { text-align: justify }` sets Word's *Normal* style to justify,
  and the footer/header paragraphs (positioned by left/centre/right tab
  stops) inherited it — Word stretched the slots across the page width
  instead of centring the middle slot. Both paragraphs are now explicitly
  left-aligned. Multiline footer slots also re-tab after each soft line
  break, so the second line of a centred/right slot stays under the first
  instead of falling back to the left margin.
- **Adjacent tables no longer merge in Word.** OOXML treats consecutive
  `w:tbl` elements as a single table, so two tables authored with a blank
  line between them (e.g. an endorsement table followed by a sign/date table
  from a separate `{% include %}`) fused into one block in docx/dotx output.
  The builder now inserts a tiny spacer paragraph (2pt mark + 8pt after,
  mirroring the PDF's `table + table` 10pt gap) between consecutive tables.
- **Header-bar logos scale with the bar.** Page-header-bar logos were
  hard-capped at 8mm in both formats, looking lost inside taller brand bands.
  The default cap is now 70% of the bar height in PDF and Word alike;
  `header_logo_height` still forces an exact size.
- **PDF header-bar text no longer disappears, and the logo honours its
  position.** WeasyPrint 68.x drops flex children inside `position: fixed`
  boxes — `header_text` in a `page_header_bar` vanished and the logo ignored
  `page_header_bar_logo_position`, landing centred. The bar now lays out with
  table-cell slots (the same 35/30/35 grid as the Word header table).
- **Upgrading md-doc now invalidates existing outputs.** The incremental
  build's freshness check covered the document's inputs (source, `_meta.yml`
  cascade, theme, templates) but not the pipeline itself — so after an
  upgrade, `md-doc build` kept reporting "up to date" and fixes never reached
  the documents without `--force`. The installed package's newest mtime is now
  a build input. The Neovim plugin's *build workspace* (`<leader>mB`) also
  passes `--force` — an explicit workspace build always regenerates everything.
- **Header logos now render at the same size in PDF and Word.** The PDF drew
  margin-box logos at raw pixel size (a high-resolution logo blew out the page
  header) while Word forced every logo to 6mm — too small and inconsistent
  across contexts. Shared rule everywhere now: natural size capped at **8mm**
  tall, never upscaled; the new **`header_logo_height`** key forces an exact
  height in both formats (PDF via computed `image-resolution`, Word via
  matching picture extents). Bar and cover-bar logos follow the same
  no-upscale rule.
- **Tables from adjacent `{% include %}` templates no longer merge into one.**
  The renderer's `trim_blocks` joins fragments tightly, so two templates each
  containing a table butted together with no blank line — and markdown parsed
  the run as ONE table. The renderer now detects a second header-separator row
  inside a contiguous table run (unambiguous — a real table has exactly one)
  and re-inserts the blank line, fixing all output formats.
- **Two adjacent tables no longer render merged into one grid.** With a theme
  that sets no `table { margin }`, consecutive tables rendered flush and looked
  like a single table. A theme-independent separation rule now guarantees a gap
  (margins collapse, so themed spacing isn't doubled). `md-doc lint` also warns
  when two tables are jammed together with **no blank line** between them —
  markdown genuinely merges those into one table.
- **A `_theme.css` at the repo root now applies to documents at the root.**
  The theme resolver's directory walk excluded the repo root itself, so a
  hand-written root theme was skipped and a default `_pdf-theme.css` was
  auto-generated next to it — silently shadowing the brand theme from then on.
- **The first body H1 no longer forces a page break** (PDF + Word). With a
  letterhead include before the H1, the theme's `h1 { page-break-before:
  always }` used to strand the letterhead alone on a near-blank page 1 —
  common in forms and letters. Later H1s still start new pages.
- **`css_vars` config key (PDF)** — inject CSS custom properties on `:root` so a
  theme can keep its styling in CSS while the *asset* (or any value) is
  overridden per-document from YAML. A value ending in an image extension is
  resolved through the asset cascade and wrapped as `url("file://…")`; other
  values are injected literally. Lets you swap, e.g., a cover-bar watermark
  (`.cover-bar-bottom::after { background: var(--cover-watermark) … }`) per
  document with `css_vars: {cover-watermark: assets/logo.png}`.

- **Boolean config keys now accept string / templated values.** A quoted YAML
  value (`cover_page: "false"`) or one rendered from a Jinja variable
  (`cover_page: "{{ want_cover }}"`) arrives as a *string*, and Python's
  `bool("false")` is `True` — so the cover (or any boolean-gated feature) turned
  on when it should have been off, and `md-doc lint` errored with
  "must be true or false, got str". Booleans are now coerced correctly
  (`true/false/yes/no/on/off/1/0`, case-insensitive) after Jinja rendering, the
  linter accepts bool-like and still-templated values, and only a genuinely
  non-boolean string (e.g. `maybe`) is flagged. Applies to every boolean key
  (`cover_page`, `pdf_forms`, `section_bar`, `page_header_bar`, `cover_*`, …).

- **Single-file builds no longer abort on an unrelated file's lint error.**
  Building one document (e.g. the Neovim plugin's *build this file*) ran the
  lint pre-flight over the document's whole parent directory, so a lint error
  in a *sibling* (a WIP draft, a broken template) aborted the build and the
  file you asked for never built — while a whole-directory "workspace" build of
  a clean subtree worked. A single-file build now lints only that file; its own
  lint errors still abort as before.
- **Single-file builds in non-git projects now resolve the full config
  cascade.** `_find_repo_root` recognised only `.git` / `pyproject.toml`; in a
  project rooted by `_meta.yml` alone, building a single file (e.g. from the
  Neovim plugin's *build this file*) fell back to the document's own directory
  and silently dropped every parent `_meta.yml` — so `author`/theme/`outputs`
  went missing and `_pdf-theme.css` was written next to the doc instead of at
  the project root. It now falls back to the **topmost `_meta.yml`**, matching
  what a whole-directory build resolves.

- **Word content-fidelity gaps found by the full parity review.**
  - *Loose lists* (blank lines between items) no longer lose their bullets in
    docx — the first paragraph of a list item reuses the bullet paragraph, and
    later paragraphs render as indented continuations.
  - *Footnotes and internal/TOC links* now work in Word: `#anchor` hyperlinks
    become real bookmark jumps (headings, footnote definitions and references
    are bookmarked) with no literal `(#fn:1)` suffix, and footnote markers
    render superscript.
  - *`<sup>`/`<sub>`/`<del>`* render as superscript/subscript/strikethrough
    runs in docx instead of plain text.
  - *Markdown column alignment* (`:--:` / `--:`) is honoured in docx table
    cells, and hyperlinks inside cells are clickable instead of losing their
    URL.
  - *Tables and code blocks stay on one page* in Word (`cantSplit` rows,
    `keepLines` code paragraphs), matching the PDF theme's
    `page-break-inside: avoid`.
- **Config keys that only one format honoured.**
  - `--theme` / `pdf_theme` now restyles Word and PowerPoint typography too
    (previously only the PDF and Word's page geometry), so one override drives
    all formats.
  - `body_text_align` now applies to the PDF (previously Word-only).
  - `cover_text_align` and `cover_footer_line: false` now work in the PDF
    (the cover classes previously had no CSS behind them); `center` is now a
    supported cover alignment in both formats.
  - `page_header_bar_logo` now beats `header_logo` inside the page header bar
    in both formats (PDF previously preferred `header_logo`, Word the
    opposite).
  - `cover_background` is documented as PDF-only (Word has no per-page fill).

### Removed
- Shipped-feature planning records (`docs/superpowers/`, `docs/pdf-forms-plan.md`), the unreferenced
  `docs/_theme.example.css` (`md-doc theme init` generates a theme), and dead code in the
  builders. `docs/sample-parity-audit.md` became the evergreen `docs/handbook.md#word-and-pdf`, and the
  sample documents moved from `docs/examples/` to `examples/starter/` so `docs/` holds only docs.

## 0.3.0 — 2026-07-02 (never tagged; shipped in 0.4.0)

### Added
- **PPTX (PowerPoint) output** via a new `python-pptx` builder. `outputs: [pptx]`
  or `md-doc build --format pptx` segments Markdown into slides — first H1 (or
  `title`) → title slide, later H1s → section slides, each H2 → a content slide;
  `<!-- slide -->` forces a break and `<!-- notes: … -->` adds speaker notes.
  Bullets (with nesting), tables, images, code, blockquotes, and Mermaid
  diagrams (as PNGs) are supported. New keys: `slide_split`, `slide_size`,
  `pptx_template`.
- **Theming parity** across PDF / docx / pptx: slides apply the full CSS theme
  palette — heading colours (H1/H2), body colour + font family, strong/em/code
  colours, blockquote styling, and table header + alternating-row colours —
  from the same `_pdf-theme.css`/`_theme.css` cascade the other builders use.
  (Font *sizes* stay slide-appropriate rather than inheriting print pt sizes.)
- `md-doc doctor` now also checks `python-pptx`.

### Changed
- Shared image/Mermaid helpers extracted to `md_doc/builders/_assets.py` and
  reused by the docx and pptx builders.
- Sync and register now include `.pptx` (and `.dotx`) outputs.

### Fixed
- Mermaid flowchart nodes with **unquoted** labels (`A[Plan]`, `A(Go)`, `A{Q}`,
  etc.) now parse and render — previously only quoted labels (`A["Plan"]`) were
  recognised, so unquoted nodes were dropped and layout crashed with a
  `KeyError`. Affects all builders (PDF/docx/pptx).

## 0.2.0 — 2026-07-02 (never tagged; shipped in 0.4.0)

Major reliability, parity, and hardening release.

### Added
- **PDF ↔ Word parity**: the docx/dotx builders now match the PDF builder for
  section heading bars, body images, Mermaid diagrams (rasterized to PNG via the
  optional `cairosvg` / `[mermaid]` extra), three-slot footers with `{page}` /
  `{pages}` fields, standalone header text/logo, nested-list indentation, and a
  richer cover page. `table_col_widths` now also applies to PDF output.
- **`md-doc doctor`** — preflight that checks the Python version, core imports, a
  live WeasyPrint render (surfaces missing system libraries with install hints),
  and reports optional extras (s3/azure/mermaid).
- **Config schema validation** wired into `md-doc lint` and the build pre-flight:
  warns on likely typos of reserved keys and errors on wrong-typed/enum values,
  while leaving custom Jinja-variable keys alone.
- **Incremental builds** (skip outputs newer than source/config/theme/templates;
  `--force` to override) and **parallel builds** (`--jobs N`).
- `[mermaid]` optional dependency extra (`cairosvg`).

### Changed
- **Resilient sync**: each file uploads independently with bounded retry and
  backoff; a partial failure reports an uploaded/failed summary and exits
  non-zero instead of aborting silently. Local copies are atomic.
- **Concurrency-safe export** staging (unique per-run temp dir).
- Document bodies render in a Jinja2 sandbox (blocks build-time code execution).
- CI now type-checks with mypy as a gate, enforces a coverage floor, and installs
  the WeasyPrint/cairo system libraries.

### Fixed
- Numerous correctness bugs from the code review: `md-doc extract` crash,
  `export: true` no longer optional, `output_filename`/`export_filename` output
  placement, Mermaid ER attributes / full-circle pie & donut / subgraph edge
  members, frontmatter without a trailing newline, and CSS/HTML injection vectors
  in the PDF builder (colors, footer/header strings, form-field attributes).

[Unreleased]: https://github.com/gregshallardau/md-doc-pipeline/compare/v0.4.0...HEAD
[0.4.0]: https://github.com/gregshallardau/md-doc-pipeline/releases/tag/v0.4.0
