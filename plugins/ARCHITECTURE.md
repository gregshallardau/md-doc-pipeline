# md-doc-pipeline: lean core + `plugins/`, an assessment and plan

Research only. No repo files were changed. Line numbers are against `e65734a` (2026-12-20,
now on `refactor/plugin-architecture`). `feature/llm-integration` was read with
`git fetch origin feature/llm-integration` and `git diff HEAD...FETCH_HEAD`.

**Owner's layout decisions this report is built around:**
- Core = the `md-doc` CLI and pipeline (`md_doc/`, root `pyproject.toml`) at the repo root. It must stay lean.
- Everything optional lives under a single top-level **`plugins/<name>/`** folder. There is no `packages/` folder. Python plugins are uv workspace members with their own `pyproject.toml`, all sharing the **single root `uv.lock`**.
- Plugins: `plugins/mermaid`, `plugins/charts`, `plugins/bpmn` (new), `plugins/pptx` (format builder), `plugins/llm` (from `feature/llm-integration`), `plugins/web-editor` (moved from `md-doc-web-editor/`), possibly `plugins/sync-azure` and `plugins/sync-s3`. Non-Python: `plugins/nvim` (moved from `nvim-plugin/`), `plugins/vscode` and `plugins/mcp` (placeholder READMEs on this branch).
- The web editor is secondary: just another plugin. Core must not depend on it.
- Extras keep working: `md-doc-pipeline[mermaid]` pulls in the plugin package, so `uv sync --extra mermaid` is unchanged.
- Order: (1) registry plus Mermaid → `plugins/mermaid`, (2) charts, (3) move the editor into `plugins/` with no behaviour change. PPTX, LLM and BPMN are folded into this plan below.

---

## TL;DR

- **Size versus weight.** `md_doc/mermaid.py` is 10,884 of 33,125 lines in `md_doc/` (33%), but it is pure Python with no dependencies of its own. Extracting it slims the codebase, not the install. Install weight is dominated by `markitdown[pdf,docx,pptx]`, which pulls in `magika`, then `onnxruntime` and `numpy` (≈15 + 13 + 16 MB wheels), and is used only by `md-doc extract`. Vega-Lite already exists (`md_doc/charts.py`, `[charts]` extra, `vl-convert-python` ≈30 MB).
- **The editor has no general plugin system.** It has a self-registering **chart-type registry** (`ChartCatalog`, `md-doc-web-editor/md_doc_web_editor/static/chart-core.js:9-42`): register by id, later registrations override, scripts load lazily, and the host passes in a context object. That shape is worth generalising. Its hard-coded file list and window globals are not.
- **The pipeline already has unofficial seams, each wired by hand.** Fence rendering is copy-pasted into three builders. Output formats are an `if/elif` in two places in `cli.py`. Sync backends are an `if/elif`. `::: name` figures use a dict. All builders share one PNG side channel (`mermaid://N`).
- **Design:** an in-core registry `md_doc.plugins` fed by the Python entry-point group `md_doc.plugins`, with lazy loading. Hooks: fence renderer, asset-type renderer, `:::` block, Markdown pre, rendered-Markdown post, Jinja globals, HTML post, PDF CSS/finisher, DOCX document pass, **output-format builder**, config keys (including a user-only scope), lint rules (documents and sidecar files), build-input files, doctor checks, CLI commands, sync backends. Plugins talk to core through a small **stable facade `md_doc.api`**, never through `_private` helpers.
- **Core keeps pdf, docx and dotx.** dotx is a 39-line shim over `docx.build(output_format="dotx")` (`builders/dotx.py`). All field logic is in `docx.py`, so it cannot leave without docx. **pptx moves to `plugins/pptx`.** It is cleanly separable: no slide logic leaks into the pdf/docx builders. But python-pptx is a hard dependency today, and `markitdown[pptx]` would keep installing it anyway until extraction moves behind an `[extract]` extra.
- **LLM branch (~6,200 lines, ~2,200 of them in `md_doc/`):** stdlib-only, so it adds no install weight but does add security surface. Every one of its core edits maps onto a hook this design needs anyway. **Recommendation: don't merge it into core and extract it later. Rebase it as `plugins/llm` right after the registry lands, and use it as the second test of the API.** It exercises the CLI, config, lint, render and editor hooks that Mermaid doesn't.
- **Packaging:** uv workspace monorepo with explicit `members = ["plugins/mermaid", ...]` (non-Python `nvim`, `vscode` and `mcp` not listed). Lockstep versions. Root extras alias plugin distributions. Caveat: releases currently attach wheels to GitHub only, with nothing on PyPI, so `pip install md-doc-pipeline[mermaid]` *outside* the repo needs the plugin wheels published or attached too.

---

## 1. Size map

### 1.1 `md_doc/` (Python, 33,125 lines at HEAD)

| Lines | Module | Notes / heavy deps | Destination |
|---:|---|---|---|
| **10,884** | `mermaid.py` | Pure Python. ≈600 lines (≈560–1150, plus `diagram_theme` at 10818) are **generic** theming and text-metric code used across core (3.1). ≈10,200 are ~45 parsers/renderers behind an if/elif at `_render_by_type` (≈10750–10805). | generic → core `md_doc/diagram_theme.py`; rest → `plugins/mermaid` |
| 5,540 | `builders/docx.py` | python-docx. `_DocxBuilder(HTMLParser)` at 1015, tag `if/elif` 1908–2330 | core |
| 2,281 | `builders/pdf.py` | weasyprint | core |
| 2,207 | `cli.py` | click | core |
| 1,287 | `docx_theme.py` | | core (pptx uses it, see 3.6) |
| 1,225 | `pdf_features.py` | | core |
| **1,051** | `builders/pptx.py` | **python-pptx (hard dep today)** | `plugins/pptx` |
| 882 | `linter.py` | | core |
| 840 | `critic.py` | | core |
| 760 + 645 | `diagrams.py` + `components.py` | `:::` figures, `FIGURES` registry (`components.py:227, 364`) | core for now (later candidate) |
| **417** | `charts.py` | **vl_convert (`[charts]`)** | `plugins/charts` |
| 342 | `builders/_assets.py` | cairosvg (`[mermaid]`) in `_svg_to_png` (49) | core (becomes part of `md_doc.api`) |
| 306 | `extractors.py` | **markitdown (hard dep)** | core, behind an `[extract]` extra |
| 459 | `sync/` | boto3 / azure (extras) | core + optional `plugins/sync-*` |
| — | `data/us-10m.json`, `world-110m.json` | **762 KB**, only `charts.py` uses them (`charts.py:150`) | `plugins/charts` |

### 1.2 `feature/llm-integration` (not in HEAD)

`git diff --stat HEAD...FETCH_HEAD`: 37 files, +6,176 / −17.
- Core additions: `md_doc/llm/` (agent 496, providers 405, generate 348, settings 236, prompts 165, handbook 98, `__init__` 27 = 1,775) + `md_doc/cli_ai.py` 434. Edits: `cli.py` +141, `config.py` +78, `config_schema.py` +45, `linter.py` +89, `renderer.py` +29, `pyproject.toml` +4.
- Editor: `assistant.py` 518, `static/assistant.js` 803, `editor.css` +248, `editor.js` +46, `index.html`, `tokenizers.js` +8, `server.py` +3, `snapshots.py` +14.
- Tests: `test_llm_*` (≈935), `tests/llm_helpers.py`, **an autouse `tests/conftest.py` that imports `md_doc.llm`**, editor `test_assistant.py` 299, `tests/browser/assistant.cjs`.
- Docs: handbook +300, AGENTS.md, workspace/AGENTS.md.
- **No new dependencies.** HTTP goes through `urllib` (`llm/providers.py:21-22`).

### 1.3 Editor (`md-doc-web-editor/` → `plugins/web-editor/`)

`editor.js` 5,076 · `chart-templates.js` 6,789 (canonical copy lives in the presentation-framework repo, SHA-256 checked by `tests/chart-wizard.sha256.json`) · `editor.css` 2,459 · `server.py` 1,037 · `studio.py` 810 · chart-*.js ≈2,600 · `tokenizers.js` 544 · **`static/vendor/` 22 MB** (monaco 14 MB, pdf.js 6.6 MB, vega 1.6 MB). It is already its own distribution (setuptools, script `md-doc-edit`) but has **its own `uv.lock`**. The root pulls it in as a path source (`pyproject.toml:84,101`, `editor` dependency group, on by default through `default-groups`). It pins `weasyprint==68.1` while core allows `>=68,<71`.

### 1.4 Dependency weight (uv.lock, manylinux x86_64)

| Dep | Used by | Today | Wheel size | After the plan |
|---|---|---|---|---|
| weasyprint (+ pango/cairo) | PDF | required | core | required |
| python-docx, lxml | DOCX/DOTX | required | moderate | required |
| python-pptx | PPTX, markitdown[pptx] | **required** (`pyproject.toml` deps, also doctor's "Core dependencies" list `cli.py:729`) | moderate | `plugins/pptx` (and `[extract]`) |
| markitdown → magika → onnxruntime + numpy | `md-doc extract`, editor import, llm agent's file import | **required** | **≈44 MB** | `[extract]` extra |
| vl-convert-python | charts | `[charts]` | ≈30 MB | `plugins/charts` |
| cairosvg | Office rasters of SVG figures | `[mermaid]` | small | core extra `[raster]`, pulled in by `[mermaid]`, `[charts]`, `[pptx]` |
| boto3 / azure | sync | extras | large / moderate | extras or `plugins/sync-*` |

---

## 2. The editor's existing extension mechanism

### 2.1 Where it is and how it registers things
- **`ChartCatalog`** (`static/chart-core.js:9-42`): `C.group`, `C.option(id, def)`, `C.sample(key, text|fn)`, `C.type({id, group, label, roles, options, defaults, opts, build(s)})`. `C.type` replaces an existing entry with the same id (`findIndex`, then overwrite).
- **Self-registering IIFE modules**: `chart-types-custom.js` and `chart-types-upstream.js` call `C.option/C.sample/C.type`.
- **Ordered lazy loading**: `chart-wizard.js:27-62`. A hard-coded `FILES` list, then `LATE` files whose same-id registrations replace the earlier ones. `loadScript` is memoised. Vega loads lazily (64-84), with Monaco's AMD `define` hidden during the load.
- **Host-object inversion of control**: `ChartWizard.open(host)`. The host is built in `editor.js:3609-3655` (`chartHost()`: `getConfig` → `/api/charts/config`, `parseSpec` → `/api/charts/parse`, `onInsert`, `replaceRange`, `notify`). The same wizard runs in the presentation framework with `format: 'deck-element'`.
- **Cross-repo contract**: byte-identical copies checked by SHA-256 manifest.

### 2.2 Hard-coded "extension points" elsewhere in the editor
- Insert snippets and menu: `editor.js:2388-2402` and `3666-3720`.
- Config-key highlighting: `tokenizers.js:19-78`, enforced by `tests/test_docs_coverage.py:96-108`.
- Server routes: `server.py:400-424` imports `md_doc.charts` and `md_doc.mermaid.diagram_theme` directly. `studio.py:425` `install_studio(app, …)` is a route-bundle installer. The LLM branch adds a second one, `install_assistant` (`server.py` +3).
- Formats: `/api/capabilities` → `"formats": ["pdf","docx","dotx","pptx"]` (`studio.py:519`). Also `studio.py:549, 623`, `server.py:636, 793`, `worker.py:52`, `snapshots.py:29`.
- **Sandboxing by monkeypatch**: `worker.py:18-75` replaces `pdf._local_url_fetcher`, `pdf._make_url_fetcher`, `_assets._resolve_asset`, `docx/pptx._resolve_asset` and `docx_theme._load_css_with_imports`.

### 2.3 What it can and can't do
| Can | Can't |
|---|---|
| Add or replace chart types declaratively by id | Discover files beyond the hard-coded `FILES`/`LATE` |
| Defer loading to first use | Version or validate a contract. No isolation: everything is a global, and one throwing IIFE breaks the catalogue. |
| Run the same UI in two hosts through a context object | Contribute to the rest of the editor (menu, tokenizer, preview, routes). There is no server-side counterpart. |
| Keep a pure, DOM-free core (`chart-core.js`) | Disable or enable per workspace |

### 2.4 Should it be generalised?
**Copy the shape:** (1) declarative registration keyed by id, where a later one overrides an earlier one; (2) cheap eager metadata with lazy heavy code; (3) a context object passed in instead of reaching into globals, which also fixes the monkeypatch sandboxing; (4) a pure renderer core with format adapters owned by the host. **Don't copy:** hard-coded file lists, load-order coupling, or the missing versioned contract.

Two levels of hooks follow from the owner's "editor is just a plugin" rule:
- **Core hooks** (`md_doc.plugins`, entry-point group `md_doc.plugins`) know nothing about the editor.
- **Editor hooks** are owned by `plugins/web-editor` (entry-point group `md_doc_web_editor.extensions`): route installers like `install_studio`/`install_assistant`, static bundles, insert-menu items, Monaco highlighting, snapshot extras. A plugin such as `llm` or `charts` registers in both groups if it has editor UI. When the editor isn't installed, the second registration is simply never read.

---

## 3. Current seams in the pipeline

### 3.1 Fenced code blocks: dispatched three times, by hand
Matching is a regex on `<pre><code class="language-X">` after Markdown→HTML (`mermaid.py:8300`, `charts.py:29-32`).

| Builder | Where | Sequence |
|---|---|---|
| PDF | `builders/pdf.py:2105-2120` | `diagram_theme(...)` → `mermaid.process_html` → `charts.process_html` (inline SVG) |
| DOCX/DOTX | `builders/docx.py:5355-5385` | `diagram_theme` → `_assets._render_mermaid_to_images` (`_assets.py:90-119`) → `charts.render_to_images` → `_render_component_svgs` (`docx.py:994-1012`). All three append PNGs to one list, referenced as `<img src="mermaid://N">` and embedded at `docx.py:2405-2420`. |
| PPTX | `builders/pptx.py:971-1003` | Same, but mermaid → **components → charts**. The order differs from DOCX. |

- `mermaid://N` is effectively a **generic picture side channel** with a misleading name.
- Fallbacks are inconsistent. Mermaid falls back to a code block in Office output without cairosvg (`_assets.py:110-112`). Charts warn once and keep the code block in all formats without vl_convert (`charts.py:356-361`).
- **The generic theme lives inside Mermaid.** It is imported by `pdf.py:1107` (`_lighten`), `pdf.py:2106`, `docx.py:619` (`css_color_to_hex`), `docx.py:2581` (`extract_theme_from_css`), `docx.py:5363`, `pptx.py:978`, `charts.py:87` (`_palette`, `_series_palette`, `_tokens`, `_CATEGORICAL*`), **`table_layout.py:242` (`_text_w`, for table column fitting)**, the editor's `server.py:404`, and the tests `test_table_layout_words.py:8` and `test_docx_builder.py:702`. **It must move to core before Mermaid can leave.**
- Nothing lints fence sources.

### 3.2 PDF pipeline order (`pdf.build`, `pdf.py:1899-2228`), which is effectively the hook list
1. `apply_theme_config_defaults` (`--mddoc-*` → config, `_MDDOC_PROP_TO_KEY` at `_assets.py:295`)
2. Strip frontmatter, then `critic.prepare` (`critic.py:399`)
3. Markdown pre (`pdf.py:2030-2040`): blank lines, page breaks, `inject_section_breaks`, `expand_directives` (`pdf_features.py:439`), forms, `expand_components` (`components.py:474`)
4. `markdown_html` + `render_math`
5. HTML post: `postprocess_html` (`pdf_features.py:578`), critic notes, striping, col widths, **fences**
6. `_build_html` with `feature_css` (870), `head_meta` (189), `font_face_css` (388)
7. `render_options` (221)
8. Finishers (`pdf.py:2210-2220`): forms, change bars, layout check, combined by `chain_finishers` (`pdf_features.py:1111`). This is already composable.

Before all of this, `renderer.render` (`renderer.py:~221-320`) runs the Jinja stage. That is where the LLM branch hooks in (§7).

### 3.3 Critic, forms, components
- `critic` touches five hook points: Markdown pre (`prepare`), lint (`problems`, 404), HTML post (`mark_changed_blocks`, `margin_notes`), PDF finisher (change bars) and DOCX element handling (`docx.py:1937-1946`). It also has **format special-cases**: `critic.py:92, 379` downgrade review modes for `pptx`. A format plugin must be able to declare which review modes it supports.
- Forms are tightly coupled to the walkers. They stay in core.
- `components._expand` (`components.py:417-471`) is already a name-keyed registry (callouts, `list-of`, `FIGURES[name](opts) -> svg`) with lint through `component_problems`.

### 3.4 Output-format dispatch
- `cli.py:399-424` (`_build_document`) and `cli.py:1326-1340` (export) are duplicate `if/elif` ladders over `pdf|docx|dotx|pptx`. Unknown formats already get a warning (`cli.py:423`).
- Format names and extensions are hard-coded in: `click.Choice([...,"pptx","all"])` at `cli.py:815` and `cli.py:1142`; `config_schema._FORMATS` (32), used for `outputs` (310-313, an **error** for unknown formats) and `export_format` (99); `sync._OUTPUT_EXTENSIONS` (`sync/__init__.py:30`); `dependencies.py:20`; `register.py:37`; `extractors.py:25, 275-276` (importing a `.pptx` writes `outputs: [pptx]` and `slide_split: h1`); and the editor files listed in 2.2.
- Special case: the `-form.pdf` suffix (`cli.py:339, 554`). This is a per-format output-name rule.
- All builders share `build(rendered_md, config, out_path, *, doc_path, repo_root)`.
- **dotx** = `builders/dotx.py` (39 lines), which calls `docx.build(..., output_format="dotx")`. Field logic, the `.dotx` content-type patch and the theme all live in `docx.py`. It stays with docx in core.
- **pptx** has no counterpart in pdf/docx: no `slide` handling in `pdf.py`, `docx.py`, `renderer.py` or `pagination.py`. `<!-- slide -->` directives are plain HTML comments elsewhere. Its config keys are `pptx_template`, `slide_size` and `slide_split` (`config_schema.py:101-102, 142-145`). There are **no pptx lint rules** today.

### 3.5 Sync
A factory protocol (`make_uploader`), selected by `if/elif` at `sync/__init__.py:100-110`. It converts trivially to an `md_doc.sync_backends` registry.

### 3.6 What pptx borrows from core internals (it needs a stable API instead)
`builders/pptx.py` imports:
- `docx_theme._hex_to_rgb`, `resolve_docx_theme` (52), `_load_css_with_imports` (977)
- `_assets._EMU_PER_PX`, `_MERMAID_IMG_RE`, `_drop_empty_table_headers`, `_render_mermaid_to_images`, `_resolve_asset` (53-59)
- `pdf._resolve_css`, `pdf._resolve_logo` (976)
- `docx._render_component_svgs` (990)
- `critic.prepare` (949), `components.expand_components` (951), `linebreaks.backslash_line_breaks` (51)
- `mermaid.diagram_theme` (978), `charts.render_to_images` (993)
- plus its own copy of `_MD_EXTENSIONS` (63)

Most of these are underscore-private, and the editor monkeypatches `pptx._resolve_asset` (`worker.py:69`). Every one of them maps onto a facade function in §4.2.

### 3.7 Config schema
`BOOL_KEYS` (36), `INT_KEYS` (81), `ENUM_KEYS` (90) and `KNOWN_KEYS` (115) are frozensets built at import. Floats are hand-coded (`pdf_zoom`; the LLM branch adds `llm_temperature` the same way). There is no notion of key **scope**; the LLM branch invents `USER_LEVEL_KEYS`.

### 3.8 Docs and skills tests
- `tests/test_docs_coverage.py`: config-key index (47-51), click commands and options (54-66), `--mddoc-*` properties, README links to guides, relative links, the editor tokenizer key list (96-108), plus it renders `md-doc-web-editor/README.md` and `nvim-plugin/README.md` (25-26).
- `tests/test_skills_pack.py` with `tools/build_skills.py` `PACK` (41-107) maps handbook anchors to skills. Mermaid has its own spans (`markdown-diagrams-mermaid`, handbook 1467; `markdown-diagram-gallery`, 1679; `themes-diagram-colours`, 4645). The handbook's Python API section documents `from md_doc.mermaid import render_to_svg, render_to_svgs` (≈7053-7064). That is a public import path.
- CI (`ci.yml:34-46`): `uv sync --group dev --group editor`, then `pytest tests/ md-doc-web-editor/tests/`, with the gate `--cov=md_doc --cov-fail-under=70`.

---

## 4. Proposed design

### 4.1 Registry and plugin object (`md_doc/plugins/__init__.py`)

```python
API_VERSION = 1

@dataclass(frozen=True)
class Plugin:
    name: str
    api: int = API_VERSION
    version: str = ""                                # folded into incremental-build signatures
    # content
    fences: Mapping[str, FenceRenderer] = {}          # "mermaid"; "chart", "vega-lite", "vega"; "bpmn"
    asset_types: Mapping[str, AssetRenderer] = {}     # ".bpmn", ".mmd": ![](x.bpmn) becomes a figure
    blocks: Mapping[str, BlockRenderer] = {}          # "::: name" (today's FIGURES)
    jinja_globals: Sequence[JinjaGlobalsHook] = ()    # (ctx) -> {"ai": LazyGenerator}
    rendered_post: Sequence[RenderedHook] = ()        # after Jinja, before builders (LLM directives)
    markdown_pre: Sequence[MdHook] = ()               # inside builders, before markdown→HTML
    html_post: Sequence[HtmlHook] = ()
    pdf_css: Sequence[CssHook] = ()
    pdf_finishers: Sequence[FinisherFactory] = ()
    docx_document: Sequence[DocxHook] = ()            # (Document, ctx) after build, before normalise
    formats: Mapping[str, FormatBuilder] = {}         # "pptx"
    # configuration and tooling
    config_keys: Mapping[str, KeySpec] = {}
    theme_props: Mapping[str, str] = {}               # --mddoc-<prop> -> key
    lint: Sequence[LintHook] = ()                     # documents
    lint_files: Mapping[str, FileLintHook] = {}       # sidecar files: {"_brief.md": fn}
    build_inputs: Sequence[str] = ()                  # sidecar names that affect freshness: "_brief.md"
    doctor: Sequence[DoctorCheck] = ()
    commands: Sequence[LazyCommand] = ()              # "ai", "brief"
    sync_backends: Mapping[str, UploaderFactory] = {}
```

**Sources**, in order (later wins on the same id, as in `ChartCatalog`):
1. Core built-ins registered in code: pdf, docx and dotx formats; critic, forms, directives, components; local sync.
2. Entry points, group **`md_doc.plugins`**, e.g. `mermaid = "md_doc_mermaid:plugin"`.
3. Later, optionally, `MD_DOC_PLUGINS_DISABLE=name,...` and a `plugins:` config key. This needs care with remote workspaces in the editor.

**Laziness.** Discovery (`importlib.metadata.entry_points`) and a plugin's top module must be cheap: metadata only. Heavy engines (`vl_convert`, python-pptx, the 10k-line Mermaid renderer, LLM providers) are imported on first use inside the renderer, builder or command. Click commands use a lazy group (`list_commands` reads names, `get_command` imports).

**Isolation.** A plugin that fails to import or has an API mismatch logs one warning, is listed by `md-doc plugins` and `md-doc doctor`, and the build continues with the fallbacks in 4.5.

### 4.2 A stable core facade for plugins: `md_doc.api`

Plugins import **only** from `md_doc.api` (plus `md_doc.plugins` types). It re-exports or wraps what pptx, charts, mermaid and llm reach for today:

| Facade function | Replaces |
|---|---|
| `resolve_theme_css(config, repo_root, doc_path) -> str \| None` | `pdf._resolve_css` + `docx_theme._load_css_with_imports` |
| `word_theme(doc_path, repo_root, config)` | `docx_theme.resolve_docx_theme`, `_hex_to_rgb` |
| `diagram_theme(css, config, resolve, column_px=None)` and `palette/tokens/text_width/css_color_to_hex` | `mermaid.diagram_theme`, `_tokens`, `_palette`, `_series_palette`, `_text_w`, `_lighten`, `css_color_to_hex` (moved to `md_doc/diagram_theme.py`) |
| `ctx.resolve_asset(name) -> Path`, `ctx.read_asset(name) -> bytes` | `_assets._resolve_asset`, `pdf._resolve_logo`, ad-hoc `Path(url).read_text()` |
| `prepare_markdown(body, config, fmt)` | `critic.prepare` + `expand_components` + `backslash_line_breaks` (+ registered `markdown_pre` hooks) |
| `markdown_to_html(body, config, fmt)` | per-builder `_MD_EXTENSIONS` copies + `_drop_empty_table_headers` |
| `render_figures(html, ctx) -> (html, images)` | `_render_mermaid_to_images` + `charts.render_to_images` + `_render_component_svgs` (one call, defined order) |
| `IMG_REF_RE`, `svg_to_png(svg)` | `_MERMAID_IMG_RE`, `_svg_to_png` |
| `cascade_files(doc_path, name, repo_root) -> list[Path]` | the walk inside `load_merge_fields`, and the LLM branch's `_cascade_dirs`/`load_brief` |
| `load_config`, `find_repo_root`, `coerce_bool` | `config.load_config`, `config._find_repo_root` |
| `lint_file/lint_directory`, `build_document(...)` | `linter.*`, **`cli._build_document`** (the LLM agent calls it at `llm/agent.py:312`) |
| `handbook_path()` / `handbook_text()` | the LLM branch's `llm/handbook.py` file-path guessing plus hatch `force-include` |

Mark the facade as versioned (`API_VERSION`). Everything else stays private and free to refactor. The editor's sandbox should then patch **one** resolver in the `RenderContext` instead of five module attributes.

### 4.3 Fence and asset renderers (one renderer, every format)

```python
@dataclass
class Figure:
    svg: str | None = None
    png: tuple[bytes, int, int] | None = None     # renderer-native raster (vl-convert)
    html: str | None = None                       # PDF-only escape hatch
    alt: str = ""; caption: str | None = None; natural_width_px: float | None = None

class FenceRenderer(Protocol):
    def render(self, source: str, ctx: RenderContext) -> list[Figure]   # list = page-split parts
    def check(self, source: str) -> list[tuple[int, str]]               # optional, for lint

@dataclass
class RenderContext:
    fmt: str; mode: Literal["build", "preview", "lint"]
    theme: dict[str, str]; config: Mapping[str, Any]; doc_path: Path | None; repo_root: Path
    resolve_asset: Callable[[str], Path | None]; read_asset: Callable[[str], bytes]
    report: Callable[[dict], None]                # diagnostics/events (LLM's ai_events, preview badges)
```

Core owns embedding. PDF inlines `svg` in a figure div sized to `natural_width_px`. DOCX, DOTX and PPTX use `png`, or `svg_to_png(svg)`, appended to the image list as `<img src="mddoc-img://N">` (the regex also accepts `mermaid://` for one release). One dispatcher in `md_doc/fences.py` runs at a fixed slot in every builder and replaces `pdf.py:2105-2118`, `docx.py:5355-5385` and `pptx.py:971-1003`. Asset-type renderers (`![](process.bpmn)`) resolve through `ctx.read_asset` and return the same `Figure`.

### 4.4 Format builder hook

```python
@dataclass(frozen=True)
class FormatBuilder:
    name: str                       # "pptx"
    extension: str                  # ".pptx"
    build: Callable[..., None]      # build(rendered_md, config, out_path, *, doc_path, repo_root, ctx)
    mime: str = ""
    review_modes: frozenset[str] = frozenset({"accept", "reject"})  # critic downgrades the rest (critic.py:92, 379)
    output_name: Callable[[Path, dict], Path] | None = None         # e.g. the -form.pdf rule
    extra_inputs: tuple[str, ...] = ()                              # e.g. ("_pptx-template.pptx",)
    # config keys and lint rules come from the owning Plugin (config_keys, lint)
```

- `outputs: [pptx]` and `--format pptx` resolve through `registry.formats`. The two ladders in `cli.py` collapse into `registry.formats[name].build(...)`. `click.Choice` at `cli.py:815, 1142` is built from registry names plus `all`. That is a metadata-only load at CLI start, plus the **known** names (below) so help text stays stable.
- `config_schema._FORMATS`, `sync._OUTPUT_EXTENSIONS`, `dependencies.py:20`, `register.py:37` and editor capabilities read from the registry.
- A `KNOWN_FORMATS = {"pptx": "md-doc-pptx [pptx]"}` table in core turns today's `Unknown output format` **error** (`config_schema.py:313`) into a **warning with an install hint** when the plugin isn't installed. The build skips that format with the same hint (`cli.py:423` already skips).
- `extractors.py:275` still writes `outputs: [pptx]` when importing a deck, and warns if the format isn't installed.
- **Core formats: pdf, docx, dotx.** Plugin formats: pptx now; html, epub or reveal.js later. The latest handbook commits mention a reveal.js deck import.

### 4.5 Missing plugins
`KNOWN_FENCES` / `KNOWN_FORMATS` / `KNOWN_COMMANDS` are plain data mapping names to an install hint, e.g. `"bpmn": "md-doc-bpmn  (uv sync --extra bpmn)"`.
- **Lint** warns at the fence line (next to `_check_layout_blocks`, `linter.py:351`). With the plugin installed, it calls `renderer.check()`, which gives Mermaid lint for the first time.
- **Build** warns once per name per run and leaves the original code block (today's behaviour). `--strict` turns a fence that is actually used but has no renderer into an error.
- **Config keys** from a known-but-absent plugin get "`slide_size` belongs to md-doc-pptx (not installed)" instead of "unknown key".
- `md-doc doctor` lists installed plugins, failed loads and known-but-missing ones. This replaces the hard-coded extras tuple at `cli.py:756-779` and the LLM branch's `_doctor_llm`.

### 4.6 Config keys: `KeySpec`
```python
@dataclass(frozen=True)
class KeySpec:
    type: Literal["bool", "int", "float", "enum", "str", "list", "map", "any"]
    range: tuple[float, float] | None = None
    choices: frozenset[str] | None = None
    scope: Literal["project", "user"] = "project"   # "user": ignored with a warning in _meta.yml/frontmatter
    doc: str = ""                                    # handbook anchor
```
`config_schema` computes the effective key sets as core plus registry. The module constants stay as core-only sets. Core also adds `FLOAT_KEYS`, which removes the hand-coded `pdf_zoom` and `llm_temperature` branches. **The `*_api_key` secret check from the LLM branch should land in core unconditionally** (`config_schema.py` diff, +19). It is a generic safety rule. `scope="user"` must be enforced in core's config cascade, not just in the linter, because it is a security property (§7).

### 4.7 Ordering
Named slots with integer order, defined once in core: `render.jinja=100`, `render.post=200` (LLM); `md.critic=100`, `md.directives=300`, `md.forms=400`, `md.components=500`; `html.post=100`, `html.figures=600`. This fixes the DOCX/PPTX figure-order drift (3.1).

### 4.8 Incremental builds
`dependencies.signature` folds in `{plugin: version}` and `registry.build_inputs` (replacing the LLM branch's edit to `_BUILD_DEP_NAMES`, `cli.py:192`).

### 4.9 Docs for plugins
First-party plugin docs **stay in `docs/handbook.md`**, so anchors, skills `PACK` spans and coverage tests keep working. Each plugin section opens with an "Install: `[name]`" line. Coverage tests iterate the registry (keys, fences, formats, commands) with **all workspace members installed**. A new test checks that every first-party registration has a handbook anchor. Each plugin's `README.md` under `plugins/<name>/` is short and links into the handbook. `test_docs_coverage.py:22-27` gets a glob over `plugins/*/README.md`. Third-party plugins document themselves, and `md-doc plugins --keys` prints their keys.

---

## 5. Packaging and layout

### 5.1 Recommended layout
```
pyproject.toml              # md-doc-pipeline (core) + [tool.uv.workspace]
uv.lock                     # single lock for core + every Python plugin
md_doc/                     # core: CLI, pipeline, pdf/docx/dotx, md_doc/plugins/, md_doc/api.py, md_doc/diagram_theme.py
tests/                      # core tests
plugins/
  mermaid/   pyproject.toml  md_doc_mermaid/   tests/  README.md
  charts/    pyproject.toml  md_doc_charts/ (+ data/*.json)  tests/
  pptx/      pyproject.toml  md_doc_pptx/      tests/
  llm/       pyproject.toml  md_doc_llm/       tests/ (conftest.py moves here)
  bpmn/      pyproject.toml  md_doc_bpmn/      tests/
  web-editor/ pyproject.toml md_doc_web_editor/ tests/   (moved from md-doc-web-editor/)
  sync-azure/, sync-s3/     (optional, see 5.4)
  nvim/      (Lua, not a uv member; moved from nvim-plugin/)
  vscode/    (TypeScript, not a uv member; placeholder README)
  mcp/       (placeholder README; becomes a uv member when it gets a pyproject)
```

Root `pyproject.toml`:
```toml
[tool.uv.workspace]
members = ["plugins/mermaid", "plugins/charts", "plugins/pptx", "plugins/llm",
           "plugins/bpmn", "plugins/web-editor"]          # explicit: nvim/vscode/mcp have no pyproject
# (alternative: members = ["plugins/*"], exclude = ["plugins/nvim", "plugins/vscode", "plugins/mcp"];
#  explicit is safer: uv rejects a member directory without pyproject.toml, and a new
#  non-Python plugin would otherwise break `uv sync`)

[project.optional-dependencies]
raster  = ["cairosvg>=2.7"]
mermaid = ["md-doc-mermaid", "cairosvg>=2.7"]   # keeps `--extra mermaid` meaning "diagrams everywhere"
charts  = ["md-doc-charts"]                      # md-doc-charts depends on vl-convert-python
pptx    = ["md-doc-pptx"]
llm     = ["md-doc-llm"]
bpmn    = ["md-doc-bpmn"]
extract = ["markitdown[pdf,docx,pptx]>=0.1.0"]
xlsx    = ["markitdown[xlsx]>=0.1.0"]
editor  = ["md-doc-web-editor"]                  # optional extra; core never imports it
azure   = ["azure-storage-file-share>=12.0"]     # or "md-doc-sync-azure", see 5.4
s3      = ["boto3>=1.34"]
all     = ["md-doc-pipeline[mermaid,charts,pptx,llm,bpmn,extract]"]

[tool.uv.sources]
md-doc-mermaid = { workspace = true }
md-doc-charts = { workspace = true }
md-doc-pptx = { workspace = true }
md-doc-llm = { workspace = true }
md-doc-bpmn = { workspace = true }
md-doc-web-editor = { workspace = true }

[tool.uv]
default-groups = ["dev"]        # drop "editor" from defaults: the editor is opt-in now
```
Each plugin: `dependencies = ["md-doc-pipeline>=0.5,<0.6", <its heavy deps>]`, `[tool.uv.sources] md-doc-pipeline = { workspace = true }`, and `[project.entry-points."md_doc.plugins"] mermaid = "md_doc_mermaid:plugin"`. Import names are separate top-level packages (`md_doc_mermaid`), not namespace packages under `md_doc`, so core's hatch config (`packages = ["md_doc"]`) and mypy paths are unaffected.

### 5.2 Why a uv workspace with `plugins/` (rather than extras-only or separate repos)
- **Extras-only** (code stays in `md_doc/`) shrinks dependencies but not the codebase, and it doesn't enforce boundaries. It fails the "lean core" goal.
- **Separate repos** would mean API churn across repos, version matrices, a split handbook, and a second `uv.lock` per repo. The chart-wizard SHA-256 manifest already shows that cost.
- **Workspace:** one lock, one CI run, atomic changes to API plus plugin, one handbook, enforced import boundaries, and independent installs. It also fixes the editor's dual lock and the weasyprint pin skew (`==68.1` vs `>=68,<71`). Once in one lock, the resolver must satisfy both, so core effectively resolves to 68.1 in the workspace lock. Decide whether that is acceptable or relax the editor's pin; the dependabot comment at `.github/dependabot.yml:10` already notes it.
- **Lockstep versions** (one tag, every wheel) until `API_VERSION` 1.0.

### 5.3 Distribution caveat
`release.yml` attaches `dist/*` to a GitHub release and uploads nothing to PyPI (`release.yml:4, 49`). Inside the repo, `uv sync --extra mermaid` resolves the workspace member. **For `pip install "md-doc-pipeline[mermaid]"` elsewhere, `md-doc-mermaid` must be resolvable**: either publish every wheel to an index, or attach them all to the release and document `pip install --find-links <release>`. `release.yml` must run `uv build --all-packages`, and the CI wheel smoke job (`ci.yml:125-146`) should install core plus `[mermaid,pptx]` from built wheels.

### 5.4 Sync backends
Low value as separate distributions: they are already behind extras and core code is ≈180 lines. Do the **registry** (`sync_backends` hook, 3.5) in core now. Move azure and s3 to `plugins/sync-*` only if third-party backends (SharePoint, GCS) appear, or for symmetry. Keeping `[azure]`/`[s3]` as extras means either choice is invisible to users.

### 5.5 Non-Python plugins under `plugins/`
- **`plugins/nvim`: yes, move it.** It is an optional integration and belongs with the others. It is Lua, so it is **not** a uv member (explicit members list). Fallout:
  - CI `ci.yml:48-56` (`dofile('nvim-plugin/tests/run.lua')`)
  - README link (`README.md:31`)
  - `test_docs_coverage.py:26`
  - **Users' plugin-manager configs.** The nvim README tells people to point lazy.nvim, packer, vim-plug or `runtimepath` at `/path/to/md-doc-pipeline/nvim-plugin` (`nvim-plugin/README.md:46, 58, 70, 80, 94`). Moving it silently breaks their editor setup. Options: leave a `nvim-plugin -> plugins/nvim` symlink for one release (fails on Windows checkouts without symlink support), or announce it loudly in CHANGELOG and the README.
- **`plugins/vscode`**: TypeScript, not a member. Give it its own `package.json` and CI job later. It wants the same `/api/plugins`-style metadata (config keys, fence languages) as the web editor, which is another argument for core exposing it as data (`md-doc plugins --json`).
- **`plugins/mcp`**: an MCP server wrapping the CLI will almost certainly be Python. Add it to `members` when it gets a `pyproject.toml`. It is the natural consumer of `md_doc.api` (`build_document`, `lint_*`, `handbook_text`). It overlaps with the LLM plugin's agent `ToolBox` (`llm/agent.py`: list/read/write/lint/build/config/brief/fields/handbook). Consider one shared tool layer, owned by core's facade, with both `llm` and `mcp` as thin front ends.

---

## 6. Staged migration plan

Every stage keeps `uv run pytest` green and changes no output (`tests/parity` as the guard).

### Stage 0: groundwork inside core (no behaviour change)
1. Create `md_doc/diagram_theme.py` and move the generic half of `mermaid.py` into it: palette and `_tokens`, colour helpers, `_FontMetrics`/`register_fonts`/`font_generation`/`_text_w`, CSS theme extraction, `diagram_theme`, `svg_natural_width`, `_svg_root`. `mermaid.py` re-imports them. Repoint `pdf.py`, `docx.py`, `pptx.py`, `charts.py`, `table_layout.py`, `_assets.py`, the editor `server.py:404` and the two tests. Split `test_mermaid_theme.py`.
2. Add `md_doc/api.py` (facade, 4.2). Add `mddoc-img://` with the `mermaid://` alias, and `md_doc/fences.py` (one dispatcher, fixed slot, unified fallbacks).
3. Independent and the quickest install win: make `markitdown` lazy, move it to `[extract]`, give `md-doc extract` a clear error, add a doctor line. The editor and LLM plugins declare `md-doc-pipeline[extract]`.

### Stage 1: registry, with Mermaid extracted to `plugins/mermaid` (owner's step 1)

> **Status (#101):** done. The registry, `md_doc.api`, the uv workspace, the CI boundary and the
> swatches example landed in #128; Mermaid moved to `plugins/mermaid` (`md_doc_mermaid`, BPMN
> type included) afterwards. Differences from the plan below, following the owner's decisions:
> the core wheel stays core-only, so Mermaid is installed by default through the `plugins`
> dependency group (`uv sync`), not as a hard dependency or through the `[mermaid]` extra (which
> still means cairosvg); the plugin reaches the theme only through `md_doc.api` (which gained
> `dark_surface`, `EDGE_COLOUR`, `OTHER_COLOUR` and `CRITICAL_COLOUR`); and the
> `md_doc.mermaid` shim raises `ImportError` naming `uv sync --group mermaid`. Charts stay a
> built-in until stage 2. Integration tests skip with `pytest.importorskip("md_doc_mermaid")`.
- `md_doc/plugins/`: `Plugin`, `KeySpec`, `FormatBuilder`, `FenceRenderer`, `RenderContext`, entry-point discovery, `API_VERSION`, isolation. Register core built-ins (pdf/docx/dotx formats, critic, forms, directives, components, local sync) through it. Add `md-doc plugins [--json] [--keys]`, doctor integration, computed config keys with `FLOAT_KEYS` and `scope`, the core secret-key rule, `KNOWN_*` tables, lint for missing plugins.
- **Design the hook set against both Mermaid and the LLM branch now** (§7), so Stage 1b needs no API changes.
- Convert the root to a uv workspace, initially with just `plugins/mermaid`.
- Move the ≈10,200 Mermaid-specific lines to `plugins/mermaid/md_doc_mermaid/`. Optionally split the file and replace the `_render_by_type` ladder with a type table.
- **Compatibility:** `md_doc/mermaid.py` stays as a shim re-exporting `render_to_svg`, `render_to_svgs`, `process_html` and the theme names (the handbook Python API, ≈7053), with a `DeprecationWarning`. If the plugin is absent it raises an `ImportError` naming `[mermaid]`. **For 0.5.x core lists `md-doc-mermaid` as a hard dependency**, so `pip install md-doc-pipeline` keeps rendering Mermaid in PDFs. In **0.6** it moves to the `[mermaid]` extra only (already defined to include it).
- Tests: `tests/test_mermaid.py` (1,463 lines) and the Mermaid half of `test_mermaid_theme.py` move to `plugins/mermaid/tests/`. Integration tests that build docs containing Mermaid (`test_docx_parity.py`, `test_pptx_builder.py`, `tests/parity`) stay in core with a `requires_plugin("mermaid")` marker. Add a core-only CI job (`uv sync --package md-doc-pipeline`) proving fallbacks and lint warnings. CI runs `uv sync --all-packages --group dev` and `pytest tests plugins/*/tests …`. Coverage gates per package (`--cov=md_doc`, `--cov=md_doc_mermaid`), because removing the heavily tested Mermaid code shifts core's percentage.
- Docs: handbook sections stay put, plus install lines. New handbook section `#plugins` (registry, `md-doc plugins`, writing a plugin): add a `PACK` span in `tools/build_skills.py` (new skill `md-doc-plugins` with a hand-written `SKILL.md`, or under `md-doc-workspace`). Update AGENTS.md (repo layout, architecture item 4, "new keys go in `config_schema.py`" → "core keys there; plugin keys in the plugin's `config_keys`", commands).

### Stage 1b: `plugins/llm` (second proof, rebased from `feature/llm-integration`)
See §7. Move `md_doc/llm/*` and `cli_ai.py` to `plugins/llm/md_doc_llm/`. Replace each core edit with its hook. Move `tests/conftest.py`'s LLM fixture and `test_llm_*` into `plugins/llm/tests/`. While the editor is still at `md-doc-web-editor/`, the assistant either waits for Stage 3 or registers through a minimal `md_doc_web_editor.extensions` group added in this stage.

### Stage 2: charts → `plugins/charts` (owner's step 2)
Move `charts.py` and `data/*.json`. Keep a `md_doc/charts.py` shim. `[charts]` → `md-doc-charts`. Move `tests/test_charts.py`. Editor routes `/api/charts/*` (`server.py:400-424`) get guarded now, and become a charts editor contribution after Stage 3. **Fix in passing:** `charts._inline_data` (`charts.py:175-222`) reads `data.url` via `Path(url)`, so absolute or `../` paths are allowed and bypass the editor's scoped resolver (see Risks). Switch it to `ctx.read_asset`.

### Stage 3: editor → `plugins/web-editor` (owner's step 3; a pure move, separate PR)
`git mv md-doc-web-editor plugins/web-editor`, then delete its `uv.lock` and join the workspace. Path fallout to fix in the same PR:

| File | Line(s) | Change |
|---|---|---|
| `pyproject.toml` | 84 (`editor` group), 97-101 (`default-groups`, `[tool.uv.sources]` path) | workspace source; optional extra/group; drop from default groups (owner's "secondary") |
| `plugins/web-editor/pyproject.toml` | `[tool.uv.sources] md-doc-pipeline = { path = "..", … }` | `{ workspace = true }` (".." would now point at `plugins/`) |
| `.github/workflows/ci.yml` | 34, 46 (`pytest … md-doc-web-editor/tests/`), 70, 143-145 (`uv build --directory md-doc-web-editor`, `smoke_installed.py`) | new paths, `--all-packages` |
| `.github/dependabot.yml` | 10 (comment, plus any `directory:` entries) | path |
| `.gitignore` | 44-45 (pdf.js vendor un-ignore rules) | **easy to miss**: the vendor `legacy/build/*.mjs` files would become ignored or untracked |
| `tests/test_docs_coverage.py` | 25 (README render), 98 (`tokenizers.js` path) | new paths, or a glob over `plugins/*/README.md` |
| `tests/browser/studio.cjs`, `remote.cjs` | 9 (`path.resolve(__dirname, "../..")` is the repo root, unchanged), plus module imports | probably fine; verify they run from the repo root |
| `plugins/web-editor/tests/test_chart_wizard.py:175`, `test_studio.py:24` | `parents[2]` → repo root | **becomes `parents[3]`** |
| `THIRD_PARTY_NOTICES.md` | 9, 54 | paths |
| `README.md` | 31 (link) | path |
| `docs/handbook.md` | 112, 6984 (`../md-doc-web-editor/README.md`) | path. Then run `tools/build_skills.py`: the generated `.agents/skills/*/references/{getting-started,troubleshooting}.md` contain the link, so `test_skills_pack` fails until regenerated. |
| `AGENTS.md` | repo layout, the "Web editor" paragraph added by the LLM branch | paths |
| `check.sh` | only runs `pytest tests/` (no editor tests), `mypy md_doc/` | optionally add `plugins/*/tests`; no breakage |
| `pyproject.toml` sdist include | already excludes the editor ("optional editors are separate packages") | unchanged. Plugins aren't in the include list, so core sdist stays lean. Plugin sdists come from `uv build --all-packages`. |
| presentation-framework repo | its SHA-256 manifest flow references `md-doc-pipeline`'s `md-doc-web-editor/.../static/` | coordinate the path change there |
| local dev | `.venv` editable finder points at old path | `uv sync` re-creates it |

### Stage 4: pptx → `plugins/pptx`
Move `builders/pptx.py` (1,051 lines) behind the format hook using only `md_doc.api` (3.6 lists every internal it uses today). Keys `pptx_template`, `slide_size`, `slide_split` move to its `config_keys`. Add lint rules (unknown `<!-- slide: layout -->` names, which today only warn at build). `review_modes={"accept","reject"}` replaces `critic.py:92, 379`. python-pptx leaves core deps and the doctor core list (`cli.py:729`). It stays in `[extract]` via markitdown. Keep `[pptx]` in `[all]`. Move `test_pptx_builder.py`. Handbook `#slides` stays, with an install line. `outputs: [pptx]` without the plugin produces a warning plus hint (4.4). The editor's format lists come from `/api/capabilities` built from the registry.

### Stage 5: `plugins/bpmn` (first plugin written from scratch against the API)
Fence `bpmn` plus asset type `.bpmn`. BPMN 2.0 XML from a modeler carries DI coordinates, so rendering needs no layout engine. Themed through `md_doc.api.diagram_theme`. If it needs anything beyond the facade, fix the API before 1.0.

### Stage 6 (optional)
Editor contributions manifest (`/api/plugins`: insert items, highlight keys, static bundles at `/static/plugins/<name>/`, `ChartCatalog`-style `MdDocEditor.contribute({...})` with lazy `loadScript`). Sync backends as plugins. `:::` figure components as a plugin. `vscode` and `mcp` built on `md-doc plugins --json` and `md_doc.api`.

---

## 7. The LLM branch as the second test of the hook API

### 7.1 Every core change on `feature/llm-integration`, and the hook it implies

| Core change (HEAD...FETCH_HEAD) | What it does | Hook / core API it needs | Verdict |
|---|---|---|---|
| `cli.py` end: `from .cli_ai import ai; main.add_command(_ai_group)` | `md-doc ai ping/agent/draft/review/fix/ask` | **CLI command contribution** (lazy group) | genuine, needed |
| `cli.py` `brief` command (+~60) | show the `_brief.md` cascade | CLI command contribution (plugin-owned `md-doc brief`) | genuine. Lives in the plugin. |
| `cli.py` `new folder --brief` | write `_brief.md` on scaffold | **option contribution to a core command** | not worth a hook. Use `md-doc brief init PATH` in the plugin. |
| `cli.py` `build --ai-refresh`, threaded through `_build_document(ai_refresh=)` and `render(...)` | regenerate cached AI output | option contribution to `build` **plus** plumbing a value into render hooks | avoid in v1: `md-doc ai refresh [PATH]` (clears the cache, then builds with `--force`), or `MD_DOC_LLM_REFRESH=1`. Later, generic `build_options` contributions that land in `RenderContext.options`. |
| `cli.py:192` `_BUILD_DEP_NAMES += "_brief.md"` | brief edits invalidate outputs | **build-input contribution** (`build_inputs`) | genuine, tiny |
| `cli.py` `_doctor_llm()` | settings, key presence, CLI agent on PATH | **doctor hook** | genuine |
| `renderer.render(ai=, ai_refresh=, ai_events=)`; `env.globals["ai"] = LazyGenerator`; post-Jinja `generator.expand(...)` | an `ai("…")` call in double braces and `<!-- ai: … -->` | **`jinja_globals`** + **`rendered_post`** hooks; core **`RenderContext.mode`** = `build` (network allowed) / `preview` / `lint` (cache only); **`ctx.report`** for events | genuine, and the most important. A render mode that forbids network access in previews and lint is good core policy for any future plugin (data fetch, includes from URLs). Keep the plugin-specific kwargs **out** of `render()`'s public signature. |
| export path `render(…, ai="generate")` | builds generate | covered by `mode="build"` | — |
| `config.py` `BriefLayer`, `load_brief`, `render_brief`, `BRIEF_*` | additive `_brief.md` cascade with `inherit: false` | generic **`md_doc.api.cascade_files(doc, name)`** in core (the same walk as `load_merge_fields`). Brief semantics stay in the plugin. | core API, not a hook. Open question: are briefs a core concept? (8) |
| `config_schema.py` `llm*` keys in BOOL/INT/ENUM/KNOWN | validation and unknown-key warnings | **config-key contribution** (`KeySpec`) | genuine |
| `config_schema.py` `USER_LEVEL_KEYS` (warning, then ignored, in project config) | a cloned repo must not redirect your API key or launch a CLI agent | `KeySpec(scope="user")`, **enforced by core** | genuine and security-critical. Core must strip user-scope keys from project cascades for *every* consumer, not just warn. |
| `config_schema.py` `*_api_key` → error | never store secrets in config | core rule regardless of plugins | land in core |
| `config_schema.py` `llm_temperature` 0–2 | float range | core `FLOAT_KEYS` / `KeySpec(type="float", range=…)` | small core improvement |
| `linter.py` `_check_ai_directives` | directive syntax; "LLM off and nothing cached" warning | **document lint hook** (needs body, first line, undeclared Jinja vars, config, paths) | genuine |
| `linter.py` `known_vars |= {"ai"}` | `ai` isn't an undefined variable | falls out of `jinja_globals` automatically (the linter asks the registry for global names) | genuine, free |
| `linter.py` `lint_brief_file` + `rglob("_brief.md")` | lint sidecar files | **`lint_files` hook** keyed by filename | genuine |
| `pyproject.toml` hatch `force-include docs/handbook.md → md_doc/data/handbook.md`; `llm/handbook.py` guesses paths relative to `md_doc/` | agent reads the handbook | core ships the handbook and exposes **`md_doc.api.handbook_text()`** (also wanted by `mcp`, `vscode` and the editor) | core API. Without it the plugin's path guess (`here.parent / "docs"`) breaks once it lives in `plugins/llm/`. |
| `llm/agent.py:217, 230, 246-259, 312` imports `extractors`, `linter`, `config`, **`cli._build_document`** | agent tools | `md_doc.api` (`extract_file`, `lint_*`, `load_config`, `load_merge_fields`, `build_document`) | facade. `cli._build_document` is private and must not be a plugin dependency. |
| `tests/conftest.py` (autouse, imports `md_doc.llm`) | isolate user LLM config | moves to `plugins/llm/tests/conftest.py` | **would break the core-only test job if left in core** |
| editor: `assistant.py` via `install_assistant`, `assistant.js`, `editor.js`/`index.html`/`editor.css`, `tokenizers.js` keys, `snapshots.py` copying `.md-doc/ai-cache` | editor assistant | **editor-level** hooks owned by `plugins/web-editor`: route installer, static bundle, UI slot, highlight keys from the registry, **snapshot extra paths** | genuine, but editor hooks, not core hooks |

**What this teaches about the API beyond Mermaid:** Mermaid exercises only fences, theme and lint. The LLM branch adds CLI commands, config keys with scope, float types, Jinja globals, a post-Jinja transform, render modes (offline previews), sidecar files (lint plus build inputs), doctor checks, a facade for build/lint/extract/handbook, and second-level editor hooks. Between them the two cover nearly the whole proposed surface. pptx then tests the format hook, and BPMN tests the asset-type hook.

### 7.2 Recommendation: land it as a plugin, not land-then-extract
- The core footprint is thin (≈380 changed lines across six core files) and **every edit maps onto a hook the design needs anyway**. Rebasing it costs about as much as merging it.
- Land-then-extract would publish `render(ai=…, ai_refresh=…, ai_events=…)`, `_build_document(ai_refresh=…)`, `config.load_brief` and the `llm_*` keys as core surface. The editor and agent code would come to depend on them, and a later extraction becomes a breaking change.
- The branch edits `md-doc-web-editor/…` paths that Stage 3 moves, so landing it first guarantees conflicts with the move. Rebasing after Stage 1 (and ideally after Stage 3 for the assistant half) avoids that.
- Security: the user-scope key rule belongs in core config handling, designed once, not bolted onto `validate_config` warnings.
- **Sequence:** Stage 1 builds the registry with the hook list in §7.1, then Stage 1b rebases the branch into `plugins/llm/`. The assistant lands into `plugins/web-editor/` after Stage 3, through the editor's extension group. **If the owner needs it sooner:** merge `plugins/llm/` against a **minimal registry v0** that has only the hooks it uses (commands, config keys, jinja_globals, rendered_post, lint, lint_files, build_inputs, doctor). That is still better than merging into `md_doc/`.
- The branch's design is already plugin-friendly in spirit: stdlib-only, lazy (`LazyGenerator`), off unless `llm: true`, and a committed, model-independent cache.

---

## 8. Risks

1. **Plugins escaping the editor sandbox.** The editor confines builds by monkeypatching five private functions (`worker.py:18-75`). Plugins that open files themselves escape it. **It already happens:** `charts._inline_data` (`charts.py:175-222`) reads `data: {url: …}` through `Path(url)`. Absolute and `../` paths are accepted, nothing goes through `_resolve_asset`, so a chart block in an edited document can read any `.json`/`.csv`/`.tsv` the editor process can read. Worth confirming and fixing independently. Make `ctx.read_asset` the only sanctioned file access, and have the editor patch that one point.
2. **LLM trust boundary.** Project config must never set provider, base URL or key-env (`scope="user"`). With a registry, a *plugin* could also contribute keys or Jinja globals. Third-party plugins run with full user privileges, so treat installing one as trusting it, and say so in the docs.
3. **PDF↔Word parity** depends on one theme and one rasteriser. Keep both in core, and keep parity tests in core.
4. **Silent output changes** if Mermaid or pptx are no longer installed by default. Mitigations: the hard dependency for 0.5.x, lint warnings, `doctor`, `--strict`, and warnings instead of errors for known-but-missing formats.
5. **Public API freeze.** `md_doc.api`, `RenderContext`, `Figure` and the hook signatures become promises. Keep them small, exclude DOCX walker tag hooks, and version via `API_VERSION`.
6. **Distribution.** No PyPI today. Extras pointing at plugin distributions only resolve inside the workspace unless the wheels are published or attached (5.3).
7. **Single lock pin conflicts.** The editor's `weasyprint==68.1` constrains everyone once there is one `uv.lock`.
8. **Global state and concurrency.** Mermaid ContextVars, font registries, `_RASTER_LOCK`, the LLM `settings._warned` set. `-j N` and the long-running editor worker require re-entrant plugins.
9. **Test and coverage reshuffle.** Use per-package coverage gates, run CI with all packages, add a core-only job, and use `requires_plugin` markers so a plain `uv run pytest` skips instead of failing.
10. **Path-move fallout** (Stage 3 table): `.gitignore` vendor rules, `parents[2]`, generated skills references, the presentation-framework manifest, nvim users' configs.
11. **Scope creep.** If install size is the real pain, the `[extract]` move in Stage 0 delivers most of it in a day. The plugin work is about code size and maintainability.

## 9. Open questions for the owner

### Decision: briefs live in `_meta.yml`, not `_brief.md` (owner, 2026-12-20)

`feature/llm-integration` hasn't been reviewed yet. When it's reworked as `plugins/llm`,
replace the separate `_brief.md` files with a `brief` key in `_meta.yml` and in document
frontmatter:

```yaml
# _meta.yml
brief: |
  Proposals for Stormfront. Formal tone, Australian English, always quote in AUD.
brief_inherit: false   # optional: drop the briefs from folders above (was `inherit: false`)
```

What has to carry over from the branch's `load_brief` / `render_brief` (`md_doc/config.py`):

- **Additive cascade, not override.** Every other `_meta.yml` key is shallow-merged, so the
  deepest value wins. Briefs on the branch are concatenated root → document, each under a
  "Brief for <folder>" heading. So the config-key hook needs a per-key **merge strategy**
  (`replace` by default, `append` for `brief`), which is another genuine core hook need.
- `inherit: false` becomes `brief_inherit: false`. The branch's `title` brief key can be
  dropped, since the folder name or the `_meta.yml` `title` serves.
- The size warning (32k characters) moves to a lint rule on the resolved `brief`.
- Trade-off accepted: long Markdown inside a YAML block scalar loses Markdown preview and
  highlighting in editors. If that hurts later, allow `brief_file: notes.md` as an escape
  hatch rather than bringing back a magic filename.
- Ownership: `plugins/llm` contributes the `brief` / `brief_inherit` keys and the merge
  strategy through the config-key hook, so the core gets no brief-specific code. Other
  plugins (MCP, VS Code) read the resolved `brief` like any config value.


### Idea: guided setup after `git clone` (owner, 2026-12-20)

> **Built in #102:** `md-doc plugins` (`list`, `status`, `install`, `remove`) and
> `md-doc setup` (numbered checklist with plain click prompts; `--with`, `--without`, `--all`),
> with `init.sh` / `init.bat` handing over to it. Plugins are dependency groups rather than
> extras, so each change is one `uv sync --no-default-groups` that repeats the groups and
> extras the environment already has. See the handbook, `#commands-setup` and
> `#commands-plugins`.

Nobody should have to remember `uv sync --extra …` incantations. After cloning, one command
asks what you want and does the rest.

- **One engine, three front ends.** Add a core `md-doc plugins` command (`list`, `install`,
  `remove`, `status`) that wraps the `uv sync` calls and reads plugin metadata from the
  registry and `plugins/*/pyproject.toml`. The setup TUI, the editor's Plugins menu and
  scripts all call it, so the install logic exists once.
- **Entry point.** `init.sh` / `init.bat` already check Python, install uv, run `uv sync` and
  offer the WeasyPrint system libraries. Keep those bootstrap steps, then hand over to
  `uv run md-doc setup`. It shows a checklist of plugins (Mermaid, charts, PowerPoint,
  extract, LLM, web editor, sync backends), each with its one-line description and what it
  installs, then runs the installs and finishes with `md-doc doctor`.
- **Re-runnable.** `md-doc setup` shows what's installed and lets you add or remove plugins.
  Selections are just extras, so `uv sync` stays the source of truth with no extra state.
- **Keep core lean.** The TUI must not drag a large dependency into core. Use a small prompt
  library (or plain numbered prompts with click) rather than a full TUI framework, and fall
  back to non-interactive flags (`md-doc setup --with mermaid,extract`, `--all`) for CI and
  scripts.


### Idea: install plugins from the editor (owner, 2026-12-20)

> **Built in #102**, in `md-doc-web-editor` before its move to `plugins/web-editor`: the
> Plugins menu runs `md-doc plugins`, restarts the preview workers and says when the editor
> itself needs a restart (a new plugin's editor routes and scripts are mounted at start-up).

A **Plugins** menu in the web editor that lists available plugins (from `plugins/*` in the
checkout), shows which are installed, and installs or removes them. Notes for when it's built:

- Install means running `uv sync --extra <name>` (or `--all-extras`) in the repo, then
  restarting the editor's worker so the entry points are re-read. Python can't reliably
  hot-load a newly installed distribution into a running process.
- List from the same entry-point metadata the registry uses, plus each plugin's
  `pyproject.toml` (name, description, extra), so the menu never keeps its own list.
- **Security:** installing runs package-manager commands. Allow it only when the editor is
  bound to `127.0.0.1`, and disable it under `--host 0.0.0.0` unless explicitly enabled.
- Fits after the editor moves to `plugins/web-editor` (stage 3), since it depends on the
  registry API.


1. **Goal priority: decided (2026-12-20).** The goal is **containing the effects of a change**. Changing one thing today ripples through the codebase, and with a few real users each change is risky. Writing more plugins safely, mainly by the owner, follows from that. Install size is secondary. Consequences for the plan:
   - The public `md_doc.api` surface and the hook contracts are the most important deliverable. Define them early, version them (`API_VERSION`), and treat changes to them as breaking.
   - CI enforces the boundary. Core must not import from `plugins/` (import-linter contract). A plugin may import only `md_doc.api`, never `md_doc._*` or builder internals.
   - CI runs the core test suite **with no plugins installed**, plus a job per plugin, so a plugin change can't break core unnoticed and the reverse shows up as a failing contract test.
   - Golden-output tests: a few reference documents built to PDF and DOCX, checked for unintended changes, catch the cascading effects that unit tests miss.
   - Extract Mermaid first anyway. It's the biggest coupling (about 600 shared lines) and proves the API under real load.
2. **Defaults:** must `pip install md-doc-pipeline` keep rendering Mermaid (and building pptx) with no changes through 0.5.x? Is dropping them from the default install in 0.6 acceptable?
3. **Compatibility shims:** how long to keep `from md_doc.mermaid import render_to_svg` (documented) and `md_doc.charts` working?
4. **Distribution: decided (2026-12-20).** Plugins aren't published. They're installed from the repo with `uv sync` (`uv sync --extra mermaid`, `uv sync --all-extras`), resolving as workspace members through `[tool.uv.sources] md-doc-mermaid = { workspace = true }`. Consequences: `release.yml` stays core-only for now. The core wheel attached to a GitHub release must not list plugin distributions in its extras, or `pip install "md-doc-pipeline[mermaid]"` from that wheel fails to resolve. Either drop those extras from the released metadata or note that plugins need a repo checkout. Revisit if anyone installs outside the repo.
5. **`_brief.md`: decided.** Briefs become a `brief` key in `_meta.yml` / frontmatter with an append merge strategy. See the decision above.
6. **`--ai-refresh`:** acceptable as `md-doc ai refresh`, or must plugins be able to add options to `md-doc build`?
7. **Extract: decided (2026-12-20).** Extract becomes a plugin, `plugins/extract`, which owns `md-doc extract`, `extractors.py` and the `markitdown` dependency. Core no longer installs markitdown. The editor's import and the LLM agent's file import depend on the extract plugin, so the registry needs plugin-to-plugin dependencies, declared in each plugin's `pyproject.toml` and checked at load time with a clear "install the extract plugin" message.
8. **Editor in the single lock:** accept core resolving to `weasyprint==68.1` in the workspace, or relax the editor's pin?
9. **nvim move: decided (2026-12-20).** Hard move to `plugins/nvim`, no symlink. The owner is the only user. Add a CHANGELOG line.
10. **BPMN input:** modeler XML with DI (feasible), a text DSL needing auto-layout (Mermaid-flowchart-sized effort), or both? Inline fence, linked `.bpmn` file, or both?
11. **MCP vs the LLM agent:** share one tool layer, owned by `md_doc.api`, between `plugins/mcp` and `plugins/llm`?
12. **Per-workspace enable/disable** of plugins (a `plugins:` config key)? This matters for remote workspaces opened in the editor.
