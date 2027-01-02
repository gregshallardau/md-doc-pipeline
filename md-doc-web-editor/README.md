---
title: md-doc browser editor
outputs: [pdf]
cover_page: false
---

{% raw %}
# md-doc Document Studio

A local browser workspace for the [md-doc pipeline](https://github.com/gregshallardau/md-doc-pipeline). Edit Markdown, inherited metadata and themes, review the actual generated PDF, and export PDF, DOCX, DOTX or PowerPoint. Monaco provides the source editor; PDF.js displays the pipeline's immutable output. All browser assets are bundled locally.

![md-doc studio: Markdown source beside the live PDF preview](../docs/images/editor-tables.png)

## Launch

From the repository root:

```bash
uv sync --group editor
uv run --offline --no-sync md-doc-edit
```

With no directory, the editor discovers local folders under `workspace/` and the remote shares in `workspace/remote-workspaces.yml`, falling back to examples on a fresh checkout. The workspace button switches between available workspaces; unmounted shares remain listed. Each workspace has its own editor session, buffers and output artifacts. New workspaces appear without restarting.

An available configured remote workspace is opened before local samples. Its configured `path` is used exactly; relative paths resolve from the project directory. The header identifies remote workspaces and the explorer displays the full directory path. **Choose document folder** lets you explicitly open a nested folder without changing the configuration or guessing where documents live.

The Files rail button toggles the sidebar. Click the workspace row to collapse its files, or use **Expand all / Collapse all** for folders. New sessions open the first two folder levels; folder badges count Markdown documents recursively. When the workspace has any `templates/` folder, the tree splits into **Documents** and **Templates** areas. Each has a collapsible, sticky heading with a count; **Only** (shown on hover) collapses the other area so you see just that one, and **Show all** brings both back. Templates keep their folder path, so you can see which level each `templates/` folder belongs to, and the file filter searches both areas. The choice is remembered per browser. PDFs, Office outputs, images and authoring files appear alongside Markdown. Clicking a `.pdf`, `.docx` or `.dotx` shows it in the output preview pane instead of downloading it (PDF through the bundled PDF.js; Word files through the bundled docx-preview, an HTML approximation of Word's layout); the pane's download button saves the file, and opening a Markdown document returns the pane to its live preview. Images open in a browser tab and PowerPoint files download. **Dark mode / Light mode** is available directly in the header.

In Source mode, click a `{% include "fragment.md" %}` line (or press **Alt+Enter**) to expand its source directly into the main editor. Multiple and nested templates share the document's font, background, cursor, selection and scrolling. Click an expanded include again to collapse it, or use **Collapse templates** to collapse them all. The source indicator identifies the file under the cursor; **Save source** saves that file, and the main **Save** button / **Ctrl+S** saves changed sources in the expanded document. Template drafts stay separate from the parent source and update the final document's PDF without writing to disk. Collapsing keeps drafts. Selections crossing file boundaries cannot be changed in one edit; collapse templates to change an include declaration.

Expanded template sections have a **TEMPLATE · filename** label, a subtle tint and a continuous edge marker. **END TEMPLATE** marks where each expanded section finishes, including its nested templates. The source indicator distinguishes document text from upstream template text; these indicators are editor decorations and do not appear in saved files or output.

The **Outline** shows the composed downstream document, using the pipeline's Jinja rendering and Markdown parser. It includes nested Markdown/HTML template headings, resolves variables, follows loops and excludes conditional sections that will not appear in the output. It updates from unsaved document, metadata and template drafts, including when automatic PDF preview is paused. Clicking a heading expands its source in the main document and navigates there. Template lookup uses the same directory cascade as the final build.

Automatic preview generation waits **1.5 seconds** after typing stops. Choose **3 seconds** or **5 seconds** in **Studio settings → Preview delay after typing**, or use manual refresh. While a render is running, automatic updates are combined into one follow-up using the latest drafts, so edits do not repeatedly cancel long document builds. Manual refresh can replace a running render immediately.

For inline Markdown edits, including unsaved included `.md` files, PDF preview retains the previous layout in an isolated worker. It maps composed content blocks to pages and resumes layout ten pages before the earliest changed block, moving farther back for enclosing paragraphs, tables, heading groups or an unsafe page boundary. Unchanged earlier body pages are reused; headers and footers are refreshed so final page totals remain correct. Markdown composition and CSS calculation still run for the complete document.

The page visible when rendering starts can update before the rest of the document finishes. It appears over the previous PDF with **Updating · visible page ready** status. This page is provisional: total-page counts and references may change, and text selection/forms on it wait for the completed PDF. The final PDF replaces the temporary page, restoring normal viewer features. Downloads, search and thumbnails continue to refer to the last completed PDF during rendering. The preview window receives the same page updates.

Theme, metadata and asset changes invalidate the cache. Interactive forms, footnotes, cross-reference counters, multi-column/flex/grid layouts and general floating/absolutely positioned content use a full render. The pipeline's hidden running date and cover artwork are supported. The adapter is verified against **WeasyPrint 68.1**, pinned by the editor package; other installed versions fall back to the public full-render API. PDF exports always use the normal full renderer. This first implementation rebuilds the tail after an edit; it does not yet reuse an unchanged tail or provide exact Markdown-line-to-page navigation.

Use **Move preview to new window** (the arrow button in the preview panel's header, or the command of the same name) to open the preview in a resizable window, including on a second monitor. The preview panel leaves the dock while the window is open and comes back when you close the window or press its **Dock in editor** button. The window follows the editor’s rendered updates, including unsaved changes, and has independent zoom, page navigation, search, thumbnails and PDF download. Using the action again focuses the existing window. Rendering and automatic/manual refresh remain controlled by the editor.

Linked folders whose targets remain inside the configured workspace are scanned and included in preview snapshots. Cycles, external links and unreadable directories appear as scan diagnostics instead of silently disappearing.

To reproduce remote discovery with sample documents, run from the checkout:

```bash
uv run --no-sync python tools/create_remote_editor_demo.py
```

The generator prints a separate demo project path. Change into that project and launch the checkout's installed `md-doc-edit` executable. It creates two remote fixtures with 15 folders and 50 Markdown files each, plus cascading metadata, imported PDF CSS and an HTML include. One fixture uses linked folders; its first folder is deliberately empty. It leaves existing directories untouched and does not change your real remote configuration.

To open all samples as one directory:

```bash
uv run --offline --no-sync md-doc-edit serve examples/
```

The browser opens at **http://127.0.0.1:8765/**. Choose **Open a sample** for a complete branded document. To work on live documents:

```bash
uv run --offline --no-sync md-doc-edit serve workspace/
uv run --offline --no-sync md-doc-edit serve workspace/acme/ --port 9000
```

Add `--no-browser` to start only the server. The editor answers only requests whose `Host` header names the address it listens on (or `localhost` / `127.0.0.1`), so a web page that rebinds its own domain to your machine cannot reach it. `--host 0.0.0.0` exposes the editor on the network, accepts any `Host` and prints a warning, because the editor has no sign-in; add `--allow-plugin-install` only if the [Plugins menu](#plugins-menu) should still install there. The editor and pipeline must be installed in the same Python environment. In this repository a plain `uv sync` keeps the editor installed (`default-groups` in `pyproject.toml`); if you pass `--no-default-groups`, include `--group editor` to keep it. Installation needs internet access or a populated package cache; running the installed editor does not.

## Editing and preview

- **Source**: Monaco with Markdown, Jinja2, Word fields, PDF forms and YAML highlighting. Each tab retains its buffer, cursor, undo stack and scroll position.
- **Write**: visual editing for supported paragraphs and headings. Frontmatter, templates, forms, tables, HTML, images and other advanced syntax remain protected source blocks. Clicking a protected block opens it in Source. Untouched blocks retain their original source.
- **Output preview**: the actual PDF, including the complete theme, imported CSS, local fonts and images, cover, page breaks, diagrams, headers and footers. Automatic rendering starts after 1.5 seconds of idle time and combines edits made during a running render into one follow-up; pause it or refresh manually for large documents.
- **Unsaved edits**: previews include open unsaved document, YAML, CSS and template buffers. The renderer uses an isolated project snapshot. Preview and export never save these buffers or generate themes in your source project.
- **Pinned document**: opening its metadata, theme or included template keeps the document visible in the preview. Opening another document selects that document's output.
- **Current output**: a status label distinguishes current, updating, out-of-date and failed output. The last successful PDF remains visible during updates and errors. Errors and renderer logs are available from the status bar.

### Panels

The studio is a set of dockable panels, like VS Code: **Files** (the sidebar, which also shows search, outline, shared content and source control), **Editor** (the document tabs and Source/Write editor), **Preview**, **Inspector**, **Problems** and **Output** (render diagnostics). The editor is always present; every other panel can be closed and brought back from its button, menu entry or shortcut.

- **Move a panel:** drag its tab to the left, right, top or bottom edge of another panel to dock it there, or onto another tab strip to stack it as a tab.
- **Resize:** drag the handle between two panels. Focus a handle with Tab and use the arrows (Shift for larger steps); double-click it to give the sidebar its default width, or to share the space equally between two other panels.
- **Maximise:** double-click a tab, or use the maximise button in the panel header. Do the same again to restore it.
- **Change layout** offers side-by-side, stacked, source-only and preview-only arrangements of the editor and preview, and **Reset layout**, which puts every panel back where it started. **Reset layout** is also a command.
- Use **Hide preview** / **Show preview** beside Save in the editor toolbar to toggle the preview panel.

The layout is saved for each workspace in the editor's per-user state database (with the other UI preferences, see [Saving and history](#saving-and-history)) and restored when you reload, in any browser. A change made just before you reload or close the page is kept too: until the server confirms a UI-state write, this browser also keeps it in local storage, and the next load uses and resends it; the server ignores a write from this browser that arrives after a newer one. A layout an earlier version saved in this browser's local storage is moved to the database the first time the workspace opens. A panel that was moved to its own window is docked again on reload. The PDF viewer re-fits **Fit width** and **Fit page** whenever its panel is resized or moved. In narrow windows the panels share the space in the same arrangement; use **Preview only** or the Files button to make room.

The PDF viewer supports page navigation, fit page/width, zoom, text selection, search, lazy thumbnails, bookmarks and maximised preview. Choose **Side by side** in the **Page view** selector to review pairs of pages (1–2, 3–4, and so on), or **Single page** for one page per row. **Fit width** fits the pair to the available width. **Fit width** and **Fit page** recalculate when the current page changes, including landscape sections within portrait documents; fixed zoom percentages stay unchanged. This also works in the preview window. Form test mode is available in Settings; test values do not change source defaults or exported artifacts. Print opens the displayed PDF in a browser tab for the browser's print controls.

**Linked scroll** in the source toolbar is enabled by default and remembered for this workspace. Scrolling the source moves the PDF preview to the corresponding text, including in the preview window. It follows the active document when that document is also selected for preview, and works with expanded includes. Matching uses the last rendered PDF's text, with positions interpolated between matching source lines. Source-only syntax, images, and diagrams follow nearby text; large unrendered edits may need a preview refresh for accurate alignment. Turn Linked scroll off to browse the preview independently. Scrolling the preview does not move the source editor.

JavaScript modules and PDF.js workers are served with explicit browser-compatible content types, independent of system MIME settings. If a viewer module fails to load, Diagnostics reports the failing asset or response type and **Open generated PDF** remains available. Restart the editor and reload the page after updating; the browser can retain a failed module import until reload.

### Files panel

The Files panel works like VS Code's Explorer; when in doubt, it does what VS Code does.

- **New document** (the file **+** button, **Ctrl/⌘+N**, or *New document…* on a right-click menu) opens a menu of scaffolds (report, fillable PDF form, deck, blank). Pick one and a name field appears in the tree, in the folder you last clicked (or the open document's folder), filled with `untitled.md` and the name before `.md` selected. Type a name and press **Enter** to create and open it; **Escape** cancels and creates nothing. A name without an extension gets `.md`.
- **New folder** (the folder **+** button or the right-click menu) also asks for the name inline. The folder is created empty: no `_meta.yml` is written behind your back. Right-click a folder → **Add folder settings** creates its `_meta.yml` and opens it (**Open folder settings** once it exists).
- **Rename** (**F2** or the right-click menu) edits the name in place with only the part before the extension selected, so the extension is kept. Changing or removing the extension asks first. Save a file with unsaved changes before renaming it.
- **Folders** rename the same way (**F2** or the right-click menu), with the whole name selected. Open files in the folder follow the rename and their history moves with them. Save or close a folder's open files before renaming or deleting it.
- **Delete** (or **⌘+Backspace** on macOS) moves the focused file, or a folder and everything in it, to the editor trash after a confirmation; the toast's **Undo** restores it. A folder is kept whole, as one trash item. Folders that contain links or hold more than 128 MiB are refused.
- **Show trash** (on every right-click menu, or the **Trash** command) lists deleted files and folders, newest first, for 30 days. **Restore** puts each back where it was; if the name has been taken since, it says so and keeps the item.
- **Discard** (closing an unsaved tab) and **Use disk version** (after an external edit) offer **Undo** in a toast, which reopens the file with the discarded text as an unsaved change.
- A name that is empty, contains `/`, starts with `.` or is already taken is reported under the field while you type; moving focus away confirms a valid name and drops an invalid one.
- **Right-click** a file or folder (or press **Shift+F10** / the Menu key on a focused row) for the same actions as the toolbar: Open, Rename, Move to…, Duplicate, Move to trash, New document…, New folder, Import documents here, folder settings, Refresh files and Show trash. Folders also offer Rename and Move to trash.
- A click opens a file and keeps keyboard focus in the tree, so F2 and Delete act on it; **Enter** or a double-click opens it and moves into the editor. **↑/↓** move between rows and **←/→** collapse and expand folders. These keys act only while a tree row has focus, never while you type in Source or Write.

Every dialog follows the same rules: **Escape**, **Cancel**, the close button or finishing the action closes it, and a click outside never does, so nothing you typed is lost. Quick open is a picker rather than a dialog and, as in VS Code, closes when you click elsewhere.

## Document tools

The inspector shows editable common properties, the configuration cascade and provenance, the resolved PDF theme, included templates, and documented merge fields. Simple property changes update individual frontmatter lines. Structured YAML is edited in Source to preserve its syntax. Inherited metadata, theme and template files can be opened without changing the selected document.

Use the insertion toolbar for formatting, tables, fields, PDF forms, page breaks, Mermaid, includes and slide directives. The **More insert options** button opens a compact submenu beside the toolbar. Use arrow keys to choose an item, Enter to insert, or Escape/click outside to dismiss. Insert images by searching existing workspace assets or uploading a new local image; existing filenames are never silently overwritten. Menus are popups, not dialogs: arrow keys move, Enter chooses, Escape or a click elsewhere closes. Import converts and saves immediately with an Undo (see the [handbook](../docs/handbook.md#extracting-importing-in-the-web-editor)); drop files on a folder to import there, or on the editor to insert at the cursor. After moving a document, review relative asset/include references; the studio preserves them as written.

Use **Check workspace** (in the **Problems** panel, or as a command) to run the pipeline linter against the current workspace snapshot, including unsaved text buffers. The Problems panel opens with the results grouped by file, with a count of errors and warnings; click a problem to open its file at the reported line. The status bar shows the number of issues and toggles the Problems panel; missing local Markdown image files are reported with their line number. Run the check again after editing to refresh its results.

Workspace search finds text in Markdown, YAML and CSS. The outline navigates source headings. The shared command bar opens with **Ctrl+P** for file search or **Ctrl+Shift+P** / **F1** for commands (**Ctrl+K** also opens commands). Type `>` to switch to commands, or delete it to search files in the same input. File names, paths and commands support fuzzy matching. Use ⌘ instead of Ctrl on macOS.

| Shortcut | Action |
| --- | --- |
| Ctrl/⌘ P | Quick open |
| Ctrl/⌘ K | Files and commands |
| Ctrl/⌘ S | Save active buffer |
| Ctrl/⌘ N | New document (menu, then name it in the tree); Ctrl/⌘ Alt N where the browser keeps Ctrl+N |
| F2 (tree) | Rename the focused file or folder in place |
| Delete (tree), ⌘ Backspace on macOS | Move the focused file or folder to trash (Undo in the toast) |
| Enter (tree) | Open the focused file in the editor |
| Shift F10 or Menu key (tree) | Context menu for the focused row |
| ↑ / ↓, ← / → (tree) | Move between rows; collapse / expand a folder |
| Ctrl/⌘ B / I | Bold / italic in Source |
| Ctrl/⌘ B (outside Source and Write) | Toggle the sidebar (Files panel) |
| Ctrl/⌘ Shift V | Toggle the preview panel |
| F6 / Shift F6 | Focus the next / previous panel |
| Double-click a tab | Maximise or restore its panel |
| Escape | Close dialog, cancel an inline name, or leave focus mode |
| Arrows on a resize handle | Resize panels |

## Saves and recovery

Save is an explicit action. Atomic, revision-checked writes detect external edits and offer a comparison before choosing the disk version or saving your draft. Opening another file replaces the previous tab if it has never been edited. Once edited, a tab stays open even after saving or undoing its changes; this is preserved across reloads. Switching tabs preserves unsaved changes. Closing an unsaved tab offers Save, Discard or Cancel; Discard can be undone from its toast.

Drafts are stored in this browser's local storage, scoped to the workspace path; preferences and the panel layout live in the per-user state database. Reloading or reopening restores drafts without writing them to disk. If the disk revision changed, review the recovered draft before saving. Private browsing, storage limits and clearing browser data can remove these drafts; save important work to disk.

External file changes are checked every second while the tab is visible, and when you return to the editor. Saved files refresh automatically in source and visual mode, including expanded templates and the pinned preview. Unsaved edits are preserved without repeated warning pop-ups; if both versions changed, saving offers a comparison before overwriting the disk file. Dependency changes refresh the pinned preview.

## Shared content

The **Shared content** panel (layers icon in the left rail, or *Find repeated text* in the command bar) finds text repeated across documents, such as a company blurb, legal wording or a set of list items, and moves it into shared templates. Scan the whole workspace or the open document's folder (a folder is compared with the whole workspace, so its copies and their siblings are found together). *Sensitivity* sets the minimum number of documents and characters, the similarity (90% by default) and whether headings at different levels still match. Results are grouped: *Matches an existing template* (text that already matches a fragment in a reachable `templates/` folder, even in one document), *Repeated text* (identical copies, whole sections, list items, table rows or sentences), *Similar text · with values* (copies that differ only in a name, amount or date, each with its similarity score), *Frontmatter → _meta.yml* (a key every document in a folder sets to the same value), and *Output would change · review only* (copies whose rendered output differs, for example curly versus straight quotes; these are never applied). *Review…* shows the copies side by side with their differences highlighted and explains each value: one that matches a config key becomes `{{ key }}`, any other is passed where the template is included with `{% with name = "…" %}{% include "name.md" %}{% endwith %}`. Name the template, choose where it is saved (by default the closest folder the selected documents share, or any parent folder up to the workspace root, since includes only resolve from there) and which documents to change (documents with unsaved edits are disabled until saved). *Preview changes* shows the new template and each document's diff without writing anything. Every document is rendered before and after, and nothing is written if any output would change. Each refactor can be undone from the toast or from *Recent refactors* at the bottom of the panel; if a file changed since, the editor asks before overwriting it. *Hide* moves a match to the *Hidden* list so it stops coming back (it is remembered in your per-user editor database, not in the workspace, and *Restore* brings it back). To let one document differ again, open it, go to *Inspector → Theme → Included templates* and choose *Inline* next to the include: its text goes back into the document, ready to edit. Open tabs reload automatically and earlier versions stay in the file history. It is the editor front end of `md-doc refactor`.

## Source control

The Git panel shows the repository branch, workspace changes, staged changes, diffs and recent workspace history. Stage/unstage individual files, create a feature branch, commit staged workspace files, or explicitly pull with `--ff-only`. Git must be installed and the selected workspace must be inside a repository.

Commits use staged content and preserve unstaged edits and staged files outside the selected workspace. Commits, branch changes and pulls run only when selected in the interface. Git authentication and commit identity use the machine's existing configuration. Rename paths and deleted files are represented by Git's status. The editor has no push action.

## Export

Export uses the current editing snapshot, including unsaved dependency buffers. Downloading the displayed PDF reuses that exact immutable artifact. Save remains separate.

**Export workspace** builds every Markdown document in the workspace (or the folder the workspace is opened at) from the files **saved on disk** and downloads a ZIP of all outputs, preserving the source tree layout. The dialog lets you keep each document's configured output formats or force one (PDF, DOCX, DOTX, PPTX, or every format). A progress bar tracks how many documents have been built. Unsaved editor edits are not included — save first if you want them in the archive.

PDF has an authoritative visual preview. DOCX and DOTX use the Word theme and native pipeline builders; PPTX uses the slide builder. These formats are downloadable and do not claim exact browser/Word/PowerPoint layout equivalence. No Office conversion service is required.

## Local operation and limits

The editor defaults to loopback and is intended for use on your own machine. It is not an authenticated multi-user hosting service. Browser writes require the local session token and reject cross-origin requests. Document scripts and external links cannot execute in the PDF viewer. PDF assets are restricted to the project snapshot; remote resources are blocked.

Snapshots retain project-relative paths so the CLI's cascade, template resolution, CSS imports and assets continue to work when a subdirectory is selected. Hidden directories, symlinks, dependency packages and generated outputs are excluded. Preview can use inherited project metadata/themes/templates; there is no general filesystem browser.

Limits: 128 MiB / 10,000 snapshot inputs, 20 MiB text files, 100 unsaved buffers, 10 MiB uploaded raster images, two render workers, eight pending/running jobs, and 180 seconds per render. Up to two preview sessions retain a snapshot and layout cache; idle sessions expire after 30 minutes or are evicted for another client. Job snapshots are discarded after rendering. Artifact leases expire after 30 minutes and are refreshed by downloads. Refresh an expired preview to produce it again. Artifacts and workers are cleaned on expiry/shutdown.

## Service APIs

| Endpoint | Purpose |
| --- | --- |
| GET `/api/capabilities` | Workspace, project context, formats, limits and local session token |
| POST `/api/outline` | Composed document headings and source locations from an isolated snapshot of authoring buffers |
| GET `/api/tree` | Workspace authoring files |
| GET/PUT `/api/file` | Buffer contents and revision; conditional atomic save |
| POST `/api/preview/jobs` | Immutable buffer snapshot; format, revision, client and purpose |
| GET/DELETE `/api/jobs/{id}` | Poll render state, inspection, diagnostics and artifact; cancel |
| GET `/api/artifacts/{id}` | Display artifact; `?download=true` for attachment |
| GET `/api/changes` | Dependency change signature |
| GET `/api/search?q=…` | Workspace text matches |
| POST `/api/files/action` | Scaffold, create an (empty) folder, rename or move a file or folder, duplicate, trash or restore a file or folder |
| POST `/api/assets` | Validated base64 raster image upload |
| GET `/api/refactor/scan`, POST `/api/refactor/ignore` | Find repeated and similar text and shared frontmatter (`path`, `min_docs`, `min_chars`, `similarity`, `heading_levels`); hide or restore a match |
| POST `/api/refactor/preview`, POST `/api/refactor/apply` | Show the files a chosen match would write; apply it (revision-checked, verified, rolled back on any output change) and return its undo id |
| GET `/api/refactor/history`, POST `/api/refactor/undo` | Recent refactors of this workspace; undo one (409 with the changed paths unless `force`) |
| POST `/api/refactor/inline` | Replace one `{% include %}` in a document with the template's text (revision-checked, undoable) |
| GET `/api/git/status`, `/api/git/diff` | Workspace source control inspection |
| POST `/api/git/action` | Explicit stage, unstage, commit, branch or pull |
| GET `/api/plugins` | Editor extensions from installed md-doc plugins: route prefix, scripts, styles, load error |
| GET/POST `/api/plugin-manager` | The [Plugins menu](#plugins-menu): `md-doc plugins list --json` plus `allowed`, `reason` and `restart`; POST `{action: install\|remove, name}` runs `md-doc plugins` (session token required; loopback or `--allow-plugin-install` only) |
| any `/api/plugins/<name>/…` | A plugin's own routes; the session token is required on every method |

Snapshot job responses include effective configuration, provenance, theme, fields and includes. Editable inherited resources use scoped `project:` handles. Legacy config/CSS/includes and saved-file `/api/build` endpoints remain available for existing integrations. Browser mutations send `X-Editor-Token` from capabilities; cross-origin requests are rejected.

PDF preview requests accept `visible_page` (1-based, default 1). While a job runs,
`preview_pages` can contain `{page, url, revision, provisional}` entries for early
page updates. `preview_reset` clears provisional output if a checkpoint fails.
Completed jobs include `render_stats` with the render mode, fallback reason,
reused/rebuilt page counts and composed block-to-page mapping. Page artifacts use
the existing artifact endpoint; the final `artifact` is the complete document.

## Plugin extensions

Installed md-doc plugins can extend the studio through `Plugin.editor`
(`md_doc.api.EditorExtension`): server routes under `/api/plugins/<name>/`, scripts and
styles served from the plugin package at `/static/plugins/<name>/`, and extra files copied
into preview snapshots. Plugin scripts use `window.MdDocEditor` (`static/plugin-host.js`) to
add dock panels, command palette entries and syntax colouring, and are loaded before the saved
panel layout is restored. They can also read and replace editor buffers (as one undoable,
unsaved edit), open and create files, show the editor's dialog, add Monaco actions and ask
the server for a snapshot of the project with the unsaved buffers. A plugin panel is not part
of the default layout: it is added the first time it is shown. Previews render plugin directives in `preview` mode (cached results,
no network calls). Guide: [Editor extensions](../docs/handbook.md#plugins-editor-extensions);
example: `tests/demo_plugin`.

## Plugins menu

The plug button in the header (or **Commands → Plugins**) lists every plugin and optional
feature the checkout offers, the same list as `md-doc plugins list`: what each one does, what
it installs, and whether it is installed, a default or failed to load. **Install** and
**Remove** run `md-doc plugins install NAME` / `md-doc plugins remove NAME` on the server (one
`uv sync` in the checkout), then restart the preview workers, so the next preview, export and
lint use the change. A plugin's own editor panels are mounted when the editor starts: the
menu says when to restart `md-doc-edit` to load them (or drop them after a removal). The
editor cannot remove itself from the menu.

Installing runs a package manager, so the buttons work only when the editor listens on a
loopback address (the default `127.0.0.1`, `::1` or `localhost`). Under `--host 0.0.0.0` the
menu lists but does not install, and says why; start the editor with
`--allow-plugin-install` to allow it anyway. Every install request needs the editor session
token. Guide: [md-doc plugins](../docs/handbook.md#commands-plugins).

## AI assistant

The `llm` plugin (installed on request with `uv sync --group llm`) adds the optional
[LLM integration](../docs/handbook.md#llm) to the studio through the extension API above. It is
off until `llm: true` and an endpoint are set in your own `~/.config/md-doc/llm.yml`
(OpenAI-compatible API, Anthropic API, or your Claude Code / Codex login); the studio only
*shows* those settings. Open it with **Show AI assistant** in the command palette (**F1**).

The **AI assistant** panel shows, top to bottom:

- **Status**: whether AI is on, the provider and model, and where requests go (a host name, or
  "stay on this machine"). *Connection* lists the endpoint, whether the key variable is set
  (never the key) and the settings file, with **Test connection** and **Reload settings**.
- **Brief**: the [`brief`](../docs/handbook.md#llm-brief) that applies to the open document
  (from its frontmatter or the nearest `_meta.yml`). Shown with AI off too.
- **AI parts in this document**: whether the document's `<!-- ai: … -->` directives and
  `{{ ai() }}` calls are cached, and **Generate** / **Regenerate**, which produce them, save the
  results to `.md-doc/ai-cache/` and refresh the preview. Previews only read that cache; they
  never call the model. `ai` directives are highlighted in the source.
- **Assistant** (AI on): a conversation with the authoring agent. *Ask* answers questions
  without changing anything, *Draft* starts a new document in the folder, *Review* proofreads
  the open document as CriticMarkup suggestions, and *Fix lint* repairs what **Check workspace**
  reports. Each step is listed as it happens; **Stop** cancels. The scope menu limits changes to
  *This folder* or the *Whole workspace*; the assistant can read the whole project either way.
  **+** starts a new conversation.

**Inline actions** (AI on): select text and right-click (or use the command palette) for
**AI: Shorten**, **Proofread as suggestions**, **Rewrite…**, **Explain** and **Ask AI about
selection…**. The result opens as a diff; **Apply** replaces the selection as one undo step.
Explain only answers. The palette also has **AI: Review this document**, **AI: Fix lint
issues** and **AI: Generate** / **Regenerate AI content**.

**Nothing the assistant does is written to disk.** Every request runs in an isolated snapshot
of the project that includes your unsaved buffers. The files it changes there come back as
proposals: **Review AI changes** shows each as a diff against your current text, with *Accept
this file*, *Accept all* and *Reject*. Accepting applies the text to the editor buffer as a
single undoable edit and leaves it unsaved, so the normal Save (with its revision check and
history) is the only write. A proposal is refused if you edited that file after asking; ask
again. New files are created only for `.md`, `.yml` and `.css`. The one thing written directly
is the generation cache.

AI requests send the files the assistant reads, and the brief, to the configured endpoint.
Limits: four AI requests at a time, 100 unsaved buffers, conversations kept in memory for the
session, results kept 30 minutes.

| Route (under `/api/plugins/llm/`) | Purpose |
|---|---|
| GET `status`, POST `ping` | AI settings (never the key) and a connection test |
| GET `brief?path=…` | The `brief` that applies to a document or folder |
| POST `jobs`, GET/DELETE `jobs/{id}?after=N` | Run the assistant in a snapshot (`preset` agent/ask/review/fix, `scope`, `buffers`, `conversation`, `lint_issues`); poll steps, answer and file proposals; cancel |
| POST `inline` | Shorten, proofread, rewrite, explain or a custom action on selected text |
| POST `directives`, POST `generate` | Cached/missing status of a document's AI parts; generate them into `.md-doc/ai-cache/` |

## Verification

```bash
.venv/bin/pytest md-doc-web-editor/tests --no-cov
npm ci --prefix tests/browser
node tests/browser/offline.cjs   # studio.cjs, remote.cjs and explorer.cjs
node tests/browser/plugins.cjs   # editor extensions (the demo plugin)
node tests/browser/assistant.cjs # the llm plugin's AI assistant, against a local mock endpoint
```

The browser suite uses a disposable Git project and blocks all nonlocal browser requests. It exercises real Monaco, PDF rendering, panel docking, resizing, layout persistence and reset, the problems panel, drafts, conflicts, visual editing, inspector dependencies, Git and responsive layouts; `explorer.cjs` covers the Files panel (inline create and rename of files and folders, tree-only keys, context menus, file and folder trash with Undo, the trash view, Undo for Discard, dialog close rules). Set `MD_DOC_TEST_BROWSER` for a locally installed Chromium executable and `MD_DOC_TEST_PYTHON` for a packaged editor environment.

Build distributable assets and run the installed-package smoke check:

```bash
uv build md-doc-web-editor
python md-doc-web-editor/tests/smoke_installed.py
```

Run the smoke check with the installed environment's Python. The built wheel includes Monaco, marked, PDF.js, fonts, CMaps, WebAssembly decoders, icons, and vendor licenses; no frontend build or runtime Node installation is needed.
{% endraw %}

### Save recovery and concurrent editors

See the [saving and recovery review](SAVE_SAFETY_REVIEW.md) for findings, fixes
and remaining limitations.

Existing files require the revision returned by `GET /api/file` on every
`PUT /api/file`. A missing, null or stale revision returns **409** and leaves the
file unchanged. New files can be created with a null revision only while the
path is absent. File API responses bypass browser caches. Save completion marks
only the submitted text as saved; text typed during a save stays unsaved, and
Save & close keeps that tab open. External-file responses that began before a
save completed are ignored and retried. Review dialogs refuse to replace a draft
that changed after the comparison opened.

Before each accepted save, the editor preserves both the current disk content
and the submitted content as revisions in its per-user state database
(`md-doc doctor` shows where; see `md-doc editor-state` in the
[handbook](../docs/handbook.md#commands-editor-state)). Nothing is written into the
workspace. These are exact recovery copies, including original line endings,
stored once per distinct content (compressed), and survive server restarts and
preview cleanup. If a revision cannot be recorded, the source is not replaced.
*File history* in the command bar lists a file's revisions, shows one beside the
current text and can restore it as an unsaved change; without the editor,
`md-doc editor-state history FILE --revision HASH` prints one. Renaming a file in
the editor moves its history with it. Revisions are kept for 7 days, then one per
day up to 30 days, then one per week (the newest is always kept). They only
capture external edits present at an editor save, not every VS Code keystroke.

Deleted files and folders go to the editor's **Trash** (right-click → **Show trash**,
or the command bar), also in the database, and are purged after 30 days. A folder is
stored whole, as one compressed item. Renaming a folder moves the history of every
file in it. UI preferences (preview delay, layout, recent
choices) are stored there per workspace, so they follow you between browsers;
unsaved drafts and recovery journals stay in the browser. Losing the database
loses only this convenience data, never a document.

Older editors kept `.editor-history/`, `.editor-trash/` and
`.editor-ignored-matches.json` inside the workspace. The editor imports them
the first time it opens the workspace, read each copy back to verify it, and then
delete the old files whose copy was verified and that have not changed since
(the first-run clean-up pass). Anything that fails verification is left alone and
is still read as a fallback; it stays hidden from the file tree, previews and Git
actions, and the editor offers to retry the clean-up.

The browser also keeps an independent last-draft recovery journal for each page
session, in addition to automatic draft restoration. Saving, discarding,
choosing the disk version, or another tab updating automatic drafts does not
clear that journal. In browser developer tools, open **Application → Local
Storage** (Firefox: **Storage → Local Storage**) for the editor's address and
look for `md-doc-studio:<workspace-path>:recovery:<session-id>`. Each file entry
contains `content`, its saved baseline, revision and update timestamp. Copy the
value to a separate recovery file. These journals are for manual recovery and
are not automatically replayed as drafts. Storage remains specific to browser
profile and origin (including port); private browsing, clearing data and quota
limits can remove or prevent recovery. Journals retain the latest unsaved text
per file per page session, not a history of every keystroke. They are not
pruned automatically; back them up before deleting old recovery entries.

Concurrent VS Code writes cannot participate in the editor's server lock. A
revision check detects changes already on disk, but a write made by another
program during the small check-and-replace interval can still race. Recovery
copies reduce the consequences; they do not provide a cross-application lock.
Preview/export snapshots are temporary rendering inputs, not backups: jobs,
expiry and shutdown can delete them. A displayed or downloaded output can still
help reconstruct content when no source copy remains.

## Chart wizard

**Insert → Chart…** opens a four-step builder (type, data, customize, insert) for Vega-Lite and Vega
charts: 86 chart types in 11 groups, with a searchable picker whose thumbnails are drawn from each
chart's own sample data. Paste a table or edit the sample, pick columns and options, and it inserts a
`chart` block at the cursor; the preview uses this document's own theme
(`GET /api/charts/config?path=…`). The block is rendered by `md-doc build` (needs the `charts` extra) and
is the same one the presentation framework's Markdown slides take. The full catalogue is in the
[handbook](../docs/handbook.md#markdown-charts-catalogue).

**Right-click → Edit chart…** inside a chart block (or **Insert → Edit chart at cursor**) reopens the wizard on that
chart. The wizard reads the block itself: it recognises the upstream example the spec is, takes the table out of
the data and finds which columns fill the example's fields, then opens on that chart type only with everything
restored; **Update chart** replaces the block in place. Nothing is stored in the block, so a chart pasted from the
Vega documentation or edited by hand opens the same way. The page reads the block through
`POST /api/charts/parse` (YAML or JSON to a spec).

The wizard is the shared files `static/chart-*.js` (core, one module per chart family, map lookup tables
and the dialog), byte-identical copies of the canonical ones in the presentation framework's studio.
`static/vendor/vega-6.2.0/` holds Vega, Vega-Lite and vega-embed (see `VERSIONS.txt`) and the two
basemaps. `tests/test_chart_wizard.py` checks the copies against `tests/chart-wizard.sha256.json`, that
PyYAML reads back what the wizard writes for every chart, and that md-doc's renderer draws all of them
identically twice. To change the wizard, edit it in the presentation framework and run
`node scripts/chart-manifest.mjs --copy <this static folder>` there, which syncs both repos.

To look at the charts, `uv run python tools/chart_contact_sheet.py SPECS OUT` renders a folder of specs
(`node scripts/chart-check.mjs --out SPECS` writes one per chart type) into contact sheets.
