# AGENTS.md

This file provides guidance to AI coding agents (Claude Code, Codex, Gemini CLI, Cursor, Copilot and others) when working with code in this repository. Tool-specific files such as `CLAUDE.md` only import it.

## Repo layout

```
workspace/          ← all live client/company projects go here
  acme/
  blueshift/
examples/           ← reference examples, not production documents
md_doc/             ← pipeline source code (the core; never imports plugins/)
plugins/            ← optional plugins; Python ones are uv workspace members
  swatches/         ← the example plugin (imports only md_doc.api)
  llm/              ← LLM-assisted authoring (md-doc ai, <!-- ai: -->, editor assistant)
tests/              ← core tests (plugin tests live in plugins/<name>/tests/)
```

Build a specific company: `md-doc build workspace/acme/`
Build everything: `md-doc build workspace/`

`md-doc build` without a path defaults to `.` (current directory) — run from a project folder or pass the path explicitly.

## Branch names

Never use auto-generated branch names (for example `claude/<adjective>-<name>-<hash>` or
`codex/...`). Every branch is named `<type>/<short-kebab-description>`, where the type says
what the work is:

| Type | Use for |
|------|---------|
| `feature/` | New user-facing capability |
| `fix/` | Bug fix |
| `refactor/` | Restructuring with no behaviour change |
| `docs/` | Documentation only |
| `test/` | Tests only |
| `chore/` | Tooling, dependencies, CI, housekeeping |

Examples: `feature/llm-integration`, `refactor/plugin-architecture`, `fix/docx-table-spacing`.
If your tool or harness starts you on an auto-named branch, create a correctly named branch
before your first commit and push only to that one.

## Working the backlog

Work is tracked as GitHub issues. When asked to "work through the issues" (or pick up the next
one):

1. **Pick:** the earliest open milestone (`M1`, then `M2`, ...), then the lowest priority label
   (`P0` before `P1` before `P2` before `P3`), then the oldest issue. Skip umbrella issues
   (they only group sub-issues; work their sub-issues) and anything already assigned or with an
   open PR.
2. **Skip `needs-decision`:** those issues have open questions only the owner can answer. Don't
   guess. List the questions and ask. Likewise, stop and ask whenever an issue marks something as
   open or undecided.
3. **Branch:** one issue per branch, named with the rule in [Branch names](#branch-names) plus the
   issue number: `<type>/<issue#>-<short-kebab-description>`. Take the type from the issue's
   label (`feature`, `fix`, `refactor`, `docs`, `test`, `chore`), e.g.
   `test/100-golden-outputs`, `fix/87-chart-data-paths`. Branch from the latest `master`.
4. **Scope:** only what the issue asks. Note anything else you find as a new issue rather than
   fixing it in the same branch.
5. **Finish:** tests and docs updated in the same change (see [Documentation](#documentation)),
   `uv run pytest`, `ruff`, `black --check` and `mypy` passing, then open a PR that says
   `Closes #<issue>` and summarises what changed and anything left open. One PR per issue. The
   owner reviews and merges; never merge your own PR.

## Commands

```bash
# Install dependencies (uses uv package manager)
uv sync --group dev

# Lint (fast pre-build check)
uv run md-doc lint workspace/acme/           # lint one company
uv run md-doc lint workspace/                # lint everything

# Build
uv run md-doc build workspace/acme/          # one company
uv run md-doc build workspace/               # all workspace projects
uv run md-doc build workspace/acme/ --format dotx  # merge templates only
uv run md-doc build workspace/acme/ --format pptx  # PowerPoint slide deck
uv run md-doc build my-doc/ --theme path/to/_pdf-theme.css  # one-off theme override
uv run md-doc build workspace/               # incremental: skips docs whose output is newer
                                             #   than the source, config, theme and templates
uv run md-doc build workspace/ --force       # rebuild everything, ignoring the freshness check
uv run md-doc build workspace/ -j 8          # build up to 8 documents in parallel
uv run md-doc build workspace/acme/ --stages  # per-stage status, time, plugin, warnings
uv run md-doc build workspace/acme/ --allow-command-hooks  # run build_hooks commands this once
uv run md-doc build workspace/ --skip diagrams  # turn a stage off (lint, diagrams); --no-lint = --skip lint

# Scaffold
uv run md-doc new folder clients/acme --in workspace/blueshift/  # new folder + _meta.yml
uv run md-doc new doc proposal --in workspace/blueshift/clients/acme/  # new .md

# Plugins and optional features (one uv sync that keeps what is installed)
uv run md-doc setup                          # checklist, then md-doc doctor
uv run md-doc setup --with mermaid,charts    # non-interactive (also --without, --all)
uv run md-doc plugins list                   # what the checkout offers, what is installed
uv run md-doc plugins install llm            # also: remove NAME, status, --dry-run

# Fields
uv run md-doc fields workspace/blueshift/clients/acme/  # show available [[fields]]

# LLM integration (llm plugin; off unless llm: true; connection in ~/.config/md-doc/llm.yml)
uv run md-doc ai ping
uv run md-doc ai draft notes.txt -o workspace/acme/report.md [--as deck|letter|form|template]
uv run md-doc ai review workspace/acme/proposal.md     # suggestions as CriticMarkup
uv run md-doc ai fix workspace/acme/                   # fix lint issues
uv run md-doc ai ask workspace/acme "question"         # read-only
uv run md-doc ai agent workspace/acme ["instruction"]  # full agent / interactive
uv run md-doc build workspace/ --ai-refresh            # regenerate <!-- ai: --> directives

# Theme
uv run md-doc theme init workspace/acme/     # full branded theme
uv run md-doc theme override workspace/acme/clients/stormfront/  # colour override

# Export (scan for export: true in frontmatter, build, collect outputs)
uv run md-doc export /path/to/vault              # scan vault, output to vault/Exports/
uv run md-doc export -w acme                 # named workspace (same as build -w)
uv run md-doc export -w acme -o /output      # workspace + custom output dir
uv run md-doc export /path/to/vault -o /output   # custom output directory
uv run md-doc export /path/to/vault --tag cheatsheet  # filter by tag
uv run md-doc export /path/to/vault --format pdf  # force format (default: per-doc)
uv run md-doc export /path/to/vault --no-symlinks # copy files instead of symlinks
uv run md-doc export /path/to/vault --dry-run    # show what would be exported

# Other
uv run md-doc doctor             # Check Python, deps, WeasyPrint system libs, optional extras
uv run md-doc sync [PATH]        # Push outputs to remote storage
uv run md-doc register [PATH]    # Generate document registry

# Global logging (place BEFORE the subcommand)
uv run md-doc --debug build workspace/   # verbose: config/theme warnings + per-doc timing
uv run md-doc --quiet build workspace/   # errors only  (also: --log-level debug|info|warning|error)

# Tests
uv run pytest                    # All tests
uv run pytest tests/test_renderer.py -v  # Single file
uv run pytest tests/test_golden.py --update-golden  # approve intended PDF/DOCX output changes
                                 #   (docs/handbook.md#word-and-pdf-golden-outputs)

# Linting / formatting
uv run ruff check .
uv run black --check .
uv run mypy md_doc/

# Plugins (see "Plugins" under Architecture)
uv sync --group llm                          # the llm plugin is opt-in; lint-imports needs every plugin
uv run lint-imports                          # core never imports plugins/; plugins import only md_doc.api
uv run pytest plugins/swatches/tests -o addopts="--import-mode=importlib"  # one plugin's tests
uv sync --no-default-groups --group dev      # core only (CI's no-plugins job), then:
uv run --no-sync pytest tests/
```

## Documentation

Every user-facing feature must be documented before it ships. Where things live:

| Topic | File |
|-------|------|
| Install and first steps | `README.md`, `docs/handbook.md#getting-started` |
| Every command, option, env var, remote workspaces | `docs/handbook.md#commands` |
| Every config key (with a complete key index) | `docs/handbook.md#configuration` |
| Writing documents, variables, includes, page breaks, maths | `docs/handbook.md#authoring`, `docs/handbook.md#markdown` |
| Themes, `--mddoc-*`, `css_vars`, what Word reads, form styling | `docs/handbook.md#themes` |
| Fillable forms | `docs/handbook.md#forms` |
| Slides | `docs/handbook.md#slides` |
| Export and extract | `docs/handbook.md#exporting`, `docs/handbook.md#extracting` |
| Word/PDF parity and known differences | `docs/handbook.md#word-and-pdf` |
| Accessibility (alt text, tagged PDF, lint checks, `lang`, contrast) | `docs/handbook.md#accessibility` |
| Troubleshooting, Python API | `docs/handbook.md#troubleshooting`, `docs/handbook.md#python-api` |
| Agent-assisted authoring | `docs/handbook.md` |
| Workspace setup and theme maintenance | `docs/handbook.md#workspace-setup`, `docs/theme_upgrade.md` |
| Plugins: installing, the API, writing one | `docs/handbook.md#plugins`, `plugins/<name>/README.md` (short, links to the handbook) |
| Agent skills pack (task recipes) | `.agents/skills/*/SKILL.md` (hand-written); `references/` generated |

`.agents/skills/` splits the handbook into task-sized Agent Skills. The `SKILL.md` recipes are
written by hand; every `references/*.md` file is generated from `docs/handbook.md` and
`docs/theme_upgrade.md` by `tools/build_skills.py` — never edit those directly. After changing
the handbook run `uv run python tools/build_skills.py`; a new top-level handbook section must
also be added to `PACK` in that script. `tests/test_skills_pack.py` fails when the references are
stale, a handbook line is in no skill, a top-level handbook section starts no `PACK` span, or a
recipe links to a missing file. Update a recipe when a
feature changes the workflow it describes.

`tests/test_docs_coverage.py` fails when a config key, CLI command or option, or `--mddoc-*`
property is undocumented, when a guide is not linked from the README, or when a relative link in
the docs is broken. Update the docs in the same change as the feature.

## Architecture

md-doc-pipeline converts Markdown files into PDF/DOCX documents with cascading configuration, Jinja2 template composition, and pluggable cloud sync.

### Field syntax (`.dotx` output)

`[[field_name]]` in Markdown source becomes a Word field in `.dotx` output. This is intentionally distinct from Jinja2 `{{ }}` so both can coexist:

```markdown
Dear [[contact_name]],          ← Word field in .dotx (type set by dotx_field_type)
This is version {{ version }}.  ← resolved from _meta.yml at build time
```

Field type is controlled by `dotx_field_type` in `_meta.yml`:
- `"form"` (default) — Word Text Form Field with Bookmark = field name. Directly fillable in Word, no mail merge needed.
- `"merge"` — Classic `«MERGEFIELD»`. Requires a data source and mail merge run.

### Cover page config

```yaml
cover_page: false  # default — applies to pdf and dotx; set true to add a cover
```

### Core pipeline (per document)

Every step below is a named **build stage** (`md_doc/stages.py`: `config` → `lint` → `render` →
`review` → `directives` → `diagrams` → `html` → `layout` → `finish` → `write`). Builders open
and close stages with `stages.begin(name)` / `.end()`; `fences.py` times each plugin as a
`diagrams` entry; `cli._build_document` wraps each document in `stages.run()` and returns its
events as `result["stages"]`. `--stages`, `--skip`, `build_stages` and `--debug` timing all read
that one stream (`md_doc.api.subscribe_stages` for other tools). Only `lint` and `diagrams` are
skippable (`stages.SKIPPABLE`). Full mapping per format: `docs/handbook.md#commands-build-stages`.

**Build hooks** (`md_doc/hooks.py`; guide: `docs/handbook.md#commands-build-hooks`). The
`build_hooks` config key (event → hook name → `true` | `false` | `{hook: NAME}` |
`{run: COMMAND, shell, timeout, required}`; `config.py` merges it per event and per name via
`hooks.merge_levels`) names what runs at `pre_build`, `before_`/`after_` each stage from `render`
to `write` (not `config`/`lint`), and `post_build`, once per document. `cli._build_document`
builds a `HookRunner` in the `config` stage (`HookConfigError` fails the document), puts it on
the stage run (`Run.hooks`) only for stale documents, and runs `pre_build`/`before_render`
(which may change a copy of the config, passed to `render(config=…)`, and the source, via
`source_transform`; the up-to-date signature keeps the written config), `after_render`, one
`begin_format`/`end_format` per output, and `post_build`. Format events need no builder code:
`StageHandle.__init__` calls `run.hooks.stage_begins(name)`, which runs the `after_` hooks of
earlier entered stages and the stage's `before_` hook; `stages.skipped` marks a stage skipped.
The one builder call is `hooks.after_html(html)` (PDF: the whole page; Word: the walker's HTML;
pptx observes only). Plugin hooks (`Plugin.build_hooks`, a function or `BuildHook(run, events=)`,
given a `HookContext(DocumentContext)` with `set_config`/`set_source`/`set_html` allowed only at
`hooks.CHANGE_POINTS`) run only when named, in plugin load order, then command hooks in cascade
order. Before/pre failures raise `HookError` (the document fails); after/post failures warn
unless `required`. Command hooks run via `subprocess` (`shlex.split`, no shell unless `shell:
true`, cwd = the document's folder, `MD_DOC_*` env, 60 s timeout) only in `build` mode and only
under a root in the user file `~/.config/md-doc/hooks.yml` (`MD_DOC_HOOKS_CONFIG`,
`trusted_workspaces`) or with `--allow-command-hooks`; `trusted_workspaces`/`allow_command_hooks`
in project config is an error (`hooks.USER_ONLY_KEYS`). Each hook is a `hook:<event>` stage.
`md-doc export` runs no hooks yet. Tests: `tests/test_build_hooks.py`.

1. **Config resolution** (`config.py`) — walks filesystem from repo root to document directory, shallow-merging each `_meta.yml` encountered; document YAML frontmatter has highest precedence. Repo root is auto-detected via `.git/` or `pyproject.toml`.

2. **Rendering** (`renderer.py`) — strips frontmatter (preserved verbatim), processes Markdown body through Jinja2. Template fragment search order: doc dir → `doc/templates/` → ancestor `templates/` dirs (deepest first) → repo-root `templates/`. A custom `_MarkdownLoader` handles `{% include %}` resolution.

3. **Building** (`builders/`):
   - `pdf.py` — Markdown → HTML → PDF via WeasyPrint. Theme cascade: at each directory level (doc dir → ancestors → repo root) looks for `_pdf-theme.css` first, then `_theme.css` (shared base). Auto-generates `_theme.css` at repo root if nothing found anywhere. Extracts first H1 as cover page title when `cover_page: true`. Key call: `weasyprint.HTML(...).write_pdf(path)`.
   - PDF forms — Add `pdf_forms: true` to any document's frontmatter or parent `_meta.yml` to produce interactive fillable PDFs. The standard `pdf.py` builder passes `pdf_forms=True` to WeasyPrint 68.x, which natively supports AcroForm fields. HTML `<input>`, `<select>`, `<textarea>` elements become real interactive fields. Output file gets a `-form` suffix: `onboarding.md` → `onboarding-form.pdf`. See `workspace/AGENTS.md` for authoring guidance.
   - `docx.py` — Markdown → HTML → python-docx Document via a custom `_DocxBuilder` HTML walker. For copy-to-email use. Just before saving, `_ooxml_order.normalize_document` puts the children of every `w:pPr`/`w:rPr`/`w:tblPr`/`w:tcPr`/`w:sectPr`/border/margin container and `w:settings` into ECMA-376 schema order and drops repeated singletons (the last one wins) — Word refuses a file with misordered properties even though LibreOffice opens it, so hand-built `pPr.append(...)` is safe but must not be relied on for order. `tests/test_docx_schema_order.py` guards this. Word theme cascade: at each directory level looks for `_docx-theme.css` first, then `_theme.css` (shared base), then `_pdf-theme.css` (legacy fallback). CSS `@import` in any of these files is resolved by `docx_theme.parse_css_for_word`. **PDF↔DOCX visual parity:**
     - *Page breaks* — the docx builder injects the *same* page breaks the PDF builder does (explicit `<!-- pagebreak -->` via `_inject_page_breaks`, orientation sections via `pagination.inject_section_breaks`), honours custom theme page-break rules (default themes do not force heading or APPENDIX breaks), sets *keep-with-next* on headings, and uses matching paper/margin geometry parsed from the theme's `@page` — so both formats break at the same declared points. (Exact page-for-page identity isn't guaranteed: WeasyPrint and Word are different layout engines.)
     - *Adjacent tables* — Word merges back-to-back `w:tbl` elements into one table, so the builder inserts a tiny spacer paragraph (2pt mark + 8pt after, mirroring the PDF's `table + table { margin-top: 10pt }`) between consecutive tables.
     - *Adjacent blockquotes/callouts* — Word joins consecutive paragraphs with identical `w:pBdr`/`w:shd` into one box, so `_finish_blockquote` inserts an unboxed spacer paragraph (2pt mark, exact line height = the larger of the two collapsed margins) between back-to-back blockquotes and zeroes both boxes' outer spacing; the spacer also stops `apply_change_bars` spreading a bar into the next box.
     - *Cover page* — mirrors the PDF cover element for element: the top bar/stripe are floating tables at the physical page edges (the PDF cover uses `@page cover { margin: 0 }`), the bottom bar is an in-flow full-bleed band exactly where the PDF lays it out, label/title/divider/meta use the PDF's sizes and colours (divider is `$primary`), `cover_logo`/`cover_bar_logo`/`cover_bar_position`/`cover_stripe`/`cover_footer_line` are honoured, author/date fall back to the same defaults as the PDF, and the cover footer is a text frame ~14mm from the page bottom. With `cover_page: false` the leading H1 stays in the body as a Heading 1 (same as the PDF).
     - *Headers & footers* — headers/footers are suppressed on the cover via Word's *different first page* (the PDF does this with `@page cover`); with no `footer_*` config the theme's default `@page @bottom-*` boxes (org name, running date, `Page N of M`) are parsed from the CSS and rendered as the Word footer with live PAGE/NUMPAGES fields; `page_header_bar` renders full-bleed at the physical page top with 8pt regular text and multi-logo slots, and drops the footer rule exactly like the PDF.
   - `dotx.py` — Extends `_DocxBuilder`; converts `[[field_name]]` markers to Word fields (Text Form Fields by default, MERGEFIELDs if `dotx_field_type: merge`). Patches the saved file's ZIP content type from `.docx` → `.dotx`. Applies Word CSS theme via the same cascade as `docx.py`.
   - `pptx.py` — Markdown → HTML → python-pptx presentation. Unlike the flowing builders, it **segments** the document into slides: the first H1 (or `title`) → title slide, later H1s → section slides, each H2 → a content slide; `<!-- slide -->` forces a break and `<!-- notes: … -->` attaches speaker notes. `slide_split` (`h2` default | `h1` | `marker`) selects the strategy. Reuses the shared image helpers in `builders/_assets.py` (`_resolve_asset`, `_svg_to_png` — extracted so docx and pptx share them); Mermaid and other plugin fences arrive through `fences.render_images`. Theme colours/fonts come from the same CSS cascade (`resolve_docx_theme`); an optional `_pptx-template.pptx`/`.potx` (via `pptx_template`) is used as the base for brand master slides.
   - `pdf_features.py` — everything WeasyPrint offers beyond the basic HTML → PDF call, one config key each (full list and guide: `docs/handbook.md#pdf-features`). `pdf.py` calls it in four places: `expand_directives` (Markdown `<!-- columns: N -->` / `<!-- grid: N -->` blocks), `postprocess_html` (page footnotes, cross-reference classes, contents levels), `feature_css` + `head_meta` + `font_face_css` inside `_build_html` (bookmarks, typography, numbering, running titles, duplex, chapter breaks, marks/bleed, `<meta>` tags, `@font-face`), and `render_options` for `write_pdf()` (PDF variant, tags, attachments, image/size options, XMP). `_write_pdf` passes a `FontConfiguration`; a `finisher` chain runs the forms patcher and the `pdf_layout_check` inspection of the `Document`. Keep `_write_pdf`'s `options` dict to genuine WeasyPrint options — the web editor forwards it untouched. New core keys must also go in `config_schema.py` (`KNOWN_KEYS`, plus `BOOL_KEYS` / `ENUM_KEYS` / `INT_KEYS`), the handbook key index, and the editor's `tokenizers.js`; a plugin's keys are `ConfigKey`s in its own `Plugin.config_keys` and go in the handbook key index (`tests/test_docs_coverage.py` reads them from `plugins/`).

   - `critic.py` — CriticMarkup (`{++ ++}`, `{-- --}`, `{~~ ~> ~~}`, `{== ==}`, `{>> <<}`). Each builder calls `critic.prepare(body, config, fmt)` right after stripping frontmatter; `review_markup` (`accept` default | `reject` | `show` | `simple` | `hybrid`, CLI `--review`) resolves the marks, or in `show` mode turns them into `<ins class="critic-ins">`/`<del class="critic-del">`/`<mark class="critic-hl">`/`<span class="critic-comment" data-comment=…>`. PDF styles those (`margin_notes` groups the comment/change anchors of each block (`p`/`li`/heading/`tr`, via `_owner_spans`) into one absolutely positioned `.critic-card` (a `.critic-margin-note`) of `.critic-entry` rows, each with a swatch in the item's colour (`critic-c1`..`c10`, assigned in document order by `_Palette`; a highlight and its comment share one) with a tint on the text or a `.critic-tick` where there is none; with comments, `review_page`/`review_page_css` widen the page by `COLUMN_MM` and the PDF is scaled back with `zoom` so the document shrinks while the text area and page breaks stay identical, and `spread_margin_notes` (a measuring pre-render, via `pdf._measure_layout`; `_place_notes` centres each colliding stack on its anchors) separates colliding cards; `legend_html` sits above the text area, outside the placement; Word gets `legend_text` as a plain first paragraph); `_DocxBuilder` turns them into real `w:ins`/`w:del`, highlights and Word comments (table cells fall back to formatting); `pptx` treats `show`/`simple`/`hybrid` as `accept`; Word treats `hybrid` as `show` (`mode_for`). `hybrid` applies the changes with `<span class="critic-chg">` highlights, bar markers and `critic-change-note` anchors that `margin_notes` turns into colour-matched review-column notes (a deleted line's anchor rides on the line above). `simple` applies the changes and drops `<span class="critic-bar">` markers (PDF: `mark_changed_blocks` tags the block — paragraph, li, heading, `tr`, or the whole blockquote — `critic-changed`, and `pdf_features.change_bars_finisher` draws a bar in the right margin from each block's laid-out extent; Word: `_DocxBuilder.apply_change_bars` adds a right paragraph border after the document is built, and a right cell edge for table rows). `review_exports` (cli `_review_variants`) builds one suffixed file per variant. `extractors.py` reverses it for `.docx` (revisions → marks).

4. **Plugins and fences** — `md_doc/plugins/` is the registry: `Plugin` objects found through the `md_doc.plugins` entry-point group on first use (`registry()`), plus the built-in in `plugins/builtin.py` (charts, which still lives in core). Phase-1 hooks: fence renderers by language (`render(source, RenderContext) -> [Figure] | None`), `ConfigKey`s (validated by `config_schema`; `merge="append"` is applied by `config._merge_config`), and lint rules (run by `linter.lint_file`). `md_doc/fences.py` is the single fence dispatcher every builder calls (`render_html` for PDF, `render_images` for docx/dotx/pptx, which appends PNGs to the shared `mermaid://N` picture list); a fence of a known plugin that is not installed stays code, with one build warning and a lint warning naming the plugin (`KNOWN_FENCES`/`INSTALL_HINTS`). `md_doc/api.py` is the versioned plugin API (`API_VERSION`); plugins import only it (import-linter contracts in `pyproject.toml`, `tests/test_plugin_boundary.py`). The shared theme, design tokens and text measurement are core: `md_doc/diagram_theme.py` (`diagram_theme`, `extract_theme_from_css`, `_tokens`, `_text_w`, `register_fonts`). Plugins are installed with `uv sync` through dependency groups, never extras, so the released core wheel names no plugin (`tools/check_core_wheel.py`, `tests/test_core_wheel.py`). First-party plugins: `plugins/mermaid` (`md_doc_mermaid`, in the default install through the `plugins` group), `plugins/llm` (`md_doc_llm`, opt-in: `uv sync --group llm`, not in the `plugins` group) and `plugins/swatches` (the example). New Python plugin: add it to `[tool.uv.workspace] members`, a dependency group (and the `plugins` group, unless it is opt-in like `llm`), `[tool.uv.sources]`, both import-linter contracts and the CI `plugin` matrix. Guide: `docs/handbook.md#plugins`.

   **Extension points** (optional `Plugin` fields, additive to API 1; guide: `docs/handbook.md#plugins-extension-points`). `commands` (Click commands or zero-argument factories) are mounted by `plugins/cli.py`'s `PluginGroup`, the `md-doc` group class: core names are answered first and never trigger plugin discovery, a clash with a core command is refused with a warning. `build_options` (`BuildOption`) are added to `build`/`export` by `PluginOptionsCommand.get_params`; `invoke` moves their values out of the Click kwargs into `ctx.meta` (`option_values()`), and `_build_document(plugin_options=…, render_mode=…)` passes them to `render()` (pickled to `-j` workers); `forces_rebuild` sets `--force`. `jinja_globals` and `directives` run inside `renderer.render(mode=, options=, plugin_state=)` through `plugins/source.py`: globals are `_PluginGlobal` proxies (a config key of the same name wins) called as `fn(DocumentContext, *args)`; directives (`<!-- name opt=v: arg -->`, optional `<!-- /name -->` block) are expanded on the Jinja output before Markdown, outside fenced code, and fail the render with `DirectiveError`; each call is timed as a `render` stage under the plugin's name (`stages.stage("render", plugin=…)`), as fences are under `diagrams`. One `DocumentContext` per plugin per render (`state` dict shared by its globals and directives). Render modes: `build` (CLI build/export, side effects allowed), `preview` (default; editor previews via `worker.py`, `api.render_document`), `lint` (`md-doc lint --render`); plain lint only checks directive syntax (`source.directive_problems`) and treats plugin globals as defined. `doctor` hooks get a `DoctorReport` (`_doctor_plugins`). `editor` (`EditorExtension`) is read by `md-doc-web-editor/md_doc_web_editor/extensions.py`: routes mounted at `/api/plugins/<name>/` (the server middleware requires the session token on every method there), `static_dir` at `/static/plugins/<name>/` (mounted before `/static`), `preview_files` copied by `snapshots.make_snapshot`; `static/plugin-host.js` loads the scripts before the panel layout is restored and gives them `window.MdDocEditor` (`registerPanel`, `registerCommand`, `addTokens` → `tokenizers.js` `addMdDocTokens`, `fetch`, `on("file"|"preview")`). Tests: `tests/test_plugin_extensions.py`, `md-doc-web-editor/tests/test_editor_extensions.py` (demo plugin in `md-doc-web-editor/tests/demo_plugin`), `tests/browser/plugins.cjs`.

5. **Mermaid diagrams** (the `mermaid` plugin: `plugins/mermaid/md_doc_mermaid/render.py`, fence glue in `fence.py`, tests in `plugins/mermaid/tests/`) — fenced `mermaid` code blocks in Markdown are rendered to inline SVGs during the PDF build (PNG pictures in Word/PowerPoint), through the fence dispatcher. Pure Python — no external rendering service required. The plugin imports only `md_doc.api`; core never imports it. `md_doc/mermaid.py` is a deprecated re-export shim (`DeprecationWarning`, removed in the next minor release) that resolves theme names from `diagram_theme` and the rest from the plugin by name. Without the plugin a `mermaid` fence stays a code block with a build warning and a lint warning (`uv sync --group mermaid`). Supported diagram types (also `bpmn`, BPMN 2.0, and many more — see the handbook):
   - `flowchart`/`graph` — directed graphs with 8 node shapes (rect, diamond, stadium, rounded, circle, cylinder, hexagon, subroutine), edge styles (solid `-->`, dotted `-.->`, thick `==>`, no-arrow `---`), pipe labels (`-->|label|`), and subgraph grouping
   - `pie` — pie charts with title, labelled slices, percentage labels, and legend
   - `donut` — donut charts (same data as pie, with centre hole and total label)
   - `bar` / `xychart-beta` — bar charts with x-axis labels, y-axis scale, value labels
   - `gauge` — gauge/meter with arc, value display, min/max labels
   - `sequenceDiagram` — sequence diagrams with participants, solid/dashed arrows, and labels
   - `timeline` — vertical timelines with period labels and event cards
   - `gantt` — Gantt charts with sections, task bars, durations, and dependencies
   - `mindmap` — hierarchical mind maps with root, branch, and leaf nodes
   - `erDiagram` — entity-relationship diagrams with entities, attributes, and relationship lines
   - `stateDiagram` / `stateDiagram-v2` — state diagrams with states, transitions, start/end markers
   - Diagram colours come from the document's merged theme CSS (`@import`s followed; the later declaration wins), via `diagram_theme.extract_theme_from_css`: primary/accent/text/muted/font from `h1`/`h2`/`body`/`h3`, or explicit `--mddoc-diagram-primary|accent|text|muted|font|surface|mode` custom properties; colours may be hex, `rgb()`, `hsl()`, names or `var()`. Chart series start from the brand colours (`--mddoc-diagram-palette` sets them; `default` keeps the validated palette). PDF, DOCX and PPTX all read the merged CSS (`docx_theme._load_css_with_imports`). Full guide: `docs/handbook.md#themes-diagram-colours`

6. **LLM integration** (the `llm` plugin: `plugins/llm/md_doc_llm/`, off unless `llm: true`; guide: `docs/handbook.md#llm`) — stdlib-only, built entirely on the extension points above; core and editor contain no LLM code.
   - `__init__.py` builds the `Plugin` (light: everything else is imported lazily): `commands={"ai": …}` (`cli.py`), `BuildOption("--ai-refresh", forces_rebuild=True)`, the `ai` Jinja global and block directive (`generate.py`), `config_keys` (`llm*` and `brief`), `lint` (`lint.py`), `doctor` (`doctor.py`) and an `EditorExtension` (`editor.py` routes, `static/assistant.js`/`.css`, `preview_files=(".md-doc/ai-cache/*.json",)`).
   - `settings.py` — `resolve_settings(project_config, overrides)`: defaults < `~/.config/md-doc/llm.yml` (`MD_DOC_LLM_CONFIG`) < project cascade < `MD_DOC_LLM_*` env < CLI flags. **Security rule:** `CONNECTION_KEYS` (`llm_provider`, `llm_base_url`, `llm_api_key_env`) are ignored with a warning when they come from a project `_meta.yml`/frontmatter (a cloned repo must not redirect the user's key or launch a CLI agent); keys are only ever an env-var *name*; the lint rule errors on `*_api_key` keys. No built-in model: HTTP providers need `llm_model`.
   - `providers.py` — one `complete(system, messages, tools) -> Reply` interface: `OpenAICompatible`, `Anthropic`, `ClaudeCodeCLI`, `CodexCLI`. HTTP via `urllib` with retry on 429/5xx.
   - `agent.py` — `ToolBox` sandboxed to read the repo root and write only the target folder (text suffixes, no hidden/`.env` paths), diff + confirm per write; it reaches core only through `md_doc.api` (`load_config`, `lint_file`, `build_document`, `extract_markdown`, `load_merge_fields`). `run_tool_loop` drives HTTP models; Claude Code/Codex are delegated to (`cli_agent_command`). `handbook.py` serves `docs/handbook.md` of the checkout (`MD_DOC_HANDBOOK` overrides); `prompts.py` holds the prompts.
   - **Brief** — the `brief` config key (normal cascade, deepest wins; `prompts.brief_of(config)`), sent with every request and part of the generation cache key. There is no `_brief.md` file or `md-doc brief` command.
   - `generate.py` — `<!-- ai: … -->` (context=document|section|none), `<!-- ai: … -->…<!-- /ai -->` blocks and `{{ ai("…") }}`. Calls the model only when `ctx.allow_side_effects` (render mode `build`); `preview`/`lint` read `.md-doc/ai-cache/`. Cache key = prompt + context + brief + metadata (not the model). Per-render events (`ctx.state["events"]`: cached/missing/generated) reach callers through `render_document(plugin_state=…)`.
   - Editor (`editor.py`, routes under `/api/plugins/llm/`): **AI never writes user files there** — each request runs in `EditorContext.snapshot(...)` (project + unsaved buffers) and changed files come back as proposals the browser applies to buffers as one undoable edit (`host.replaceSource`/`host.createFile`). Only `.md-doc/ai-cache` entries are copied into the project (Generate). Tests: `plugins/llm/tests/` (fakes in `llm_helpers.py`, no network), `tests/browser/assistant.cjs`.

7. **Syncing** (`sync/`) — discovers `*.pdf`, `*.docx` (optionally `*.md`) outputs and uploads via the configured backend: `azure_files.py` (Azure File Share), `s3.py` (AWS S3), or `local.py`. Directory structure is preserved relative to the search root.

8. **Registering** (`register.py`) — scans build outputs, resolves metadata from config cascade, writes `register.json` / `register.md` / `register.csv`.

### Merge field schema (`_merge_fields.yml`)

Place `_merge_fields.yml` at any directory level to document available `[[fields]]`. Files cascade additively — deeper levels add to parent fields. Shallower definitions are overridden by deeper ones for the same key.

```yaml
# workspace/acme/_merge_fields.yml
contact_name: Full name of the primary contact
company: Client company name

# workspace/acme/clients/stormfront/_merge_fields.yml
account_manager: Assigned account manager for this client
```

Use `md-doc fields [DIR]` to see all resolved fields at a given level. `config.load_merge_fields(doc_path)` returns the full merged dict.

### Configuration keys (in `_meta.yml` or document frontmatter)

**Metadata & output control:**
```yaml
title, product, document_type, version, status, author  # standard metadata fields
outputs: [pdf, docx]          # default: [pdf]; valid values: pdf | docx | dotx | pptx
output_filename: "{{ product }}-proposal"  # override output filename (all formats); Jinja2 vars supported; extension auto-appended
output_dir: /path/to/dest/    # route outputs here; cascades from _meta.yml; CLI --output wins
pdf_forms: true               # enable interactive form fields in PDF (uses -form.pdf suffix)
include_md_in_share: false    # whether to include .md source in sync output
```

**Theme & styling:**
```yaml
pdf_theme: path/to/custom/_pdf-theme.css
                               # also available as CLI flag: --theme / -t
                               # _pdf-theme.css is also used as Word theme fallback (see below)
                               # path is resolved relative to repo root or absolute
dotx_field_type: form         # "form" (default, Text Form Fields, fillable in Word) | "merge" (classic MERGEFIELDs)
body_text_align: justify      # default paragraph alignment for docx/dotx body text: justify | left | center | right
table_col_widths: [30, 70]    # relative column widths for tables (pdf/docx/dotx); must match column count or it is ignored
                              # per-table override: <!-- col-widths: 30, 70 --> comment on the line before a table (all formats)
```

**Slides (`pptx` output):**
```yaml
outputs: [pptx]
slide_split: h2               # slide boundaries: h2 (default, each H2 → slide) | h1 | marker (only <!-- slide -->)
slide_size: "16:9"            # "16:9" (default) | "4:3"  — quote it so YAML doesn't parse 16:9 as a number
pptx_template: templates/brand.pptx   # optional .pptx/.potx base for brand master slides (cascade-resolved)
# reuses title / author / product / date (title slide) and the theme colour/font cascade
```

Segmentation: the first `# H1` (or `title`) → title slide, later `# H1`s → section slides,
each `## H2` → content slide. `<!-- slide -->` forces a break; `<!-- notes: … -->` adds speaker
notes. Mermaid diagrams embed as PNGs (needs the `[mermaid]` extra / `cairosvg`).

**Deck-first layout directives** (full guide: `docs/handbook.md#slides`, worked example:
`examples/blueshift/decks/quarterly-review.md`). A directive starts a new slide; the next
heading titles that slide instead of splitting to another. Overlong slides shrink text to fit.

```markdown
<!-- slide: section background=#1b4f72 -->   forced section divider (solid fill)
<!-- slide: columns -->                       2–4 column body; <!-- col --> divides
<!-- slide: stat -->                          big-number tiles: - **47%** YoY growth
<!-- slide: quote -->                         centred pull-quote; — Name = attribution
<!-- slide: image -->                         picture(s)/Mermaid fill the body, text = caption
<!-- slide: center -->                        vertically centred statement
```

`background=#hex` works on any directive; dark fills flip text to white automatically.
Unknown layout names degrade to the default content layout with a warning.
`.agents/skills/md-doc-slides/SKILL.md` is a ready-made agent recipe that converts raw
content into a valid deck file in this schema.

**Per-section alignment in Markdown (docx/dotx):**

Wrap sections in an HTML `<div style="text-align: ...">` block to override alignment for that block:

```markdown
<!-- Justify the whole document via body_text_align: justify in _meta.yml -->

<div style="text-align: left">

This paragraph and the heading below will be left-aligned.

## Left-Aligned Section

Normal content here.

</div>

Back to justified body text here.
```

The alignment cascades: all `<p>` and heading tags inside a `<div>` inherit its `text-align`. PDF uses native CSS so this works there too. For docx, `body_text_align` sets the default and `<div>` blocks override it per section.

Note: `_docx-theme.css` (filesystem config file, not a _meta.yml key) is an optional Word-specific CSS override. Place alongside `_pdf-theme.css`. If present, it is used instead of `_pdf-theme.css` for docx/dotx output. If absent, docx/dotx builders fall back to `_pdf-theme.css`. Same CSS format — only properties meaningful to python-docx are needed (body font-family/font-size, h1–h4 color/font-size, code font-family, th background/color).

**CSS custom properties from config (`css_vars`, PDF only):** override an asset or value that lives in your theme CSS, per document, without editing the theme. Each entry becomes a `:root { --name: value }` declaration. A value ending in an image extension (`.png/.jpg/.jpeg/.svg/.webp/.gif`) is resolved through the asset cascade (doc dir → ancestors → repo root) and wrapped as `url("file://…")`; other values are injected literally.

```css
/* _pdf-theme.css — keep the styling, reference a variable for the asset */
.cover-bar-bottom::after { background: var(--cover-watermark) no-repeat center center; }
```
```yaml
# document frontmatter (or a parent _meta.yml)
css_vars:
  cover-watermark: assets/client-logo.png   # → --cover-watermark: url("file://…/assets/client-logo.png")
  accent: "#e67e22"                          # literal value, injected as-is
```

**Brand defaults from theme CSS (`--mddoc-*` custom properties):** the pure
*look* values below can live in the theme CSS at the global level instead of
YAML — the theme provides the brand default, and any YAML key (any `_meta.yml`
or frontmatter) still wins. Feature toggles (`page_header_bar`, `cover_page`)
and content (texts, logo choices) stay YAML-only.

```css
/* _theme.css — the brand lives here */
:root {
  --mddoc-header-bar-color: #002a5b;        /* page_header_bar_color */
  --mddoc-header-bar-text-color: #ffffff;   /* page_header_bar_text_color */
  --mddoc-header-bar-height: 24mm;          /* page_header_bar_height */
  --mddoc-header-bar-padding: 8mm;          /* page_header_bar_padding */
  --mddoc-header-logo-height: 10mm;         /* header_logo_height */
  --mddoc-cover-bar-height: 132mm;          /* cover_bar_height (+ -top-/-bottom- variants) */
  --mddoc-cover-stripe-height: 120mm;       /* cover_stripe_height (+ -width) */
  --mddoc-cover-footer-color: "#ffffff";    /* cover_footer_color */
  --mddoc-section-bar-color: #2563eb;       /* section_bar_color (+ -text-color) */
}
```

Read from whichever theme file each builder resolves (PDF: `_pdf-theme.css` →
`_theme.css`; Word: `_docx-theme.css` → `_theme.css` → `_pdf-theme.css`) — put
them in the shared `_theme.css` unless the formats deliberately diverge.

**Cover page:**
```yaml
cover_page: false             # default false — set true to add a branded cover
cover_label: Report           # text above the title on cover page (default: "Report")
cover_text_align: left        # left | center | right (default: left) — alignment of cover content
cover_background: white       # cover page background colour (default: "white"; PDF only — Word has no per-page fill)
cover_divider: true           # show horizontal rule under title (default: true)
cover_meta_label: "Prepared by"  # label before the author name (default: "Prepared by")
cover_meta_author: "Custom Name" # override author on cover only (default: author value)
cover_subtitle: "Sub-line under the title"
cover_version: "Version 2.0"       # version line below the divider
cover_date: false                  # hide the Date line
cover_meta: false                  # hide the whole Prepared by / Date block
cover_footer: true            # show footer on cover page (default: true)
cover_footer_text: "Author · Confidential"  # footer text (default: "{author} · Confidential")
cover_footer_line: true       # show border-top line on footer (default: true)
cover_footer_color: "#738599" # footer text colour
cover_logo: logo.png          # optional logo on cover page (resolved like header_logo)
cover_bar: true               # show coloured bar(s) on cover (default: true)
cover_bar_position: top       # top | bottom | both (default: "top")
cover_bar_height: "10mm"      # bar height (default: "10mm")
cover_bar_top_height: "10mm"  # top bar height (overrides cover_bar_height for top)
cover_bar_bottom_height: "10mm" # bottom bar height (overrides cover_bar_height for bottom)
cover_bar_logo: logo.png      # logo inside the cover bar (resolved like header_logo)
cover_text_on_bar: false      # true = place cover content inside top bar (default: false)
cover_stripe: false           # vertical accent stripe on cover (default: false)
cover_stripe_height: "120mm"  # stripe height (default: "120mm")
cover_stripe_width: "6mm"     # stripe width (default: "6mm")
```

**Headers & footers (content pages):**
```yaml
header_logo: assets/logo.png  # logo image in page header (resolved doc dir → ancestors → repo root)
header_logo_position: right   # left | center | right (default: right)
header_logo_height: "10mm"    # exact logo height (default: intrinsic size capped at 8mm, or 70% of the bar height inside page_header_bar; same rule in PDF and Word)
header_text: "Company Name"   # text in page header
header_text_position: left    # left | center | right (default: left)
footer_left: "Company Name"   # text in left footer slot (injected as CSS @bottom-left)
footer_center: "Confidential" # text in center footer slot (injected as CSS @bottom-center)
footer_right: "Page 1"        # text in right footer slot (injected as CSS @bottom-right)
                               # footer_* keys are optional; cover page always suppresses them
```

**Page header bar (optional coloured bar on every content page):**
```yaml
page_header_bar: true          # show coloured bar (default: false)
page_header_bar_color: "#2563eb"
page_header_bar_text_color: "#ffffff"
page_header_bar_height: "12mm"
page_header_bar_padding: "6mm" # gap between bar and content
page_header_bar_logo: path.png # single logo in bar (falls back to header_logo)
page_header_bar_logo_position: right
page_header_bar_logos:         # multi-logo: list of {path, position} objects
  - path: logo.png
    position: left
```

**Section heading styling:**
```yaml
section_bar: true              # coloured background bars on H1/H2 headings (default: false)
section_bar_color: "#2563eb"   # bar colour (default: "#2563eb")
section_bar_text_on_bar: true  # true = white text on bar, false = border-top line (default: true)
section_bar_text_color: "#ffffff"  # text colour when text_on_bar is true
section_bar_headings: "h1,h2" # which headings get bars (default: "h1,h2")
```

**Sync & integration:**
```yaml
sync_target: azure | s3 | local
sync_config: { ... }          # backend-specific connection params
```

### Output placement

- Default: alongside the source `.md` file
- With `--output DIR` (CLI flag): mirrors the source tree under `DIR`
- With `output_dir` (config key): mirrors the source tree under that directory (same behaviour as CLI `--output`)
- CLI `--output` takes precedence over config `output_dir`

### Export frontmatter keys (for vault/document export workflow)

When using `md-doc export`, Markdown files can include special frontmatter to control export behavior:

```yaml
export: true                  # required — marks this note for export
export_format: pdf            # output format (pdf, docx, dotx). Default: pdf
export_path: Cheat Sheets     # relative subdirectory in export output. Default: mirrors source structure
export_filename: My Doc       # override output filename (extension added automatically)
draft: true                   # optional — skip this note even if export: true
tags: [cheatsheet, cli]       # optional — metadata tags; use --tag flag to filter exports
```

Export workflow:
1. `md-doc export /path/to/vault` scans for files with `export: true`
2. Files with `draft: true` are skipped
3. Use `--tag TAGNAME` to filter by tags
4. Outputs go to `vault/Exports/` by default, or `-o /path/` to override
5. Use `--format pdf|docx|dotx` to force a single format (default: per-document)

### Headerless tables

Markdown pipe tables require a header row. To render a table **without** a
header band (e.g. a signature block), make every header cell empty — the
builders drop the all-empty header row in every format:

```markdown
| | |
| --- | --- |
| Greg Shallard | [[signed_date]] |
```

### Word header/footer geometry

Word's header/footer distance from the page edge (default 12.7mm) can be set
from the theme CSS `@page` block — custom properties, so WeasyPrint ignores
them and the PDF is unaffected. Put them in `_docx-theme.css` (or the shared
theme):

```css
@page {
  margin: 24mm 20mm 20mm 25mm;
  --docx-header-distance: 8mm;   /* header text starts 8mm from the top edge */
  --docx-footer-distance: 6mm;   /* footer sits 6mm from the bottom edge */
}
```

Header/footer paragraphs never inherit the theme's body line-height or
paragraph spacing (a 1.6 line height would triple the container height).

### List spacing (Word)

`li { margin / line-height }` in the theme CSS sets Word's *List Bullet* /
*List Number* style spacing — the same rules the PDF already reads:

```css
li { margin: 0 0 2pt 0; line-height: 1.2; }   /* tight bullets, both formats */
```

### Footer rendering (docx/dotx)

Multiline footer text in Word documents uses soft line breaks (`<w:br/>`) instead of separate paragraphs. This keeps the footer as a single logical unit while preserving line breaks visually. No behavior change for users — footers render correctly whether you use single or multi-line text in `footer_left`, `footer_center`, `footer_right` config keys.

### WeasyPrint PDF forms — key facts for implementation

WeasyPrint 68–70 support interactive AcroForm PDF fields natively (the dependency is bounded to `>=68,<71`). No extra libraries needed.

- Pass `pdf_forms=True` to `write_pdf()`: `weasyprint.HTML(...).write_pdf(path, pdf_forms=True)`
- HTML `<input type="text" name="x">` → `/Tx` text field
- HTML `<input type="checkbox" name="x">` → `/Btn` checkbox
- HTML `<input type="radio" name="x" value="y">` → `/Btn` radio group
- HTML `<select name="x"><option>…</option></select>` → `/Ch` dropdown
- HTML `<textarea name="x">` → `/Tx` multiline text field
- HTML `<button type="submit">` / `<input type="submit">` → submit action field
- The `name` attribute becomes the PDF field name (use snake_case)
- WeasyPrint natively carries `name`, `value`, `checked`, `maxlength`; it silently
  drops `required`, `readonly`, `title` (tooltip) and `<option selected>` — md-doc
  patches those into the PDF itself via a `write_pdf(finisher=…)` hook
  (`_collect_form_field_meta` / `_make_forms_finisher` in `builders/pdf.py`)
- CSS `appearance: auto` must be set on form elements for WeasyPrint to render them as interactive fields
- CSS controls visual appearance — form field styles should live in `_pdf-theme.css`

**`?[...]` shorthand** (see `docs/handbook.md#forms` for the full reference —
parsing shared via `md_doc/forms.py`):
- `?[text: name, required]` (also email/date/number/tel/url), `?[textarea: x, rows=4]`,
  `?[checkbox: x, label=…]`, `?[yesno: x]` (Yes/No pair → `x_yes`/`x_no`),
  `?[select: x | A | B]`, `?[radio-inline: x | A | B]`, `?[signature: x]`, `?[submit Label]`
- `?[box] … ?[/box]` — bordered insurance-form field grid; rows split on `|`,
  `**labels**`/`*hints*` live inside cells, `?[box: widths=72,28]` fixes columns,
  short rows span (colspan). `?[row] … ?[/row]` — borderless side-by-side cells.
- Fields inside ordinary markdown tables render borderless, filling the cell.
- `md-doc lint` validates fields: unknown types, duplicate names (AcroForm links
  same-named fields), and `?[…]` present without `pdf_forms: true`.
- **dotx**: `?[...]` maps to real Word form fields (FORMTEXT / FORMCHECKBOX /
  FORMDROPDOWN); plain docx renders bordered, PDF-sized boxes (and blank grid cells) for
  print-and-write.
- The first body H1 never forces a page break (letterhead-friendly; applies to
  all documents, both PDF and Word).

### WeasyPrint system dependencies

PDF generation requires system libraries (`libpango`, `libgdk-pixbuf`, Cairo). On Linux install via `apt install weasyprint` or the equivalent for your distro.

### Optional package extras

```bash
uv sync --extra azure   # azure-storage-file-share
uv sync --extra s3      # boto3
```

### Explicit page and orientation breaks

Headings and APPENDIX subsections do not force new pages in the default themes.
Use `<!-- pagebreak -->` for a new page, `<!-- sectionbreak: landscape -->` or
`<!-- sectionbreak: portrait -->` for a new section with that orientation, and
`<!-- sectionbreak -->` to restore the theme's original orientation. Orientations
persist through page breaks until the next section marker (PDF/DOCX/DOTX).
