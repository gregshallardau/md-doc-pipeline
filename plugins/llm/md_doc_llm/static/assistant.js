/* The llm plugin's editor script: the "AI assistant" dock panel, inline actions on a
 * selection, the brief, and the status of the open document's build-time AI parts.
 * It uses only window.MdDocEditor (md_doc_web_editor/static/plugin-host.js).
 *
 * Safety model: the server runs every AI request in a snapshot of the project (disk plus
 * unsaved buffers). Changed files come back as proposals; accepting one applies it to the
 * editor buffer as a single undoable edit. Nothing is written to disk until the author saves.
 */
MdDocEditor.addTokens({
  rules: [
    [/<!--\s*\/?ai(?=[\s:-]).*?-->/, "directive.ai"],
    [/<!--\s*ai(?=[\s:]).*$/, "directive.ai"],
  ],
  colors: [{ token: "directive.ai", foreground: "8b5cf6", fontStyle: "bold" }],
});

MdDocEditor.plugin("llm", async (host) => {
  "use strict";
  const ai = {
    status: null,
    conversation: "",
    transcript: [],
    job: null,
    busy: false,
    proposals: [],
    scope: "folder",
    directives: null,
    brief: null,
  };

  const PRESETS = [
    ["Ask", "ask", "Ask about this document or folder…"],
    ["Draft", "agent", "Draft a new document in this folder from…"],
    ["Review", "review", "Proofread the open document (suggestions as CriticMarkup)"],
    ["Fix lint", "fix", "Fix the issues md-doc lint reports"],
  ];
  const INLINE = [
    ["shorten", "Shorten"],
    ["proofread", "Proofread as suggestions"],
    ["rewrite", "Rewrite…"],
    ["explain", "Explain"],
    ["custom", "Ask AI about selection…"],
  ];
  const DIRECTIVE = /<!--\s*\/?ai[\s:]|\bai\(/;

  const enabled = () => !!ai.status?.enabled;
  const h = (...args) => host.el(...args);
  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  const post = (path, json) => host.fetch(path, { method: "POST", json });
  const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

  function activePath() {
    const path = host.activeFile() || "";
    return path.startsWith("project:") ? "" : path;
  }

  // ── panel layout: status, brief, AI parts, conversation ──────────────────

  const root = h("div", "ai-panel");
  root.id = "ai-assistant";
  const statusBox = h("section", "ai-section ai-status-box");
  const briefBox = h("section", "ai-section ai-brief");
  const partsBox = h("section", "ai-section ai-parts");
  const chatBox = h("section", "ai-chat");
  root.append(statusBox, briefBox, partsBox, chatBox);
  const panel = host.registerPanel({ id: "assistant", title: "AI assistant", element: root });

  // ── status ───────────────────────────────────────────────────────────────

  async function loadStatus() {
    try {
      ai.status = await host.fetch("status");
    } catch (error) {
      ai.status = { enabled: false, error: error.message };
    }
    root.dataset.ai = enabled() ? "on" : "off";
    ai.contextKey?.set(enabled());
    renderStatus();
    renderChat();
  }

  /** Where requests go, said plainly: the editor's files otherwise never leave the machine. */
  function destination() {
    const s = ai.status || {};
    if (s.provider === "claude-code") return "Requests go to Claude Code.";
    if (s.provider === "codex") return "Requests go to Codex.";
    if (!s.endpoint) return "";
    try {
      const url = new URL(s.endpoint);
      return ["localhost", "127.0.0.1", "::1"].includes(url.hostname)
        ? "Requests stay on this machine."
        : `Requests go to ${url.hostname}.`;
    } catch {
      return `Requests go to ${s.endpoint}.`;
    }
  }

  function renderStatus() {
    const s = ai.status || {};
    statusBox.replaceChildren();
    const head = h("div", "ai-head");
    head.append(h("strong", null, s.enabled ? "AI is on" : "AI is off"));
    if (s.enabled) head.append(h("span", "ai-model", [s.provider, s.model].filter(Boolean).join(" · ")));
    statusBox.append(head);
    if (s.enabled) statusBox.append(h("p", "ai-note ai-where", destination()));
    const rows = [];
    if (s.error) rows.push(["Problem", s.error]);
    if (s.endpoint) rows.push(["Endpoint", s.endpoint]);
    if (s.keyVariable)
      rows.push(["API key", `$${s.keyVariable} ${s.keySet ? "is set" : "is not set"}`]);
    if (s.binary) rows.push(["Command", `${s.binary} ${s.binaryFound ? "found" : "not found on PATH"}`]);
    rows.push(["Settings file", s.userConfig || "~/.config/md-doc/llm.yml"]);
    const details = h("details", "ai-details");
    details.append(h("summary", null, "Connection"));
    const table = h("dl", "ai-status");
    for (const [label, value] of rows) table.append(h("dt", null, label), h("dd", null, value));
    details.append(table);
    if (!s.enabled) {
      details.open = true;
      details.append(
        h(
          "p",
          "ai-note",
          "To turn the assistant on, add `llm: true` and a provider to the settings file, then reload. Connection settings are never read from the browser or the project.",
        ),
        h("pre", "ai-example", "llm: true\nllm_provider: openai   # or anthropic, claude-code, codex\nllm_model: <model id>\n"),
      );
    }
    const row = h("div", "ai-actions");
    const test = h("button", "button", "Test connection");
    test.type = "button";
    test.id = "ai-test";
    test.disabled = !s.enabled;
    const result = h("span", "ai-test-result");
    test.onclick = async () => {
      test.disabled = true;
      result.textContent = "Testing…";
      try {
        const data = await post("ping");
        result.textContent = `✓ “${data.reply}” in ${data.seconds.toFixed(1)}s`;
      } catch (error) {
        result.textContent = error.message;
      } finally {
        test.disabled = false;
      }
    };
    const reload = h("button", "button", "Reload settings");
    reload.type = "button";
    reload.onclick = loadStatus;
    row.append(test, reload, result);
    details.append(row);
    statusBox.append(details);
  }

  // ── brief (the `brief` config key; shown with AI off too) ────────────────

  async function loadBrief() {
    const path = activePath();
    try {
      ai.brief = { path, ...(await host.fetch("brief?path=" + encodeURIComponent(path))) };
    } catch (error) {
      ai.brief = { path, error: error.message };
    }
    renderBrief();
  }

  function renderBrief() {
    briefBox.replaceChildren(h("h3", null, "Brief"));
    const b = ai.brief;
    if (!b) return;
    if (b.error) {
      briefBox.append(h("p", "ai-note error", b.error));
      return;
    }
    const text = h("p", "brief-text", b.brief || "No brief applies here.");
    text.id = "ai-brief-text";
    briefBox.append(text);
    briefBox.append(
      h(
        "p",
        "ai-note",
        b.brief
          ? `From ${b.fromDocument ? "this document's frontmatter" : "the nearest _meta.yml"} (\`brief:\`). Every AI request carries it.`
          : "Add `brief:` to a _meta.yml (or the frontmatter): who reads these documents, the tone, house rules. Every AI request carries it.",
      ),
    );
  }

  // ── build-time AI parts of the open document ─────────────────────────────

  async function loadParts() {
    const path = activePath();
    const text = path && /\.md$/.test(path) ? await host.readFile(path) : null;
    if (!text || !DIRECTIVE.test(text)) {
      ai.directives = null;
      renderParts();
      return;
    }
    try {
      ai.directives = await post("directives", { path, buffers: host.buffers() });
    } catch (error) {
      ai.directives = { total: 0, error: error.message };
    }
    renderParts();
  }

  function renderParts() {
    partsBox.replaceChildren();
    const d = ai.directives;
    partsBox.hidden = !d;
    if (!d) return;
    partsBox.append(h("h3", null, "AI parts in this document"));
    const line = h("p", "ai-parts-state" + (d.missing ? " missing" : ""));
    line.id = "ai-parts-state";
    if (d.error) line.textContent = d.error;
    else if (!d.missing) line.textContent = `${plural(d.total, "part")} generated and cached`;
    else line.textContent = `${d.missing} of ${plural(d.total, "part")} not generated`;
    partsBox.append(line);
    if (d.items?.length) {
      const list = h("ul", "ai-parts-list");
      for (const item of d.items)
        list.append(h("li", item.status, `${item.status === "missing" ? "○" : "●"} ${item.prompt}`));
      partsBox.append(list);
    }
    if (d.enabled && !d.error) {
      const row = h("div", "ai-actions");
      const go = h("button", "button" + (d.missing ? " primary" : ""), d.missing ? "Generate" : "Regenerate");
      go.type = "button";
      go.id = "ai-generate";
      go.onclick = () => generate(!d.missing);
      row.append(go);
      partsBox.append(row);
    } else if (!d.enabled && d.missing)
      partsBox.append(h("p", "ai-note", "AI is off: builds leave these parts empty until they are generated."));
  }

  async function generate(refresh) {
    const path = activePath();
    if (!path) return host.toast("Open a Markdown document first.", true);
    const button = partsBox.querySelector("#ai-generate");
    if (button) {
      button.disabled = true;
      button.textContent = refresh ? "Regenerating…" : "Generating…";
    }
    try {
      let job = await post("generate", { path, buffers: host.buffers(), refresh });
      while (job.state === "queued" || job.state === "running") {
        await sleep(400);
        job = await host.fetch(`jobs/${job.id}`);
      }
      if (job.state !== "done") throw new Error(job.error || "Generation failed");
      host.toast(job.answer + " Saved to .md-doc/ai-cache.");
      await loadParts();
      host.refreshPreview();
    } catch (error) {
      host.toast(error.message, true);
      renderParts();
    }
  }

  // ── conversation ─────────────────────────────────────────────────────────

  function renderChat() {
    chatBox.replaceChildren();
    if (!enabled()) return;
    const head = h("div", "ai-head");
    head.append(h("h3", null, "Assistant"));
    const scope = h("select", "input ai-scope");
    scope.setAttribute("aria-label", "Files the assistant may change");
    for (const [value, label] of [
      ["folder", "This folder"],
      ["workspace", "Whole workspace"],
    ]) {
      const option = h("option", null, label);
      option.value = value;
      scope.append(option);
    }
    scope.value = ai.scope;
    scope.onchange = () => (ai.scope = scope.value);
    const fresh = h("button", "icon-button small");
    fresh.title = "New conversation";
    fresh.setAttribute("aria-label", fresh.title);
    fresh.append(host.icon("plus"));
    fresh.onclick = () => {
      ai.conversation = "";
      ai.transcript = [];
      ai.proposals = [];
      renderChat();
    };
    head.append(scope, fresh);
    chatBox.append(head);

    const form = h("form", "ai-compose");
    const input = h("textarea", "input");
    input.id = "ai-input";
    input.rows = 3;
    input.placeholder = "Ask or instruct… (Ctrl+Enter to send)";
    input.dataset.preset = "agent";
    input.disabled = ai.busy;

    const presets = h("div", "ai-presets");
    for (const [label, preset, hint] of PRESETS) {
      const button = h("button", "text-button", label);
      button.type = "button";
      button.dataset.preset = preset;
      button.title = hint;
      button.disabled = ai.busy;
      button.onclick = () => {
        if (preset === "review" || preset === "fix") run(preset, "");
        else {
          input.dataset.preset = preset;
          input.placeholder = hint;
          input.focus();
        }
      };
      presets.append(button);
    }
    chatBox.append(presets);

    const log = h("div", "ai-transcript");
    log.id = "ai-transcript";
    log.setAttribute("aria-live", "polite");
    if (!ai.transcript.length)
      log.append(
        h(
          "p",
          "ai-note",
          `Ask about ${activePath() || "this workspace"}, draft a document, or review and fix. The assistant follows the brief and the handbook, and proposes changes you review before they reach your buffers.`,
        ),
      );
    for (const item of ai.transcript) log.append(transcriptItem(item));
    if (ai.proposals.length) log.append(proposalCard());
    chatBox.append(log);

    input.onkeydown = (event) => {
      if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
        event.preventDefault();
        form.requestSubmit();
      }
    };
    const send = h("button", "button primary", ai.busy ? "Working…" : "Send");
    send.type = "submit";
    send.id = "ai-send";
    send.disabled = ai.busy;
    form.append(input);
    const row = h("div", "ai-compose-row");
    if (ai.busy) {
      const stop = h("button", "button", "Stop");
      stop.type = "button";
      stop.onclick = stopJob;
      row.append(stop);
    }
    row.append(send);
    form.append(row);
    form.onsubmit = (event) => {
      event.preventDefault();
      const text = input.value.trim();
      if (text) run(input.dataset.preset || "agent", text);
    };
    chatBox.append(form);
    log.scrollTop = log.scrollHeight;
  }

  function transcriptItem(item) {
    if (item.role === "step") {
      const row = h("div", "ai-step" + (item.error ? " error" : ""));
      row.append(host.icon(item.error ? "alert" : "check"), h("span", null, item.text));
      return row;
    }
    const node = h("div", "ai-message " + item.role);
    const role = { user: "You", error: "Error" }[item.role] || "Assistant";
    node.append(h("span", "ai-role", role));
    const body = h("div", "ai-body");
    if (item.role === "assistant" && window.marked) body.append(safeMarkdown(item.text || ""));
    else body.textContent = item.text;
    node.append(body);
    return node;
  }

  const ALLOWED = new Set(
    "P UL OL LI STRONG EM B I CODE PRE BLOCKQUOTE H1 H2 H3 H4 H5 H6 TABLE THEAD TBODY TR TH TD A BR HR DEL INS".split(
      " ",
    ),
  );

  /** Model output is untrusted: render Markdown, keep an allowlist of tags, no attributes but safe links. */
  function safeMarkdown(text) {
    const template = document.createElement("template");
    template.innerHTML = window.marked.parse(text, { async: false });
    const walk = (parent) => {
      for (const node of [...parent.childNodes]) {
        if (node.nodeType === Node.COMMENT_NODE) node.remove();
        else if (node.nodeType === Node.ELEMENT_NODE) {
          if (!ALLOWED.has(node.tagName)) {
            node.replaceWith(document.createTextNode(node.textContent));
            continue;
          }
          const href = node.tagName === "A" ? node.getAttribute("href") : null;
          for (const attr of [...node.attributes]) node.removeAttribute(attr.name);
          if (href && /^https?:\/\//i.test(href)) {
            node.setAttribute("href", href);
            node.setAttribute("target", "_blank");
            node.setAttribute("rel", "noopener noreferrer");
          }
          walk(node);
        }
      }
    };
    walk(template.content);
    return template.content;
  }

  function stepText(event) {
    const path = event.path ? ` ${event.path}` : "";
    const names = {
      read_file: "Read",
      list_files: "Listed",
      write_file: "Drafted",
      edit_file: "Edited",
      lint: "Linted",
      build: "Built",
      config: "Read settings for",
      brief: "Read the brief for",
      fields: "Read merge fields for",
      handbook: "Read handbook",
    };
    if (event.type === "tool_error") return `${event.summary} — ${event.result}`;
    if (event.name === "lint") return `Linted${path} — ${String(event.result).split("\n")[0]}`;
    if (event.name === "handbook")
      return event.summary.replace(/^handbook\(section=/, "Read handbook § ").replace(/\)$/, "");
    return (names[event.name] || event.name) + path;
  }

  async function run(preset, task) {
    if (ai.busy) return;
    if (!enabled()) return host.toast("The AI assistant is off.", true);
    if (preset === "review" && !/\.md$/.test(activePath()))
      return host.toast("Open a Markdown document to review.", true);
    panel.show();
    ai.busy = true;
    ai.proposals = [];
    const label = task || { review: "Review this document", fix: "Fix lint issues" }[preset] || "";
    ai.transcript.push({ role: "user", text: label });
    renderChat();
    try {
      let job = await post("jobs", {
        task,
        preset,
        path: activePath(),
        scope: ai.scope,
        buffers: host.buffers(),
        conversation: ai.conversation,
        lint_issues: preset === "fix" ? host.lintIssues() : [],
      });
      ai.job = job.id;
      let next = 0;
      while (job.state === "queued" || job.state === "running") {
        await sleep(400);
        job = await host.fetch(`jobs/${job.id}?after=${next}`);
        next = job.next;
        for (const event of job.events)
          if (event.type === "tool" || event.type === "tool_error")
            ai.transcript.push({ role: "step", text: stepText(event), error: event.type === "tool_error" });
          else if (event.type === "text") ai.transcript.push({ role: "step", text: event.text });
        if (job.events.length) renderChat();
      }
      ai.conversation = job.conversation || ai.conversation;
      if (job.state === "done") {
        ai.transcript.push({ role: "assistant", text: job.answer || "(done)" });
        ai.proposals = job.proposals;
      } else if (job.state === "cancelled") ai.transcript.push({ role: "step", text: "Stopped." });
      else ai.transcript.push({ role: "error", text: job.error || "The request failed." });
    } catch (error) {
      ai.transcript.push({ role: "error", text: error.message });
    } finally {
      ai.busy = false;
      ai.job = null;
      renderChat();
      if (ai.proposals.length) reviewProposals();
    }
  }

  async function stopJob() {
    if (ai.job) await host.fetch(`jobs/${ai.job}`, { method: "DELETE" }).catch(() => {});
  }

  function proposalCard() {
    const card = h("div", "ai-proposals");
    card.append(h("strong", null, `${plural(ai.proposals.length, "proposed change")}`));
    const list = h("ul");
    for (const p of ai.proposals)
      list.append(h("li", null, `${p.status === "added" ? "New" : "Changed"}: ${p.path}`));
    card.append(list);
    const button = h("button", "button primary", "Review changes");
    button.type = "button";
    button.onclick = reviewProposals;
    card.append(button);
    return card;
  }

  // ── review: Monaco diff, accept into buffers ─────────────────────────────

  async function applyProposal(p) {
    const now = await host.readFile(p.path);
    if (p.status === "added") {
      if (now !== null) throw new Error(`${p.path} already exists; ask again so the assistant sees it.`);
      if (!p.creatable) throw new Error(`${p.path}: the editor can create .md, .yml and .css files only.`);
      await host.createFile(p.path, p.content);
      return;
    }
    if (now !== p.base)
      throw new Error(`${p.path} changed after the request. Ask again so the suggestion uses your latest text.`);
    await host.replaceSource(p.path, p.content); // one undoable edit; the buffer stays unsaved
  }

  /** Dispose a diff editor and its models once its diff is computed: disposing it while
   * Monaco's worker is still diffing rejects a promise ("no diff result available"). */
  function disposeDiff(diff, models) {
    const list = [...models];
    let done = false;
    const finish = () => {
      if (done) return;
      done = true;
      diff?.dispose();
      list.forEach((m) => m.dispose());
    };
    if (!diff || diff.getLineChanges() !== null) return finish();
    const sub = diff.onDidUpdateDiff(() => {
      sub.dispose();
      finish();
    });
    setTimeout(() => {
      sub.dispose();
      finish();
    }, 10000);
  }

  const diffTheme = () => (document.documentElement.dataset.theme === "dark" ? "vs-dark" : "mddoc-light");
  const language = (path) =>
    /\.ya?ml$/.test(path) ? "mddoc-yaml" : /\.css$/.test(path) ? "css" : "mddoc-markdown";

  function reviewProposals() {
    if (!ai.proposals.length) return;
    const pending = [...ai.proposals];
    let index = 0;
    let diff = null;
    const models = [];
    const body = h("div", "ai-review");
    const files = h("div", "ai-review-files");
    const pane = h("div", "ai-diff");
    body.append(
      h("p", "ai-note", "Left: your current text. Right: the suggestion. Accepting edits the buffer; save when you are happy."),
      files,
      pane,
    );

    async function show() {
      files.replaceChildren();
      pending.forEach((p, i) => {
        const tab = h("button", "ai-file-tab" + (i === index ? " active" : ""), (p.status === "added" ? "+ " : "") + p.path);
        tab.type = "button";
        tab.onclick = () => {
          index = i;
          show();
        };
        files.append(tab);
      });
      const p = pending[index];
      if (!p) return;
      const original = p.status === "added" ? "" : ((await host.readFile(p.path)) ?? p.base);
      if (window.monaco) {
        const previous = models.splice(0);
        models.push(
          monaco.editor.createModel(original, language(p.path)),
          monaco.editor.createModel(p.content, language(p.path)),
        );
        diff ??= monaco.editor.createDiffEditor(pane, {
          readOnly: true,
          originalEditable: false,
          automaticLayout: true,
          renderSideBySide: pane.clientWidth > 700,
          wordWrap: "on",
          diffWordWrap: "on",
          minimap: { enabled: false },
          theme: diffTheme(),
        });
        diff.setModel({ original: models[0], modified: models[1] });
        previous.forEach((m) => m.dispose()); // no longer shown
      } else pane.replaceChildren(h("pre", null, p.content));
    }

    function settle() {
      index = Math.min(index, pending.length - 1);
      renderChat();
      if (!pending.length) node.close();
      else show();
    }

    async function accept(which) {
      const errors = [];
      for (const p of which) {
        try {
          await applyProposal(p);
          pending.splice(pending.indexOf(p), 1);
          ai.proposals = ai.proposals.filter((q) => q !== p);
        } catch (error) {
          errors.push(error.message);
        }
      }
      if (errors.length) host.toast(errors.join(" "), true);
      else
        host.toast(
          which.length === 1
            ? `Applied to ${which[0].path} — not saved yet.`
            : `Applied ${which.length} changes — not saved yet.`,
        );
      settle();
    }

    const node = host.dialog(
      "Review AI changes",
      body,
      [
        { label: "Close", run: (d) => d.close() },
        {
          label: "Reject",
          run: () => {
            const p = pending[index];
            pending.splice(index, 1);
            ai.proposals = ai.proposals.filter((q) => q !== p);
            settle();
          },
        },
        { label: "Accept this file", run: () => accept([pending[index]]) },
        { label: "Accept all", primary: true, run: () => accept([...pending]) },
      ],
      true,
    );
    node.addEventListener("close", () => disposeDiff(diff, models), { once: true });
    show();
  }

  // ── inline actions on a selection ────────────────────────────────────────

  async function inline(action) {
    if (!enabled()) return host.toast("The AI assistant is off.", true);
    const editor = host.editor();
    const model = editor?.getModel();
    const selection = editor?.getSelection();
    if (!model || !selection || selection.isEmpty()) return host.toast("Select some text first.", true);
    const text = model.getValueInRange(selection);
    let instruction = "";
    if (action === "rewrite" || action === "custom") {
      instruction = await ask(
        action === "rewrite" ? "Rewrite the selection" : "Ask AI about the selection",
        action === "rewrite" ? "e.g. friendlier tone, for a non-technical reader" : "e.g. turn this into a table",
      );
      if (!instruction) return;
    }
    const versionId = model.getAlternativeVersionId();
    host.toast("Asking the assistant…");
    let result;
    try {
      result = await post("inline", { action, text, instruction, path: activePath() });
    } catch (error) {
      return host.toast(error.message, true);
    }
    if (result.answer !== undefined) {
      const body = h("div", "ai-body");
      body.append(safeMarkdown(result.answer));
      host.dialog("Explanation", body, [{ label: "Close", primary: true, run: (d) => d.close() }]);
      return;
    }
    previewReplacement(text, result.replacement, () => {
      if (editor.getModel() !== model || model.getAlternativeVersionId() !== versionId)
        throw new Error("The text changed while the assistant was working. Select it and try again.");
      editor.pushUndoStop();
      editor.executeEdits("md-doc-ai", [{ range: selection, text: result.replacement, forceMoveMarkers: true }]);
      editor.pushUndoStop();
      editor.focus();
    });
  }

  function previewReplacement(before, after, apply) {
    const pane = h("div", "ai-diff small");
    const body = h("div", "ai-review");
    body.append(pane);
    let diff = null;
    let models = [];
    const node = host.dialog(
      "AI suggestion",
      body,
      [
        { label: "Discard", run: (d) => d.close() },
        {
          label: "Apply",
          primary: true,
          run: (d) => {
            apply();
            d.close();
          },
        },
      ],
      true,
    );
    if (window.monaco) {
      models = [
        monaco.editor.createModel(before, "mddoc-markdown"),
        monaco.editor.createModel(after, "mddoc-markdown"),
      ];
      diff = monaco.editor.createDiffEditor(pane, {
        readOnly: true,
        automaticLayout: true,
        renderSideBySide: false,
        wordWrap: "on",
        diffWordWrap: "on",
        minimap: { enabled: false },
        theme: diffTheme(),
      });
      diff.setModel({ original: models[0], modified: models[1] });
    } else pane.append(h("pre", null, after));
    node.addEventListener("close", () => disposeDiff(diff, models), { once: true });
  }

  function ask(title, placeholder) {
    return new Promise((resolve) => {
      const input = h("input", "input");
      input.placeholder = placeholder;
      let done = false;
      const finish = (d) => {
        done = true;
        resolve(input.value.trim());
        d.close();
      };
      const node = host.dialog(title, input, [
        { label: "Cancel", run: (d) => d.close() },
        { label: "Ask", primary: true, run: finish },
      ]);
      input.onkeydown = (event) => {
        if (event.key === "Enter") {
          event.preventDefault();
          finish(node);
        }
      };
      node.addEventListener("close", () => done || resolve(""), { once: true });
    });
  }

  host.on("editor", (editor) => {
    ai.contextKey = editor.createContextKey("mdDocAiOn", enabled());
    INLINE.forEach(([action, label], order) =>
      editor.addAction({
        id: "md-doc.ai." + action,
        label: "AI: " + label,
        contextMenuGroupId: "9_md-doc-ai",
        contextMenuOrder: order + 1,
        precondition: "editorHasSelection && mdDocAiOn",
        run: () => inline(action),
      }),
    );
  });

  // ── commands and events ──────────────────────────────────────────────────

  host.registerCommand({ title: "AI: Review this document", run: () => run("review", "") });
  host.registerCommand({ title: "AI: Fix lint issues", run: () => run("fix", "") });
  host.registerCommand({ title: "AI: Generate AI content", run: () => generate(false) });
  host.registerCommand({ title: "AI: Regenerate AI content", run: () => generate(true) });
  for (const [action, label] of INLINE)
    host.registerCommand({ title: "AI: " + label, run: () => inline(action) });

  let timer = null;
  const refresh = () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      loadBrief();
      loadParts();
      if (!ai.busy) renderChat();
    }, 150);
  };
  host.on("file", refresh);
  host.on("preview", refresh);

  window.mdDocAssistant = { run, inline, generate, show: panel.show };
  await loadStatus();
  refresh();
});
