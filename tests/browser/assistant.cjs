/* The llm plugin's AI assistant in the real editor, against a local mock of an
 * OpenAI-compatible endpoint (no network). The plugin is installed through its entry
 * point (`uv sync` installs it by default) and talks to the editor only through
 * window.MdDocEditor (static/plugin-host.js).
 *
 * Covers: with AI off, the panel shows the brief (`brief:` in _meta.yml) and the
 * document's AI parts but no conversation; with AI on, Generate fills the cache, an
 * assistant review whose proposal is accepted into an unsaved buffer (disk untouched),
 * an inline "Shorten" applied as one undo step, and the tokenizer rule.
 */
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const http = require("node:http");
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

async function freePort() {
  const listener = net.createServer();
  await new Promise((r) => listener.listen(0, "127.0.0.1", r));
  const { port } = listener.address();
  await new Promise((r) => listener.close(r));
  return port;
}

/** Scripted OpenAI-style chat endpoint: plain completions and a short tool-using review. */
function mockEndpoint(seen) {
  const call = (name, args) => ({
    choices: [
      {
        message: {
          content: null,
          tool_calls: [{ id: name, type: "function", function: { name, arguments: JSON.stringify(args) } }],
        },
      },
    ],
  });
  const text = (content) => ({ choices: [{ message: { content } }] });
  return http.createServer((req, res) => {
    let raw = "";
    req.on("data", (c) => (raw += c));
    req.on("end", () => {
      const body = JSON.parse(raw);
      const msgs = body.messages;
      seen.push(msgs[0].content);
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
          call("edit_file", {
            path: "documents/report.md",
            old_text: "recieved",
            new_text: "{~~recieved~>received~~}",
          }),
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

async function startEditor(workspace, env) {
  const port = await freePort();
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
    if (server.exitCode !== null) break;
    await delay(100);
  }
  server.kill();
  throw new Error("editor did not start:\n" + output);
}

async function stop(editor) {
  if (!editor) return;
  editor.server.kill();
  await new Promise((resolve) =>
    editor.server.exitCode !== null ? resolve() : editor.server.once("exit", resolve),
  );
}

(async () => {
  const project = fs.mkdtempSync(path.join(os.tmpdir(), "md-doc-ai-"));
  const state = fs.mkdtempSync(path.join(os.tmpdir(), "md-doc-ai-state-"));
  fs.mkdirSync(path.join(project, ".git"));
  const workspace = path.join(project, "documents");
  fs.mkdirSync(workspace);
  fs.writeFileSync(path.join(project, "_meta.yml"), "lang: en-GB\nbrief: Board papers. UK English.\n");
  const original =
    "---\ntitle: Q3\ncover_page: false\n---\n# Q3\n\nRevenue rose 12% to $4.1m, ahead of the plan the board approved, and we recieved renewals.\n\n<!-- ai: Summarise for the board -->\n";
  fs.writeFileSync(path.join(workspace, "report.md"), original);
  const config = path.join(state, "llm.yml");
  const seen = [];
  const mock = mockEndpoint(seen);
  await new Promise((r) => mock.listen(0, "127.0.0.1", r));
  const endpoint = `http://127.0.0.1:${mock.address().port}/v1`;
  const env = {
    MD_DOC_LLM_CONFIG: config,
    MD_DOC_DATA_DIR: path.join(state, "data"),
    MD_DOC_CACHE_DIR: path.join(state, "cache"),
    NO_PROXY: "127.0.0.1,localhost",
    no_proxy: "127.0.0.1,localhost",
  };
  let browser;
  let editor;
  try {
    browser = await chromium.launch({
      headless: true,
      ...(process.env.MD_DOC_TEST_BROWSER ? { executablePath: process.env.MD_DOC_TEST_BROWSER } : {}),
    });
    const errors = [];
    const open = async (origin) => {
      const context = await browser.newContext({
        viewport: { width: 1440, height: 900 },
        serviceWorkers: "block",
      });
      await context.route("**/*", (route) => {
        const url = new URL(route.request().url());
        if (url.origin !== origin && !["data:", "blob:", "about:"].includes(url.protocol))
          return route.abort();
        return route.continue();
      });
      const page = await context.newPage();
      page.on("pageerror", (e) => errors.push(e.stack || e.message));
      await page.goto(origin + "/?file=report.md");
      await page.waitForFunction(() => window.monaco?.editor.getEditors().length && window.mdDocAssistant, null, {
        timeout: 30000,
      });
      await page.waitForFunction(() =>
        document.querySelector("#md-doc-filename")?.textContent.includes("report.md"),
      );
      return page;
    };
    const showPanel = async (page) => {
      await page.keyboard.press("F1");
      await page.locator("#command-query").fill(">Show AI assistant");
      await page.locator("#command-results").getByText("Show AI assistant").waitFor();
      await page.keyboard.press("Enter");
      await page.locator("#ai-assistant").waitFor({ state: "visible" });
    };

    // ── AI off: brief and AI parts, no conversation ─────────────────────────
    fs.writeFileSync(config, "llm: false\n");
    editor = await startEditor(workspace, env);
    let page = await open(editor.origin);
    check(
      (await page.locator('link[data-plugin="llm"]').count()) === 1,
      "The plugin's stylesheet is loaded",
    );
    await showPanel(page);
    await page.waitForFunction(() => document.querySelector("#ai-assistant")?.dataset.ai === "off");
    check(!(await page.isVisible("#ai-input")), "No conversation when AI is off");
    await page.waitForFunction(() =>
      document.querySelector("#ai-brief-text")?.textContent.includes("UK English"),
    );
    check(true, "The brief from _meta.yml shows with AI off");
    await page.waitForFunction(() =>
      document.querySelector("#ai-parts-state")?.textContent.includes("not generated"),
    );
    check(!(await page.isVisible("#ai-generate")), "No Generate button while AI is off");
    const tokens = await page.evaluate(() =>
      monaco.editor.tokenize("<!-- ai: Summarise -->", "mddoc-markdown")[0].map((t) => t.type),
    );
    check(tokens.some((t) => t.includes("directive.ai")), "The ai directive is coloured: " + tokens.join(", "));
    await page.context().close();
    await stop(editor);

    // ── AI on ───────────────────────────────────────────────────────────────
    fs.writeFileSync(config, `llm: true\nllm_provider: openai\nllm_base_url: ${endpoint}\nllm_model: mock\n`);
    editor = await startEditor(workspace, env);
    page = await open(editor.origin);
    await showPanel(page);
    await page.waitForFunction(() => document.querySelector("#ai-assistant")?.dataset.ai === "on");
    check(
      (await page.textContent("#ai-assistant")).includes("Requests stay on this machine."),
      "The panel says where requests go",
    );

    await page.locator(".ai-details summary").click(); // connection details are folded when on
    await page.locator("#ai-test").click();
    await page.waitForSelector('.ai-test-result:has-text("pong")', { timeout: 20000 });
    check(true, "Test connection reaches the endpoint");

    await page.locator("#ai-generate").click();
    await page.waitForFunction(
      () => document.querySelector("#ai-parts-state")?.textContent.includes("generated and cached"),
      null,
      { timeout: 30000 },
    );
    check(
      fs.readdirSync(path.join(project, ".md-doc", "ai-cache")).length === 1,
      "Generate writes one cache entry into the project",
    );
    check(
      seen.some((system) => system.includes("## Brief") && system.includes("Board papers")),
      "The brief is sent with the request",
    );

    await page.locator('.ai-presets button[data-preset="review"]').click();
    await page.waitForSelector('#dialog-title:text("Review AI changes")', { timeout: 30000 });
    await page.click('#dialog-actions button:text("Accept all")');
    await page.waitForFunction(() =>
      monaco.editor.getEditors()[0].getModel().getValue().includes("{~~recieved~>received~~}"),
    );
    check(
      fs.readFileSync(path.join(workspace, "report.md"), "utf8") === original,
      "Accepting a proposal leaves the file on disk untouched",
    );
    check(
      (await page.textContent("#ai-transcript")).includes("One spelling suggestion."),
      "The answer is in the transcript",
    );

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
    check(applied.includes("Revenue rose 12%, beating plan."), "Inline shorten replaces the selection");
    await page.evaluate(() => monaco.editor.getEditors()[0].trigger("test", "undo"));
    const undone = await page.evaluate(() => monaco.editor.getEditors()[0].getModel().getValue());
    check(
      undone.includes("{~~recieved~>received~~}") && !undone.includes("beating plan"),
      "One undo reverts the inline edit",
    );

    check(errors.length === 0, "No page errors:\n" + errors.join("\n"));
    console.log(
      `${checks} assistant browser checks passed (AI off, brief, tokens, test connection, generate, review, inline)`,
    );
  } catch (error) {
    console.error(error);
    if (editor) console.error("SERVER LOG:", editor.output().slice(-1500));
    process.exitCode = 1;
  } finally {
    await browser?.close();
    await stop(editor);
    mock.close();
    fs.rmSync(project, { recursive: true, force: true });
    fs.rmSync(state, { recursive: true, force: true });
  }
})();
