---
name: md-doc-workspace
description: Set up and manage md-doc workspaces — install and check md-doc, create a company or client workspace, folder `_meta.yml` cascades, merge-field schemas, named remote workspaces, installing and writing plugins, building, exporting, syncing and registering outputs, and diagnosing failed builds. Use when the user asks to set up, organise, build, export, publish or troubleshoot an md-doc project rather than write a document's content.
compatibility: Needs a checkout or install of md-doc-pipeline (the md-doc command) to lint and build; without one, return the Markdown source unbuilt.
---

# md-doc workspaces: setup and management

md-doc turns folders of Markdown into PDF, Word (`.docx`/`.dotx`) and PowerPoint. A
*workspace* is a folder tree where each level's `_meta.yml` and theme CSS cascade down to
the documents below it. Live company libraries go in `workspace/<company>/`, never in
`examples/`. Run commands with `uv run md-doc …` from a checkout (`md-doc …` when installed).

## Recipe: install and check the environment

1. `uv sync`, then `uv run md-doc setup --with NAMES` for the features needed (`charts`,
   `mermaid`, `llm`, `s3`, `azure`, `xlsx`; `uv run md-doc plugins list` shows them all).
   It keeps what is installed; a bare `uv sync --extra …` would drop the rest.
2. `uv run md-doc doctor` — fix every failure before claiming a build works. WeasyPrint needs
   Pango/Cairo system libraries ([troubleshooting](references/troubleshooting.md)).

## Recipe: create a company workspace

Follow [workspace-setup.md](references/workspace-setup.md) exactly. In short:

1. **Gather** organisation name, formats, cover choice, brand colours/fonts, page size, logo
   paths, header/footer wording, grouping (clients, products) and Word field names. Ask for
   missing essentials *in one message*; never invent brand values, legal text or addresses.
2. **Check** `md-doc doctor`, and that `workspace/<slug>/` does not already exist.
3. **Theme and root config** — `md-doc theme init workspace/<slug>/` (for brand work use the
   `md-doc-theming` skill). Keep only company-wide defaults in the root `_meta.yml`.
4. **Folders and starters** — `md-doc new folder clients/<name> --in workspace/<slug>/`,
   `md-doc new doc <name> --in <folder>`. Folder `_meta.yml` holds only new values/overrides.
   Shared wording goes in `templates/*.md`; Word fields in `_merge_fields.yml`.
5. **Validate** — `md-doc fields <folder>`, `md-doc lint --render workspace/<slug>/`,
   `md-doc build workspace/<slug>/ --force`; open the outputs and look at them.
6. **Report** the tree, where each setting lives, defaults used, checks actually run, and the
   build command. Do not `git init`, commit or push unless asked.

## Recipe: change a setting for part of a tree

1. Decide the level: company root, client/product folder, or one document's frontmatter
   (deepest wins; frontmatter beats every `_meta.yml`).
2. Look the key up in the key index in [configuration.md](references/configuration.md) —
   unknown keys are lint errors.
3. Set it at that level only, then `md-doc lint` and rebuild that folder. If nothing changes,
   see "My `_meta.yml` change had no effect" in [troubleshooting.md](references/troubleshooting.md).

## Recipe: plugins

1. `uv run md-doc doctor` lists the installed plugins, their fences and config keys, and any
   that failed to load. A lint warning such as "```swatches block needs the swatches plugin"
   names the command that installs it (usually `uv sync`, or `uv sync --group <name>`);
   `uv run md-doc plugins install <name>` does the same without dropping anything else.
2. Plugin config keys go in `_meta.yml` or frontmatter like core keys; check their merge
   strategy (`append` keys add up down the folder tree) in [plugins.md](references/plugins.md).
3. Writing a plugin: copy `plugins/swatches`, import only `md_doc.api`, and follow
   "Writing a plugin" in [plugins.md](references/plugins.md). Never import a plugin from
   `md_doc/`.
4. A plugin that needs more than fences, keys and lint rules (an `md-doc` subcommand, a
   `build` option, a Jinja function, a `<!-- name: … -->` directive, `doctor` lines or a
   browser editor panel) uses the optional `Plugin` fields in "Extension points" in
   [plugins.md](references/plugins.md). Network calls belong only in `build` mode
   (`ctx.allow_side_effects`); previews and lint use cached results.

## Recipe: LLM integration (the `llm` plugin)

1. It is off until `llm: true` and a connection in the user's `~/.config/md-doc/llm.yml`
   (never a project `_meta.yml`: `llm_provider`, `llm_base_url` and `llm_api_key_env` are
   ignored there). `uv run md-doc ai ping` and `md-doc doctor` check it. API keys stay in
   environment variables; config names the variable only.
2. Say what a folder's documents are for with `brief:` in its `_meta.yml` (or a document's
   frontmatter); the deepest one wins and every LLM request carries it.
3. `<!-- ai: … -->` directives and `{{ ai("…") }}` are generated by `md-doc build` and cached in
   `.md-doc/ai-cache/` (commit it); `--ai-refresh` regenerates. Lint and previews read the cache
   only. Details: [llm.md](references/llm.md).

## Recipe: build, export and publish

- Build: `md-doc build <path>` (incremental; `--force` to rebuild, `-j N` in parallel,
  `--format pdf|docx|dotx|pptx|all` to override `outputs`, `-o DIR` or `output_dir` to route).
- Export a notes vault: mark notes `export: true`, then `md-doc export <vault>` (`--dry-run`
  first, `--tag`, `-o`) — see [exporting.md](references/exporting.md).
- Sync to Azure/S3/local: `sync_target` + `sync_config` in `_meta.yml`, secrets as `${ENV}`
  references only, then `md-doc sync <path>`. Register: `md-doc register <path>`.
- Named remote workspaces: `md-doc workspaces`, then `-w NAME` on build/lint/export.

## Rules

- Do not edit `md_doc/` to configure a document library.
- Credentials live in environment variables, never in `_meta.yml`.
- Report only checks you actually ran.

## References

| File | Read when |
|------|-----------|
| [getting-started.md](references/getting-started.md) | Installing, the first document, the browser editor |
| [workspace-setup.md](references/workspace-setup.md) | Creating a company workspace (the full procedure) |
| [configuration.md](references/configuration.md) | General/sync keys, output placement, the **complete key index** |
| [commands.md](references/commands.md) | Every command, option, env var, remote workspaces file, exit codes |
| [exporting.md](references/exporting.md) | `md-doc export` and `export:` frontmatter |
| [troubleshooting.md](references/troubleshooting.md) | Build failures, stale outputs, ignored config |
| [python-api.md](references/python-api.md) | Calling md-doc from Python |
| [plugins.md](references/plugins.md) | Installing plugins, plugin config keys, writing a plugin against `md_doc.api`, extension points (commands, build options, Jinja functions, directives, doctor, editor) |
| [llm.md](references/llm.md) | The `llm` plugin: setup and security rules, the `brief` key, `md-doc ai`, build-time `ai` generation and its cache, the editor's assistant |
