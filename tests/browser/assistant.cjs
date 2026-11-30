/* AI assistant in the real studio, against a local mock of an OpenAI-compatible endpoint.
 *
 * Covers: controls hidden when AI is off; the directive badge and Generate; an assistant
 * review whose proposal is accepted into an unsaved buffer (disk untouched); an inline
 * "Shorten" applied as one undo step; the Brief inspector tab.
 */
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const http = require("node:http");
const os = require("node:os");
const path = require("node:path");
const net = require("node:net");
const { spawn, spawnSync } = require("node:child_process");
const root = path.resolve(__dirname, "../..");
const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
let checks = 0;
function check(condition, message) {
  assert(condition, message);
  checks++;
}

async function freePort() {
  const listener = net.createServer();
  await new Promise((r) => listener.listen(0, "127.0.0.1", r));
  const { port } = listener.address();
  await new Promise((r) => listener.close(r));
  return port;
}

/** Scripted OpenAI-style chat endpoint: plain completions and a short tool-using review. */
function mockEndpoint() {
  const call = (name, args) => ({
    choices: [{ message: { content: null, tool_calls: [{ id: name, type: "function", function: { name, arguments: JSON.stringify(args) } }] } }],
  });
  const text = (content) => ({ choices: [{ message: { content } }] });
  return http.createServer((req, res) => {
    let raw = "";
    req.on("data", (c) => (raw += c));
    req.on("end", () => {
      const body = JSON.parse(raw);
      const msgs = body.messages;
      let reply;
      if (!body.tools) {
        const last = msgs[msgs.length - 1].content;
        if (last === "ping") reply = text("pong");
        else if (last.startsWith("Make the passage")) reply = text("Revenue rose 12%, beating plan.");
        else reply = text("Board summary: revenue up 12%.");
      } else {
        let start = 0;
        msgs.forEach((m, i) => m.role === "user" && (start = i));
        const steps = msgs.slice(start).filter((m) => m.role === "tool").length;
        const plan = [
          call("read_file", { path: "documents/report.md" }),
          call("edit_file", { path: "documents/report.md", old_text: "recieved", new_text: "{~~recieved~>received~~}" }),
          call("lint", { path: "documents/report.md" }),
          text("One spelling suggestion."),
        ];
        reply = plan[Math.min(steps, plan.length - 1)];
      }
      res.writeHead(200, { "Content-Type": "application/json" });
      res.end(JSON.stringify(reply));
    });
  });
}

async function startStudio(workspace, env) {
  const port = await freePort();
  const server = spawn(
    process.env.MD_DOC_TEST_PYTHON || path.join(root, ".venv/bin/python"),
    ["-c", "from md_doc_web_editor.cli import main; raise SystemExit(main())", "serve", workspace, "--no-browser", "--port", String(port)],
    { cwd: root, stdio: ["ignore", "pipe", "pipe"], env: { ...process.env, ...env } },
  );
  let output = "";
  server.stdout.on("data", (c) => (output = (output + c).slice(-20000)));
  server.stderr.on("data", (c) => (output = (output + c).slice(-20000)));
  const origin = `http://127.0.0.1:${port}`;
  for (let i = 0; i < 150; i++) {
    try {
      if ((await fetch(origin)).ok) return { server, origin, output: () => output };
    } catch {}
    await delay(100);
  }
  server.kill();
  throw new Error("studio did not start:\n" + output);
}

(async () => {
  const project = fs.mkdtempSync(path.join(os.tmpdir(), "md-doc-ai-"));
  const workspace = path.join(project, "documents");
  fs.mkdirSync(workspace);
  spawnSync("git", ["-C", project, "init", "-q"]);
  fs.writeFileSync(path.join(project, "_brief.md"), "Board papers. UK English.\n");
  const original =
    "---\ntitle: Q3\ncover_page: false\n---\n# Q3\n\nRevenue rose 12% to $4.1m, ahead of the plan the board approved, and we recieved renewals.\n\n<!-- ai: Summarise for the board -->\n";
  fs.writeFileSync(path.join(workspace, "report.md"), original);
  const config = path.join(project, "llm.yml");
  const mock = mockEndpoint();
  await new Promise((r) => mock.listen(0, "127.0.0.1", r));
  const endpoint = `http://127.0.0.1:${mock.address().port}/v1`;
  const env = {
    MD_DOC_LLM_CONFIG: config,
    NO_PROXY: "127.0.0.1,localhost",
    no_proxy: "127.0.0.1,localhost",
  };
  let browser;
  let studio;
  try {
    browser = await chromium.launch();
    const errors = [];
    const open = async (origin) => {
      const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
      page.on("pageerror", (e) => errors.push(e.message));
      await page.goto(origin + "/?file=report.md");
      await page.waitForFunction(() => window.monaco && monaco.editor.getEditors().length, null, { timeout: 30000 });
      await page.waitForSelector('#preview-status:text("Current")', { timeout: 90000 });
      return page;
    };

    // ── AI off: no AI controls ───────────────────────────────────────────────
    fs.writeFileSync(config, "llm: false\n");
    studio = await startStudio(workspace, env);
    let page = await open(studio.origin);
    await page.waitForFunction(() => document.body.dataset.ai === "off");
    check(!(await page.isVisible('.rail-button[data-nav="assistant"]')), "assistant rail hidden when AI is off");
    await page.waitForSelector("#ai-badge:not([hidden])", { timeout: 20000 });
    check((await page.textContent("#ai-badge")).includes("(AI is off)"), "badge explains AI is off");
    await page.click('[data-action="inspector"]');
    await page.click('[data-inspect="brief"]');
    await page.waitForSelector(".brief-layer");
    check((await page.textContent("#inspector-content")).includes("UK English"), "brief tab works with AI off");
    await page.close();
    studio.server.kill();

    // ── AI on ────────────────────────────────────────────────────────────────
    fs.writeFileSync(config, `llm: true\nllm_provider: openai\nllm_base_url: ${endpoint}\nllm_model: mock\n`);
    studio = await startStudio(workspace, env);
    page = await open(studio.origin);
    await page.waitForFunction(() => document.body.dataset.ai === "on");
    check(await page.isVisible('.rail-button[data-nav="assistant"]'), "assistant rail shown when AI is on");

    await page.waitForSelector("#ai-badge >> text=not generated", { timeout: 20000 });
    await page.click("#ai-badge button");
    await page.waitForSelector("#ai-badge >> text=cached", { timeout: 30000 });
    check(fs.readdirSync(path.join(project, ".md-doc", "ai-cache")).length === 1, "Generate writes one cache entry");

    await page.click('.rail-button[data-nav="assistant"]');
    await page.click('.ai-presets button:text("Review")');
    await page.waitForSelector('#dialog-title:text("Review AI changes")', { timeout: 30000 });
    await page.click('#dialog-actions button:text("Accept all")');
    await page.waitForFunction(() => monaco.editor.getEditors()[0].getModel().getValue().includes("{~~recieved~>received~~}"));
    check(fs.readFileSync(path.join(workspace, "report.md"), "utf8") === original, "accepting a proposal leaves the file on disk untouched");
    check((await page.textContent("#save-status")).includes("1 unsaved"), "accepted proposal is an unsaved buffer");

    await page.evaluate(() => {
      const ed = monaco.editor.getEditors()[0];
      const m = ed.getModel();
      const line = m.getLinesContent().findIndex((l) => l.startsWith("Revenue")) + 1;
      ed.setSelection(new monaco.Selection(line, 1, line, m.getLineMaxColumn(line)));
    });
    await page.evaluate(() => monaco.editor.getEditors()[0].getAction("md-doc.ai.shorten").run());
    await page.waitForSelector('#dialog-title:text("AI suggestion")', { timeout: 30000 });
    await page.click('#dialog-actions button:text("Apply")');
    const applied = await page.evaluate(() => monaco.editor.getEditors()[0].getModel().getValue());
    check(applied.includes("Revenue rose 12%, beating plan."), "inline shorten replaces the selection");
    await page.evaluate(() => monaco.editor.getEditors()[0].trigger("test", "undo"));
    const undone = await page.evaluate(() => monaco.editor.getEditors()[0].getModel().getValue());
    check(undone.includes("{~~recieved~>received~~}") && !undone.includes("beating plan"), "one undo reverts the inline edit");

    check((await page.textContent("#privacy-note")).includes("AI runs locally"), "privacy note reflects a local endpoint");
    check(errors.length === 0, "no page errors: " + errors.join("; "));
    console.log(`assistant browser checks passed: ${checks}`);
  } catch (error) {
    console.error(error);
    if (studio) console.error(studio.output());
    process.exitCode = 1;
  } finally {
    await browser?.close();
    studio?.server.kill();
    mock.close();
    fs.rmSync(project, { recursive: true, force: true });
  }
})();
