/* Shared content panel (#99): near-duplicates side by side with their differences,
   a preview of every change, apply per match, undo from the toast and from Recent
   refactors, review-only matches, and inlining an include from the inspector. */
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

const CLAUSE =
  "Blueshift and NAME each agree to keep the other party's confidential information " +
  "secret and to use it only for this engagement, as set out in clause N.";
const ABOUT =
  "## About Blueshift\n\nBlueshift is a consultancy helping teams ship documents faster, with\n" +
  "templates, themes and automated builds across every format.\n";

(async () => {
  const project = fs.mkdtempSync(path.join(os.tmpdir(), "md-doc-shared-"));
  const state = fs.mkdtempSync(path.join(os.tmpdir(), "md-doc-shared-state-"));
  fs.mkdirSync(path.join(project, ".git"));
  const workspace = path.join(project, "documents");
  for (const [client, name, clause, quote] of [
    ["acme", "Acme Corp", 4, "\u201cfair use\u201d"],
    ["globex", "Globex", 7, '"fair use"'],
  ]) {
    const dir = path.join(workspace, "clients", client);
    fs.mkdirSync(dir, { recursive: true });
    fs.writeFileSync(path.join(dir, "_meta.yml"), `client: ${name}\n`);
    fs.writeFileSync(
      path.join(dir, "terms.md"),
      `# Terms\n\n${CLAUSE.replace("NAME", name).replace("N.", clause + ".")}\n\n` +
        `Every quotation in our reports follows the ${quote} rules and names its source, its author and the year.\n`,
    );
    fs.writeFileSync(path.join(dir, "proposal.md"), `# Proposal\n\n${ABOUT}\nFor ${name}.\n`);
  }
  const read = (rel) => fs.readFileSync(path.join(workspace, rel), "utf8");
  const original = read("clients/globex/terms.md");

  const listener = net.createServer();
  await new Promise((r) => listener.listen(0, "127.0.0.1", r));
  const port = listener.address().port;
  await new Promise((r) => listener.close(r));
  const origin = `http://127.0.0.1:${port}`;
  const server = spawn(
    process.env.MD_DOC_TEST_PYTHON || path.join(root, ".venv/bin/python"),
    [
      "-c",
      "from md_doc_web_editor.cli import main; raise SystemExit(main())",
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
  let browser;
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
    const page = await context.newPage();
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.stack || error.message));
    await page.goto(origin);
    await page.waitForFunction(() => window.monaco?.editor);
    const panel = page.locator("#shared-panel");
    const dialogBox = page.locator("#form-dialog");

    // ── Sections, scores and review-only matches ─────────────────────────
    await page.locator('[data-nav="shared"]').click();
    await panel.locator(".shared-card").first().waitFor();
    const labels = await panel.locator(".field-label").allTextContents();
    for (const label of ["REPEATED TEXT", "SIMILAR TEXT · WITH VALUES", "OUTPUT WOULD CHANGE"])
      check(labels.some((l) => l.startsWith(label)), `The panel has a ${label} section`);
    const similar = panel
      .locator(".shared-card", { hasText: "% similar" })
      .filter({ hasNotText: "Not applied" });
    check((await similar.count()) === 1, "A near-duplicate shows its similarity score");
    const blocked = panel.locator(".shared-card", { hasText: "Not applied" }).first();
    check(
      (await blocked.textContent()).includes("would change"),
      "A match whose output would change says why",
    );
    await blocked.getByRole("button", { name: "Review…" }).click();
    check(
      !(await dialogBox.getByRole("button", { name: /^Extract/ }).count()),
      "A review-only match offers no apply button",
    );
    await dialogBox.getByRole("button", { name: "Close", exact: true }).click();

    // ── Side by side, values, preview, apply, undo from the toast ─────────
    await similar.getByRole("button", { name: "Review and extract…" }).click();
    const copies = dialogBox.locator(".shared-copy");
    check((await copies.count()) === 2, "Each copy is shown side by side");
    const marked = await dialogBox.locator(".shared-copy mark").allTextContents();
    check(
      marked.includes("Globex") && marked.includes("7"),
      "Differences between the copies are highlighted: " + marked,
    );
    check(
      (await dialogBox.textContent()).includes("{{ client }} reads each document's client setting"),
      "A value from config is explained",
    );
    await dialogBox.getByRole("textbox", { name: "Template name" }).fill("nda");
    await dialogBox.getByRole("button", { name: "Preview changes" }).click();
    await dialogBox.locator(".shared-diff").first().waitFor();
    const previewText = await dialogBox.locator(".shared-review").first().textContent();
    check(previewText.includes("New file · clients/templates/nda.md"), "Preview names the new template");
    check(
      previewText.includes('+{% with amount = "7" %}{% include "nda.md" %}{% endwith %}'),
      "Preview shows each document's diff",
    );
    check(read("clients/globex/terms.md") === original, "Preview writes nothing");
    await dialogBox.getByRole("button", { name: "Extract from 2 documents" }).click();
    const toastUndo = page.locator(".toast", { hasText: "nda.md" }).getByRole("button", { name: "Undo" });
    await toastUndo.waitFor();
    check(read("clients/globex/terms.md").includes('{% include "nda.md" %}'), "Apply writes the include");
    await toastUndo.click();
    await page.locator(".toast", { hasText: "Undone" }).waitFor();
    check(read("clients/globex/terms.md") === original, "Undo restores the document");
    check(
      !fs.existsSync(path.join(workspace, "clients/templates/nda.md")),
      "Undo removes the created template",
    );

    // ── Recent refactors and inlining from the inspector ─────────────────
    await panel.locator(".shared-card", { hasText: "Blueshift is a consultancy" }).waitFor();
    await panel
      .locator(".shared-card", { hasText: "Blueshift is a consultancy" })
      .getByRole("button", { name: "Review and extract…" })
      .click();
    await dialogBox.getByRole("button", { name: "Extract from 2 documents" }).click();
    await page
      .locator(".toast", { hasText: "templates/" })
      .first()
      .waitFor({ timeout: 5000 })
      .catch(async (e) => {
        throw new Error(e.message + (await page.locator(".toast").allTextContents()).join(" / "));
      });
    const history = panel.locator(".shared-history");
    await history.waitFor();
    await history.locator("summary").click();
    check(
      (await history.textContent()).includes("proposal-2 (2 documents)"),
      "Recent refactors lists the change",
    );
    await page.locator('[data-nav="files"]').click();
    await page
      .locator("#md-doc-tree details")
      .evaluateAll((nodes) => nodes.forEach((n) => (n.open = true)));
    await page.locator('#md-doc-tree [data-path="clients/acme/proposal.md"]').first().click();
    await page.getByRole("button", { name: "Document properties", exact: true }).click();
    await page.locator('[data-inspect="theme"]').click();
    await page.locator(".include-row").first().getByRole("button", { name: "Inline" }).click();
    await dialogBox.getByRole("button", { name: "Inline", exact: true }).click();
    await page.locator(".toast", { hasText: "Inlined" }).waitFor();
    const inlined = read("clients/acme/proposal.md");
    check(
      !inlined.includes("{% include") && inlined.includes("Blueshift is a consultancy"),
      "Inline puts the template text back into the document",
    );
    check(errors.length === 0, "No page errors: " + errors.join("\n"));
    console.log(`shared.cjs: ${checks} checks passed`);
  } finally {
    await browser?.close();
    server.kill();
    fs.rmSync(project, { recursive: true, force: true });
    fs.rmSync(state, { recursive: true, force: true });
  }
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
