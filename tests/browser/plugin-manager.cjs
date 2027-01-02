/* The Plugins menu (#102): lists what `md-doc plugins list` reports for this checkout and
   installs through `md-doc plugins install`. A fake `uv` ($UV) records the sync it was
   asked for, so nothing is installed. On 127.0.0.1 the buttons work; under
   --host 0.0.0.0 they are disabled with the reason. */
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const net = require("node:net");
const { spawn } = require("node:child_process");
const root = path.resolve(__dirname, "../..");
const python = process.env.MD_DOC_TEST_PYTHON || path.join(root, ".venv/bin/python");
const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
let checks = 0;
function check(condition, message) {
  assert(condition, message);
  checks++;
}

async function freePort() {
  const listener = net.createServer();
  await new Promise((r) => listener.listen(0, "127.0.0.1", r));
  const port = listener.address().port;
  await new Promise((r) => listener.close(r));
  return port;
}

(async () => {
  const project = fs.mkdtempSync(path.join(os.tmpdir(), "md-doc-plugin-menu-"));
  const state = fs.mkdtempSync(path.join(os.tmpdir(), "md-doc-plugin-menu-state-"));
  fs.mkdirSync(path.join(project, ".git"));
  const workspace = path.join(project, "documents");
  fs.mkdirSync(workspace, { recursive: true });
  fs.writeFileSync(path.join(workspace, "doc.md"), "# Document\n\nOne two three.\n");
  const uvLog = path.join(state, "uv-calls.txt");
  const uv = path.join(state, "uv");
  fs.writeFileSync(
    uv,
    `#!${python}\nimport sys\nopen(${JSON.stringify(uvLog)}, "a").write(" ".join(sys.argv[1:]) + "\\n")\nprint("Resolved 3 packages")\n`,
  );
  fs.chmodSync(uv, 0o755);

  let server;
  let output = "";
  async function start(host) {
    const port = await freePort();
    const args = ["-m", "md_doc_web_editor.cli", "serve", workspace, "--no-browser", "--port", String(port)];
    if (host) args.push("--host", host);
    server = spawn(python, args, {
      cwd: root,
      stdio: ["ignore", "pipe", "pipe"],
      env: {
        ...process.env,
        UV: uv,
        MD_DOC_DATA_DIR: path.join(state, "data"),
        MD_DOC_CACHE_DIR: path.join(state, "cache"),
      },
    });
    for (const stream of [server.stdout, server.stderr])
      stream.on("data", (chunk) => (output = (output + chunk).slice(-20000)));
    const origin = `http://127.0.0.1:${port}`;
    for (let i = 0; i < 150; i++) {
      try {
        if ((await fetch(origin)).ok) return origin;
      } catch {}
      if (server.exitCode !== null) throw new Error(output);
      await delay(100);
    }
    throw new Error("editor did not start:\n" + output);
  }
  async function stop() {
    if (!server) return;
    server.kill();
    await new Promise((resolve) => (server.exitCode !== null ? resolve() : server.once("exit", resolve)));
    server = null;
  }

  let browser, page;
  try {
    browser = await chromium.launch({
      headless: true,
      ...(process.env.MD_DOC_TEST_BROWSER ? { executablePath: process.env.MD_DOC_TEST_BROWSER } : {}),
    });
    async function open(origin) {
      const context = await browser.newContext({ viewport: { width: 1400, height: 900 }, serviceWorkers: "block" });
      await context.route("**/*", (route) => {
        const url = new URL(route.request().url());
        if (url.origin !== origin && !["data:", "blob:", "about:"].includes(url.protocol)) return route.abort();
        return route.continue();
      });
      const tab = await context.newPage();
      tab.errors = [];
      tab.on("pageerror", (error) => tab.errors.push(error.stack || error.message));
      await tab.goto(origin);
      await tab.locator('[data-path="doc.md"]').waitFor();
      return tab;
    }

    // ── On 127.0.0.1 the menu lists the checkout's plugins and installs ────
    page = await open(await start());
    await page.getByRole("button", { name: "Plugins", exact: true }).click();
    let dialog = page.locator("#form-dialog");
    await dialog.locator(".plugin-item").first().waitFor();
    check((await page.locator("#dialog-title").textContent()) === "Plugins", "The Plugins dialog opens");
    const names = await dialog.locator(".plugin-item").evaluateAll((rows) => rows.map((r) => r.dataset.plugin));
    for (const name of ["mermaid", "swatches", "llm", "charts", "editor", "s3", "azure", "xlsx"])
      check(names.includes(name), `${name} is listed: ${names.join(", ")}`);
    check(
      (await dialog.getByText("Optional features", { exact: true }).count()) === 1,
      "Plugins and optional features are listed apart",
    );
    const mermaid = dialog.locator('.plugin-item[data-plugin="mermaid"]');
    check((await mermaid.getAttribute("data-state")) === "installed", "Mermaid (a default plugin) is installed");
    check((await mermaid.locator(".plugin-badge").allTextContents()).includes("Default"), "Default plugins are marked");
    check(
      (await mermaid.locator(".plugin-installs").textContent()).startsWith("Installs: "),
      "Each item says what it installs",
    );
    const editorRemove = dialog.getByRole("button", { name: "Remove editor" });
    check(await editorRemove.isDisabled(), "The editor cannot remove itself from the menu");
    check((await dialog.locator(".plugin-manager-note").count()) === 0, "No warning on 127.0.0.1");

    const s3 = dialog.locator('.plugin-item[data-plugin="s3"]');
    check((await s3.getAttribute("data-state")) === "missing", "The S3 backend is not installed");
    await dialog.getByRole("button", { name: "Install s3" }).click();
    await page.locator(".toast").filter({ hasText: "Installed s3" }).waitFor();
    check(true, "Installing reports success in a toast");
    const sync = fs.readFileSync(uvLog, "utf8").trim().split("\n").pop();
    check(
      sync.startsWith("sync --no-default-groups") && sync.includes("--extra s3") && sync.includes("--inexact"),
      "The install ran one uv sync with the s3 extra: " + sync,
    );
    check(sync.includes("--group editor"), "The sync keeps the editor installed: " + sync);
    await dialog.locator('.plugin-item[data-plugin="s3"]').waitFor();
    check(
      (await dialog.getByRole("button", { name: "Install s3" }).isEnabled()),
      "The list is redrawn after the change (the fake uv installed nothing)",
    );

    // ── The command palette opens it too ───────────────────────────────────
    await page.keyboard.press("Escape");
    await page.keyboard.press("F1");
    await page.locator("#command-query").fill(">Plugins");
    await page.locator("#command-results").getByText("Plugins", { exact: true }).waitFor();
    await page.keyboard.press("Enter");
    await dialog.locator(".plugin-item").first().waitFor();
    check(true, "Commands → Plugins opens the menu");
    check(!page.errors.length, "No page errors:\n" + page.errors.join("\n"));
    await page.context().close();
    await stop();

    // ── Under --host 0.0.0.0 installs are off, with the reason ─────────────
    const before = fs.readFileSync(uvLog, "utf8");
    page = await open(await start("0.0.0.0"));
    dialog = page.locator("#form-dialog");
    await page.getByRole("button", { name: "Plugins", exact: true }).click();
    await dialog.locator(".plugin-item").first().waitFor();
    const note = await dialog.locator(".plugin-manager-note").first().textContent();
    check(note.includes("listens on 0.0.0.0") && note.includes("--allow-plugin-install"), "The menu says why: " + note);
    check(await dialog.getByRole("button", { name: "Install s3" }).isDisabled(), "Install buttons are disabled");
    const refused = await page.evaluate(async () => {
      const { session } = await (await fetch("/api/capabilities")).json();
      const response = await fetch("/api/plugin-manager", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Editor-Token": session },
        body: JSON.stringify({ action: "install", name: "s3" }),
      });
      return response.status;
    });
    check(refused === 403, "The server refuses an install request too");
    check(fs.readFileSync(uvLog, "utf8") === before, "uv was not run");
    check(!page.errors.length, "No page errors:\n" + page.errors.join("\n"));

    console.log(`${checks} Plugins menu browser checks passed (list, install, palette, exposed host)`);
  } catch (error) {
    if (page) await page.screenshot({ path: path.join(os.tmpdir(), "md-doc-plugin-menu-failure.png") });
    console.error("SERVER LOG:", output.slice(-3000));
    throw error;
  } finally {
    if (browser) await browser.close();
    await stop();
    fs.rmSync(project, { recursive: true, force: true });
    fs.rmSync(state, { recursive: true, force: true });
  }
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
