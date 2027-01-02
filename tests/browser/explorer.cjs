/* Files panel behaves like VS Code's Explorer: inline create and rename (files and
   folders), tree-scoped keys, a context menu, recoverable deletes (files, folders, a
   trash view, Undo for Discard) and one set of dialog close rules (#88). */
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const net = require("node:net");
const { spawn } = require("node:child_process");
const root = path.resolve(__dirname, "../..");
const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
let checks = 0;
function check(condition, message) {
  assert(condition, message);
  checks++;
}

(async () => {
  const project = fs.mkdtempSync(path.join(os.tmpdir(), "md-doc-explorer-"));
  // The trash lives in the editor state database: keep it out of the real user folder.
  const state = fs.mkdtempSync(path.join(os.tmpdir(), "md-doc-explorer-state-"));
  fs.mkdirSync(path.join(project, ".git"));
  const workspace = path.join(project, "documents");
  fs.mkdirSync(path.join(workspace, "reports"), { recursive: true });
  fs.writeFileSync(path.join(workspace, "doc.md"), "# Document\n\nBody text.\n");
  fs.writeFileSync(path.join(workspace, "notes.md"), "# Notes\n\nKeep me.\n");
  fs.writeFileSync(path.join(workspace, "reports", "nested.md"), "# Nested\n");
  const exists = (rel) => fs.existsSync(path.join(workspace, rel));
  const listener = net.createServer();
  await new Promise((r) => listener.listen(0, "127.0.0.1", r));
  const port = listener.address().port;
  await new Promise((r) => listener.close(r));
  const origin = `http://127.0.0.1:${port}`;
  const server = spawn(
    process.env.MD_DOC_TEST_PYTHON || path.join(root, ".venv/bin/python"),
    [
      "-c",
      "import mimetypes; mimetypes.add_type('text/plain', '.js'); mimetypes.add_type('application/octet-stream', '.mjs'); from md_doc_web_editor.cli import main; raise SystemExit(main())",
      "serve",
      workspace,
      "--no-browser",
      "--port",
      String(port),
    ],
    {
      cwd: root,
      stdio: ["ignore", "pipe", "pipe"],
      env: {
        ...process.env,
        MD_DOC_DATA_DIR: path.join(state, "data"),
        MD_DOC_CACHE_DIR: path.join(state, "cache"),
      },
    },
  );
  let output = "";
  for (const stream of [server.stdout, server.stderr])
    stream.on("data", (chunk) => (output = (output + chunk).slice(-20000)));
  let browser, page;
  try {
    for (let i = 0; i < 100; i++) {
      try {
        if ((await fetch(origin)).ok) break;
      } catch {}
      if (server.exitCode !== null) throw new Error(output);
      await delay(100);
    }
    const cached =
      "/home/gregshallard/.cache/ms-playwright/chromium-1208/chrome-linux64/chrome";
    browser = await chromium.launch({
      headless: true,
      ...(process.env.MD_DOC_TEST_BROWSER
        ? { executablePath: process.env.MD_DOC_TEST_BROWSER }
        : fs.existsSync(cached)
          ? { executablePath: cached }
          : {}),
    });
    const context = await browser.newContext({
      viewport: { width: 1400, height: 900 },
      serviceWorkers: "block",
    });
    await context.route("**/*", (route) => {
      const url = new URL(route.request().url());
      if (url.origin !== origin && !["data:", "blob:", "about:"].includes(url.protocol))
        return route.abort();
      return route.continue();
    });
    page = await context.newPage();
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.stack || error.message));
    await page.goto(origin);
    await page.locator('[data-path="doc.md"]').waitFor();
    await page.waitForFunction(() => window.monaco?.editor);

    const dialogOpen = () => page.locator("#form-dialog").evaluate((n) => n.open);
    const inline = page.locator("#md-doc-tree .tree-inline-input");
    const activeLabel = () =>
      page.evaluate(() => {
        const node = document.activeElement;
        return node?.dataset?.path ?? node?.dataset?.folder ?? node?.getAttribute("aria-label");
      });
    const row = (rel) => page.locator(`#md-doc-tree [data-path="${rel}"]`);
    const folderRow = (rel) => page.locator(`#md-doc-tree summary[data-folder="${rel}"]`);
    // A finished rename or create ends by focusing its row.
    const focusedOn = (rel) =>
      page.waitForFunction(
        (rel) => document.activeElement?.closest?.("#md-doc-tree")
          && (document.activeElement.dataset.path ?? document.activeElement.dataset.folder) === rel,
        rel,
      );
    const selection = () =>
      inline.evaluate((n) => [n.value, n.selectionStart, n.selectionEnd]);

    // ── One dialog, one set of close rules ────────────────────────────────
    await row("doc.md").click({ button: "right" });
    await page.getByRole("menuitem", { name: /^Move to…/ }).click();
    await page.locator("#file-name").fill("typed-name.md");
    await page.mouse.click(5, 450);
    check(await dialogOpen(), "A click outside a dialog with input does not close it");
    check(
      (await page.locator("#file-name").inputValue()) === "typed-name.md",
      "What was typed survives an outside click",
    );
    await page.keyboard.press("Escape");
    check(!(await dialogOpen()), "Escape closes the dialog");
    await row("doc.md").click({ button: "right" });
    await page.getByRole("menuitem", { name: /^Duplicate/ }).click();
    await page.locator("#form-dialog").getByRole("button", { name: "Cancel", exact: true }).click();
    check(!(await dialogOpen()), "Cancel closes the dialog");
    await row("doc.md").click({ button: "right" });
    await page.getByRole("menuitem", { name: /^Duplicate/ }).click();
    await page.locator("#dialog-close").click();
    check(!(await dialogOpen()), "The close button closes the dialog");
    check(exists("doc.md") && !exists("typed-name.md"), "Cancelled dialogs change nothing");

    // ── Inline new folder: Escape cancels, Enter creates an empty folder ──
    await page.locator('#sidebar [data-action="new-folder"]').click();
    await inline.waitFor();
    check(
      (await activeLabel()) === "New folder name",
      "New folder asks for a name inline, with the field focused",
    );
    await page.keyboard.type("clients");
    await page.keyboard.press("Escape");
    check((await inline.count()) === 0, "Escape removes the inline name field");
    check(!exists("clients"), "Escape creates nothing");
    await page.locator('#sidebar [data-action="new-folder"]').click();
    await inline.waitFor();
    await page.keyboard.type("reports");
    check(
      (await page.locator(".tree-inline-message").textContent()).includes("already exists"),
      "A taken name is reported while typing",
    );
    await page.keyboard.press("Enter");
    check((await inline.count()) === 1, "Enter on a taken name keeps the field open");
    await inline.fill("clients");
    await page.keyboard.press("Enter");
    await focusedOn("clients");
    check(fs.statSync(path.join(workspace, "clients")).isDirectory(), "Enter creates the folder");
    check(
      fs.readdirSync(path.join(workspace, "clients")).length === 0,
      "The new folder is empty: no _meta.yml is created",
    );
    check((await activeLabel()) === "clients", "Focus moves to the new folder's row");

    // ── Folder context menu: explicit folder settings ─────────────────────
    await folderRow("clients").click({ button: "right" });
    const folderMenu = page.getByRole("menu", { name: "Folder actions" });
    await folderMenu.waitFor();
    for (const name of [/^New document/, /^New folder/, /^Import documents here/, /^Refresh files/])
      check(await folderMenu.getByRole("menuitem", { name }).isVisible(), `Folder menu offers ${name}`);
    await folderMenu.getByRole("menuitem", { name: /^Add folder settings/ }).click();
    await page.waitForFunction(() =>
      monaco.editor.getEditors()[0]?.getValue().includes("Settings inherited"),
    );
    check(exists("clients/_meta.yml"), "Add folder settings creates _meta.yml on request");
    await folderRow("clients").click({ button: "right" });
    check(
      await page.getByRole("menuitem", { name: /^Open folder settings/ }).isVisible(),
      "Folders with settings offer to open them instead",
    );
    await page.keyboard.press("Escape");

    // ── Inline rename: stem selected, extension kept ──────────────────────
    await row("doc.md").click();
    await page.waitForFunction(() => monaco.editor.getEditors()[0]?.getValue().includes("Body text"));
    check((await activeLabel()) === "doc.md", "A click opens the file and keeps focus in the tree");
    await page.keyboard.press("F2");
    await inline.waitFor();
    const [value, start, end] = await selection();
    check(value === "doc.md" && start === 0 && end === 3, "F2 selects only the name, not .md");
    await page.keyboard.type("report");
    await page.keyboard.press("Enter");
    await focusedOn("report.md");
    check(exists("report.md") && !exists("doc.md"), "Rename keeps the extension");
    check((await activeLabel()) === "report.md", "Focus returns to the renamed row");
    check(
      (await page.evaluate(() => monaco.editor.getEditors()[0].getValue())).includes("Body text"),
      "The open document follows the rename",
    );

    // ── Changing the extension asks first ─────────────────────────────────
    await page.keyboard.press("F2");
    await inline.waitFor();
    await inline.fill("report.txt");
    await page.keyboard.press("Enter");
    await page.getByRole("heading", { name: "Change the file extension?" }).waitFor();
    await page.locator("#form-dialog").getByRole("button", { name: "Cancel", exact: true }).click();
    await page.waitForFunction(() => document.activeElement?.classList.contains("tree-inline-input"));
    check(
      exists("report.md") && (await inline.inputValue()) === "report.txt",
      "Declining the warning keeps the file and returns to the name field",
    );
    await page.keyboard.press("Escape");
    check((await inline.count()) === 0 && exists("report.md"), "Escape cancels a rename");
    await page.keyboard.press("F2");
    await inline.fill("report.txt");
    await page.keyboard.press("Enter");
    await page.locator("#form-dialog").getByRole("button", { name: "Use .txt" }).click();
    await focusedOn("report.txt");
    check(exists("report.txt") && !exists("report.md"), "Confirming changes the extension");
    await page.keyboard.press("F2");
    await inline.fill("report.md");
    await page.keyboard.press("Enter");
    await page.locator("#form-dialog").getByRole("button", { name: "Use .md" }).click();
    await focusedOn("report.md");
    await page.waitForFunction(() => monaco.editor.getEditors()[0]?.getValue().includes("Body text"));

    // ── Tree keys only act while the tree has focus ───────────────────────
    await page.evaluate(() => {
      const editor = monaco.editor.getEditors()[0];
      const model = editor.getModel();
      editor.setPosition(model.getPositionAt(model.getValue().length));
      editor.focus();
    });
    for (const key of ["F2", "Delete", "Enter"]) await page.keyboard.press(key);
    await delay(300);
    check((await inline.count()) === 0, "F2 in the editor does not rename a file");
    check(!(await dialogOpen()), "Delete in the editor does not offer to trash a file");
    check(exists("report.md") && exists("notes.md"), "Editor keys leave files alone");
    check(
      (await page.evaluate(() => monaco.editor.getEditors()[0].getValue())).endsWith("Body text.\n\n"),
      "Enter in the editor still types a new line",
    );
    await page.evaluate(() => monaco.editor.getEditors()[0].trigger("test", "undo"));

    // Enter on a focused row opens it and moves into the editor.
    await row("report.md").focus();
    await page.keyboard.press("ArrowUp");
    check((await activeLabel()) === "notes.md", "Arrow keys move between tree rows");
    await page.keyboard.press("ArrowDown");
    check((await activeLabel()) === "report.md", "Arrow keys move both ways");
    await page.keyboard.press("ArrowUp");
    await page.keyboard.press("Enter");
    await page.waitForFunction(() => monaco.editor.getEditors()[0]?.getValue().includes("Keep me"));
    check(
      await page.evaluate(() => !!document.activeElement.closest(".monaco-editor")),
      "Enter opens the file in the editor",
    );

    // ── Ctrl+N: choose a kind, then name the document inline ──────────────
    await row("notes.md").click();
    await page.keyboard.press("Control+n");
    const newMenu = page.getByRole("menu", { name: "New document" });
    await newMenu.waitFor();
    check(true, "Ctrl+N opens the new document menu");
    await page.keyboard.press("Enter");
    await inline.waitFor();
    const [draft, from, to] = await selection();
    check(draft === "untitled.md" && from === 0 && to === 8, "New documents select the stem");
    await page.keyboard.type("proposal");
    await page.keyboard.press("Enter");
    await page.waitForFunction(() =>
      monaco.editor.getEditors()[0]?.getValue().includes("# proposal"),
    );
    check(
      fs.readFileSync(path.join(workspace, "proposal.md"), "utf8").includes("outputs: [pdf, docx]"),
      "The new document is created with the chosen kind and opened",
    );
    await row("notes.md").click({ button: "right" });
    await page.getByRole("menuitem", { name: /^Move to…/ }).click();
    await page.keyboard.press("Control+n");
    await delay(200);
    check(
      (await page.getByRole("menu", { name: "New document" }).count()) === 0,
      "Ctrl+N does nothing while a dialog is open",
    );
    await page.keyboard.press("Escape");

    // ── File context menu has the toolbar's actions ───────────────────────
    await row("notes.md").click({ button: "right" });
    const fileMenu = page.getByRole("menu", { name: "File actions" });
    await fileMenu.waitFor();
    for (const name of [
      /^Open/,
      /^Rename/,
      /^Move to…/,
      /^Duplicate/,
      /^Move to trash/,
      /^New document/,
      /^New folder/,
      /^Import documents here/,
    ])
      check(await fileMenu.getByRole("menuitem", { name }).isVisible(), `File menu offers ${name}`);
    await fileMenu.getByRole("menuitem", { name: /^Rename/ }).click();
    await inline.waitFor();
    check((await selection())[0] === "notes.md", "Rename from the menu edits inline");
    await page.keyboard.press("Escape");
    await row("notes.md").focus();
    await page.keyboard.press("Shift+F10");
    await page.getByRole("menu", { name: "File actions" }).waitFor();
    check(true, "Shift+F10 opens the context menu for the focused row");
    await page.keyboard.press("Escape");

    // ── Delete moves to trash, and Undo restores ──────────────────────────
    await row("notes.md").focus();
    await page.keyboard.press("Delete");
    await page.getByRole("heading", { name: "Move file to trash?" }).waitFor();
    await page.locator("#form-dialog").getByRole("button", { name: "Move to trash" }).click();
    await row("notes.md").waitFor({ state: "detached" });
    check(!exists("notes.md"), "Delete moves the file out of the workspace");
    check(
      await page.evaluate(() => !!document.activeElement.closest("#md-doc-tree")),
      "Focus stays in the tree after a delete",
    );
    await page.locator("#toast-stack").getByRole("button", { name: "Undo" }).click();
    await row("notes.md").waitFor();
    check(
      fs.readFileSync(path.join(workspace, "notes.md"), "utf8") === "# Notes\n\nKeep me.\n",
      "Undo restores the deleted file unchanged",
    );

    // ── Folders rename in place, and open tabs follow ─────────────────────
    const tabs = () =>
      page.evaluate(() =>
        [...document.querySelectorAll("#document-tabs [role=tab]")].map((tab) => tab.title),
      );
    const editorText = () => page.evaluate(() => monaco.editor.getEditors()[0]?.getValue() ?? "");
    const lastUndo = () => page.locator("#toast-stack").getByRole("button", { name: "Undo" }).last();
    await row("reports/nested.md").click();
    await page.waitForFunction(() => monaco.editor.getEditors()[0]?.getValue().includes("# Nested"));
    await folderRow("reports").focus();
    await page.keyboard.press("F2");
    await inline.waitFor();
    const [folderName, folderFrom, folderTo] = await selection();
    check(
      folderName === "reports" && folderFrom === 0 && folderTo === 7,
      "F2 on a folder edits its name in place, all of it selected",
    );
    await inline.fill("notes.md");
    check(
      (await page.locator(".tree-inline-message").textContent()).includes("already exists"),
      "A folder cannot take a name that is in use",
    );
    await inline.fill("archive");
    await page.keyboard.press("Enter");
    await focusedOn("archive");
    check(exists("archive/nested.md") && !exists("reports"), "Enter renames the folder on disk");
    check(await row("archive/nested.md").isVisible(), "The renamed folder stays open in the tree");
    check(
      (await tabs()).includes("archive/nested.md") && !(await tabs()).includes("reports/nested.md"),
      "An open file in the folder follows the rename",
    );
    check((await editorText()).includes("# Nested"), "The editor still shows the moved file");
    await folderRow("archive").click({ button: "right" });
    await page.getByRole("menu", { name: "Folder actions" }).getByRole("menuitem", { name: /^Rename/ }).click();
    await inline.waitFor();
    await inline.fill("reports");
    await page.keyboard.press("Enter");
    await focusedOn("reports");
    check(exists("reports/nested.md") && !exists("archive"), "Rename from the folder menu works too");

    // ── Delete on a folder moves all of it to trash, and Undo restores ────
    fs.mkdirSync(path.join(workspace, "reports", "drafts"));
    fs.writeFileSync(path.join(workspace, "reports", "drafts", "draft.md"), "# Draft\n");
    await row("reports/nested.md").click();
    await page.waitForFunction(() => monaco.editor.getEditors()[0]?.getValue().includes("# Nested"));
    await folderRow("reports").focus();
    await page.keyboard.press("Delete");
    await page.getByRole("heading", { name: "Move folder to trash?" }).waitFor();
    await page.locator("#form-dialog").getByRole("button", { name: "Cancel", exact: true }).click();
    check(exists("reports/nested.md"), "Cancel keeps the folder");
    await folderRow("reports").focus();
    await page.keyboard.press("Delete");
    await page.getByRole("heading", { name: "Move folder to trash?" }).waitFor();
    await page.locator("#form-dialog").getByRole("button", { name: "Move to trash" }).click();
    await folderRow("reports").waitFor({ state: "detached" });
    check(!exists("reports"), "Delete moves the whole folder out of the workspace");
    check(!(await tabs()).includes("reports/nested.md"), "Its open files close");
    check(
      await page.evaluate(() => !!document.activeElement.closest("#md-doc-tree")),
      "Focus stays in the tree after deleting a folder",
    );
    await lastUndo().click();
    await folderRow("reports").waitFor();
    check(
      fs.readFileSync(path.join(workspace, "reports", "nested.md"), "utf8") === "# Nested\n" &&
        fs.readFileSync(path.join(workspace, "reports", "drafts", "draft.md"), "utf8") === "# Draft\n",
      "Undo restores the folder and everything in it",
    );

    // ── The trash view restores files and folders after the toast is gone ─
    await page.evaluate(() => document.querySelectorAll("#toast-stack .toast").forEach((t) => t.remove()));
    await row("notes.md").focus();
    await page.keyboard.press("Delete");
    await page.locator("#form-dialog").getByRole("button", { name: "Move to trash" }).click();
    await row("notes.md").waitFor({ state: "detached" });
    await folderRow("reports").click({ button: "right" });
    await page.getByRole("menuitem", { name: /^Move to trash/ }).click();
    await page.locator("#form-dialog").getByRole("button", { name: "Move to trash" }).click();
    await folderRow("reports").waitFor({ state: "detached" });
    await page.evaluate(() => document.querySelectorAll("#toast-stack .toast").forEach((t) => t.remove()));
    await page.locator("#tree-root-toggle").click({ button: "right" });
    await page.getByRole("menuitem", { name: /^Show trash/ }).click();
    await page.getByRole("heading", { name: "Trash" }).waitFor();
    const trashed = page.locator("#form-dialog .trash-item");
    await trashed.first().waitFor();
    check(
      JSON.stringify(await trashed.evaluateAll((rows) => rows.map((r) => r.dataset.trashPath))) ===
        JSON.stringify(["reports", "notes.md"]),
      "The trash lists deleted files and folders, newest first",
    );
    check(
      (await page.locator('#form-dialog [data-trash-path="reports"]').textContent()).includes("Folder"),
      "A trashed folder is marked as a folder",
    );
    fs.writeFileSync(path.join(workspace, "notes.md"), "# In the way\n");
    await page.getByRole("button", { name: "Restore notes.md" }).click();
    await page.locator("#toast-stack .toast.error").waitFor();
    check(
      (await page.locator("#toast-stack .toast.error").textContent()).includes("already exists") &&
        (await trashed.count()) === 2,
      "Restoring over an existing name is refused and the item stays in the trash",
    );
    fs.rmSync(path.join(workspace, "notes.md"));
    await page.getByRole("button", { name: "Restore notes.md" }).click();
    await page.getByRole("button", { name: "Restore reports" }).click();
    await page.locator("#form-dialog").getByText("The trash is empty").waitFor();
    check(
      fs.readFileSync(path.join(workspace, "notes.md"), "utf8") === "# Notes\n\nKeep me.\n" &&
        exists("reports/drafts/draft.md"),
      "Restore puts each file and folder back where it was",
    );
    await row("notes.md").waitFor();
    await folderRow("reports").waitFor();
    check(true, "Restored items reappear in the tree");
    await page.keyboard.press("Escape");
    check(!(await dialogOpen()), "Escape closes the trash");

    // ── Discarding unsaved changes can be undone ──────────────────────────
    await row("notes.md").click();
    await page.waitForFunction(() => monaco.editor.getEditors()[0]?.getValue().includes("Keep me"));
    await page.evaluate(() => {
      const editor = monaco.editor.getEditors()[0];
      const model = editor.getModel();
      editor.executeEdits("test", [
        { range: model.getFullModelRange(), text: model.getValue() + "A draft worth keeping.\n" },
      ]);
    });
    await page.locator('#document-tabs button[title="Close notes.md"]').click();
    await page.getByRole("heading", { name: "Close unsaved document?" }).waitFor();
    await page.locator("#form-dialog").getByRole("button", { name: "Discard" }).click();
    await page.waitForFunction(
      () => ![...document.querySelectorAll("#document-tabs [role=tab]")].some((t) => t.title === "notes.md"),
    );
    check(
      fs.readFileSync(path.join(workspace, "notes.md"), "utf8") === "# Notes\n\nKeep me.\n",
      "Discard leaves the file on disk unchanged",
    );
    await lastUndo().click();
    await page.waitForFunction(() =>
      monaco.editor.getEditors()[0]?.getValue().includes("A draft worth keeping."),
    );
    check((await tabs()).includes("notes.md"), "Undo reopens the discarded file");
    check(
      (await page.locator("#save-status").textContent()) === "1 unsaved file",
      "The discarded text comes back as an unsaved change",
    );
    await page.locator('#document-tabs button[title="Close notes.md"]').click();
    await page.locator("#form-dialog").getByRole("button", { name: "Discard" }).click();
    await page.evaluate(() => document.querySelectorAll("#toast-stack .toast").forEach((t) => t.remove()));

    // ── Changes on disk always reach the tree, even while it has focus ────
    // Force the race behind a flaky "deleted file stays in the tree" failure: a file
    // appears between a poll's /api/changes and the tree reload it triggers, then goes
    // again. The client stored the older signature, so deleting the file must still
    // change it (folder mtimes), or the tree would keep the row for good.
    await row("notes.md").click();
    check(
      await page.evaluate(() => document.activeElement?.dataset?.path === "notes.md"),
      "A click keeps focus on the tree row",
    );
    let raced = false;
    let reloadedAfterRace = false;
    const onRequest = (request) => {
      if (raced && new URL(request.url()).pathname.endsWith("/api/tree")) reloadedAfterRace = true;
    };
    page.on("request", onRequest);
    await page.route("**/api/changes*", async (route) => {
      if (raced) return route.continue();
      const response = await route.fetch();
      fs.writeFileSync(path.join(workspace, "arrived.md"), "# Arrived\n");
      raced = true;
      await route.fulfill({ response });
    });
    // An edit elsewhere makes the next poll reload the tree.
    fs.writeFileSync(path.join(workspace, "reports", "nested.md"), "# Nested, edited\n");
    await row("arrived.md").waitFor();
    check(reloadedAfterRace, "The file arrived between a poll and the tree reload it caused");
    fs.rmSync(path.join(workspace, "arrived.md"));
    await row("arrived.md").waitFor({ state: "detached" });
    check(true, "A file deleted on disk leaves the tree while the tree has focus");
    await page.unroute("**/api/changes*");
    page.off("request", onRequest);

    check(!errors.length, "No page errors:\n" + errors.join("\n"));
    console.log(
      `${checks} explorer browser checks passed (inline create and rename, folders, tree keys, context menus, trash and trash view, undo discard, dialogs, changes on disk)`,
    );
  } catch (error) {
    if (page) await page.screenshot({ path: path.join(os.tmpdir(), "md-doc-explorer-failure.png") });
    console.error("SERVER LOG:", output.slice(-1500));
    throw error;
  } finally {
    if (browser) await browser.close();
    server.kill();
    await new Promise((resolve) =>
      server.exitCode !== null ? resolve() : server.once("exit", resolve),
    );
    fs.rmSync(project, { recursive: true, force: true });
    fs.rmSync(state, { recursive: true, force: true });
  }
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
