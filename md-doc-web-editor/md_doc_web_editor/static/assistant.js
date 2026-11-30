/* AI assistant for the document studio.
 *
 * Safety model: the server runs every AI request in a snapshot of the project (disk plus
 * unsaved buffers). Changed files come back as proposals; accepting one applies it to the
 * editor buffer as a single undoable edit. Nothing is written to disk until the author saves.
 */
(() => {
  "use strict";
  let host = null;
  const ai = {
    status: null,
    conversation: "",
    transcript: [],
    job: null,
    busy: false,
    proposals: [],
    scope: "folder",
    directives: null,
    directivesFor: "",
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

  const enabled = () => !!ai.status?.enabled;
  const h = (...args) => host.el(...args);
  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

  // ── status ───────────────────────────────────────────────────────────────

  async function loadStatus() {
    try {
      ai.status = await host.api("/api/ai/status");
    } catch (error) {
      ai.status = { enabled: false, error: error.message };
    }
    document.body.dataset.ai = enabled() ? "on" : "off";
    privacyNote();
    if (host.state.nav === "assistant" && !enabled()) host.nav("files");
    renderPanel();
  }

  /** The sidebar promises files stay local; say plainly where AI requests go when it is on. */
  function privacyNote() {
    const note = host.$("privacy-note");
    if (!note) return;
    if (!ai.original) ai.original = note.innerHTML;
    if (!enabled()) {
      note.innerHTML = ai.original;
      return;
    }
    let where = ai.status.provider === "claude-code" ? "Claude Code" : ai.status.provider === "codex" ? "Codex" : "";
    if (ai.status.endpoint) {
      try {
        const url = new URL(ai.status.endpoint);
        where = ["localhost", "127.0.0.1", "::1"].includes(url.hostname) ? "" : url.hostname;
      } catch {
        where = ai.status.endpoint;
      }
    }
    note.replaceChildren(
      document.createTextNode("Files stay on your machine."),
      h("br"),
      h("strong", null, where ? `AI requests go to ${where}.` : "AI runs locally."),
    );
  }

  function statusLines() {
    const s = ai.status || {};
    const rows = [];
    if (s.error) rows.push(["Problem", s.error]);
    rows.push(["State", s.enabled ? "On" : "Off"]);
    if (s.provider) rows.push(["Provider", s.provider]);
    if (s.model) rows.push(["Model", s.model]);
    if (s.endpoint) rows.push(["Endpoint", s.endpoint]);
    if (s.keyVariable)
      rows.push(["API key", `$${s.keyVariable} ${s.keySet ? "is set" : "is not set"}`]);
    if (s.binary)
      rows.push(["Command", `${s.binary} ${s.binaryFound ? "found" : "not found on PATH"}`]);
    rows.push(["Settings file", s.userConfig || "~/.config/md-doc/llm.yml"]);
    return rows;
  }

  /** Read-only AI section for Studio settings. */
  function settingsSection() {
    const box = h("div", "ai-settings");
    box.append(h("p", null, null));
    box.lastChild.append(h("strong", null, "AI assistant"));
    const table = h("dl", "ai-status");
    for (const [label, value] of statusLines()) table.append(h("dt", null, label), h("dd", null, value));
    box.append(table);
    const note = h(
      "p",
      "ai-note",
      enabled()
        ? "Connection settings are read from the settings file (never from the browser). AI suggestions are applied to unsaved buffers; nothing is written until you save."
        : "To turn the assistant on, add `llm: true` and a provider to the settings file, then reopen the studio. See the handbook's LLM integration section.",
    );
    box.append(note);
    if (!enabled()) {
      const example = h("pre", "ai-example", "llm: true\nllm_provider: openai      # or anthropic, claude-code, codex\nllm_model: gpt-5\n");
      box.append(example);
    }
    const row = h("div", "ai-actions");
    const test = h("button", "button", "Test connection");
    test.type = "button";
    test.disabled = !enabled();
    const result = h("span", "ai-test-result");
    test.onclick = async () => {
      test.disabled = true;
      result.textContent = "Testing…";
      try {
        const data = await host.api("/api/ai/ping", { method: "POST" });
        result.textContent = `✓ “${data.reply}” in ${data.seconds.toFixed(1)}s`;
      } catch (error) {
        result.textContent = error.message;
      } finally {
        test.disabled = false;
      }
    };
    const reload = h("button", "button", "Reload settings");
    reload.type = "button";
    reload.onclick = async () => {
      await loadStatus();
      const fresh = settingsSection();
      box.replaceWith(fresh);
    };
    row.append(test, reload, result);
    box.append(row);
    return box;
  }

  // ── assistant panel ──────────────────────────────────────────────────────

  function activePath() {
    const path = host.state.active || "";
    return path.startsWith("project:") ? "" : path;
  }

  function renderPanel() {
    const panel = host.$("assistant-panel");
    if (!panel) return;
    panel.replaceChildren();
    if (!enabled()) {
      panel.append(h("p", "ai-note", "The AI assistant is off. Open Studio settings to see how to enable it."));
      return;
    }
    const head = h("div", "ai-head");
    head.append(h("span", "ai-model", ai.status.model ? `${ai.status.provider} · ${ai.status.model}` : ai.status.provider));
    const scope = h("select", "input ai-scope");
    scope.setAttribute("aria-label", "Files the assistant may change");
    for (const [value, label] of [["folder", "This folder"], ["workspace", "Whole workspace"]]) {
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
      renderPanel();
    };
    head.append(scope, fresh);
    panel.append(head);

    const presets = h("div", "ai-presets");
    for (const [label, preset, hint] of PRESETS) {
      const button = h("button", "text-button", label);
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
    panel.append(presets);

    const log = h("div", "ai-transcript");
    log.setAttribute("aria-live", "polite");
    if (!ai.transcript.length)
      log.append(
        h(
          "p",
          "ai-note",
          `Ask about ${activePath() || "this workspace"}, draft a document, or review and fix. The assistant reads the folder brief and the handbook, and proposes changes you review before they reach your buffers.`,
        ),
      );
    for (const item of ai.transcript) log.append(transcriptItem(item));
    if (ai.proposals.length) log.append(proposalCard());
    panel.append(log);

    const form = h("form", "ai-compose");
    const input = h("textarea", "input");
    input.rows = 3;
    input.placeholder = "Ask or instruct… (Ctrl+Enter to send)";
    input.dataset.preset = "agent";
    input.disabled = ai.busy;
    input.onkeydown = (event) => {
      if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
        event.preventDefault();
        form.requestSubmit();
      }
    };
    const send = h("button", "button primary", ai.busy ? "Working…" : "Send");
    send.type = "submit";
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
      if (!text) return;
      run(input.dataset.preset || "agent", text);
    };
    panel.append(form);
    log.scrollTop = log.scrollHeight;
  }

  function transcriptItem(item) {
    if (item.role === "step") {
      const row = h("div", "ai-step" + (item.error ? " error" : ""));
      row.append(host.icon(item.error ? "alert" : "check"), h("span", null, item.text));
      return row;
    }
    const node = h("div", "ai-message " + item.role);
    node.append(h("span", "ai-role", item.role === "user" ? "You" : item.role === "error" ? "Error" : "Assistant"));
    const body = h("div", "ai-body");
    if (item.role === "assistant" && window.marked) {
      body.append(safeMarkdown(item.text || ""));
    } else body.textContent = item.text;
    node.append(body);
    return node;
  }

  const ALLOWED = new Set("P UL OL LI STRONG EM B I CODE PRE BLOCKQUOTE H1 H2 H3 H4 H5 H6 TABLE THEAD TBODY TR TH TD A BR HR DEL INS".split(" "));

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
    if (event.name === "lint") return `Linted${path} — ${event.result.split("\n")[0]}`;
    if (event.name === "handbook") return event.summary.replace(/^handbook\(section=/, "Read handbook § ").replace(/\)$/, "");
    return (names[event.name] || event.name) + path;
  }

  async function run(preset, task) {
    if (ai.busy) return;
    if (preset === "review" && !/\.md$/.test(activePath())) {
      host.toast("Open a Markdown document to review.", true);
      return;
    }
    ai.busy = true;
    ai.proposals = [];
    const label = task || { review: "Review this document", fix: "Fix lint issues" }[preset] || "";
    ai.transcript.push({ role: "user", text: label });
    renderPanel();
    try {
      const body = {
        task,
        preset,
        path: activePath(),
        scope: ai.scope,
        buffers: host.buffers(),
        conversation: ai.conversation,
        lint_issues: preset === "fix" ? host.state.lintIssues || [] : [],
      };
      let job = await host.api("/api/ai/jobs", { method: "POST", body: JSON.stringify(body) });
      ai.job = job.id;
      let next = 0;
      while (job.state === "queued" || job.state === "running") {
        await sleep(400);
        job = await host.api(`/api/ai/jobs/${job.id}?after=${next}`);
        next = job.next;
        for (const event of job.events)
          if (event.type === "tool" || event.type === "tool_error")
            ai.transcript.push({ role: "step", text: stepText(event), error: event.type === "tool_error" });
          else if (event.type === "text")
            ai.transcript.push({ role: "step", text: event.text });
        if (job.events.length) renderPanel();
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
      renderPanel();
      if (ai.proposals.length) reviewProposals();
    }
  }

  async function stopJob() {
    if (ai.job) await host.api(`/api/ai/jobs/${ai.job}`, { method: "DELETE" }).catch(() => {});
  }

  function proposalCard() {
    const card = h("div", "ai-proposals");
    card.append(h("strong", null, `${ai.proposals.length} proposed change${ai.proposals.length === 1 ? "" : "s"}`));
    const list = h("ul");
    for (const p of ai.proposals) list.append(h("li", null, `${p.status === "added" ? "New" : "Changed"}: ${p.path}`));
    card.append(list);
    const button = h("button", "button primary", "Review changes");
    button.onclick = reviewProposals;
    card.append(button);
    return card;
  }

  // ── review: Monaco diff, accept into buffers ─────────────────────────────

  async function currentContent(path) {
    const open = host.state.buffers.get(path);
    if (open) return open.content;
    try {
      return (await host.api("/api/file?path=" + encodeURIComponent(path))).content;
    } catch {
      return null;
    }
  }

  async function applyProposal(p) {
    const now = await currentContent(p.path);
    if (p.status === "added") {
      if (now !== null) throw new Error(`${p.path} already exists; ask again so the assistant sees it.`);
      if (!p.creatable) throw new Error(`${p.path}: the studio can create .md, .yml and .css files only.`);
      await host.api("/api/files/action", {
        method: "POST",
        body: JSON.stringify({ action: "new", path: p.path, content: p.content }),
      });
      await host.loadTree();
      await host.openFile(p.path);
      return;
    }
    if (now !== p.base)
      throw new Error(`${p.path} changed after the request. Ask again so the suggestion uses your latest text.`);
    await host.openFile(p.path);
    host.sourceValue(p.content); // one undoable edit; the buffer stays unsaved
  }

  function reviewProposals() {
    if (!ai.proposals.length) return;
    const pending = [...ai.proposals];
    let index = 0;
    let diff = null;
    const models = [];
    const body = h("div", "ai-review");
    const files = h("div", "ai-review-files");
    const pane = h("div", "ai-diff");
    const caption = h("p", "ai-note", "Left: your current text. Right: the suggestion. Accepting edits the buffer; save when you are happy.");
    body.append(caption, files, pane);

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
      const original = p.status === "added" ? "" : (await currentContent(p.path)) ?? p.base;
      models.forEach((m) => m.dispose());
      models.length = 0;
      if (window.monaco) {
        const lang = /\.ya?ml$/.test(p.path) ? "mddoc-yaml" : /\.css$/.test(p.path) ? "css" : "mddoc-markdown";
        models.push(monaco.editor.createModel(original, lang), monaco.editor.createModel(p.content, lang));
        if (!diff) {
          diff = monaco.editor.createDiffEditor(pane, {
            readOnly: true,
            originalEditable: false,
            automaticLayout: true,
            renderSideBySide: pane.clientWidth > 700,
            wordWrap: "on",
            diffWordWrap: "on",
            minimap: { enabled: false },
            theme: document.documentElement.dataset.theme === "dark" ? "vs-dark" : "mddoc-light",
          });
        }
        diff.setModel({ original: models[0], modified: models[1] });
      } else {
        pane.replaceChildren(h("pre", null, p.content));
      }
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
      else host.toast(which.length === 1 ? `Applied to ${which[0].path} — not saved yet.` : `Applied ${which.length} changes — not saved yet.`);
      index = Math.min(index, pending.length - 1);
      renderPanel();
      if (!pending.length) node.close();
      else show();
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
            renderPanel();
            if (!pending.length) node.close();
            else {
              index = Math.min(index, pending.length - 1);
              show();
            }
          },
        },
        { label: "Accept this file", run: () => accept([pending[index]]) },
        { label: "Accept all", primary: true, run: () => accept([...pending]) },
      ],
      true,
    );
    node.addEventListener(
      "close",
      () => {
        diff?.dispose();
        models.forEach((m) => m.dispose());
      },
      { once: true },
    );
    show();
  }

  // ── inline actions on a selection ────────────────────────────────────────

  async function inline(action) {
    if (!enabled()) return host.toast("The AI assistant is off (see Studio settings).", true);
    const editor = host.state.editor;
    const model = editor?.getModel();
    const selection = editor?.getSelection();
    if (!model || !selection || selection.isEmpty()) return host.toast("Select some text first.", true);
    const text = model.getValueInRange(selection);
    let instruction = "";
    if (action === "rewrite" || action === "custom") {
      instruction = await ask(action === "rewrite" ? "Rewrite the selection" : "Ask AI about the selection", action === "rewrite" ? "e.g. friendlier tone, for a non-technical reader" : "e.g. turn this into a table");
      if (!instruction) return;
    }
    const versionId = model.getAlternativeVersionId();
    host.toast("Asking the assistant…");
    let result;
    try {
      result = await host.api("/api/ai/inline", {
        method: "POST",
        body: JSON.stringify({ action, text, instruction, path: activePath() }),
      });
    } catch (error) {
      return host.toast(error.message, true);
    }
    if (result.answer !== undefined) {
      const body = h("div", "ai-body");
      body.append(transcriptItem({ role: "assistant", text: result.answer }).lastChild);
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
      models = [monaco.editor.createModel(before, "mddoc-markdown"), monaco.editor.createModel(after, "mddoc-markdown")];
      diff = monaco.editor.createDiffEditor(pane, {
        readOnly: true,
        automaticLayout: true,
        renderSideBySide: false,
        wordWrap: "on",
        diffWordWrap: "on",
        minimap: { enabled: false },
        theme: document.documentElement.dataset.theme === "dark" ? "vs-dark" : "mddoc-light",
      });
      diff.setModel({ original: models[0], modified: models[1] });
    } else pane.append(h("pre", null, after));
    node.addEventListener("close", () => {
      diff?.dispose();
      models.forEach((m) => m.dispose());
    }, { once: true });
  }

  function ask(title, placeholder) {
    return new Promise((resolve) => {
      const input = h("input", "input");
      input.placeholder = placeholder;
      let done = false;
      const node = host.dialog(title, input, [
        { label: "Cancel", run: (d) => d.close() },
        {
          label: "Ask",
          primary: true,
          run: (d) => {
            done = true;
            resolve(input.value.trim());
            d.close();
          },
        },
      ]);
      input.onkeydown = (event) => {
        if (event.key === "Enter") {
          event.preventDefault();
          done = true;
          resolve(input.value.trim());
          node.close();
        }
      };
      node.addEventListener("close", () => done || resolve(""), { once: true });
    });
  }

  function bindEditor(editor) {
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
    ai.contextKey = editor.createContextKey("mdDocAiOn", enabled());
  }

  // ── brief (inspector tab; works with AI off) ─────────────────────────────

  async function renderBrief(container) {
    const section = h("div", "inspector-section");
    section.append(h("h3", null, "FOLDER BRIEF"));
    section.append(h("p", "inspector-note", "What this folder is for: audience, tone, house rules. Briefs add up from the project root down; people read them and the AI assistant follows them."));
    container.append(section);
    let data;
    try {
      data = await host.api("/api/brief?path=" + encodeURIComponent(activePath()));
    } catch (error) {
      section.append(h("p", "diagnostic-error", error.message));
      return;
    }
    if (!data.layers.length) section.append(h("p", "inspector-note", "No brief applies here yet."));
    for (const layer of data.layers) {
      const open = host.state.buffers.get(layer.path);
      const text = open ? open.content.replace(/^---\n[\s\S]*?\n---\n?/, "").trim() : layer.text;
      const card = h("div", "brief-layer");
      const head = h("div", "property-row");
      head.append(h("strong", null, layer.folder === "." ? "Project root" : layer.folder + "/"));
      if (!layer.inherit) head.append(h("span", "brief-tag", "inherit: false"));
      if (open && host.dirty(open)) head.append(h("span", "brief-tag", "unsaved"));
      const edit = h("button", "text-button", "Open");
      edit.onclick = () => host.openFile(layer.path);
      head.append(h("span", "toolbar-space"), edit);
      card.append(head, h("p", "brief-text", text || "(empty)"));
      section.append(card);
    }
    if (data.create) {
      const create = h("button", "button", "Create a brief for this folder");
      create.onclick = async () => {
        await host.api("/api/files/action", {
          method: "POST",
          body: JSON.stringify({
            action: "new",
            path: data.create,
            content: "Who reads documents in this folder, the tone to use, house rules and terms to use or avoid.\n",
          }),
        });
        await host.loadTree();
        await host.openFile(data.create);
      };
      section.append(create);
    }
  }

  // ── <!-- ai: … --> directives: badge + Generate ──────────────────────────

  const DIRECTIVE = /<!--\s*\/?ai[\s:]|\bai\(/;

  async function afterPreview() {
    const badge = host.$("ai-badge");
    if (!badge) return;
    const path = host.state.pinned;
    const buffer = path ? host.state.buffers.get(path) : null;
    if (!buffer || !/\.md$/.test(path) || path.startsWith("project:") || !DIRECTIVE.test(buffer.content)) {
      badge.hidden = true;
      return;
    }
    try {
      ai.directives = await host.api("/api/ai/directives", {
        method: "POST",
        body: JSON.stringify({ path, buffers: host.buffers() }),
      });
      ai.directivesFor = path;
    } catch {
      badge.hidden = true;
      return;
    }
    renderBadge();
  }

  function renderBadge() {
    const badge = host.$("ai-badge");
    const d = ai.directives;
    if (!d || !d.total) {
      badge.hidden = true;
      return;
    }
    badge.hidden = false;
    badge.replaceChildren();
    if (!d.missing) {
      badge.className = "ai-badge done";
      badge.append(h("span", null, `${d.total} AI part${d.total === 1 ? "" : "s"} cached`));
      if (d.enabled) {
        const again = h("button", "text-button", "Regenerate");
        again.onclick = () => generate(true);
        badge.append(again);
      }
      return;
    }
    badge.className = "ai-badge missing";
    badge.append(h("span", null, `${d.missing} AI part${d.missing === 1 ? "" : "s"} not generated`));
    if (d.enabled) {
      const go = h("button", "text-button", "Generate");
      go.onclick = () => generate(false);
      badge.append(go);
    } else badge.append(h("span", "ai-note", "(AI is off)"));
  }

  async function generate(refresh) {
    const path = host.state.pinned;
    if (!path) return;
    const badge = host.$("ai-badge");
    badge.replaceChildren(h("span", null, refresh ? "Regenerating…" : "Generating…"));
    try {
      let job = await host.api("/api/ai/generate", {
        method: "POST",
        body: JSON.stringify({ path, buffers: host.buffers(), refresh }),
      });
      while (job.state === "queued" || job.state === "running") {
        await sleep(500);
        job = await host.api(`/api/ai/jobs/${job.id}`);
      }
      if (job.state !== "done") throw new Error(job.error || "Generation failed");
      host.toast(job.answer + " Saved to .md-doc/ai-cache.");
      await afterPreview(); // the badge updates even when automatic preview is paused
      host.schedulePreview(0, true);
    } catch (error) {
      host.toast(error.message, true);
      renderBadge();
    }
  }

  // ── entry points used by editor.js ───────────────────────────────────────

  function fixWithAI() {
    host.nav("assistant");
    run("fix", "");
  }

  function commands() {
    if (!enabled()) return [];
    return [
      ["AI assistant", () => host.nav("assistant")],
      ["AI: Review this document", () => (host.nav("assistant"), run("review", ""))],
      ["AI: Fix lint issues", fixWithAI],
      ["AI: Generate AI content", () => generate(false)],
      ["AI: Regenerate AI content", () => generate(true)],
      ...INLINE.map(([action, label]) => ["AI: " + label, () => inline(action)]),
    ];
  }

  window.Assistant = {
    async init(api) {
      host = api;
      await loadStatus();
      ai.contextKey?.set(enabled());
    },
    bindEditor(editor) {
      bindEditor(editor);
      ai.contextKey?.set(enabled());
    },
    enabled,
    renderPanel,
    renderBrief,
    settingsSection,
    afterPreview,
    fixWithAI,
    commands,
    inline,
  };
})();
