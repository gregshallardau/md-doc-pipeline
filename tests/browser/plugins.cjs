/* Editor extensions from md-doc plugins (#142): the demo plugin in
   md-doc-web-editor/tests/demo_plugin adds a dock panel that calls its own route, a
   command palette entry and syntax colouring for its directive, all through
   window.MdDocEditor (static/plugin-host.js). */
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
  const project = fs.mkdtempSync(path.join(os.tmpdir(), "md-doc-plugins-"));
  const state = fs.mkdtempSync(path.join(os.tmpdir(), "md-doc-plugins-state-"));
  fs.mkdirSync(path.join(project, ".git"));
  const workspace = path.join(project, "documents");
  fs.mkdirSync(workspace, { recursive: true });
  fs.writeFileSync(
    path.join(workspace, "doc.md"),
    "# Document\n\nOne two three four.\n\n<!-- demo: a directive -->\n",
  );
  const listener = net.createServer();
  await new Promise((r) => listener.listen(0, "127.0.0.1", r));
  const port = listener.address().port;
  await new Promise((r) => listener.close(r));
  const origin = `http://127.0.0.1:${port}`;
  // The demo plugin is registered in the server process (no entry point to install).
  const launcher = [
    "import sys",
    `sys.path.insert(0, ${JSON.stringify(path.join(root, "md-doc-web-editor/tests/demo_plugin"))})`,
    "import md_doc_demo_editor",
    "from md_doc.plugins import registry",
    "registry().add(md_doc_demo_editor.plugin)",
    "from md_doc_web_editor.cli import main",
    "raise SystemExit(main())",
  ].join("\n");
  const server = spawn(
    process.env.MD_DOC_TEST_PYTHON || path.join(root, ".venv/bin/python"),
    ["-c", launcher, "serve", workspace, "--no-browser", "--port", String(port)],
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
    browser = await chromium.launch({
      headless: true,
      ...(process.env.MD_DOC_TEST_BROWSER
        ? { executablePath: process.env.MD_DOC_TEST_BROWSER }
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
    await page.waitForFunction(() => window.monaco?.editor && window.demoPluginLoaded);
    check(
      (await page.evaluate(() => window.MdDocEditor?.version)) === 1,
      "The editor exposes MdDocEditor version 1 to plugin scripts",
    );
    check(
      (await page.locator('link[data-plugin="demo"]').count()) === 1,
      "The plugin's stylesheet is loaded",
    );

    // ── A route without the session token is refused ──────────────────────
    const anonymous = await page.evaluate(async () => {
      const response = await fetch("/api/plugins/demo/words?path=doc.md");
      return response.status;
    });
    check(anonymous === 403, "Plugin routes need the editor session token");

    // ── The command palette opens the plugin's panel, which calls its route ─
    await page.locator('[data-path="doc.md"]').click();
    await page.waitForFunction(() => document.querySelector("#md-doc-filename")?.textContent.includes("doc.md"));
    await page.keyboard.press("F1");
    await page.locator("#command-query").fill(">Count words");
    const entry = page.locator("#command-results").getByText("Count words in this document");
    await entry.waitFor();
    check(true, "The plugin's command is in the palette");
    await page.keyboard.press("Enter");
    const result = page.locator("#demo-result");
    await page.waitForFunction(
      () => document.querySelector("#demo-result")?.textContent.includes("words"),
    );
    check(await result.isVisible(), "The plugin's dock panel is shown");
    check(
      (await result.textContent()) === "doc.md: 11 words",
      "The panel shows the answer from the plugin's route: " + (await result.textContent()),
    );
    check(
      (await page.locator(".demo-panel").getAttribute("data-file")) === "doc.md",
      "The plugin hears which file is active",
    );
    check(
      (await result.evaluate((n) => getComputedStyle(n).fontWeight)) === "600",
      "The plugin's stylesheet applies to its panel",
    );
    await page.locator("#demo-count").click();
    await page.waitForFunction(() => document.querySelector("#demo-result").textContent === "doc.md: 11 words");
    check(true, "The panel's own button calls the route again");

    // ── The plugin's tokenizer rule colours its directive ─────────────────
    const tokens = await page.evaluate(() =>
      monaco.editor
        .tokenize("<!-- demo: a directive -->", "mddoc-markdown")[0]
        .map((t) => t.type),
    );
    check(
      tokens.some((type) => type.includes("directive.demo")),
      "The plugin's tokenizer rule applies: " + tokens.join(", "),
    );

    // ── The panel survives a reload through the saved layout ──────────────
    await page.reload();
    await page.waitForFunction(() => window.demoPluginLoaded);
    await page.locator("#demo-count").waitFor({ state: "visible" });
    check(true, "A plugin panel that was open is restored with the layout");

    // ── Reset layout is not disturbed by a registered plugin panel ────────
    // A plugin panel kept hidden in the default layout still took a share of the
    // dock, so the reset arrangement changed whenever any plugin added a panel.
    await page.getByRole("button", { name: "Change layout", exact: true }).click();
    await page.getByRole("button", { name: "Reset layout", exact: false }).click();
    await page.locator(".demo-panel").waitFor({ state: "hidden" });
    await page.waitForTimeout(300);
    const editorBox = await page.locator("#editor-pane").boundingBox();
    const previewBox = await page.locator("#preview-pane").boundingBox();
    const sidebarBox = await page.locator("#sidebar").boundingBox();
    check(
      previewBox.x >= editorBox.x + editorBox.width - 2 &&
        Math.abs(previewBox.y - editorBox.y) < 2 &&
        Math.abs(editorBox.width - previewBox.width) < 4 &&
        Math.abs(sidebarBox.width - 240) < 2,
      "Reset layout gives the default arrangement with a plugin panel registered: " +
        JSON.stringify({ editorBox, previewBox, sidebar: sidebarBox.width }),
    );
    await page.keyboard.press("F1");
    await page.locator("#command-query").fill(">Count words");
    await page.locator("#command-results").getByText("Count words in this document").waitFor();
    await page.keyboard.press("Enter");
    await page.locator("#demo-result").waitFor({ state: "visible" });
    check(true, "The plugin panel opens again after a reset");

    check(!errors.length, "No page errors:\n" + errors.join("\n"));
    console.log(
      `${checks} plugin browser checks passed (scripts and styles, token-protected route, panel, command, tokens, layout)`,
    );
  } catch (error) {
    if (page) await page.screenshot({ path: path.join(os.tmpdir(), "md-doc-plugins-failure.png") });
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
