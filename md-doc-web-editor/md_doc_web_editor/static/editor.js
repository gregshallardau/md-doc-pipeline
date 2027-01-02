/* Document studio. The Python pipeline owns output; this client owns buffers and interaction. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const icons = {
    folder:
      "M3 7V5a2 2 0 0 1 2-2h4l2 3h8a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z",
    "folder-open":
      "M3 8V5a2 2 0 0 1 2-2h4l2 3h8a2 2 0 0 1 2 2 M3 8h17a1 1 0 0 1 1 1l-3 10H5a2 2 0 0 1-2-2Z",
    markdown:
      "M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9Z M14 3v6h6 M7 17v-5l3 3 3-3v5 M17 12v5 m-2-2 2 2 2-2",
    file: "M5 3h9l5 5v13H5Z M14 3v6h5 M9 13h6 M9 17h5",
    files: "M8 3h10v14H8Z M5 7H3v14h11v-2",
    search: "M10 17a7 7 0 1 0 0-14 7 7 0 0 0 0 14 M15 15l6 6",
    sun: "M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M12 2v2 M12 20v2 M2 12h2 M20 12h2 M5 5l1 1 M18 18l1 1 M5 19l1-1 M18 6l1-1",
    help: "M9 8a3 3 0 0 1 6 0c0 2-3 2-3 5 M12 17h.01 M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20",
    download: "M12 3v12 M7 10l5 5 5-5 M4 17v4h16v-4",
    upload: "M12 17V5 M7 10l5-5 5 5 M4 17v4h16v-4",
    "chevron-down": "m7 9 5 5 5-5",
    "chevron-right": "m9 6 6 6-6 6",
    "chevron-left": "m15 6-6 6 6 6",
    layers: "M12 3 3 8l9 5 9-5Z M3 12l9 5 9-5 M3 16l9 5 9-5",
    list: "M9 6h12 M9 12h12 M9 18h12 M3 6h.01 M3 12h.01 M3 18h.01",
    git: "M6 3v12a4 4 0 0 0 4 4h6 M18 5v9 M6 7a2 2 0 1 0 0-4 2 2 0 0 0 0 4 M18 7a2 2 0 1 0 0-4 2 2 0 0 0 0 4 M18 21a2 2 0 1 0 0-4 2 2 0 0 0 0 4",
    external: "M14 3h7v7 M21 3l-9 9 M10 3H3v18h18v-7",
    maximize: "M8 3H3v5 M16 3h5v5 M3 16v5h5 M21 16v5h-5",
    minimize: "M3 8h5V3 M21 8h-5V3 M3 16h5v5 M21 16h-5v5",
    settings:
      "M9 3h6l1 3 3 1 2 5-2 5-3 1-1 3H9l-1-3-3-1-2-5 2-5 3-1Z M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6",
    "file-plus": "M14 3H5v18h14V8Z M14 3v5h5 M12 12v6 M9 15h6",
    "folder-plus":
      "M3 7V5a2 2 0 0 1 2-2h4l2 3h8a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z M12 10v6 M9 13h6",
    refresh:
      "M20 8a8 8 0 0 0-14-3L3 8 M3 3v5h5 M4 16a8 8 0 0 0 14 3l3-3 M21 21v-5h-5",
    more: "M5 12h.01 M12 12h.01 M19 12h.01",
    shield: "m12 2 8 4v6c0 5-8 10-8 10S4 17 4 12V6Z M8 12l3 3 5-6",
    save: "M4 3h13l4 4v14H3V3Z M7 3v7h9V3 M7 21v-7h10v7",
    heading: "M5 4v16 M19 4v16 M5 12h14",
    link: "m10 14 4-4 M8 16l-1 1a4 4 0 0 1-6-6l4-4a4 4 0 0 1 6 0 M16 8l1-1a4 4 0 0 1 6 6l-4 4a4 4 0 0 1-6 0",
    table: "M3 3h18v18H3Z M3 9h18 M9 3v18 M3 15h18",
    plus: "M12 5v14 M5 12h14",
    columns: "M3 4h18v16H3Z M12 4v16",
    sliders:
      "M5 3v5 M5 12v9 M12 3v10 M12 17v4 M19 3v3 M19 10v11 M2 8h6 M9 17h6 M16 6h6",
    panel: "M3 4h18v16H3Z M9 4v16",
    printer: "M6 9V3h12v6 M6 17H3V9h18v8h-3 M6 14h12v7H6Z M17 12h.01",
    close: "m6 6 12 12 M18 6 6 18",
    check: "m5 12 4 4 10-10",
    alert: "M12 3 2 21h20Z M12 9v5 M12 18h.01",
    code: "m8 7-5 5 5 5 M16 7l5 5-5 5 M14 4l-4 16",
    image: "M3 3h18v18H3Z m3 18 5-6 4 4 3-3 3 5 M8 9h.01",
    moon: "M20 14A9 9 0 0 1 10 4a9 9 0 1 0 10 10",
    undo: "M3 8h11a7 7 0 0 1 0 14 M3 8l5-5 M3 8l5 5",
    trash: "M3 6h18 M9 6V3h6v3 M6 6v15h12V6 M10 10v7 M14 10v7",
    copy: "M8 8h13v13H8Z M16 8V3H3v13h5",
    edit: "m15 3 6 6-12 12H3v-6Z M12 6l6 6",
    clock: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20 M12 6v6l4 2",
    plug: "M9 2v5 M15 2v5 M6 7h12v4a6 6 0 0 1-12 0Z M12 17v5",
  };
  function icon(name) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.classList.add("icon");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    const path = document.createElementNS(svg.namespaceURI, "path");
    path.setAttribute("d", icons[name] || icons.file);
    svg.append(path);
    return svg;
  }
  function hydrate(root = document) {
    root.querySelectorAll("[data-icon]").forEach((el) => {
      if (!el.childElementCount) el.append(icon(el.dataset.icon));
    });
  }
  function el(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  }
  function escape(text) {
    const node = document.createElement("span");
    node.textContent = String(text ?? "");
    return node.innerHTML;
  }
  const state = {
    workspace: null,
    session: null,
    client: crypto.randomUUID(),
    files: [],
    tree: [],
    buffers: new Map(),
    active: null,
    pinned: null,
    editor: null,
    fallback: null,
    view: null,
    previewWindow: null,
    inspection: null,
    inspectTab: "properties",
    revision: 0,
    artifact: null,
    artifactPath: null,
    job: null,
    timer: null,
    auto: true,
    linkedScroll: true,
    previewDelay: 1500,
    inlineTemplate: null,
    nav: "files",
    layout: "split",
    panels: null,
    mode: "source",
    appearance: "system",
    connected: true,
    error: null,
    log: "",
    lintIssues: [],
    lintRevision: null,
    problemsAccessibilityOnly: false,
    changeSignature: null,
    commands: [],
    commandIndex: 0,
    writeChunks: [],
    loadingFiles: new Map(),
    recoveryDrafts: {},
    openSequence: 0,
  };
  let monacoReady;
  // Separate journals prevent another editor tab from erasing recovery text.
  // Keep the last edited text even after Save, Discard or Use disk version.
  const randomId = () =>
    globalThis.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(36).slice(2)}`;
  const recoveryJournalName = "recovery:" + randomId();
  const recoveryJournal = {};
  const current = () => state.buffers.get(state.active);
  const dirty = (buffer) => buffer.content !== buffer.saved;
  function key(name) {
    return `md-doc-studio:${state.workspace?.workspace || "pending"}:${name}`;
  }
  // UI state (panel layout, open tabs, preferences) lives in the editor's per-user
  // database via GET/PUT /api/ui-state, so it follows the user, not the browser.
  // This is the only UI-state store: everything that remembers how the studio
  // looks goes through loadUiState/saveUiState. The server scopes values to the
  // served workspace, so keys are bare names ("layout", "previewDelay").
  // loadUiState/saveUiState keep localStorage's synchronous shape: values are
  // preloaded once (preloadUiState) and writes are batched. Unsaved drafts and
  // recovery journals stay in this browser's localStorage.
  const uiState = {
    values: null,
    pending: {},
    pendingSeq: 0,
    sending: false,
    timer: null,
    unloading: false,
  };
  const browserOnly = (name) => name === "drafts" || name.startsWith("recovery:");
  // A change made just before a reload or close must be what the next load shows (#134).
  // The last write goes out as the page unloads, so the next page's read can overtake it,
  // and it can overtake a write still in flight. Every write therefore carries this
  // browser's id and an increasing sequence number (the server ignores a write older than
  // one it already applied), and each value stays in a localStorage journal until the
  // server confirms it. The next load lays unconfirmed values over the server's and sends
  // them again.
  const uiClient = (() => {
    try {
      let id = localStorage.getItem("md-doc-studio:client");
      if (!id) localStorage.setItem("md-doc-studio:client", (id = randomId()));
      return id;
    } catch {
      return randomId();
    }
  })();
  function nextUiSeq() {
    // Above every number this browser used before, in any tab, even if the clock steps back.
    let last = 0;
    try {
      last = Number(localStorage.getItem("md-doc-studio:ui-seq")) || 0;
    } catch {}
    const seq = Math.max(Date.now(), last + 1, uiState.pendingSeq + 1);
    try {
      localStorage.setItem("md-doc-studio:ui-seq", String(seq));
    } catch {}
    return seq;
  }
  function readUiJournal() {
    try {
      return JSON.parse(localStorage.getItem(key("ui-journal"))) || {};
    } catch {
      return {};
    }
  }
  function writeUiJournal(journal) {
    try {
      if (Object.keys(journal).length)
        localStorage.setItem(key("ui-journal"), JSON.stringify(journal));
      else localStorage.removeItem(key("ui-journal"));
    } catch {}
  }
  async function preloadUiState() {
    let seqs;
    try {
      const loaded = await api("/api/ui-state?client=" + encodeURIComponent(uiClient));
      uiState.values = loaded.values || {};
      seqs = loaded.seqs || {};
    } catch {
      uiState.values = null; // the server is unavailable: keep using localStorage
      return;
    }
    const journal = readUiJournal();
    for (const [name, entry] of Object.entries(journal)) {
      if ((seqs[name] ?? -1) >= entry.seq) delete journal[name];
      else uiState.values[name] = uiState.pending[name] = entry.value;
    }
    if (!Object.keys(uiState.pending).length) return writeUiJournal(journal);
    uiState.pendingSeq = nextUiSeq();
    for (const name of Object.keys(uiState.pending)) journal[name].seq = uiState.pendingSeq;
    writeUiJournal(journal);
    flushUiState();
  }
  // Where this browser kept a value before UI state moved to the server. The dockable
  // panels (#91) first stored their layout under "md-doc-studio:ui:layout:<workspace path>".
  function legacyKeys(name) {
    const keys = [key(name)];
    if (name === "layout")
      keys.push(`md-doc-studio:ui:layout:${state.workspace?.workspace || "pending"}`);
    return keys;
  }
  function loadUiState(name, fallback = null) {
    if (uiState.values && name in uiState.values) return uiState.values[name] ?? fallback;
    let value = null;
    for (const legacy of legacyKeys(name)) {
      try {
        value = JSON.parse(localStorage.getItem(legacy));
      } catch {}
      if (value !== null && value !== undefined) break;
    }
    // Preferences saved in this browser before they moved to the server.
    if (uiState.values && value !== null && value !== undefined) saveUiState(name, value);
    return value ?? fallback;
  }
  function saveUiState(name, value) {
    if (!uiState.values) return writeLocal(name, value);
    if (JSON.stringify(uiState.values[name]) === JSON.stringify(value)) return;
    uiState.values[name] = value;
    uiState.pending[name] = value;
    uiState.pendingSeq = nextUiSeq();
    const journal = readUiJournal();
    journal[name] = { value, seq: uiState.pendingSeq };
    writeUiJournal(journal);
    clearTimeout(uiState.timer);
    // A write made while the page unloads goes out at once; a timer would never fire.
    if (uiState.unloading) flushUiState(true);
    else uiState.timer = setTimeout(flushUiState, 400);
  }
  function flushUiState(unloading = false) {
    clearTimeout(uiState.timer);
    uiState.timer = null;
    // One write at a time while the page lives. The unload write cannot wait: the server
    // orders it by its sequence number instead.
    if (uiState.sending && !unloading) {
      uiState.timer = setTimeout(flushUiState, 100);
      return;
    }
    const values = uiState.pending;
    const seq = uiState.pendingSeq;
    uiState.pending = {};
    if (!Object.keys(values).length) return;
    const body = JSON.stringify({ values, client: uiClient, seq });
    uiState.sending = true;
    fetch(workspaceUrl("/api/ui-state"), {
      method: "PUT",
      // keepalive lets a write outlive a reload; browsers cap such bodies at 64 KiB.
      keepalive: body.length < 60000,
      headers: { "Content-Type": "application/json", "X-Editor-Token": state.session || "" },
      body,
    })
      .then(() => {
        // The server answered (even with an error, which a retry would repeat): drop these
        // values from the journal unless they have been changed again since.
        const journal = readUiJournal();
        for (const name of Object.keys(values))
          if (journal[name] && journal[name].seq <= seq) delete journal[name];
        writeUiJournal(journal);
      })
      // Not sent: the journal keeps the values and the next load sends them again.
      .catch(() => {
        // Navigation cancels a large (non-keepalive) write; the journal covers that.
        if (uiState.unloading) return;
        for (const [name, value] of Object.entries(values)) writeLocal(name, value);
      })
      .finally(() => {
        uiState.sending = false;
      });
  }
  addEventListener("pagehide", () => {
    // The panel layout's debounced save joins this last write instead of racing it.
    state.panels?.flush?.();
    uiState.unloading = true;
    flushUiState(true);
  });
  addEventListener("pageshow", () => {
    uiState.unloading = false;
  });
  function readStorage(name, fallback) {
    if (!browserOnly(name)) return loadUiState(name, fallback);
    try {
      return JSON.parse(localStorage.getItem(key(name))) ?? fallback;
    } catch {
      return fallback;
    }
  }
  function store(name, value) {
    if (browserOnly(name)) writeLocal(name, value);
    else saveUiState(name, value);
  }
  function writeLocal(name, value) {
    try {
      localStorage.setItem(key(name), JSON.stringify(value));
    } catch {
      if (!state.storageWarning) {
        state.storageWarning = true;
        toast(
          "Draft recovery storage is unavailable. Save your changes to disk.",
          true,
        );
      }
    }
  }
  const selectedFolder = new URLSearchParams(location.search).get("folder");
  const selectedWorkspace = new URLSearchParams(location.search).get(
    "workspace",
  );
  function workspaceUrl(url) {
    if (!selectedWorkspace) return url;
    if (selectedFolder)
      url +=
        (url.includes("?") ? "&" : "?") +
        "folder=" +
        encodeURIComponent(selectedFolder);
    return (
      url +
      (url.includes("?") ? "&" : "?") +
      "workspace=" +
      encodeURIComponent(selectedWorkspace)
    );
  }
  async function api(url, options = {}) {
    if (url !== "/api/workspaces") url = workspaceUrl(url);
    const response = await fetch(url, {
      cache: "no-store",
      ...options,
      headers: {
        "Content-Type": "application/json",
        "X-Editor-Token": state.session || "",
        ...options.headers,
      },
    });
    let data;
    try {
      data = await response.json();
    } catch {
      data = { detail: `Request failed (${response.status})` };
    }
    if (!response.ok) {
      const error = new Error(
        typeof data.detail === "string"
          ? data.detail
          : data.detail?.message || `Request failed (${response.status})`,
      );
      error.status = response.status;
      error.detail = data.detail;
      throw error;
    }
    if (data.artifact) data.artifact.url = workspaceUrl(data.artifact.url);
    // The quick "visible page" previews are artifacts too and need the workspace.
    for (const page of data.preview_pages ?? []) page.url = workspaceUrl(page.url);
    return data;
  }
  function toast(message, error = false, action = null) {
    const node = el("div", "toast" + (error ? " error" : ""));
    node.append(icon(error ? "alert" : "check"), el("p", null, message));
    if (action) {
      const button = el("button", null, action.label);
      button.onclick = () => {
        action.run();
        node.remove();
      };
      node.append(button);
    }
    const close = el("button", "icon-button small");
    close.setAttribute("aria-label", "Dismiss");
    close.append(icon("close"));
    close.onclick = () => node.remove();
    node.append(close);
    $("toast-stack").append(node);
    setTimeout(() => node.remove(), action ? 18000 : 6000);
  }
  function dialog(title, body, actions = [], wide = false) {
    const node = $("form-dialog");
    if (node.open) node.close();
    node.classList.toggle("wide-dialog", wide);
    $("dialog-title").textContent = title;
    $("dialog-body").replaceChildren();
    if (typeof body === "string") $("dialog-body").innerHTML = body;
    else $("dialog-body").append(body);
    $("dialog-actions").replaceChildren();
    for (const item of actions) {
      const button = el(
        "button",
        "button " +
          (item.primary ? "primary" : "") +
          (item.danger ? " danger" : ""),
        item.label,
      );
      button.type = "button";
      button.onclick = async () => {
        button.disabled = true;
        try {
          await item.run(node);
        } catch (error) {
          toast(error.message, true);
        } finally {
          button.disabled = false;
        }
      };
      $("dialog-actions").append(button);
    }
    hydrate(node);
    node.showModal();
    setTimeout(() => node.querySelector("input,textarea,select")?.focus(), 0);
    return node;
  }
  function confirmDialog(title, message, options) {
    return new Promise((resolve) => {
      let settled = false;
      const node = dialog(
        title,
        `<p>${escape(message)}</p>`,
        options.map((option) => ({
          ...option,
          run: () => {
            settled = true;
            node.close();
            resolve(option.value);
          },
        })),
      );
      node.addEventListener(
        "close",
        () => {
          // A close() from the dialog that opened this one can be delivered late,
          // while this dialog is open. Only a real close counts as cancelling.
          if (!settled && !node.open) resolve(null);
        },
        { once: true },
      );
    });
  }
  function persist() {
    store("session", {
      paths: [...state.buffers.values()]
        .filter((buffer) => !buffer.tabHidden)
        .map((buffer) => buffer.path),
      editedPaths: [...state.buffers.values()]
        .filter((buffer) => buffer.edited)
        .map((buffer) => buffer.path),
      active: state.active,
      pinned: state.pinned,
    });
    const drafts = { ...state.recoveryDrafts };
    for (const [path, buffer] of state.buffers) {
      if (dirty(buffer)) {
        drafts[path] = {
          content: buffer.content,
          saved: buffer.saved,
          revision: buffer.revision,
        };
        recoveryJournal[path] = { ...drafts[path], updatedAt: Date.now() };
      }
    }
    if (Object.keys(recoveryJournal).length) store(recoveryJournalName, recoveryJournal);
    store("drafts", drafts);
    updateSaveState();
  }
  function updateSaveState() {
    const count = [...state.buffers.values()].filter(dirty).length;
    const buffer = current();
    $("md-doc-save-btn").disabled =
      !buffer ||
      (projection()
        ? !projection().segments.some(
            (part) => part.path && dirty(state.buffers.get(part.path)),
          )
        : !dirty(buffer)) ||
      !!buffer.saving;
    $("save-status").textContent = count
      ? `${count} unsaved ${count === 1 ? "file" : "files"}`
      : "All changes saved";
    $("editor-word-count").textContent =
      `${buffer?.content.trim().split(/\s+/).filter(Boolean).length || 0} words`;
    renderTabs();
    syncExpandedProjection();
    updateExpansionStatus();
    document.title =
      (buffer
        ? (dirty(buffer) ? "• " : "") + buffer.path.split("/").pop() + " · "
        : "") + "md-doc studio";
  }
  function language(buffer) {
    if (/\.html$/i.test(buffer.path)) return "html";
    if (/\.txt$/i.test(buffer.path)) return "plaintext";
    return buffer.type === "css"
      ? "css"
      : buffer.type === "meta"
        ? "mddoc-yaml"
        : "mddoc-markdown";
  }
  function sourceValue(value) {
    if (state.editor) {
      closeInlineTemplate();
      const model = current()?.model;
      if (model)
        model.pushEditOperations(
          [],
          [{ range: model.getFullModelRange(), text: value }],
          () => null,
        );
    } else if (state.fallback) {
      state.fallback.value = value;
      changed(value);
    }
  }
  function changed(value, event) {
    if (projection() && event) return changedExpanded(event);
    const buffer = current();
    if (!buffer) return;
    buffer.content = value;
    buffer.edited = true;
    decorateIncludes();
    state.revision++;
    persist();
    renderOutline();
    schedulePreview();
  }
  function sourceEditorOptions(extra = {}) {
    return {
      theme:
        document.documentElement.dataset.theme === "dark"
          ? "vs-dark"
          : "mddoc-light",
      fontSize: 13,
      fontFamily: '"SFMono-Regular",Consolas,"Liberation Mono",monospace',
      lineHeight: 23,
      minimap: { enabled: false },
      wordWrap: "on",
      scrollBeyondLastLine: false,
      padding: { top: 22, bottom: 20 },
      automaticLayout: true,
      renderLineHighlight: "gutter",
      occurrencesHighlight: "off",
      smoothScrolling: true,
      roundedSelection: false,
      overviewRulerBorder: false,
      lineNumbersMinChars: 3,
      scrollbar: {
        verticalScrollbarSize: 7,
        horizontalScrollbarSize: 7,
      },
      ...extra,
    };
  }
  function initMonaco() {
    return new Promise((resolve) => {
      if (typeof window.require !== "function") {
        fallback();
        resolve();
        return;
      }
      window.require.config({
        paths: {
          vs: new URL(
            "/static/vendor/monaco-editor-0.52.2/min/vs",
            location.href,
          ).href,
        },
      });
      let settled = false;
      const done = () => {
        if (!settled) {
          settled = true;
          resolve();
        }
      };
      window.require(
        ["vs/editor/editor.main"],
        () => {
          try {
            window.registerMdDocLanguages?.(monaco);
            state.editor = monaco.editor.create(
              $("md-doc-monaco"),
              sourceEditorOptions({ value: "", language: "mddoc-markdown" }),
            );
            state.editor.onDidChangeModelContent((event) => {
              if (!state.switching) changed(state.editor.getValue(), event);
            });
            state.editor.onDidScrollChange((event) => {
              if (event.scrollTopChanged) scheduleSourceScroll();
            });
            state.editor.onMouseDown((event) => {
              if (event.event.leftButton && event.target.position)
                editIncludeAtLine(event.target.position.lineNumber).catch(
                  (error) => toast(error.message, true),
                );
            });
            // Right-click inside a chart block: Edit chart…
            window.ChartWizard?.bindEditor(state.editor, () =>
              current() ? chartHost() : null,
            );
            state.plugins?.emit("editor", state.editor);
            state.editor.addAction({
              id: "md-doc.edit-include",
              label: "Edit included template inline",
              keybindings: [monaco.KeyMod.Alt | monaco.KeyCode.Enter],
              run: () =>
                editIncludeAtLine(state.editor.getPosition().lineNumber).catch(
                  (error) => toast(error.message, true),
                ),
            });
            state.editor.onDidChangeCursorPosition((event) => {
              $("editor-position").textContent =
                `Ln ${event.position.lineNumber}, Col ${event.position.column}`;
              updateExpansionStatus();
            });
            state.editor.addCommand(
              monaco.KeyMod.CtrlCmd | monaco.KeyCode.KeyS,
              () => save(),
            );
            state.editor.addCommand(
              monaco.KeyMod.CtrlCmd | monaco.KeyCode.KeyB,
              () => insert("bold"),
            );
            state.editor.addCommand(
              monaco.KeyMod.CtrlCmd | monaco.KeyCode.KeyI,
              () => insert("italic"),
            );
            applyAppearance();
            done();
          } catch (error) {
            fallback();
            done();
            toast("Source editor is using the local text fallback.", true);
          }
        },
        () => {
          fallback();
          done();
        },
      );
      setTimeout(() => {
        if (!settled) {
          fallback();
          done();
        }
      }, 12000);
    });
  }
  function fallback() {
    if (state.editor) return;
    const input = el("textarea", "md-doc-local-editor");
    input.setAttribute("aria-label", "Document source");
    input.spellcheck = false;
    input.oninput = () => changed(input.value);
    input.onscroll = () => scheduleSourceScroll();
    $("md-doc-monaco").replaceChildren(input);
    state.fallback = input;
  }
  async function loadTree() {
    const result = await api("/api/tree");
    state.tree = result.tree;
    state.scanWarnings = result.scanWarnings || [];
    $("workspace-path").textContent = result.workspace;
    $("workspace-path").title = result.workspace;
    state.files = [];
    const flatten = (nodes) =>
      nodes.forEach((node) => {
        if (node.type === "dir") flatten(node.children);
        else state.files.push(node);
      });
    flatten(result.tree);
    const total = state.files.filter((file) => file.type === "md").length;
    $("tree-document-count").textContent = total;
    $("tree-document-count").title = `${total} documents`;
    if (readStorage("folders", null) === null) {
      const open = [];
      const expand = (nodes, depth = 0) =>
        nodes.forEach((node) => {
          if (node.type === "dir" && depth < 2) {
            open.push(node.path);
            expand(node.children, depth + 1);
          }
        });
      expand(state.tree);
      store("folders", open);
    }
    renderTree();
  }
  // Templates live in any folder called "templates"; they get their own collapsible area.
  const inTemplates = (path) => /(^|\/)templates(\/|$)/.test(path);
  const countDocs = (nodes) =>
    nodes.reduce((n, node) => n + (node.type === "dir" ? countDocs(node.children) : node.type === "md" ? 1 : 0), 0);
  // The tree restricted to templates (templates = true) or to everything else.
  function pruneTree(nodes, templates) {
    const out = [];
    for (const node of nodes) {
      if (node.type !== "dir") {
        if (inTemplates(node.path) === templates) out.push(node);
        continue;
      }
      const children = pruneTree(node.children, templates);
      const emptyOriginal = !node.children.length && inTemplates(node.path) === templates;
      if (children.length || emptyOriginal)
        out.push({ ...node, children, documentCount: countDocs(children) });
    }
    return out;
  }
  const treeSections = () => readStorage("treeSections", {});
  function setTreeSections(value) {
    store("treeSections", value);
    renderTree();
  }
  function renderTree() {
    // Re-rendering would drop the name being typed; catch up when the edit ends.
    if (state.inlineEdit?.input?.isConnected) return;
    // Keep keyboard focus on the same row across a re-render.
    const focused = document.activeElement?.closest?.("#md-doc-tree button.tree-file, #md-doc-tree summary[data-folder]");
    const focusedPath = focused ? (focused.dataset.path ?? focused.dataset.folder) : null;
    const inline = state.inlineEdit;
    let inlinePlaced = false;
    const collapsed = readStorage("rootCollapsed", false);
    $("md-doc-tree").hidden = state.nav !== "files" || collapsed;
    $("tree-root-toggle").setAttribute("aria-expanded", String(!collapsed));
    const filter = $("file-filter").value.toLowerCase();
    $("md-doc-tree").replaceChildren();
    if (state.scanWarnings?.length) {
      const details = el("details", "tree-scan-warnings");
      const summary = el(
        "summary",
        null,
        `${state.scanWarnings.length} folder or file scan problem(s)`,
      );
      summary.append(icon("alert"));
      details.append(summary);
      for (const warning of state.scanWarnings)
        details.append(el("p", null, warning.path + ": " + warning.message));
      $("md-doc-tree").append(details);
    }
    const build = (nodes, dir = "") => {
      const list = el("ul", "tree-list");
      if (inline && inline.mode !== "rename" && inline.dir === dir && !inlinePlaced) {
        inlinePlaced = true;
        const item = el("li");
        item.append(inlineRow(inline));
        list.append(item);
      }
      for (const node of nodes) {
        if (node.type === "dir") {
          if (inline?.mode === "rename" && inline.path === node.path && !inlinePlaced) {
            inlinePlaced = true;
            const item = el("li");
            item.append(inlineRow(inline));
            list.append(item);
            continue;
          }
          const children = build(node.children, node.path);
          if (filter && !children.childElementCount) continue;
          const item = el("li");
          const details = el("details", "tree-folder");
          details.dataset.path = node.path;
          details.open =
            !!filter || readStorage("folders", []).includes(node.path);
          const summary = el("summary");
          const chevron = icon("chevron-down");
          chevron.classList.add("chevron");
          const folderIcon = icon(details.open ? "folder-open" : "folder");
          const count = node.documentCount || 0;
          const badge = el(
            "span",
            "document-count",
            node.scanError ? "!" : String(count),
          );
          badge.title = `${count} documents`;
          summary.append(
            chevron,
            folderIcon,
            el("span", "folder-name", node.name),
            badge,
          );
          summary.dataset.folder = node.path;
          summary.addEventListener("click", () => pickFolder(node.path));
          summary.addEventListener("contextmenu", (event) => {
            event.preventDefault();
            folderMenu(node.path, event);
          });
          summary.title = node.scanError
            ? node.path + ": " + node.scanError
            : node.path;
          if (node.linked) {
            const marker = icon("link");
            marker.classList.add("linked-folder-icon");
            summary.append(marker);
          }
          details.append(summary, children);
          details.ontoggle = () => {
            folderIcon
              .querySelector("path")
              .setAttribute(
                "d",
                icons[details.open ? "folder-open" : "folder"],
              );
            // The same folder can appear in both the Documents and Templates areas.
            for (const twin of document.querySelectorAll("details.tree-folder"))
              if (twin !== details && twin.dataset.path === node.path && twin.open !== details.open)
                twin.open = details.open;
            if (filter) return;
            const folders = new Set(readStorage("folders", []));
            details.open ? folders.add(node.path) : folders.delete(node.path);
            store("folders", [...folders]);
          };
          item.append(details);
          list.append(item);
        } else {
          if (filter && !node.path.toLowerCase().includes(filter)) continue;
          const item = el("li");
          if (inline?.mode === "rename" && inline.path === node.path && !inlinePlaced) {
            inlinePlaced = true;
            item.append(inlineRow(inline));
            list.append(item);
            continue;
          }
          const button = el(
            "button",
            "tree-file " +
              node.type +
              (node.path === state.active ? " active" : ""),
          );
          button.dataset.path = node.path;
          button.title = node.path;
          button.append(
            icon(
              node.type === "image"
                ? "image"
                : node.type === "pdf" || node.type === "office"
                  ? "file"
                  : node.type === "css" || node.type === "text"
                    ? "code"
                    : node.type === "meta"
                      ? "settings"
                      : "markdown",
            ),
            el("span", "file-name", node.name),
          );
          if (
            state.buffers.has(node.path) &&
            dirty(state.buffers.get(node.path))
          )
            button.append(el("span", "dirty-dot"));
          // As in VS Code: a click opens and keeps focus in the tree (so F2 and
          // Delete apply to it); a double-click or Enter moves into the editor.
          button.onclick = () => openFile(node.path, null, false, false);
          button.ondblclick = () => focusEditor();
          button.oncontextmenu = (event) => {
            event.preventDefault();
            fileActions(node.path, { x: event.clientX, y: event.clientY });
          };
          item.append(button);
          list.append(item);
        }
      }
      return list;
    };
    const hasTemplates = state.files.some((file) => inTemplates(file.path)) ||
      (function anyDir(nodes) {
        return nodes.some((node) => node.type === "dir" && (inTemplates(node.path) || anyDir(node.children)));
      })(state.tree);
    const areas = hasTemplates
      ? [
          ["documents", "Documents", false],
          ["templates", "Templates", true],
        ]
      : [["all", null, false]];
    const collapsedAreas = treeSections();
    let shown = 0;
    for (const [key, label, templates] of areas) {
      const nodes = key === "all" ? state.tree : pruneTree(state.tree, templates);
      const list = build(nodes);
      if (!list.childElementCount) continue;
      shown++;
      if (!label) {
        $("md-doc-tree").append(list);
        continue;
      }
      const collapsed = !filter && !!collapsedAreas[key];
      const other = key === "documents" ? "templates" : "documents";
      const onlyThis = !collapsedAreas[key] && !!collapsedAreas[other];
      const head = el("div", "tree-section-head");
      const toggle = el("button", "tree-section-toggle");
      toggle.type = "button";
      toggle.setAttribute("aria-expanded", String(!collapsed));
      toggle.title = (collapsed ? "Expand " : "Collapse ") + label.toLowerCase();
      toggle.append(icon("chevron-down"), el("span", null, label), el("span", "document-count", String(countDocs(nodes))));
      toggle.onclick = () => setTreeSections({ ...collapsedAreas, [key]: !collapsedAreas[key] });
      const focus = el("button", "tree-section-focus", onlyThis ? "Show all" : "Only");
      focus.type = "button";
      focus.title = onlyThis ? "Show both areas" : `Show only ${label.toLowerCase()}`;
      focus.onclick = () => setTreeSections(onlyThis ? {} : { [key]: false, [other]: true });
      head.append(toggle, focus);
      list.hidden = collapsed;
      $("md-doc-tree").append(head, list);
    }
    markTargetFolder();
    if (focusedPath !== null && !inline) {
      const rows = $("md-doc-tree").querySelectorAll("button.tree-file, summary[data-folder]");
      [...rows].find((row) => (row.dataset.path ?? row.dataset.folder) === focusedPath)?.focus();
    }
    $("tree-root-toggle").oncontextmenu = (event) => {
      event.preventDefault();
      folderMenu("", event);
    };
    if (!shown)
      $("md-doc-tree").append(
        el(
          "p",
          "tree-empty",
          filter
            ? "No files match this filter."
            : "No document files found in this directory. Use the workspace button to check the configured path.",
        ),
      );
  }
  function updateExpansionStatus() {
    const expanded = state.inlineTemplate;
    if (!expanded) return;
    const path = sourceAtCursor()?.path || state.active;
    const buffer = state.buffers.get(path);
    expanded.title.textContent =
      (path === state.active ? "Document: " : "Template: ") +
      path +
      (path === state.active ? "" : " · Editing upstream source") +
      (dirty(buffer) ? " · Unsaved" : "");
    expanded.title.title = path;
    expanded.saveButton.disabled = !dirty(buffer) || !!buffer.saving;
  }
  function projection() {
    return state.inlineTemplate?.composition;
  }
  function sourceAtCursor() {
    const composed = projection();
    if (!composed || !state.editor?.getPosition()) return null;
    return composed.owner(
      state.editor.getModel().getOffsetAt(state.editor.getPosition()),
    );
  }
  function decorateIncludes() {
    if (!state.editor || current()?.type !== "md") return;
    const composed =
      projection() || new DocumentComposition(state.active, state.buffers);
    const model = state.editor.getModel();
    const decorations = composed.includes.map((entry) => {
      const start = model.getPositionAt(entry.offset);
      const end = model.getPositionAt(entry.offset + entry.length);
      return {
        range: new monaco.Range(
          start.lineNumber,
          start.column,
          end.lineNumber,
          end.column,
        ),
        options: {
          inlineClassName: "template-include-link",
          hoverMessage: {
            value: entry.child
              ? "Expanded from " +
                entry.child +
                ". Click to collapse this template."
              : "Click to expand this template in the document. Alt+Enter also expands it.",
          },
          ...(entry.child
            ? {
                after: {
                  content: "  TEMPLATE · " + entry.child,
                  inlineClassName: "template-source-label",
                },
              }
            : {}),
        },
      };
    });
    for (const part of composed.segments) {
      if (!part.path || part.path === state.active) continue;
      const start = model.getPositionAt(part.start),
        end = model.getPositionAt(Math.max(part.start, part.end - 1));
      decorations.push({
        range: new monaco.Range(
          start.lineNumber,
          start.column,
          end.lineNumber,
          end.column,
        ),
        options: {
          hoverMessage: {
            value:
              "Template: " + part.path + ". Edits change this upstream file.",
          },
          isWholeLine: true,
          className: "template-source-region",
          linesDecorationsClassName: "template-source-edge",
        },
      });
    }
    const endings = new Map();
    for (const region of [...composed.regions].sort(
      (a, b) => b.depth - a.depth,
    )) {
      if (region.path === state.active || region.end <= region.start) continue;
      const start = model.getPositionAt(region.start),
        end = model.getPositionAt(region.end - 1);
      decorations.push({
        range: new monaco.Range(start.lineNumber, 1, start.lineNumber, 1),
        options: { isWholeLine: true, className: "template-source-start" },
      });
      decorations.push({
        range: new monaco.Range(end.lineNumber, 1, end.lineNumber, 1),
        options: { isWholeLine: true, className: "template-source-end" },
      });
      const names = endings.get(end.lineNumber) || [];
      names.push(region.path.split("/").pop());
      endings.set(end.lineNumber, names);
    }
    for (const [line, names] of endings) {
      const column = model.getLineMaxColumn(line);
      decorations.push({
        range: new monaco.Range(line, column, line, column),
        options: {
          showIfCollapsed: true,
          after: {
            content: "  END TEMPLATE · " + names.join(" · "),
            inlineClassName: "template-end-label",
            inlineClassNameAffectsLetterSpacing: true,
          },
        },
      });
    }
    state.includeDecorations = state.editor.deltaDecorations(
      state.includeDecorations || [],
      decorations,
    );
  }
  function syncExpandedProjection() {
    const expanded = state.inlineTemplate;
    if (!expanded || state.expandedSync) return;
    state.expandedSync = true;
    try {
      const old = expanded.model.getValue();
      const next = expanded.composition.build();
      if (old !== next) {
        let start = 0,
          suffix = 0;
        while (
          start < old.length &&
          start < next.length &&
          old[start] === next[start]
        )
          start++;
        while (
          suffix < old.length - start &&
          suffix < next.length - start &&
          old[old.length - suffix - 1] === next[next.length - suffix - 1]
        )
          suffix++;
        const from = expanded.model.getPositionAt(start),
          to = expanded.model.getPositionAt(old.length - suffix);
        state.switching = true;
        expanded.model.pushEditOperations(
          [],
          [
            {
              range: new monaco.Range(
                from.lineNumber,
                from.column,
                to.lineNumber,
                to.column,
              ),
              text: next.slice(start, next.length - suffix),
            },
          ],
          () => null,
        );
        state.switching = false;
      }
      decorateIncludes();
    } finally {
      state.switching = false;
      state.expandedSync = false;
    }
  }
  function changedExpanded(event) {
    const expanded = state.inlineTemplate;
    const composed = expanded.composition;
    let edits;
    try {
      edits = composed.sourceEdits(event.changes);
    } catch (error) {
      state.switching = true;
      if (!event.isFlush) state.editor.trigger("source-boundary", "undo", null);
      if (expanded.model.getValue() !== composed.text)
        expanded.model.setValue(composed.text);
      state.switching = false;
      toast(error.message, true);
      return;
    }
    for (const [path, changes] of edits) {
      const buffer = state.buffers.get(path);
      for (const change of changes)
        buffer.content =
          buffer.content.slice(0, change.start) +
          change.text +
          buffer.content.slice(change.start + change.length);
      buffer.edited = true;
      buffer.tabHidden = false;
      if (buffer.model) buffer.model.setValue(buffer.content);
    }
    syncExpandedProjection();
    state.revision++;
    persist();
    renderOutline();
    renderTree();
    schedulePreview();
  }
  function closeInlineTemplate() {
    state.inlineRequest = (state.inlineRequest || 0) + 1;
    const expanded = state.inlineTemplate;
    if (!expanded) return;
    const owner = sourceAtCursor();
    const offset = owner
      ? owner.sourceStart +
        expanded.model.getOffsetAt(state.editor.getPosition()) -
        owner.start
      : null;
    state.inlineTemplate = null;
    state.includeDecorations = state.editor.deltaDecorations(
      state.includeDecorations || [],
      [],
    );
    state.switching = true;
    state.editor.setModel(current()?.model || null);
    state.switching = false;
    if (owner?.path === state.active && offset !== null)
      state.editor.setPosition(current().model.getPositionAt(offset));
    expanded.model.dispose();
    expanded.node.remove();
    state.editor.layout();
    decorateIncludes();
    updateSaveState();
  }
  async function expandSourceInclude(entry, collapse = true) {
    const parent = current();
    if (!parent || !state.editor) return;
    if (projection()?.expanded.has(entry.key) && !collapse) return;
    if (projection()?.expanded.has(entry.key) && collapse) {
      projection().expanded.delete(entry.key);
      if (!projection().expanded.size) closeInlineTemplate();
      else syncExpandedProjection();
      return;
    }
    const request = (state.inlineRequest = (state.inlineRequest || 0) + 1);
    const result = await api(
      "/api/template?path=" +
        encodeURIComponent(parent.path) +
        "&name=" +
        encodeURIComponent(entry.name),
    );
    const buffer = await loadBuffer(result.path);
    if (state.active !== parent.path || request !== state.inlineRequest) return;
    const available =
      projection() || new DocumentComposition(parent.path, state.buffers);
    if (!available.includes.some((item) => item.key === entry.key)) return;
    if (!state.inlineTemplate) {
      const composition = new DocumentComposition(parent.path, state.buffers);
      const model = monaco.editor.createModel(
        composition.text,
        "mddoc-markdown",
        monaco.Uri.parse("inmemory://composed/" + encodeURI(parent.path)),
      );
      const node = el("div", "source-expansion-bar");
      const title = el("span", "expanded-source-name");
      const saveButton = el("button", "button", "Save source");
      saveButton.onclick = () => save(sourceAtCursor()?.path || parent.path);
      const openButton = el("button", "button", "Open source file");
      openButton.onclick = () =>
        openFile(sourceAtCursor()?.path || parent.path, null, true);
      const closeButton = el("button", "button", "Collapse templates");
      closeButton.onclick = () => {
        closeInlineTemplate();
        state.editor.focus();
      };
      node.append(title, saveButton, openButton, closeButton);
      $("md-doc-monaco").before(node);
      state.inlineTemplate = {
        parent: parent.path,
        composition,
        model,
        node,
        title,
        saveButton,
      };
      state.includeDecorations = state.editor.deltaDecorations(
        state.includeDecorations || [],
        [],
      );
      state.switching = true;
      state.editor.setModel(model);
      state.switching = false;
    }
    if (!buffer.edited && !dirty(buffer)) buffer.tabHidden = true;
    projection().expanded.set(entry.key, buffer.path);
    try {
      syncExpandedProjection();
    } catch (error) {
      projection().expanded.delete(entry.key);
      syncExpandedProjection();
      throw error;
    }
    updateSaveState();
    state.editor.layout();
    const offset = projection().location(buffer.path, 1);
    if (offset !== null) {
      const position = state.editor.getModel().getPositionAt(offset);
      state.editor.setPosition(position);
      state.editor.revealPositionInCenter(position);
    }
    state.editor.focus();
  }
  async function editIncludeAtLine(lineNumber) {
    const composed =
      projection() ||
      (current()?.type === "md"
        ? new DocumentComposition(state.active, state.buffers)
        : null);
    const model = state.editor?.getModel();
    if (!composed || !model) return;
    const entry = composed.includes.find(
      (entry) => model.getPositionAt(entry.offset).lineNumber === lineNumber,
    );
    if (entry) await expandSourceInclude(entry);
  }
  async function loadBuffer(path) {
    if (!state.buffers.has(path)) {
      if (state.loadingFiles.has(path)) await state.loadingFiles.get(path);
      else {
        const loading = (async () => {
          const data = await api("/api/file?path=" + encodeURIComponent(path));
          const draft = state.recoveryDrafts[path];
          delete state.recoveryDrafts[path];
          const buffer = {
            ...data,
            saved: data.content,
            model: null,
            viewState: null,
          };
          if (draft) {
            buffer.edited = true;
            buffer.content = draft.content;
            buffer.saved = draft.saved;
            buffer.revision = draft.revision;
            toast("Recovered an unsaved draft: " + path, false, {
              label: "Compare",
              run: () => compareBuffer(buffer, data),
            });
          }
          state.buffers.set(path, buffer);
        })();
        state.loadingFiles.set(path, loading);
        try {
          await loading;
        } finally {
          state.loadingFiles.delete(path);
        }
      }
    }
    return state.buffers.get(path);
  }
  // ── Workspace PDF / Word files in the preview pane ───────────────────────
  // Clicking an already-built .pdf/.docx/.dotx in the tree shows it in the
  // output preview instead of downloading it. PDF reuses the PDF.js viewer;
  // Word files are drawn by the bundled docx-preview library.
  const FILE_PREVIEW = /\.(pdf|docx|dotx)$/i;
  let docxLibrary;
  function loadDocxLibrary() {
    // Monaco's AMD loader defines a global `define`; hide it so the UMD
    // bundles register as globals (window.JSZip / window.docx) instead.
    docxLibrary ||= (async () => {
      const amd = window.define;
      window.define = undefined;
      try {
        for (const name of ["jszip.min.js", "docx-preview.min.js"])
          await new Promise((resolve, reject) => {
            const script = el("script");
            script.src = "/static/vendor/docx-preview-0.4.1/" + name;
            script.onload = resolve;
            script.onerror = () =>
              reject(new Error("The Word preview library could not load."));
            document.head.append(script);
          });
      } finally {
        window.define = amd;
      }
      if (!window.docx?.renderAsync)
        throw new Error("The Word preview library could not load.");
      return window.docx;
    })();
    docxLibrary.catch(() => (docxLibrary = null));
    return docxLibrary;
  }
  async function ensureViewer() {
    if (!state.view) {
      const module = await loadViewerModule();
      state.view = new module.DocumentViewer((error) =>
        toast("PDF viewer: " + error.message, true),
      );
    }
    return state.view;
  }
  function docxPane() {
    let pane = $("docx-preview");
    if (!pane) {
      pane = el("div", "docx-preview");
      pane.id = "docx-preview";
      pane.hidden = true;
      $("pdf-container").after(pane);
    }
    return pane;
  }
  // Scale the Word pages like PDF.js does: follow the preview zoom selector.
  function fitDocx() {
    const pane = $("docx-preview");
    const wrapper = pane?.querySelector(".docx-wrapper");
    const page = wrapper?.querySelector("section.docx");
    if (!page || pane.hidden) return;
    wrapper.style.zoom = "";
    const width = page.offsetWidth + 24,
      height = page.offsetHeight + 24,
      value = $("pdf-zoom").value;
    const zoom =
      value === "page-width"
        ? pane.clientWidth / width
        : value === "page-fit"
          ? Math.min(pane.clientWidth / width, pane.clientHeight / height)
          : Number(value) || 1;
    wrapper.style.zoom = String(Math.max(0.1, zoom));
  }
  $("pdf-zoom")?.addEventListener("change", fitDocx);
  if ($("md-doc-preview"))
    new ResizeObserver(() => fitDocx()).observe($("md-doc-preview"));
  function setPreviewKind(label, badge) {
    const kind = document.querySelector(".preview-kind");
    if (!kind) return;
    kind.replaceChildren(
      document.createTextNode(label + " "),
      el("span", "exact-badge", badge),
    );
  }
  function leaveFilePreview() {
    if (!state.fileView) return;
    state.fileView = null;
    const pane = $("docx-preview");
    if (pane) {
      pane.hidden = true;
      pane.replaceChildren();
    }
    setPreviewKind("PDF", "Final output");
  }
  async function previewFile(path) {
    const url = workspaceUrl("/api/asset?path=" + encodeURIComponent(path));
    const filename = path.split("/").pop();
    const word = !/\.pdf$/i.test(path);
    // Stop the Markdown preview so a finishing render cannot replace this file.
    clearTimeout(state.timer);
    const jobKey = crypto.randomUUID();
    state.jobKey = jobKey;
    if (state.job)
      api("/api/jobs/" + state.job, { method: "DELETE" }).catch(() => {});
    state.pinned = null;
    state.revision++;
    state.artifact = null;
    state.artifactPath = null;
    state.previewPages = [];
    state.error = null;
    state.fileView = { path, url, filename, word };
    state.view?.invalidate();
    $("preview-document").textContent = path;
    $("preview-document").title = path;
    setPreviewKind(word ? "Word" : "PDF", "Workspace file");
    setRenderState("Loading", "updating");
    const pane = docxPane();
    try {
      if (word) {
        const docx = await loadDocxLibrary();
        const response = await fetch(url);
        if (!response.ok)
          throw new Error(`Could not read ${filename} (${response.status})`);
        const data = await response.blob();
        if (state.jobKey !== jobKey) return;
        // Cover the PDF viewer rather than hide it (PDF.js dislikes hidden containers).
        $("pdf-thumbnails").hidden = true;
        $("preview-empty").hidden = true;
        pane.replaceChildren();
        pane.hidden = false;
        await docx.renderAsync(data, pane, null, {
          className: "docx",
          inWrapper: true,
          breakPages: true,
          ignoreLastRenderedPageBreak: true,
          renderHeaders: true,
          renderFooters: true,
          renderFootnotes: true,
          renderEndnotes: true,
          renderComments: true,
          renderChanges: true,
          experimental: true,
          useBase64URL: true,
        });
        $("pdf-total").textContent = "—";
        fitDocx();
      } else {
        pane.hidden = true;
        pane.replaceChildren();
        const view = await ensureViewer();
        if (state.jobKey !== jobKey) return;
        const artifact = { url, filename, format: "pdf" };
        await view.load(artifact);
        if (state.jobKey !== jobKey) return;
        state.artifact = artifact;
        state.artifactPath = path;
      }
      if (state.jobKey !== jobKey) return;
      setRenderState("Workspace file", "");
      $("preview-time").textContent = filename;
    } catch (error) {
      if (state.jobKey === jobKey) reportError(error);
    }
  }
  // focus = false keeps keyboard focus where it is (a single click in the tree).
  async function openFile(path, line = null, dependency = false, focus = true) {
    const file = state.files.find((file) => file.path === path);
    if (file && FILE_PREVIEW.test(path)) {
      if ($("preview-toggle").getAttribute("aria-pressed") !== "true") {
        state.layout =
          window.innerWidth <= 850 ? "preview" : state.lastPreviewLayout || "split";
        applyLayout();
      }
      await previewFile(path);
      return;
    }
    if (file && ["pdf", "office", "image"].includes(file.type)) {
      window.open(
        workspaceUrl("/api/asset?path=" + encodeURIComponent(path)),
        "_blank",
        "noopener",
      );
      return;
    }
    const sequence = ++state.openSequence;
    await monacoReady;
    await loadBuffer(path);
    if (sequence !== state.openSequence) return state.buffers.get(path);
    closeInlineTemplate();
    const previous = current();
    if (previous && state.editor)
      previous.viewState = state.editor.saveViewState();
    state.active = path;
    state.targetFolder = path.includes("/") ? path.slice(0, path.lastIndexOf("/")) : "";
    state.folderPicked = false;
    markTargetFolder();
    const buffer = current();
    buffer.tabHidden = false;
    state.switching = true;
    if (state.editor) {
      if (!buffer.model)
        buffer.model = monaco.editor.createModel(
          buffer.content,
          language(buffer),
          monaco.Uri.parse("inmemory://workspace/" + encodeURI(path)),
        );
      state.editor.setModel(buffer.model);
      if (buffer.viewState) state.editor.restoreViewState(buffer.viewState);
      if (line) {
        state.editor.setPosition({ lineNumber: line, column: 1 });
        state.editor.revealLineInCenter(line);
      }
      if (focus) state.editor.focus();
    } else if (state.fallback) state.fallback.value = buffer.content;
    state.switching = false;
    state.plugins?.emit("file", path);
    $("welcome").hidden = true;
    const parts = path.split("/");
    $("md-doc-filename").replaceChildren();
    parts.forEach((part, index) => {
      if (index) $("md-doc-filename").append(icon("chevron-right"));
      $("md-doc-filename").append(
        el(index === parts.length - 1 ? "strong" : "span", null, part),
      );
    });
    $("editor-language").textContent =
      buffer.type === "css"
        ? "CSS"
        : buffer.type === "meta"
          ? "YAML"
          : "Markdown";
    $("format-toolbar").hidden = buffer.type !== "md";
    if (
      buffer.type === "md" &&
      !dependency &&
      (!state.pinned ||
        !/(^|\/)templates\//.test(path.replace(/^project:/, "")))
    ) {
      if (state.pinned !== path || state.fileView) {
        leaveFilePreview();
        state.pinned = path;
        state.revision++;
        state.artifact = null;
        state.view?.invalidate();
        $("preview-empty").hidden = false;
      }
      schedulePreview(0, true);
    }
    if (
      previous &&
      previous.path !== path &&
      !previous.edited &&
      !dirty(previous) &&
      !previous.saving
    ) {
      if (previous.path === state.pinned) previous.tabHidden = true;
      else {
        state.buffers.delete(previous.path);
        previous.model?.dispose();
      }
    }
    setEditMode(state.mode);
    decorateIncludes();
    updateSaveState();
    renderOutline();
    renderTree();
    persist();
    return buffer;
  }
  function renderTabs() {
    const container = $("document-tabs");
    container.replaceChildren();
    for (const [path, buffer] of state.buffers) {
      if (buffer.tabHidden) continue;
      const tab = el(
        "div",
        "document-tab" + (path === state.active ? " active" : ""),
      );
      const button = el("button");
      button.setAttribute("role", "tab");
      button.setAttribute(
        "aria-selected",
        path === state.active ? "true" : "false",
      );
      button.append(
        icon(
          buffer.type === "css"
            ? "code"
            : buffer.type === "meta"
              ? "settings"
              : "file",
        ),
        el("span", "tab-name", path.split("/").pop()),
      );
      button.title = path;
      button.onclick = () => openFile(path);
      if (dirty(buffer)) button.append(el("span", "dirty-dot"));
      const close = el("button", "tab-close");
      close.title = "Close " + path;
      close.setAttribute("aria-label", close.title);
      close.append(icon("close"));
      close.onclick = () => closeFile(path);
      tab.append(button, close);
      container.append(tab);
    }
    if (!state.buffers.size)
      container.append(el("span", "tabs-empty", "Your documents"));
  }
  async function closeFile(path) {
    const buffer = state.buffers.get(path);
    if (buffer.saving) {
      toast("Wait for the save to finish before closing this file.", true);
      return;
    }
    let discarded = null;
    if (dirty(buffer)) {
      const choice = await confirmDialog(
        "Close unsaved document?",
        path + " has changes that are not saved to disk.",
        [
          { label: "Cancel", value: "cancel" },
          { label: "Discard", value: "discard", danger: true },
          { label: "Save & close", value: "save", primary: true },
        ],
      );
      if (!choice || choice === "cancel") return;
      if (choice === "save" && (!(await save(path)) || dirty(buffer))) return;
      if (choice === "discard") discarded = buffer.content;
    }
    if (
      projection()?.segments.some((part) => part.path === path) ||
      state.inlineTemplate?.parent === path
    )
      closeInlineTemplate();
    state.buffers.delete(path);
    buffer.model?.dispose();
    if (state.active === path) {
      state.active = null;
      const next = [...state.buffers.keys()].pop();
      if (next) await openFile(next);
      else {
        $("welcome").hidden = false;
        $("md-doc-filename").textContent = "No file selected";
        if (state.editor) state.editor.setModel(null);
      }
    }
    if (state.pinned === path) {
      state.pinned = current()?.type === "md" ? state.active : null;
      state.revision++;
      state.artifact = null;
      state.view?.invalidate();
      $("preview-empty").hidden = false;
      schedulePreview();
    }
    persist();
    renderTree();
    if (discarded !== null) offerUndoDiscard(path, discarded, "Discarded changes to " + path);
  }
  // Discarding unsaved text is destructive, so it gets an Undo like a delete does:
  // the text comes back into the file as an unsaved change.
  function offerUndoDiscard(path, text, message) {
    toast(message, false, {
      label: "Undo",
      run: () => undoDiscard(path, text).catch((error) => toast(error.message, true)),
    });
  }
  async function undoDiscard(path, text) {
    try {
      await openFile(path);
    } catch (error) {
      throw new Error(`${path} could not be opened to restore the discarded text: ${error.message}`);
    }
    if (state.active !== path) return;
    sourceValue(text);
    const buffer = state.buffers.get(path);
    if (buffer && buffer.content !== text) {
      buffer.content = text;
      buffer.edited = true;
      state.revision++;
      persist();
      schedulePreview();
    }
    toast("Discarded changes restored. Save to keep them.");
  }
  async function save(path = null) {
    if (path === null && projection()) {
      const paths = new Set([
        state.active,
        ...projection()
          .segments.map((part) => part.path)
          .filter(Boolean),
      ]);
      for (const source of paths)
        if (dirty(state.buffers.get(source)) && !(await save(source)))
          return false;
      return true;
    }
    path ??= state.active;
    const buffer = state.buffers.get(path);
    if (!buffer || buffer.saving) return false;
    if (!dirty(buffer)) return true;
    const content = buffer.content;
    buffer.saving = true;
    updateSaveState();
    try {
      const result = await api("/api/file", {
        method: "PUT",
        body: JSON.stringify({ path, content, revision: buffer.revision }),
      });
      buffer.saved = content;
      buffer.revision = result.revision;
      toast("Saved " + path.split("/").pop());
      persist();
      renderTree();
      return !dirty(buffer);
    } catch (error) {
      if (error.status === 409) compareBuffer(buffer, error.detail);
      else toast(error.message, true);
      return false;
    } finally {
      buffer.saving = false;
      updateSaveState();
    }
  }
  function compareBuffer(buffer, disk) {
    const reviewedContent = buffer.content;
    const body = el("div");
    body.append(
      el(
        "p",
        null,
        "The disk file and your draft differ. Review them before choosing how to continue.",
      ),
    );
    body.append(el("label", null, "Your draft"));
    const draft = el("textarea", "input");
    draft.value = buffer.content;
    draft.readOnly = true;
    body.append(draft, el("label", null, "Current disk file"));
    const stored = el("textarea", "input");
    stored.value = disk.content;
    stored.readOnly = true;
    body.append(stored);
    dialog(
      "Review file changes",
      body,
      [
        { label: "Keep editing", run: (d) => d.close() },
        {
          label: "Use disk version",
          run: (d) => {
            if (buffer.saving || buffer.content !== reviewedContent) {
              toast("Your draft changed during review. Keep editing and compare again.", true);
              return;
            }
            buffer.saved = disk.content;
            buffer.revision = disk.revision;
            if (buffer.model) buffer.model.setValue(disk.content);
            else {
              buffer.content = disk.content;
              if (state.active === buffer.path)
                state.fallback.value = disk.content;
            }
            buffer.content = disk.content;
            state.revision++;
            persist();
            schedulePreview();
            d.close();
            offerUndoDiscard(buffer.path, reviewedContent, "Your draft was replaced by the disk version");
          },
        },
        {
          label: "Save my draft",
          primary: true,
          run: async (d) => {
            if (buffer.saving || buffer.content !== reviewedContent) {
              toast("Your draft changed during review. Keep editing and compare again.", true);
              return;
            }
            buffer.revision = disk.revision;
            if (await save(buffer.path)) d.close();
          },
        },
      ],
      true,
    );
  }
  function buffers() {
    return Object.fromEntries(
      [...state.buffers]
        .filter(([, b]) => dirty(b))
        .map(([p, b]) => [p, b.content]),
    );
  }
  function setRenderState(text, kind = "") {
    const node = $("preview-status");
    node.textContent = text;
    node.className = "render-state " + kind;
    $("preview-loading").hidden = kind !== "updating";
    publishPreview();
  }
  function publishPreview(initialize = false) {
    const target = state.previewWindow;
    if (!target || target.closed) return;
    target.postMessage(
      {
        type: "md-doc-preview",
        markup: initialize ? $("preview-pane").outerHTML : undefined,
        artifact: state.artifact,
        previewPages: state.previewPages || [],
        previewRevision: state.previewRevision,
        path: state.artifactPath || state.pinned,
        status: $("preview-status").textContent,
        kind: $("preview-status").className,
        theme: document.documentElement.dataset.theme,
      },
      location.origin,
    );
  }
  function scheduleSourceScroll() {
    cancelAnimationFrame(state.sourceScrollFrame);
    state.sourceScrollFrame = requestAnimationFrame(() => {
      state.sourceScrollFrame = null;
      if (!state.linkedScroll || state.switching || state.mode !== "source" ||
          state.active !== state.pinned || state.active !== state.artifactPath ||
          !state.view || !state.artifact) return;
      let line, source;
      if (state.editor) {
        line = state.editor.getVisibleRanges()[0]?.startLineNumber;
        source = state.editor.getValue();
      } else if (state.fallback) {
        const style = getComputedStyle(state.fallback);
        const height = parseFloat(style.lineHeight) || parseFloat(style.fontSize) * 1.5;
        line = Math.floor(state.fallback.scrollTop / height) + 1;
        source = state.fallback.value;
      }
      if (!line || source === undefined) return;
      state.view.scrollToSource(source, line).catch(() => {});
      const target = state.previewWindow;
      if (target && !target.closed)
        target.postMessage({type: "md-doc-source-scroll", source, line,
          url: state.artifact.url}, location.origin);
    });
  }
  window.addEventListener("message", (event) => {
    if (
      event.origin !== location.origin ||
      event.source !== state.previewWindow
    )
      return;
    if (event.data?.type === "md-doc-preview-ready") publishPreview(true);
    if (event.data?.type === "md-doc-preview-refresh") schedulePreview(0, true);
    if (event.data?.type === "md-doc-preview-dock") dockPreview();
  });
  // "Move to new window": the preview panel leaves the dock while its window is open and
  // comes back when that window closes (or its "Dock in editor" button is used).
  function popOutPreview() {
    if (state.previewWindow && !state.previewWindow.closed) {
      state.previewWindow.focus();
      publishPreview();
      return;
    }
    state.previewWindow = window.open(
      "/static/preview-window.html",
      "md-doc-preview-" + state.client,
      "popup,width=1000,height=900,resizable=yes,scrollbars=yes",
    );
    if (!state.previewWindow) {
      toast("Allow pop-ups for this editor to open the preview window.", true);
      return;
    }
    state.panels?.hide("preview");
    state.panels?.setDetached("preview", true);
    clearInterval(state.previewWindowWatch);
    state.previewWindowWatch = setInterval(() => {
      if (!state.previewWindow || state.previewWindow.closed) dockPreview();
    }, 500);
  }
  function dockPreview() {
    clearInterval(state.previewWindowWatch);
    if (state.previewWindow && !state.previewWindow.closed) state.previewWindow.close();
    state.previewWindow = null;
    state.panels?.setDetached("preview", false);
    state.panels?.show("preview");
  }
  function schedulePreview(delay = state.previewDelay, force = false) {
    clearTimeout(state.timer);
    if (!state.pinned) return;
    renderOutline();
    setRenderState(
      state.artifact ? "Out of date" : "Waiting to render",
      "stale",
    );
    if (state.auto || force)
      state.timer = setTimeout(() => renderPreview(force).catch(reportError), delay);
  }
  function reportError(error) {
    state.error = error.message;
    $("preview-recovery-link")?.remove();
    setRenderState(
      error.viewerAssetFailure ? "Viewer unavailable" : "Render failed",
      "failed",
    );
    $("diagnostic-count").replaceChildren(
      icon("alert"),
      document.createTextNode("1 issue"),
    );
    renderDiagnostics();
    if (!state.artifact) {
      $("preview-empty").hidden = false;
      $("preview-empty").querySelector("h2").textContent =
        error.viewerAssetFailure
          ? "Your PDF is ready; the viewer could not load"
          : "Your document needs attention";
      $("preview-empty").querySelector("p").textContent = error.message;
      if (error.generatedArtifact) {
        const link = el("a", "button primary", "Open generated PDF");
        link.id = "preview-recovery-link";
        link.href = error.generatedArtifact.url;
        link.target = "_blank";
        link.rel = "noopener";
        $("preview-empty").append(link);
      }
    }
  }
  async function loadViewerModule() {
    try {
      return await import("/static/viewer.js");
    } catch (cause) {
      const assets = [
        "/static/viewer.js",
        "/static/vendor/pdfjs-6.4.299/legacy/build/pdf.min.mjs",
        "/static/vendor/pdfjs-6.4.299/web/pdf_viewer.mjs",
        "/static/vendor/pdfjs-6.4.299/legacy/build/pdf.worker.min.mjs",
      ];
      const problems = (
        await Promise.all(
          assets.map(async (url) => {
            try {
              const response = await fetch(url, {
                method: "HEAD",
                cache: "no-store",
              });
              if (!response.ok)
                return url + " returned HTTP " + response.status;
              const type =
                response.headers.get("content-type") || "missing Content-Type";
              if (
                !/^(text|application)\/(javascript|ecmascript|x-javascript)(;|$)/i.test(
                  type,
                )
              )
                return url + " was served as " + type;
            } catch (error) {
              return url + ": " + error.message;
            }
            return null;
          }),
        )
      ).filter(Boolean);
      const error = new Error(
        problems.length
          ? "The PDF was generated, but its viewer could not load. " +
              problems.join("; ") +
              ". Restart the updated editor and reload this page."
          : "The PDF was generated, but the browser could not load its viewer modules: " +
              cause.message +
              ". Reload this page; the generated PDF is available below.",
      );
      error.viewerAssetFailure = true;
      throw error;
    }
  }
  async function renderPreview(force = false) {
    if (!state.pinned) return;
    // Long documents must be allowed to finish. Coalesce automatic updates
    // into one follow-up instead of repeatedly killing their layout process.
    if (state.previewRunning && !force) {
      state.previewPending = true;
      return;
    }
    const path = state.pinned;
    const revision = state.revision;
    const content = buffers();
    const jobKey = crypto.randomUUID();
    state.jobKey = jobKey;
    state.previewRunning = jobKey;
    state.previewPending = false;
    state.previewPages = [];
    state.previewRevision = revision;
    state.view?.clearPreviewPages();
    setRenderState("Updating", "updating");
    $("preview-document").textContent = path;
    $("preview-document").title = path;
    try {
      if (state.job) await api("/api/jobs/" + state.job, { method: "DELETE" });
      const job = await api("/api/preview/jobs", {
        method: "POST",
        body: JSON.stringify({
          path,
          buffers: content,
          format: "pdf",
          revision,
          client: state.client,
          purpose: "preview",
          visible_page: state.view?.viewer.currentPageNumber || 1,
        }),
      });
      if (state.jobKey !== jobKey) {
        await api("/api/jobs/" + job.id, { method: "DELETE" });
        return;
      }
      state.job = job.id;
      state.inspection = job.inspection;
      renderInspector();
      let result = job;
      while (result.state === "queued" || result.state === "running") {
        await new Promise((r) => setTimeout(r, 250));
        if (state.jobKey !== jobKey) return;
        result = await api("/api/jobs/" + job.id);
        if (state.jobKey !== jobKey) return;
        if (result.preview_reset) {
          state.view?.clearPreviewPages();
          state.previewPages = [];
        } else if (
          result.preview_pages?.length && state.pinned === path && state.revision === revision
        ) {
          state.previewPages = result.preview_pages;
          await state.view?.showPreviewPages(result.preview_pages, revision);
          if (state.jobKey !== jobKey) return;
          if (state.pinned === path && state.revision === revision) {
            setRenderState("Updating · visible page ready", "updating");
          } else {
            state.view?.clearPreviewPages();
            state.previewPages = [];
            setRenderState("Out of date", "stale");
          }
        }
      }
      if (
        state.jobKey !== jobKey ||
        state.pinned !== path ||
        state.revision !== revision
      ) {
        if (state.jobKey === jobKey) {
          setRenderState("Out of date", "stale");
          if (state.auto) state.previewPending = true;
        }
        return;
      }
      state.log = result.log || "";
      if (result.state === "cancelled") {
        setRenderState("Paused", "stale");
        return;
      }
      if (result.state !== "succeeded")
        throw new Error(result.error || "Rendering failed");
      if (!state.view) {
        let module;
        try {
          module = await loadViewerModule();
        } catch (error) {
          error.generatedArtifact = result.artifact;
          throw error;
        }
        state.view = new module.DocumentViewer((error) =>
          toast("PDF viewer: " + error.message, true),
        );
      }
      if (
        state.jobKey !== jobKey ||
        state.pinned !== path ||
        state.revision !== revision
      )
        return;
      await state.view.load(result.artifact, state.artifactPath === path);
      if (
        state.jobKey !== jobKey ||
        state.pinned !== path ||
        state.revision !== revision
      )
        return;
      state.artifact = result.artifact;
      state.previewPages = [];
      state.artifactPath = path;
      state.artifactRevision = revision;
      state.error = null;
      $("preview-recovery-link")?.remove();
      setRenderState("Current", "");
      scheduleSourceScroll();
      state.plugins?.emit("preview", { path });
      $("preview-time").textContent =
        "Updated " +
        new Date().toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
        });
      $("diagnostic-count").replaceChildren(
        icon(state.lintIssues.length ? "alert" : "check"),
        document.createTextNode(state.lintIssues.length ? `${state.lintIssues.length} lint issue(s)` : "No issues"),
      );
      renderDiagnostics();
    } catch (error) {
      if (state.jobKey === jobKey) {
        state.view?.clearPreviewPages();
        state.previewPages = [];
        reportError(error);
      }
    } finally {
      if (state.previewRunning === jobKey) {
        state.previewRunning = null;
        if (state.previewPending && state.auto) {
          state.previewPending = false;
          schedulePreview();
        }
      }
    }
  }
  function renderDiagnostics() {
    $("diagnostics-content").replaceChildren();
    if (state.error) {
      const message = el("div", "diagnostic-error");
      message.append(icon("alert"), el("span", null, state.error));
      $("diagnostics-content").append(message);
    } else
      $("diagnostics-content").append(
        el(
          "div",
          "diagnostic-info",
          state.artifact
            ? "The preview uses the same PDF artifact that you download."
            : "Open a document to render its output.",
        ),
      );
    if (state.log) {
      const details = el("details");
      details.append(
        el("summary", "diagnostic-info", "Renderer log"),
        el("pre", null, state.log),
      );
      $("diagnostics-content").append(details);
    }
    if (state.lintIssues.length) {
      const group = el("details", "lint-results");
      group.open = true;
      group.append(el("summary", "diagnostic-info", `Workspace checks · ${state.lintIssues.length} issue(s)`));
      for (const issue of state.lintIssues) {
        const row = el("button", "diagnostic-info", `${issue.path}: ${issue.severity} — ${issue.message}`);
        row.title = "Open file";
        row.onclick = () => openIssue(issue);
        group.append(row);
      }
      $("diagnostics-content").append(group);
    } else if (state.lintRevision !== null) {
      $("diagnostics-content").append(el("div", "diagnostic-info", "Workspace lint passed with no issues."));
    }
  }
  async function openIssue(issue) {
    await openFile(issue.path);
    if (issue.line && state.editor) {
      state.editor.setPosition({ lineNumber: issue.line, column: 1 });
      state.editor.revealLineInCenter(issue.line);
      state.editor.focus();
    }
  }
  // Problems panel: workspace lint results, one row per issue, grouped by file.
  function renderProblems(message = null) {
    const container = $("problems-content");
    container.replaceChildren();
    // Accessibility view: the same rows, filtered to the accessibility checks.
    const accessibility = state.lintIssues.filter((issue) => issue.category === "accessibility");
    const toggle = $("problems-accessibility");
    if (toggle) {
      if (!accessibility.length) state.problemsAccessibilityOnly = false;
      toggle.hidden = !accessibility.length;
      toggle.textContent = `Accessibility (${accessibility.length})`;
      toggle.setAttribute("aria-pressed", String(state.problemsAccessibilityOnly));
      toggle.classList.toggle("active", state.problemsAccessibilityOnly);
    }
    const issues = state.problemsAccessibilityOnly ? accessibility : state.lintIssues;
    const errors = issues.filter((issue) => issue.severity === "error").length;
    $("problems-summary").textContent = issues.length
      ? `${errors} error(s), ${issues.length - errors} warning(s)`
      : "";
    if (message) {
      container.append(el("div", "diagnostic-info", message));
      return;
    }
    if (!issues.length) {
      container.append(
        el(
          "div",
          "diagnostic-info",
          state.lintRevision === null
            ? "Use Check workspace to list problems in every document."
            : "No problems in this workspace.",
        ),
      );
      return;
    }
    const files = new Map();
    for (const issue of issues) {
      if (!files.has(issue.path)) files.set(issue.path, []);
      files.get(issue.path).push(issue);
    }
    const list = el("ul", "problems-list");
    list.setAttribute("aria-label", "Problems");
    for (const [path, found] of files) {
      const file = el("li", "problems-file");
      const heading = el("div", "problems-file-name");
      heading.append(icon("file"), el("span", null, path), el("span", "document-count", String(found.length)));
      const rows = el("ul");
      for (const issue of found) {
        const item = el("li");
        const row = el("button", "problem-row " + (issue.severity === "error" ? "error" : "warning"));
        row.type = "button";
        row.dataset.problemPath = issue.path;
        row.title = "Open " + issue.path + (issue.line ? " at line " + issue.line : "");
        row.append(
          icon(issue.severity === "error" ? "alert" : "help"),
          el("span", "problem-message", issue.message),
          el("span", "problem-location", issue.line ? `Ln ${issue.line}` : ""),
        );
        row.onclick = () => openIssue(issue).catch((error) => toast(error.message, true));
        item.append(row);
        rows.append(item);
      }
      file.append(heading, rows);
      list.append(file);
    }
    container.append(list);
  }
  async function checkWorkspace() {
    state.lintRevision = null;
    state.lintIssues = [];
    state.panels?.show("problems");
    renderProblems("Checking workspace…");
    $("diagnostics-content").replaceChildren(el("div", "diagnostic-info", "Checking workspace…"));
    try {
      const result = await api("/api/lint", { method: "POST", body: JSON.stringify({ path: state.active || "", buffers: buffers(), revision: state.revision }) });
      state.lintIssues = result.issues;
      state.lintRevision = result.revision;
      renderDiagnostics();
      renderProblems();
      $("diagnostic-count").replaceChildren(
        icon(result.issues.length ? "alert" : "check"),
        document.createTextNode(result.issues.length ? `${result.issues.length} lint issue(s)` : "No issues"),
      );
    } catch (error) {
      renderProblems("Workspace check failed: " + error.message);
      $("diagnostics-content").replaceChildren(el("div", "diagnostic-error", error.message));
      $("diagnostic-count").replaceChildren(
        icon("alert"),
        document.createTextNode("Workspace check failed"),
      );
    }
  }
  function showDocumentOutline(data) {
    const container = $("outline-panel");
    container.replaceChildren();
    const summary = el("div", "outline-document");
    summary.append(
      el(
        "strong",
        null,
        data.headings.find((heading) => heading.level === 1)?.title ||
          data.path.split("/").pop(),
      ),
      el("span", null, `${data.headings.length} headings · Final document`),
    );
    summary.title = data.path;
    container.append(summary);
    if (!data.headings.length)
      container.append(
        el("p", "inspector-note", "This document has no headings."),
      );
    for (const heading of data.headings) {
      const button = el("button", "outline-item", heading.title);
      button.style.paddingLeft = 8 + (heading.level - 1) * 12 + "px";
      button.title = heading.path + ":" + heading.line;
      button.dataset.sourcePath = heading.path;
      button.dataset.sourceLine = heading.line;
      button.onclick = () =>
        revealOutlineHeading(data, heading).catch((error) =>
          toast(error.message, true),
        );
      container.append(button);
    }
  }
  async function revealOutlineHeading(data, heading) {
    setEditMode("source");
    if (state.active !== data.path) await openFile(data.path);
    if (heading.path !== data.path) {
      const queue = [{ path: data.path, chain: [] }],
        seen = new Set();
      let chain = null;
      while (queue.length) {
        const item = queue.shift();
        if (item.path === heading.path) {
          chain = item.chain;
          break;
        }
        if (seen.has(item.path)) continue;
        seen.add(item.path);
        for (const link of data.includes.filter(
          (link) => link.parent === item.path,
        ))
          queue.push({ path: link.path, chain: [...item.chain, link] });
      }
      if (!chain) {
        await openFile(heading.path, heading.line, true);
        return;
      }
      for (const link of chain) {
        const composed =
          projection() || new DocumentComposition(state.active, state.buffers);
        const entry =
          composed.includes.find(
            (entry) =>
              entry.path === link.parent &&
              entry.name === link.name &&
              entry.sourceLine === link.line,
          ) ||
          composed.includes.find(
            (entry) => entry.path === link.parent && entry.name === link.name,
          );
        if (!entry) {
          await openFile(heading.path, heading.line, true);
          return;
        }
        await expandSourceInclude(entry, false);
      }
    }
    const offset = projection()?.location(heading.path, heading.line);
    const position =
      offset !== null && offset !== undefined
        ? state.editor.getModel().getPositionAt(offset)
        : { lineNumber: heading.line, column: 1 };
    state.editor.setPosition(position);
    state.editor.revealPositionInCenter(position);
    state.editor.focus();
  }
  function renderOutline() {
    clearTimeout(state.outlineTimer);
    const request = (state.outlineRequest = (state.outlineRequest || 0) + 1);
    const path = state.pinned;
    const revision = state.revision;
    const container = $("outline-panel");
    if (!path) {
      container.replaceChildren(
        el(
          "p",
          "inspector-note",
          "Open a document to see its composed outline.",
        ),
      );
      return;
    }
    if (
      state.documentOutline?.path === path &&
      state.documentOutline.revision === revision
    ) {
      showDocumentOutline(state.documentOutline);
      return;
    }
    if (state.documentOutline?.path !== path)
      container.replaceChildren(
        el("p", "inspector-note", "Composing document outline…"),
      );
    container.setAttribute("aria-busy", "true");
    state.outlineTimer = setTimeout(async () => {
      try {
        const data = await api("/api/outline", {
          method: "POST",
          body: JSON.stringify({ path, buffers: buffers(), revision }),
        });
        if (
          request !== state.outlineRequest ||
          state.pinned !== path ||
          state.revision !== revision
        )
          return;
        state.documentOutline = data;
        showDocumentOutline(data);
      } catch (error) {
        if (request !== state.outlineRequest) return;
        container.replaceChildren(
          el(
            "p",
            "inspector-note",
            "Could not compose the document outline: " + error.message,
          ),
        );
      } finally {
        if (request === state.outlineRequest)
          container.removeAttribute("aria-busy");
      }
    }, 500);
  }
  async function openWorkspaceChooser() {
    const data = await api("/api/workspaces");
    const body = el("div", "workspace-list");
    body.append(
      el(
        "p",
        "inspector-note",
        "Open the exact root configured for a workspace, or browse its document folders.",
      ),
    );
    for (const ws of data.workspaces) {
      const row = el("div", "workspace-choice");
      const link = el("a", "workspace-choice-link");
      link.append(
        icon("folder"),
        el("strong", null, ws.name),
        el("span", "workspace-kind", ws.remote ? "Remote" : "Local"),
      );
      if (ws.available)
        link.href = "/?workspace=" + encodeURIComponent(ws.name);
      else link.setAttribute("aria-disabled", "true");
      row.append(link, el("p", "workspace-choice-path", ws.path));
      if (ws.available) {
        const browse = el("button", "button", "Choose document folder");
        browse.onclick = () => {
          $("form-dialog").close();
          browseWorkspace(ws.name);
        };
        row.append(browse);
      } else
        row.append(
          el(
            "p",
            "inspector-note",
            "Not mounted — the configured directory is unavailable.",
          ),
        );
      body.append(row);
    }
    dialog(
      "Workspaces",
      body,
      [{ label: "Close", run: (d) => d.close() }],
      true,
    );
  }
  async function browseWorkspace(name, path = "") {
    const response = await fetch(
      "/api/workspace-folders?workspace=" +
        encodeURIComponent(name) +
        "&path=" +
        encodeURIComponent(path),
    );
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail);
    const body = el("div", "workspace-list");
    body.append(el("p", "workspace-choice-path", data.absolutePath));
    const open = el("a", "button primary", "Open this directory");
    open.href =
      "/?workspace=" +
      encodeURIComponent(name) +
      (path ? "&folder=" + encodeURIComponent(path) : "");
    body.append(open);
    if (path && path !== ".") {
      const up = el("button", "button", "Up one level");
      up.onclick = () => {
        $("form-dialog").close();
        browseWorkspace(name, path.split("/").slice(0, -1).join("/"));
      };
      body.append(up);
    }
    for (const folder of data.folders) {
      const row = el("button", "workspace-folder");
      row.append(
        icon("folder"),
        el("span", null, folder.name),
        el("span", "document-count", folder.documentCount),
      );
      row.onclick = () => {
        $("form-dialog").close();
        browseWorkspace(name, folder.path);
      };
      body.append(row);
    }
    dialog(
      "Choose document directory",
      body,
      [{ label: "Close", run: (d) => d.close() }],
      true,
    );
  }
  function nav(name) {
    if (state.nav === name && state.panels?.isShown("explorer")) {
      actions["nav-toggle"]();
      return;
    }
    state.nav = name;
    $("sidebar").dataset.navigationPanel = name;
    const titles = {
      files: "FILES",
      search: "SEARCH",
      outline: "OUTLINE",
      shared: "SHARED CONTENT",
      git: "SOURCE CONTROL",
    };
    $("sidebar-title").textContent = titles[name];
    syncExplorerTitle();
    for (const id of [
      "md-doc-tree",
      "search-panel",
      "outline-panel",
      "shared-panel",
      "git-panel",
    ])
      $(id).hidden =
        (id === "md-doc-tree" && readStorage("rootCollapsed", false)) ||
        id !==
          {
            files: "md-doc-tree",
            search: "search-panel",
            outline: "outline-panel",
            shared: "shared-panel",
            git: "git-panel",
          }[name];
    $("file-filter").hidden = name !== "files";
    document
      .querySelectorAll(".rail-button[data-nav]")
      .forEach((b) => b.classList.toggle("active", b.dataset.nav === name));
    state.panels?.show("explorer");
    if (name === "search") $("workspace-query").focus();
    if (name === "shared") openShared();
    if (name === "git") loadGit().catch((error) => toast(error.message, true));
    applyLayout();
  }
  function applyAppearance() {
    const dark =
      state.appearance === "dark" ||
      (state.appearance === "system" &&
        matchMedia("(prefers-color-scheme: dark)").matches);
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    state.editor?.updateOptions({ theme: dark ? "vs-dark" : "mddoc-light" });
    publishPreview();
    const button = $("appearance-button");
    button
      .querySelector("svg path")
      .setAttribute("d", icons[dark ? "sun" : "moon"]);
    $("appearance-label").textContent = dark ? "Light mode" : "Dark mode";
    button.setAttribute("aria-pressed", String(dark));
    store("appearance", state.appearance);
  }
  function syncExplorerTitle() {
    const title = $("sidebar-title").textContent;
    state.panels?.setTitle("explorer", title.charAt(0) + title.slice(1).toLowerCase());
  }
  // The dock owns geometry; this keeps the studio's own markers in step with it.
  function applyLayout() {
    const panels = state.panels;
    if (!panels) return;
    const bench = $("workbench");
    const preview = panels.isShown("preview");
    const editor = panels.isShown("editor");
    let layout = "split";
    if (!preview) layout = "source";
    else if (!editor || panels.isMaximized("preview")) layout = "preview";
    else {
      const a = panels.box("editor"),
        b = panels.box("preview");
      if (a && b && (b.top >= a.bottom - 2 || a.top >= b.bottom - 2)) layout = "horizontal";
    }
    state.layout = layout;
    if (["split", "horizontal"].includes(layout)) state.lastPreviewLayout = layout;
    for (const value of ["source", "preview", "horizontal"])
      bench.classList.toggle("layout-" + value, layout === value);
    bench.classList.toggle("nav-hidden", !panels.isShown("explorer"));
    $("preview-toggle").setAttribute("aria-pressed", String(preview));
    $("preview-toggle").title = (preview ? "Hide preview" : "Show preview") + " (Ctrl Shift V)";
    $("preview-toggle-label").textContent = preview ? "Hide preview" : "Show preview";
    $("preview-toggle").setAttribute("aria-label", preview ? "Hide preview" : "Show preview");
    state.editor?.layout();
    state.view?.resize();
  }
  function applyLayoutPreset(value) {
    const panels = state.panels;
    if (value === "source") {
      panels.show("editor");
      panels.hide("preview");
    } else if (value === "preview") {
      panels.show("preview");
      panels.hide("editor");
    } else {
      panels.move("preview", "editor", value === "horizontal" ? "bottom" : "right");
    }
    applyLayout();
  }
  async function resetLayout() {
    await state.panels.reset();
    if (state.focusRestore) {
      state.focusRestore = null;
      $("studio").classList.remove("focus");
    }
    syncExplorerTitle();
    applyLayout();
    toast("Layout reset.");
  }
  function setFocusMode(on) {
    const studio = $("studio");
    if (on === studio.classList.contains("focus")) return;
    studio.classList.toggle("focus", on);
    if (on) {
      state.focusRestore = { explorer: state.panels.isShown("explorer") };
      state.panels.hide("explorer");
    } else {
      if (state.focusRestore?.explorer) state.panels.show("explorer");
      state.focusRestore = null;
    }
    applyLayout();
  }
  function insert(kind, value = null) {
    if (!current()) return;
    setEditMode("source");
    const snippets = {
      heading: "## Heading",
      bold: "**text**",
      italic: "*text*",
      list: "- Item\n- Item",
      link: "[Link text](https://example.com)",
      table: "| Column 1 | Column 2 |\n| --- | --- |\n| Value | Value |",
      pagebreak: "\n<!-- pagebreak -->\n",
      mermaid: "\n```mermaid\nflowchart LR\n  A[Start] --> B[Finish]\n```\n",
      form: "?[text: field_name, required]",
      slide:
        "\n<!-- slide: columns -->\n## Slide title\n\nFirst column\n\n<!-- col -->\n\nSecond column\n",
    };
    let text = value ?? snippets[kind] ?? "";
    if (state.editor) {
      const selection = state.editor.getSelection();
      const selected = state.editor.getModel().getValueInRange(selection);
      if (selected && kind === "bold") text = "**" + selected + "**";
      if (selected && kind === "italic") text = "*" + selected + "*";
      state.editor.executeEdits("studio-insert", [
        { range: selection, text, forceMoveMarkers: true },
      ]);
      state.editor.pushUndoStop();
      state.editor.focus();
    } else {
      const input = state.fallback;
      const start = input.selectionStart,
        end = input.selectionEnd;
      input.setRangeText(text, start, end, "end");
      changed(input.value);
      input.focus();
    }
  }
  function chunks(source) {
    const output = [];
    let block = "",
      fenced = false,
      frontmatter = source.startsWith("---\n"),
      first = true;
    for (const line of source.match(/[^\n]*\n|[^\n]+$/g) || []) {
      if (/^\s*```/.test(line)) fenced = !fenced;
      if (frontmatter && line.trim() === "---" && !first) frontmatter = false;
      block += line;
      first = false;
      if (!line.trim() && !fenced && !frontmatter) {
        output.push(block);
        block = "";
      }
    }
    if (block) output.push(block);
    return output;
  }
  function serializeInline(node) {
    if (node.nodeType === Node.TEXT_NODE)
      return node.textContent.replace(/([*_`\[\]\\])/g, "\\$1");
    if (node.nodeType !== Node.ELEMENT_NODE) return "";
    const text = [...node.childNodes].map(serializeInline).join("");
    switch (node.tagName) {
      case "STRONG":
      case "B":
        return "**" + text + "**";
      case "EM":
      case "I":
        return "*" + text + "*";
      case "CODE":
        return "`" + node.textContent + "`";
      case "BR":
        return "\n";
      case "DIV":
      case "P":
        return text + "\n";
      default:
        return text;
    }
  }
  function renderWrite() {
    const buffer = current();
    const container = $("write-editor");
    container.replaceChildren();
    if (!buffer) return;
    state.writeChunks = chunks(buffer.content);
    state.writeChunks.forEach((raw, index) => {
      const trim = raw.trim();
      if (!trim) {
        container.append(el("div", "write-block"));
        return;
      }
      const heading = trim.match(/^(#{1,3})\s+([^\n]+)$/);
      const simple =
        !/[{}\[\]<>|]/.test(trim) &&
        !/^---|^\s*```|^\s*[-*+]\s|^\s*\d+\.|^\s*#(?!#{0,2}\s)/m.test(trim) &&
        !trim.includes("!(");
      if (!simple) {
        const block = el("div", "protected-block");
        const label = el("span", null, "SOURCE BLOCK · CLICK TO EDIT");
        const code = el("div", null, raw.trimEnd());
        block.append(label, code);
        block.setAttribute("role", "button");
        block.tabIndex = 0;
        const select = () => {
          setEditMode("source");
          const line = state.writeChunks
            .slice(0, index)
            .join("")
            .split("\n").length;
          state.editor?.setPosition({ lineNumber: line, column: 1 });
          state.editor?.revealLineInCenter(line);
        };
        block.onclick = select;
        block.onkeydown = (e) => {
          if (e.key === "Enter") select();
        };
        container.append(block);
        return;
      }
      const block = el("div", "write-block");
      const editable = el(heading ? "h" + heading[1].length : "p");
      editable.contentEditable = "true";
      editable.setAttribute("role", "textbox");
      editable.setAttribute(
        "aria-label",
        heading ? "Heading text" : "Paragraph text",
      );
      const html = marked.parseInline(heading ? heading[2] : trim);
      const template = document.createElement("template");
      template.innerHTML = html;
      template.content.querySelectorAll("*").forEach((node) => {
        if (!["STRONG", "EM", "B", "I", "CODE", "BR"].includes(node.tagName))
          node.replaceWith(document.createTextNode(node.textContent));
        else
          [...node.attributes].forEach((attr) =>
            node.removeAttribute(attr.name),
          );
      });
      editable.append(template.content);
      editable.onpaste = (event) => {
        event.preventDefault();
        document.execCommand(
          "insertText",
          false,
          event.clipboardData.getData("text/plain"),
        );
      };
      editable.oninput = () => {
        const suffix = raw.match(/\n*$/)[0];
        state.writeChunks[index] =
          (heading ? heading[1] + " " : "") +
          serializeInline(editable).trimEnd() +
          suffix;
        sourceValue(state.writeChunks.join(""));
      };
      block.append(editable);
      container.append(block);
    });
  }
  function setEditMode(mode) {
    if (mode === "write") closeInlineTemplate();
    state.mode = mode;
    const write = mode === "write" && current()?.type === "md";
    $("write-editor").hidden = !write;
    $("md-doc-monaco").hidden = write;
    document
      .querySelectorAll("[data-edit-mode]")
      .forEach((b) =>
        b.classList.toggle(
          "active",
          b.dataset.editMode === (write ? "write" : "source"),
        ),
      );
    if (write) renderWrite();
    else state.editor?.layout();
  }
  function renderInspector() {
    const container = $("inspector-content");
    container.replaceChildren();
    const data = state.inspection;
    if (!data) {
      container.append(
        el(
          "p",
          "inspector-note",
          "Select a document to inspect its resolved properties and theme.",
        ),
      );
      return;
    }
    document
      .querySelectorAll("[data-inspect]")
      .forEach((b) =>
        b.classList.toggle("active", b.dataset.inspect === state.inspectTab),
      );
    if (state.inspectTab === "properties") {
      const section = el("div", "inspector-section");
      section.append(el("h3", null, "DOCUMENT PROPERTIES"));
      for (const [name, label, type, options] of [
        ["title", "Title", "text"],
        ["author", "Author", "text"],
        ["product", "Product / company", "text"],
        ["version", "Version", "text"],
        ["status", "Status", "text"],
        ["cover_page", "Cover page", "select", ["Inherited", "true", "false"]],
        [
          "pdf_forms",
          "PDF form fields",
          "select",
          ["Inherited", "true", "false"],
        ],
        [
          "body_text_align",
          "Body alignment",
          "select",
          ["Inherited", "left", "justify", "center", "right"],
        ],
      ]) {
        const field = el("div", "property");
        const lbl = el("label", null, label);
        lbl.htmlFor = "prop-" + name;
        field.append(lbl);
        const row = el("div", "property-row");
        const input = el(type === "select" ? "select" : "input", "input");
        input.id = "prop-" + name;
        if (type === "select") {
          for (const value of options) {
            const option = el("option", null, value);
            option.value = value === "Inherited" ? "" : value;
            input.append(option);
          }
          input.value =
            data.merged[name] === undefined ? "" : String(data.merged[name]);
        } else {
          input.type = "text";
          input.value = data.merged[name] ?? "";
        }
        input.onchange = () => setProperty(name, input.value || null);
        row.append(input);
        const reset = el("button", "icon-button small");
        reset.title = "Remove document override";
        reset.setAttribute("aria-label", reset.title);
        reset.append(icon("undo"));
        reset.onclick = () => setProperty(name, null);
        row.append(reset);
        field.append(row);
        const origin = el("span", "provenance");
        origin.append(
          icon("git"),
          document.createTextNode(data.provenance?.[name] || "Default"),
        );
        field.append(origin);
        section.append(field);
      }
      container.append(section);
      const layers = el("div", "inspector-section");
      layers.append(el("h3", null, "CONFIGURATION CASCADE"));
      for (const layer of data.layers || []) {
        const details = el("details", "layer");
        const summary = el("summary", null, layer.file);
        details.append(
          summary,
          el("pre", null, JSON.stringify(layer.values, null, 2)),
        );
        if (layer.file !== "frontmatter") {
          const button = el("button", "dependency-button", "Open source");
          button.onclick = () => openDependency(layer.file);
          details.append(button);
        }
        layers.append(details);
      }
      container.append(layers);
    } else if (state.inspectTab === "theme") {
      container.append(
        el(
          "p",
          "inspector-note",
          "The PDF uses this resolved theme and its local CSS imports. Word formats use their own theme cascade.",
        ),
      );
      const button = el(
        "button",
        "dependency-button",
        data.theme?.source || "Default PDF theme",
      );
      button.prepend(icon("code"));
      button.onclick = () =>
        data.theme?.source
          ? openDependency(data.theme.source)
          : toast("A default theme is applied inside the preview snapshot.");
      container.append(
        button,
        el(
          "pre",
          "theme-source",
          data.theme?.css ||
            "No theme found. The pipeline uses its default theme.",
        ),
      );
      const includes = el("div", "inspector-section");
      includes.append(el("h3", null, "INCLUDED TEMPLATES"));
      for (const item of data.includes || []) {
        const control = el(
          "button",
          "dependency-button",
          item.name + (item.found ? "" : " · missing"),
        );
        control.prepend(icon("file"));
        control.disabled = !item.path;
        control.onclick = () => openDependency(item.path);
        const row = el("div", "include-row");
        const inline = el("button", "text-button", "Inline");
        inline.title = "Replace the include with the template's text in this document";
        inline.disabled = !item.found;
        inline.onclick = () =>
          inlineInclude(item.name).catch((e) => toast(e.message, true));
        row.append(control, inline);
        includes.append(row);
      }
      if (!(data.includes || []).length)
        includes.append(el("p", "inspector-note", "No included templates."));
      container.append(includes);
    } else {
      container.append(
        el(
          "p",
          "inspector-note",
          "Insert document values from _meta.yml and frontmatter. Values resolve when the document is built.",
        ),
      );
      container.append(el("h3", null, "DOCUMENT VALUES"));
      for (const [name, value] of Object.entries(data.merged || {})) {
        if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(name)) continue;
        const card = el("div", "field-card");
        const button = el("button", null, "{{ " + name + " }}");
        button.onclick = () => insert("field", "{{ " + name + " }}");
        card.append(
          button,
          el(
            "p",
            null,
            typeof value === "string" ? value : JSON.stringify(value),
          ),
          el("span", "provenance", data.provenance?.[name] || "Default"),
        );
        container.append(card);
      }
      if (!Object.keys(data.merged || {}).length)
        container.append(
          el(
            "p",
            "inspector-note",
            "Add document values to _meta.yml or document frontmatter.",
          ),
        );
      container.append(
        el("h3", null, "WORD PLACEHOLDERS"),
        el(
          "p",
          "inspector-note",
          "Word placeholders are filled in Word after export. Their optional descriptions come from _merge_fields.yml; they are separate from document metadata.",
        ),
      );
      for (const [name, description] of Object.entries(data.fields || {})) {
        const card = el("div", "field-card");
        const button = el("button", null, "[[" + name + "]]");
        button.onclick = () => insert("field", "[[" + name + "]]");
        card.append(
          button,
          el(
            "p",
            null,
            typeof description === "string"
              ? description
              : JSON.stringify(description),
          ),
        );
        container.append(card);
      }
      if (!Object.keys(data.fields || {}).length)
        container.append(
          el(
            "p",
            "inspector-note",
            "No documented Word placeholders. You can insert [[field_name]] directly in the source.",
          ),
        );
    }
  }
  function openDependency(path) {
    // The server names files outside the workspace by OS path; Windows uses
    // backslashes and a drive letter, so compare in one slash style.
    const slashed = (value) => String(value || "").replace(/\\/g, "/");
    const root = slashed(state.workspace.workspace);
    path = slashed(path);
    if (path.startsWith(root + "/")) path = path.slice(root.length + 1);
    else if (path.startsWith("/") || /^[A-Za-z]:\//.test(path)) {
      const project = slashed(state.workspace.projectRoot);
      if (project && path.startsWith(project + "/"))
        path = "project:" + path.slice(project.length + 1);
      else {
        toast("This inherited file is outside the project.", true);
        return;
      }
    }
    openFile(path).catch((error) => toast(error.message, true));
  }
  async function setProperty(name, value) {
    if (!state.pinned) return;
    const buffer =
      state.buffers.get(state.pinned) || (await openFile(state.pinned));
    const source = buffer.content;
    const match = source.match(/^---\s*\n([\s\S]*?)\n---(?:\n|$)/);
    let yaml = match ? match[1] : "";
    const lines = yaml.split("\n");
    const index = lines.findIndex((line) =>
      new RegExp("^" + name + "\\s*:").test(line),
    );
    if (index >= 0) {
      const old = lines[index].replace(
        new RegExp("^" + name + "\\s*:\\s*"),
        "",
      );
      if (/^[|>&*{\[]/.test(old) || lines[index + 1]?.match(/^\s+\S/)) {
        toast(
          "This property uses structured YAML. Edit it in Source mode to preserve its syntax.",
          true,
        );
        await openFile(buffer.path);
        setEditMode("source");
        return;
      }
      if (value === null) lines.splice(index, 1);
      else
        lines[index] =
          name +
          ": " +
          (["true", "false"].includes(value) ? value : JSON.stringify(value));
    } else if (value !== null)
      lines.push(
        name +
          ": " +
          (["true", "false"].includes(value) ? value : JSON.stringify(value)),
      );
    yaml = lines.filter((line, index) => line !== "" || index > 0).join("\n");
    const next =
      "---\n" + yaml + "\n---\n" + source.slice(match ? match[0].length : 0);
    if (buffer.model) buffer.model.setValue(next);
    buffer.content = next;
    buffer.edited = true;
    if (state.active === buffer.path && state.fallback)
      state.fallback.value = next;
    state.revision++;
    persist();
    if (state.active === buffer.path && state.mode === "write") renderWrite();
    schedulePreview();
  }
  async function exportFile(format) {
    if (!state.pinned) {
      toast("Open a Markdown document first.", true);
      return;
    }
    const path = state.pinned,
      revision = state.revision,
      snapshot = buffers();
    if (
      format === "pdf" &&
      state.artifact &&
      state.artifactPath === path &&
      state.artifactRevision === revision
    ) {
      download(state.artifact);
      return;
    }
    toast(
      "Building " +
        format.toUpperCase() +
        " from your current editing snapshot…",
    );
    const job = await api("/api/preview/jobs", {
      method: "POST",
      body: JSON.stringify({
        path,
        buffers: snapshot,
        format,
        revision,
        client: state.client,
        purpose: "export",
      }),
    });
    let result = job;
    while (["queued", "running"].includes(result.state)) {
      await new Promise((r) => setTimeout(r, 300));
      result = await api("/api/jobs/" + job.id);
    }
    if (result.state !== "succeeded")
      throw new Error(result.error || "Export failed");
    download(result.artifact);
    toast("Export ready: " + result.artifact.filename);
  }
  function download(artifact) {
    const link = el("a");
    link.href =
      artifact.url + (artifact.url.includes("?") ? "&" : "?") + "download=true";
    link.download = artifact.filename;
    document.body.append(link);
    link.click();
    link.remove();
  }
  function option(label, description, iconName, run) {
    const button = el("button", "option-button");
    button.type = "button";
    button.append(icon(iconName));
    const text = el("span");
    text.append(el("strong", null, label), el("small", null, description));
    button.append(text);
    button.onclick = async () => {
      $("form-dialog").close();
      try {
        await run();
      } catch (error) {
        toast(error.message, true);
      }
    };
    return button;
  }
  function exportWorkspace() {
    const body = el("div");
    body.append(
      el(
        "p",
        null,
        "Build every Markdown document in this workspace from the files saved on disk and download a ZIP of all outputs. Unsaved edits in the editor are not included.",
      ),
    );
    const select = el("select", "input");
    for (const [value, label] of [
      ["", "Per-document config (default)"],
      ["pdf", "PDF only"],
      ["docx", "Word only"],
      ["dotx", "Word templates only"],
      ["pptx", "PowerPoint only"],
      ["all", "Every format"],
    ]) {
      const option = el("option", null, label);
      option.value = value;
      select.append(option);
    }
    body.append(el("label", null, "Output formats"));
    body.append(select);
    dialog("Export workspace", body, [
      {
        label: "Start export",
        primary: true,
        run: () => startWorkspaceExport(select.value),
      },
    ]);
  }
  async function startWorkspaceExport(format) {
    let job;
    try {
      job = await api("/api/workspace/export", {
        method: "POST",
        body: JSON.stringify({ format }),
      });
    } catch (error) {
      toast(error.message, true);
      return;
    }
    const body = $("dialog-body");
    const actions = $("dialog-actions");
    const render = (data) => {
      const total = data.total || 0;
      const done = data.done || 0;
      const pct = total ? Math.round((done / total) * 100) : 0;
      body.replaceChildren();
      body.append(el("p", null, "Building the workspace…"));
      const bar = el("div", "progress");
      const fill = el("div", "progress-fill");
      fill.style.width = pct + "%";
      bar.append(fill);
      body.append(bar);
      body.append(
        el(
          "p",
          "progress-label",
          total ? done + " / " + total + " documents" : "Counting documents…",
        ),
      );
    };
    render(job);
    actions.replaceChildren();
    const finish = (node) => {
      actions.append(node);
    };
    const tick = async () => {
      let data;
      try {
        data = await api("/api/workspace/export/" + job.job_id);
      } catch {
        return;
      }
      if (data.state === "succeeded") {
        clearInterval(timer);
        toast("Workspace export ready: " + data.filename);
        body.replaceChildren();
        body.append(el("p", null, "Export complete — " + data.filename));
        const download = () => {
          const link = el("a");
          link.href =
            workspaceUrl("/api/workspace/export/" + job.job_id + "/download");
          link.download = data.filename;
          document.body.append(link);
          link.click();
          link.remove();
        };
        const again = el("button", "button", "Download again");
        again.type = "button";
        again.onclick = download;
        const close = el("button", "button primary", "Done");
        close.type = "button";
        close.onclick = () => $("form-dialog").close();
        finish(again);
        finish(close);
        download();
      } else if (data.state === "failed") {
        clearInterval(timer);
        body.replaceChildren();
        body.append(el("p", "progress-error", data.error || "Export failed"));
        const close = el("button", "button primary", "Close");
        close.type = "button";
        close.onclick = () => $("form-dialog").close();
        finish(close);
      } else {
        render(data);
      }
    };
    const timer = setInterval(tick, 1000);
    tick();
  }
  function exportMenu() {
    const body = el("div");
    body.append(
      el(
        "p",
        null,
        "Export your current document and dependency edits. Exporting does not save source files.",
      ),
    );
    for (const [format, label, description] of [
      ["pdf", "PDF document", "The exact file shown in the output preview"],
      ["docx", "Word document", "Editable DOCX with the Word theme"],
      ["dotx", "Word template", "Template with fillable Word fields"],
      [
        "pptx",
        "PowerPoint deck",
        "Slides from document headings and directives",
      ],
    ])
      body.append(
        option(label, description, "download", () => exportFile(format)),
      );
    body.append(
      el(
        "p",
        "inspector-note",
        "PDF has an exact preview. Word and PowerPoint downloads use their native output engines; their layout may differ.",
      ),
    );
    dialog("Export document", body);
  }
  function layoutMenu() {
    const body = el("div");
    for (const [value, label, description, iconName] of [
      [
        "split",
        "Side by side",
        "Source on the left, final PDF on the right",
        "columns",
      ],
      ["horizontal", "Stacked", "Source above the final PDF", "panel"],
      ["source", "Source only", "More room for authoring", "code"],
      ["preview", "Preview only", "Review the complete document", "file"],
    ])
      body.append(
        option(label, description, iconName, () => applyLayoutPreset(value)),
      );
    body.append(
      option(
        "Reset layout",
        "Put every panel back where it started",
        "refresh",
        () => resetLayout(),
      ),
    );
    dialog("Workspace layout", body);
  }
  // ── Popup menus ──────────────────────────────────────────────────────────
  // Non-modal: opens at an element or a point, closes on click-away or Esc.
  const menuAnchor = () =>
    state.lastActionEl?.isConnected ? state.lastActionEl : { x: 240, y: 110 };
  function popupMenu(anchor, label, entries) {
    $("popup-menu")?.remove();
    const opener = document.activeElement;
    const body = el("div", "insert-submenu");
    body.id = "popup-menu";
    // "manual": a right-click opens this on mouse-down on some platforms, and the
    // following mouse-up would light-dismiss an "auto" popover straight away.
    body.setAttribute("popover", "manual");
    body.setAttribute("role", "menu");
    body.setAttribute("aria-label", label);
    for (const [title, description, iconName, run] of entries)
      body.append(option(title, description, iconName, run));
    const items = [...body.querySelectorAll("button")];
    items.forEach((button) => {
      button.setAttribute("role", "menuitem");
      button.tabIndex = -1;
      button.addEventListener("click", () => body.hidePopover(), { capture: true });
    });
    body.onkeydown = (event) => {
      const index = items.indexOf(document.activeElement);
      let next;
      if (event.key === "ArrowDown") next = (index + 1) % items.length;
      else if (event.key === "ArrowUp") next = (index - 1 + items.length) % items.length;
      else if (event.key === "Home") next = 0;
      else if (event.key === "End") next = items.length - 1;
      else if (event.key === "Escape" || event.key === "Tab") {
        body.hidePopover();
        opener?.focus?.();
        if (event.key === "Escape") event.preventDefault();
        return;
      } else return;
      event.preventDefault();
      items[next].focus();
    };
    const dismiss = (event) => {
      if (!body.contains(event.target)) body.hidePopover();
    };
    document.addEventListener("pointerdown", dismiss, true);
    body.addEventListener("toggle", () => {
      if (body.matches(":popover-open")) return;
      document.removeEventListener("pointerdown", dismiss, true);
      body.remove();
    });
    document.body.append(body);
    body.showPopover();
    const rect = anchor.getBoundingClientRect
      ? anchor.getBoundingClientRect()
      : { left: anchor.x, right: anchor.x, top: anchor.y, bottom: anchor.y };
    body.style.left =
      Math.max(8, Math.min(rect.left, window.innerWidth - body.offsetWidth - 8)) + "px";
    body.style.top =
      (rect.bottom + body.offsetHeight + 8 <= window.innerHeight
        ? rect.bottom + 6
        : Math.max(8, rect.top - body.offsetHeight - 6)) + "px";
    items[0].focus();
  }

  // ── Which folder new files go to ─────────────────────────────────────────
  // The last folder clicked in the tree, else the open document's folder.
  // Opening a file moves it to that file's folder.
  const importDirOf = (path) =>
    path.includes("/") ? path.slice(0, path.lastIndexOf("/") + 1) : "";
  const targetDir = () =>
    state.targetFolder != null
      ? state.targetFolder
        ? state.targetFolder + "/"
        : ""
      : importDirOf(state.active ?? "");
  function markTargetFolder() {
    for (const row of document.querySelectorAll("summary[data-folder]"))
      row.classList.toggle(
        "target",
        !!state.folderPicked && row.dataset.folder === state.targetFolder,
      );
  }
  function pickFolder(path) {
    state.targetFolder = path;
    state.folderPicked = true;
    markTargetFolder();
  }
  // Paths already in the workspace; a taken name gets the next free "-2" style one.
  const importTaken = () => new Set(state.files.map((file) => file.path));
  function freeImportPath(path, taken) {
    if (!taken.has(path)) return path;
    const [, base, ext = ""] = path.match(/^(.*?)(\.[^./]+)?$/);
    for (let n = 2; ; n++) if (!taken.has(`${base}-${n}${ext}`)) return `${base}-${n}${ext}`;
  }

  // ── New document / folder ────────────────────────────────────────────────
  const SCAFFOLDS = [
    ["report", "Report", "Cover page, PDF and Word output", "file"],
    ["form", "Fillable form", "Interactive PDF form fields", "edit"],
    ["deck", "Slide deck", "PowerPoint slides", "columns"],
    ["blank", "Blank document", "Just a heading", "file-plus"],
  ];
  function scaffold(kind, title) {
    return {
      report: `---\ntitle: ${JSON.stringify(title)}\noutputs: [pdf, docx]\ncover_page: true\n---\n\n# ${title}\n\n## Overview\n\nStart writing your report here.\n`,
      form: `---\ntitle: ${JSON.stringify(title)}\npdf_forms: true\n---\n\n# ${title}\n\n## Contact details\n\nName: ?[text: contact_name, required]\n\nEmail: ?[email: email, required]\n`,
      deck: `---\ntitle: ${JSON.stringify(title)}\noutputs: [pptx]\nslide_size: "16:9"\n---\n\n# ${title}\n\n## First slide\n\n- First point\n- Second point\n`,
      blank: `# ${title}\n\n`,
    }[kind];
  }
  // ── Inline create and rename in the tree (as VS Code's Explorer does) ────
  // One editable row at a time: { mode: "file" | "folder" | "rename", dir, path, kind }.
  // Enter confirms, Escape cancels, and moving focus away confirms a non-empty name.
  const dirOf = (path) => (path.includes("/") ? path.slice(0, path.lastIndexOf("/")) : "");
  const joinPath = (dir, name) => (dir ? dir + "/" + name : name);
  const extensionOf = (name) => (name.lastIndexOf(".") > 0 ? name.slice(name.lastIndexOf(".")) : "");
  const stemLength = (name) => (extensionOf(name) ? name.length - extensionOf(name).length : name.length);
  const targetFolder = () => targetDir().replace(/\/$/, "");
  function treeEntries() {
    const paths = new Set(state.files.map((file) => file.path));
    const walk = (nodes) =>
      nodes.forEach((node) => {
        if (node.type === "dir") {
          paths.add(node.path);
          walk(node.children || []);
        }
      });
    walk(state.tree);
    return paths;
  }
  // The name the server receives: a new document without an extension becomes .md.
  const inlineFinalName = (edit, name) =>
    edit.mode === "file" && !extensionOf(name) ? name + ".md" : name;
  function inlineProblem(edit, raw) {
    const name = raw.trim();
    if (!name) return "A file or folder name must be provided.";
    if (/[\\/]/.test(name)) return "Enter a name without folder separators.";
    if (name.startsWith(".")) return "Names starting with a dot are hidden from the workspace.";
    const final = inlineFinalName(edit, name);
    if (edit.mode === "file" && ![".md", ".css", ".yml", ".yaml"].includes(extensionOf(final).toLowerCase()))
      return "Use a Markdown (.md), YAML (.yml) or CSS (.css) name.";
    const dir = edit.mode === "rename" ? dirOf(edit.path) : edit.dir;
    const path = joinPath(dir, final);
    if (path !== edit.path && treeEntries().has(path))
      return `A file or folder ${final} already exists at this location. Choose a different name.`;
    return "";
  }
  // Opens the Files view and the folders down to `dir`, so the row can be shown.
  function revealInTree(dir) {
    if (state.panels && !state.panels.isShown("explorer")) {
      state.panels.show("explorer");
      applyLayout();
    }
    if (state.nav !== "files") nav("files");
    store("rootCollapsed", false);
    store("treeSections", {});
    $("file-filter").value = "";
    const folders = new Set(readStorage("folders", []));
    const parts = dir ? dir.split("/") : [];
    parts.forEach((_, i) => folders.add(parts.slice(0, i + 1).join("/")));
    store("folders", [...folders]);
  }
  function inlineRow(edit) {
    const row = el("div", "tree-inline");
    const line = el("div", "tree-inline-line");
    line.append(
      icon(edit.mode === "folder" || edit.folder ? "folder" : edit.mode === "rename" ? "edit" : "markdown"),
    );
    const input = el("input", "input tree-inline-input");
    input.value = edit.value;
    input.spellcheck = false;
    input.autocomplete = "off";
    input.setAttribute(
      "aria-label",
      edit.mode === "folder" ? "New folder name" : edit.mode === "file" ? "New document name" : "Rename " + edit.path,
    );
    const message = el("div", "tree-inline-message");
    message.setAttribute("role", "alert");
    message.hidden = true;
    const showProblem = (text) => {
      message.textContent = text;
      message.hidden = !text;
      input.setAttribute("aria-invalid", String(!!text));
    };
    input.oninput = () => {
      edit.value = input.value;
      showProblem(input.value.trim() ? inlineProblem(edit, input.value) : "");
    };
    input.onkeydown = (event) => {
      event.stopPropagation();
      if (event.key === "Enter") {
        event.preventDefault();
        commitInlineEdit(edit, false);
      } else if (event.key === "Escape") {
        event.preventDefault();
        endInlineEdit(edit);
      }
    };
    input.onblur = () => {
      // A dialog this edit opened (the extension warning) takes focus without ending it.
      if (state.inlineEdit === edit && !edit.busy) commitInlineEdit(edit, true);
    };
    line.append(input);
    row.append(line, message);
    edit.input = input;
    edit.showProblem = showProblem;
    return row;
  }
  function selectStem(edit) {
    const input = edit.input;
    if (!input?.isConnected) return;
    input.focus();
    // Folders select the whole name; files only the part before the extension.
    input.setSelectionRange(
      0,
      edit.mode === "folder" || edit.folder ? input.value.length : stemLength(input.value),
    );
  }
  function startInlineEdit(edit) {
    if (state.inlineEdit) endInlineEdit(state.inlineEdit, false);
    revealInTree(edit.mode === "rename" ? dirOf(edit.path) : edit.dir);
    edit.value ??= "";
    state.inlineEdit = edit;
    renderTree();
    if (!edit.input?.isConnected) {
      state.inlineEdit = null;
      renderTree();
      toast("That folder is not in the file tree. Refresh the files and try again.", true);
      return;
    }
    edit.input.scrollIntoView({ block: "nearest" });
    selectStem(edit);
  }
  // Leaves inline editing; returns keyboard focus to the tree unless told not to.
  function endInlineEdit(edit, refocus = true, focusPath = null) {
    if (state.inlineEdit !== edit) return;
    state.inlineEdit = null;
    renderTree();
    if (refocus)
      focusTreeRow(focusPath ?? (edit.mode === "rename" ? edit.path : edit.dir));
  }
  function focusTreeRow(path) {
    const rows = [...$("md-doc-tree").querySelectorAll("button.tree-file, summary[data-folder]")];
    const row = rows.find((node) => (node.dataset.path ?? node.dataset.folder) === path);
    (row || $("tree-root-toggle")).focus();
  }
  async function commitInlineEdit(edit, fromBlur) {
    if (state.inlineEdit !== edit || edit.busy) return;
    const name = edit.input.value.trim();
    if (!name || (edit.mode === "rename" && name === basenameOf(edit.path))) {
      if (!name && !fromBlur) {
        edit.showProblem(inlineProblem(edit, name));
        return;
      }
      endInlineEdit(edit, !fromBlur);
      return;
    }
    const problem = inlineProblem(edit, name);
    if (problem) {
      if (fromBlur) {
        endInlineEdit(edit, false);
        toast(problem, true);
      } else edit.showProblem(problem);
      return;
    }
    edit.busy = true;
    try {
      if ((await applyInlineEdit(edit, name)) === false) {
        edit.busy = false;
        if (state.inlineEdit === edit) selectStem(edit);
      }
    } catch (error) {
      edit.busy = false;
      if (state.inlineEdit !== edit) toast(error.message, true);
      else if (fromBlur) {
        endInlineEdit(edit, false);
        toast(error.message, true);
      } else {
        edit.showProblem(error.message);
        selectStem(edit);
      }
    }
  }
  const basenameOf = (path) => path.split("/").pop();
  const fileBusy = (path) =>
    state.buffers.has(path) && (dirty(state.buffers.get(path)) || state.buffers.get(path).saving);
  async function applyInlineEdit(edit, name) {
    const post = (body) => api("/api/files/action", { method: "POST", body: JSON.stringify(body) });
    if (edit.mode === "folder") {
      const path = joinPath(edit.dir, name);
      await post({ action: "folder", path });
      state.inlineEdit = null;
      pickFolder(path);
      await loadTree();
      focusTreeRow(path);
      return true;
    }
    if (edit.mode === "file") {
      const final = inlineFinalName(edit, name);
      const path = joinPath(edit.dir, final);
      const title = final.slice(0, stemLength(final)).replace(/[-_]/g, " ");
      const content = extensionOf(final).toLowerCase() === ".md" ? scaffold(edit.kind || "blank", title) : "";
      await post({ action: "new", path, content });
      state.inlineEdit = null;
      await loadTree();
      await openFile(path);
      return true;
    }
    if (edit.folder) return renameFolder(edit, name);
    const before = extensionOf(basenameOf(edit.path));
    const after = extensionOf(name);
    if (before.toLowerCase() !== after.toLowerCase()) {
      const change = after ? `from ${before || "no extension"} to ${after}` : `by removing ${before}`;
      const keep = await confirmDialog(
        "Change the file extension?",
        `Renaming ${basenameOf(edit.path)} to ${name} changes its type ${change}. ` +
          "md-doc builds only .md documents, and the file may open differently.",
        [
          { label: "Cancel", value: false },
          { label: after ? `Use ${after}` : `Remove ${before}`, value: true, primary: true },
        ],
      );
      if (!keep) return false;
    }
    if (fileBusy(edit.path)) throw new Error("Save or close this file before renaming it.");
    const destination = joinPath(dirOf(edit.path), name);
    await post({ action: "rename", path: edit.path, destination });
    state.inlineEdit = null;
    const wasOpen = state.buffers.has(edit.path);
    if (wasOpen) await closeFile(edit.path);
    await loadTree();
    if (wasOpen) await openFile(destination, null, false, false);
    focusTreeRow(destination);
    return true;
  }
  // ── Folders: rename and delete ───────────────────────────────────────────
  const insideFolder = (folder, path) => path.startsWith(folder + "/");
  const openInside = (folder) => [...state.buffers.keys()].filter((path) => insideFolder(folder, path));
  // The top-level folders of a multi-workspace tree are workspaces, not folders.
  const isWorkspaceRoot = (path) =>
    !path || state.tree.some((node) => node.workspace && node.path === path);
  async function renameFolder(edit, name) {
    const from = edit.path;
    if (openInside(from).some(fileBusy))
      throw new Error("Save or close the files in this folder before renaming it.");
    const to = joinPath(dirOf(from), name);
    await api("/api/files/action", {
      method: "POST",
      body: JSON.stringify({ action: "rename", path: from, destination: to }),
    });
    state.inlineEdit = null;
    const moved = (path) => (path === from || insideFolder(from, path) ? to + path.slice(from.length) : path);
    store("folders", readStorage("folders", []).map(moved));
    if (state.targetFolder != null) state.targetFolder = moved(state.targetFolder);
    await loadTree();
    await moveOpenBuffers(from, to);
    focusTreeRow(to);
    return true;
  }
  // Open tabs follow a renamed folder. They are all saved (renaming waits for that),
  // so each is simply read again from its new path.
  async function moveOpenBuffers(from, to) {
    const paths = openInside(from);
    if (!paths.length) return;
    const moved = (path) => to + path.slice(from.length);
    const active = paths.includes(state.active) ? state.active : null;
    if (active) state.active = null;
    for (const path of paths) {
      const old = state.buffers.get(path);
      state.buffers.delete(path);
      old.model?.dispose();
      try {
        const buffer = await loadBuffer(moved(path));
        buffer.edited = old.edited;
        buffer.tabHidden = old.tabHidden;
        buffer.viewState = old.viewState;
      } catch {
        /* gone from disk meanwhile: its tab closes */
      }
    }
    if (state.pinned && paths.includes(state.pinned)) {
      state.pinned = moved(state.pinned);
      state.revision++;
      schedulePreview();
    }
    if (active) await openFile(moved(active), null, false, false);
    persist();
    renderTree();
  }
  function renameFolderInline(path) {
    if (isWorkspaceRoot(path)) {
      toast("Workspaces are renamed in the workspace settings, not in the tree.", true);
      return;
    }
    if (openInside(path).some(fileBusy)) {
      toast("Save or close the files in this folder before renaming it.", true);
      return;
    }
    startInlineEdit({ mode: "rename", path, folder: true, value: basenameOf(path) });
  }
  async function restoreFromTrash(path, id) {
    await api("/api/files/action", {
      method: "POST",
      body: JSON.stringify({ action: "restore", path, destination: id }),
    });
    await loadTree();
  }
  // Delete on a folder: confirm, move the whole folder to trash, offer Undo.
  async function trashFolder(path) {
    if (isWorkspaceRoot(path)) {
      toast("A workspace cannot be moved to trash from the editor.", true);
      return;
    }
    const busy = () => openInside(path).some(fileBusy);
    if (busy()) {
      toast("Save or close the files in this folder before moving it to trash.", true);
      return;
    }
    const count = state.files.filter((file) => insideFolder(path, file.path)).length;
    const choice = await confirmDialog(
      "Move folder to trash?",
      `${path} and everything in it (${count} ${count === 1 ? "file" : "files"}) will be moved ` +
        "to the editor trash. Restore it from Show trash in the Files menu (kept for 30 days).",
      [
        { label: "Cancel", value: false },
        { label: "Move to trash", value: true, danger: true },
      ],
    );
    if (!choice) return;
    if (busy()) {
      toast("A file in this folder changed while the dialog was open. Save or close it first.", true);
      return;
    }
    const result = await api("/api/files/action", {
      method: "POST",
      body: JSON.stringify({ action: "trash", path }),
    });
    // The active tab closes last, so closing it never opens another doomed tab.
    const doomed = openInside(path).sort((a, b) => (a === state.active) - (b === state.active));
    for (const open of doomed) if (state.buffers.has(open)) await closeFile(open);
    if (state.targetFolder != null && (state.targetFolder === path || insideFolder(path, state.targetFolder)))
      state.targetFolder = dirOf(path);
    await loadTree();
    toast("Moved folder to trash", false, {
      label: "Undo",
      run: () => restoreFromTrash(path, result.restore).catch((error) => toast(error.message, true)),
    });
  }
  const focusEditor = () => state.panels?.focusPanel("editor");
  function renameInline(path) {
    if (fileBusy(path)) {
      toast("Save or close this file before renaming it.", true);
      return;
    }
    startInlineEdit({ mode: "rename", path, value: basenameOf(path) });
  }
  // New documents are created inline: pick a kind, then name it in the tree.
  function createDocument(kind, dir = targetFolder()) {
    const name = basenameOf(freeImportPath(joinPath(dir, "untitled.md"), treeEntries()));
    startInlineEdit({ mode: "file", dir, kind, value: name });
  }
  function newFolderInline(dir = targetFolder()) {
    startInlineEdit({ mode: "folder", dir, value: "" });
  }
  const newDocumentMenu = (anchor = menuAnchor(), dir = targetFolder()) =>
    popupMenu(
      anchor,
      "New document",
      SCAFFOLDS.map(([kind, label, description, iconName]) => [
        label,
        description,
        iconName,
        () => createDocument(kind, dir),
      ]),
    );
  // _meta.yml is never created behind the user's back: this is the explicit way.
  async function folderSettings(dir) {
    const path = joinPath(dir, "_meta.yml");
    if (!state.files.some((file) => file.path === path)) {
      await api("/api/files/action", {
        method: "POST",
        body: JSON.stringify({
          action: "new",
          path,
          content: "# Settings inherited by documents in this folder\n",
        }),
      });
      await loadTree();
    }
    await openFile(path);
  }
  // The actions every folder offers, in the toolbar's order.
  function folderEntries(path, anchor = menuAnchor()) {
    const hasSettings = state.files.some((file) => file.path === joinPath(path, "_meta.yml"));
    return [
      ["New document…", "Choose a kind, then name it here", "file-plus", () => newDocumentMenu(anchor, path)],
      ["New folder", "Name it here in the tree", "folder-plus", () => newFolderInline(path)],
      [
        "Import documents here",
        "Word, PowerPoint, Excel, HTML or PDF",
        "upload",
        () => chooseImportFiles((files) => importFiles(files, path ? path + "/" : "")),
      ],
      [
        hasSettings ? "Open folder settings" : "Add folder settings",
        hasSettings ? "Edit this folder's _meta.yml" : "Create _meta.yml for documents in this folder",
        "settings",
        () => folderSettings(path),
      ],
      ["Refresh files", "Reload the tree from disk", "refresh", () => loadTree()],
      ["Show trash", "Restore deleted files and folders", "trash", () => showTrash()],
    ];
  }
  function folderMenu(path, event) {
    pickFolder(path);
    const anchor = "clientX" in event ? { x: event.clientX, y: event.clientY } : event;
    const own = isWorkspaceRoot(path)
      ? []
      : [
          ["Rename", "Edit the name in place (F2)", "edit", () => renameFolderInline(path)],
          [
            "Move to trash",
            "The folder and everything in it (Delete)",
            "trash",
            () => trashFolder(path).catch((error) => toast(error.message, true)),
          ],
        ];
    popupMenu(anchor, "Folder actions", [...folderEntries(path, anchor), ...own]);
  }

  // ── Import ───────────────────────────────────────────────────────────────
  // No dialogs: pick files, they are converted and saved straight away, the first
  // opens in the editor, and a toast reports what happened with an Undo.
  const IMPORT_TYPES = ".docx,.dotx,.pptx,.xlsx,.html,.htm,.pdf";
  const importOption = (name) => readStorage("import-" + name, true);
  const importStem = (name) =>
    name
      .replace(/\.[^.]+$/, "")
      .replace(/[^A-Za-z0-9_-]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .toLowerCase() || "import";
  const stripImportImages = (markdown) =>
    markdown.replace(/!\[[^\]]*\]\(import-image-\d+\.\w+\)\n*/g, "");
  function fileToBase64(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result.split(",")[1]);
      reader.onerror = () => reject(new Error("The file could not be read"));
      reader.readAsDataURL(file);
    });
  }
  function chooseImportFiles(onFiles) {
    const input = $("import-file-input");
    input.accept = IMPORT_TYPES;
    input.value = "";
    input.onchange = () => {
      const files = [...input.files];
      if (files.length) onFiles(files).catch((error) => toast(error.message, true));
    };
    input.click();
  }
  function explainImportError(error) {
    return error.status === 404 && error.message === "Not Found"
      ? "This editor server does not have the import feature. Update md-doc-pipeline and md-doc-web-editor, then restart md-doc-edit."
      : error.message;
  }
  async function convertForImport(file) {
    try {
      return await api("/api/import", {
        method: "POST",
        body: JSON.stringify({ name: file.name, data: await fileToBase64(file), images: true }),
      });
    } catch (error) {
      throw new Error(`${file.name}: ${explainImportError(error)}`);
    }
  }
  // Saves each extracted image under <dir>assets/ and returns the Markdown pointing
  // at the stored files (collisions get a numeric suffix). Stored paths go in `created`.
  async function storeImportedImages(markdown, images, dir, stem, created) {
    for (const image of images) {
      const ext = image.name.split(".").pop();
      const base = image.name.replace(/^import-image-/, "").replace(/\.\w+$/, "");
      let stored = null;
      for (let attempt = 1; attempt <= 50 && !stored; attempt++) {
        const name = `${stem}-${base}${attempt > 1 ? "-" + attempt : ""}.${ext}`;
        try {
          await api("/api/assets", {
            method: "POST",
            body: JSON.stringify({ path: `${dir}assets/${name}`, data: image.data }),
          });
          stored = name;
          created.push(`${dir}assets/${name}`);
        } catch (error) {
          if (!/already exists/.test(error.message)) throw error;
        }
      }
      if (!stored) throw new Error("Could not find a free filename for " + image.name);
      markdown = markdown.split(`](${image.name})`).join(`](assets/${stored})`);
    }
    return markdown;
  }
  // Appends the fields that _merge_fields.yml does not already describe.
  async function addMergeFields(dir, fields) {
    // fields: [[name, source file]]
    const path = dir + "_merge_fields.yml";
    let existing = null;
    try {
      existing = await api("/api/file?path=" + encodeURIComponent(path));
    } catch (error) {
      if (error.status !== 404) throw error;
    }
    const known = new Set(
      [...(existing?.content ?? "").matchAll(/^([\w]+)\s*:/gm)].map((m) => m[1]),
    );
    const missing = fields.filter(([name]) => !known.has(name));
    if (!missing.length) return { added: 0, created: false };
    const lines = missing.map(([name, source]) => `${name}: Imported from ${source}\n`).join("");
    if (existing) {
      await api("/api/file", {
        method: "PUT",
        body: JSON.stringify({
          path,
          content: existing.content.replace(/\n*$/, "\n") + lines,
          revision: existing.revision,
        }),
      });
    } else {
      await api("/api/files/action", {
        method: "POST",
        body: JSON.stringify({ action: "new", path, content: lines }),
      });
    }
    return { added: missing.length, created: !existing };
  }
  async function importFiles(files, folder = targetDir()) {
    const useImages = importOption("images");
    const useFrontmatter = importOption("frontmatter");
    const useFields = importOption("fields");
    const taken = importTaken();
    const created = []; // everything written, for Undo
    const done = [];
    const failed = [];
    const fieldsByDir = new Map();
    if (files.length > 1) toast(`Importing ${files.length} files…`);
    for (const file of files) {
      try {
        const result = await convertForImport(file);
        const wanted = `${folder}${importStem(file.name)}.md`;
        const path = freeImportPath(wanted, taken);
        taken.add(path);
        let markdown = result.markdown;
        markdown = useImages
          ? await storeImportedImages(markdown, result.images, folder, importStem(file.name), created)
          : stripImportImages(markdown);
        if (useFrontmatter) markdown = result.frontmatter + markdown;
        await api("/api/files/action", {
          method: "POST",
          body: JSON.stringify({ action: "new", path, content: markdown.trimEnd() + "\n" }),
        });
        created.push(path);
        done.push({ path, renamed: path !== wanted });
        const entry = fieldsByDir.get(folder) ?? new Map();
        result.fields.forEach((name) => entry.has(name) || entry.set(name, file.name));
        fieldsByDir.set(folder, entry);
      } catch (error) {
        failed.push(error.message);
      }
    }
    let added = 0;
    if (useFields && done.length) {
      for (const [dir, entry] of fieldsByDir) {
        if (!entry.size) continue;
        const result = await addMergeFields(dir, [...entry]);
        added += result.added;
        if (result.created) created.push(dir + "_merge_fields.yml");
      }
    }
    await loadTree();
    if (done.length) await openFile(done[0].path);
    if (done.length) {
      const renamed = done.filter((item) => item.renamed);
      toast(
        (done.length === 1 ? "Imported " + done[0].path : `Imported ${done.length} documents`) +
          (renamed.length ? ` (${renamed.length} renamed: name was taken)` : "") +
          (added ? ` · ${added} merge field${added === 1 ? "" : "s"} added` : ""),
        false,
        { label: "Undo", run: () => undoImport(created) },
      );
    }
    if (failed.length) toast(failed.join("; "), true);
  }
  // Moves everything an import wrote to the trash (recoverable from Trash).
  async function undoImport(created) {
    if (created.some((path) => state.buffers.has(path) && dirty(state.buffers.get(path)))) {
      toast("Save or close the imported documents before undoing.", true);
      return;
    }
    for (const path of created) {
      try {
        await api("/api/files/action", { method: "POST", body: JSON.stringify({ action: "trash", path }) });
        if (state.buffers.has(path)) await closeFile(path);
      } catch {
        /* already gone */
      }
    }
    await loadTree();
    toast("Import undone");
  }
  // Inserts the converted Markdown at the cursor of the open document.
  async function importIntoDocument(files) {
    if (current()?.type !== "md") throw new Error("Open a Markdown document to import into.");
    const dir = importDirOf(state.active);
    const useImages = importOption("images");
    const parts = [];
    const failed = [];
    const fields = new Map();
    const created = [];
    for (const file of files) {
      try {
        const result = await convertForImport(file);
        parts.push(
          (useImages
            ? await storeImportedImages(result.markdown, result.images, dir, importStem(file.name), created)
            : stripImportImages(result.markdown)
          ).trim(),
        );
        result.fields.forEach((name) => fields.has(name) || fields.set(name, file.name));
      } catch (error) {
        failed.push(error.message);
      }
    }
    if (parts.length) {
      if (state.mode === "write") setEditMode("source");
      state.editor.executeEdits("import", [
        {
          range: state.editor.getSelection(),
          text: parts.join("\n\n") + "\n",
          forceMoveMarkers: true,
        },
      ]);
      state.editor.focus();
      let added = 0;
      if (importOption("fields") && fields.size) added = (await addMergeFields(dir, [...fields])).added;
      if (created.length || added) await loadTree();
      toast(
        "Imported at the cursor (Ctrl Z undoes it)" +
          (added ? ` · ${added} merge field${added === 1 ? "" : "s"} added` : ""),
      );
    }
    if (failed.length) toast(failed.join("; "), true);
  }
  // Drop files on a folder in the tree to import there, or on the editor to insert.
  function wireImportDrop() {
    const hasFiles = (event) => event.dataTransfer?.types.includes("Files");
    const clearDrop = () =>
      document.querySelectorAll(".drop-target").forEach((n) => n.classList.remove("drop-target"));
    const sidebar = $("sidebar");
    sidebar.addEventListener("dragover", (event) => {
      if (!hasFiles(event)) return;
      event.preventDefault();
      clearDrop();
      event.target.closest("summary[data-folder]")?.classList.add("drop-target");
    });
    sidebar.addEventListener("dragleave", (event) => {
      if (!sidebar.contains(event.relatedTarget)) clearDrop();
    });
    sidebar.addEventListener("drop", (event) => {
      if (!hasFiles(event)) return;
      event.preventDefault();
      clearDrop();
      const folder = event.target.closest("summary[data-folder]")?.dataset.folder;
      const file = event.target.closest("button.tree-file")?.dataset.path;
      const dir = folder != null ? (folder ? folder + "/" : "") : file ? importDirOf(file) : targetDir();
      importFiles([...event.dataTransfer.files], dir).catch((error) => toast(error.message, true));
    });
    const editor = $("md-doc-monaco");
    editor.addEventListener("dragover", (event) => hasFiles(event) && event.preventDefault(), true);
    editor.addEventListener(
      "drop",
      (event) => {
        if (!hasFiles(event)) return;
        event.preventDefault();
        event.stopPropagation();
        importIntoDocument([...event.dataTransfer.files]).catch((error) => toast(error.message, true));
      },
      true,
    );
  }
  // The same actions as the toolbar and the keyboard (F2, Delete), on one menu.
  function fileActions(path = state.active, anchor = menuAnchor()) {
    const entries = [];
    if (path) {
      entries.push(["Open", "Show it in the editor (Enter)", "file", () => openFile(path)]);
      for (const [action, label, description, iconName] of [
        ["rename", "Rename", "Edit the name in place (F2)", "edit"],
        ["move", "Move to…", "Choose a destination folder", "folder"],
        ["duplicate", "Duplicate", "Make a separate copy of this file", "copy"],
        ["trash", "Move to trash", "Undo from the confirmation toast (Delete)", "trash"],
      ])
        entries.push([label, description, iconName, () => fileAction(action, path)]);
    }
    const folder = path ? dirOf(path) : targetFolder();
    popupMenu(anchor, "File actions", [...entries, ...folderEntries(folder, anchor)]);
  }
  async function fileAction(action, path) {
    if (action === "rename") return renameInline(path);
    const move = action === "move";
    const unavailable = () => state.buffers.has(path) &&
      (dirty(state.buffers.get(path)) || state.buffers.get(path).saving);
    if (unavailable()) {
      toast(
        "Save or close this file before moving, duplicating or deleting it.",
        true,
      );
      return;
    }
    if (action === "trash") {
      const choice = await confirmDialog(
        "Move file to trash?",
        path +
          " will be moved to the editor trash. Restore it from Show trash in the Files menu (kept for 30 days).",
        [
          { label: "Cancel", value: false },
          { label: "Move to trash", value: true, danger: true },
        ],
      );
      if (!choice) return;
      if (unavailable()) {
        toast("The file changed while the dialog was open. Save or close it first.", true);
        return;
      }
      const result = await api("/api/files/action", {
        method: "POST",
        body: JSON.stringify({ action, path }),
      });
      if (state.buffers.has(path)) await closeFile(path);
      await loadTree();
      toast("Moved to trash", false, {
        label: "Undo",
        run: () => restoreFromTrash(path, result.restore).catch((error) => toast(error.message, true)),
      });
      return;
    }
    const parent = path.includes("/") ? path.slice(0, path.lastIndexOf("/")) : "";
    const basename = path.split("/").pop();
    const folders = [""];
    const walk = (nodes) => nodes.forEach((node) => {
      if (node.type === "dir") { folders.push(node.path); walk(node.children || []); }
    });
    walk(state.tree);
    const fileOperation = move ? "rename" : action;
    dialog(
      move ? "Move file" : "Duplicate file",
      move
        ? `<p>Choose a destination folder. Relative references may need updating after a move.</p><label for="file-folder">Destination folder</label><select class="input" id="file-folder">${folders.map((folder) => `<option value="${escape(folder)}" ${folder === parent ? "selected" : ""}>${escape(folder || "Workspace root")}</option>`).join("")}</select><label for="file-name">File name</label><input class="input" id="file-name" value="${escape(basename)}">`
        : `<label for="file-destination">Copy name</label><input class="input" id="file-destination" value="${escape(path)}">`,
      [
        { label: "Cancel", run: (d) => d.close() },
        {
          label: move ? "Move file" : "Duplicate",
          primary: true,
          run: async (d) => {
            let destination;
            if (move) {
              const name = $("file-name").value.trim();
              if (!name || name.includes("/") || name === "." || name === "..") throw new Error("Enter a file name without folder separators");
              const folder = $("file-folder").value;
              destination = [folder, name].filter(Boolean).join("/");
            } else destination = $("file-destination").value.trim();
            if (unavailable()) {
              toast("The file changed while the dialog was open. Save or close it first.", true);
              return;
            }
            await api("/api/files/action", {
              method: "POST",
              body: JSON.stringify({ action: fileOperation, path, destination }),
            });
            if (fileOperation === "rename" && state.buffers.has(path))
              await closeFile(path);
            d.close();
            await loadTree();
            await openFile(destination);
          },
        },
      ],
    );
  }
  // Explorer keys. Bound to the tree element, so they act only while a tree row has
  // focus and never while typing in the source or Write editor.
  function treeRows() {
    return [...$("md-doc-tree").querySelectorAll("button.tree-file, summary[data-folder]")].filter(
      (row) => row.offsetParent !== null,
    );
  }
  function treeKeydown(event) {
    if (event.target.closest(".tree-inline")) return;
    const row = event.target.closest("button.tree-file, summary[data-folder]");
    if (!row) return;
    const file = row.dataset.path;
    const folder = row.dataset.folder;
    const modifier = event.ctrlKey || event.metaKey || event.altKey;
    const key = event.key;
    const take = () => {
      event.preventDefault();
      event.stopPropagation();
    };
    if (key === "F2" && !modifier && !event.shiftKey) {
      take();
      if (file) renameInline(file);
      else renameFolderInline(folder);
    } else if ((key === "Delete" && !modifier) || (key === "Backspace" && event.metaKey)) {
      take();
      const index = treeRows().indexOf(row);
      const target = file ?? folder;
      (file ? fileAction("trash", file) : trashFolder(folder))
        .then(() => {
          if (treeEntries().has(target)) return focusTreeRow(target);
          const rows = treeRows();
          rows[Math.min(index, rows.length - 1)]?.focus();
        })
        .catch((error) => toast(error.message, true));
    } else if (key === "Enter" && !modifier && file) {
      take();
      openFile(file).catch((error) => toast(error.message, true));
    } else if (key === "ContextMenu" || (key === "F10" && event.shiftKey)) {
      take();
      const rect = row.getBoundingClientRect();
      const anchor = { x: rect.left + 16, y: rect.bottom };
      if (file) fileActions(file, anchor);
      else folderMenu(folder, anchor);
    } else if ((key === "ArrowDown" || key === "ArrowUp") && !modifier) {
      take();
      const rows = treeRows();
      const next = rows[rows.indexOf(row) + (key === "ArrowDown" ? 1 : -1)];
      next?.focus();
    } else if ((key === "ArrowRight" || key === "ArrowLeft") && folder != null && !modifier) {
      take();
      row.parentElement.open = key === "ArrowRight";
    }
  }
  function chartHost() {
    return {
      // The same ```chart block the presentation framework's Markdown slides take.
      format: "yaml-fence",
      scriptBase: "/static",
      vendorBase: "/static/vendor/vega-6.2.0",
      datasetBase: "/static/vendor/vega-6.2.0/datasets",
      // Preview with this document's own theme colours and fonts.
      getConfig: async () =>
        api("/api/charts/config?path=" + encodeURIComponent(state.active)),
      onInsert: (code) => insert("chart", "\n" + code),
      getSource() {
        if (state.editor) {
          const model = state.editor.getModel();
          return {
            text: model.getValue(),
            offset: model.getOffsetAt(state.editor.getPosition()),
          };
        }
        return { text: state.fallback.value, offset: state.fallback.selectionStart };
      },
      replaceRange(start, end, code) {
        if (state.editor) {
          const model = state.editor.getModel();
          const range = monaco.Range.fromPositions(
            model.getPositionAt(start),
            model.getPositionAt(end),
          );
          state.editor.executeEdits("studio-chart", [{ range, text: code }]);
          state.editor.pushUndoStop();
          state.editor.focus();
        } else {
          state.fallback.setRangeText(code, start, end, "end");
          changed(state.fallback.value);
        }
      },
      parseSpec: async (source) =>
        (
          await api("/api/charts/parse", {
            method: "POST",
            body: JSON.stringify({ source }),
          })
        ).spec,
      notify: (message) => toast(message, true),
    };
  }
  function chartWizard() {
    if (!current()) return;
    setEditMode("source");
    window.ChartWizard.open(chartHost());
  }
  function editChart() {
    if (!current()) return;
    setEditMode("source");
    window.ChartWizard.edit(chartHost());
  }
  function insertionMenu() {
    const anchor = document.querySelector('[data-action="insert-menu"]');
    const existing = $("insert-submenu");
    if (existing?.matches(":popover-open")) {
      existing.hidePopover();
      anchor.focus();
      return;
    }
    existing?.remove();
    const body = el("div", "insert-submenu");
    body.id = "insert-submenu";
    body.setAttribute("popover", "auto");
    body.setAttribute("role", "menu");
    body.setAttribute("aria-label", "Insert into document");
    body.append(
      option(
        "Image",
        "Copy a local image into this project",
        "image",
        insertImage,
      ),
    );
    for (const [kind, label, description, iconName] of [
      [
        "pagebreak",
        "Page break",
        "Start the next section on a new page",
        "file",
      ],
      ["mermaid", "Mermaid diagram", "Insert a flowchart block", "git"],
      ["form", "Form field", "Insert a required text field", "edit"],
      ["slide", "Slide layout", "Two-column slide directive", "columns"],
    ])
      body.append(option(label, description, iconName, () => insert(kind)));
    body.append(
      option(
        "Chart…",
        "Build a Vega-Lite chart step by step (bar, line, pie, scatter, heatmap…)",
        "columns",
        chartWizard,
      ),
    );
    body.append(
      option(
        "Edit chart at cursor",
        "Reopen the wizard on the chart block the cursor is in",
        "columns",
        editChart,
      ),
    );
    body.append(
      option(
        "Merge field",
        "Choose from your documented fields",
        "code",
        () => {
          state.inspectTab = "fields";
          state.panels.show("inspector");
          renderInspector();
        },
      ),
    );
    body.append(
      option(
        "Include template",
        "Choose an available Markdown template",
        "files",
        () => commandPalette("templates"),
      ),
    );
    const items = [...body.querySelectorAll("button")];
    items.forEach((button) => {
      button.setAttribute("role", "menuitem");
      button.tabIndex = -1;
      button.addEventListener("click", () => body.hidePopover(), { capture: true });
    });
    body.onkeydown = (event) => {
      const index = items.indexOf(document.activeElement);
      let next;
      if (event.key === "ArrowDown") next = (index + 1) % items.length;
      else if (event.key === "ArrowUp") next = (index - 1 + items.length) % items.length;
      else if (event.key === "Home") next = 0;
      else if (event.key === "End") next = items.length - 1;
      else if (event.key === "Escape" || event.key === "Tab") {
        body.hidePopover();
        anchor.focus();
        if (event.key === "Escape") event.preventDefault();
        return;
      } else return;
      event.preventDefault();
      items[next].focus();
    };
    body.addEventListener("toggle", () => {
      anchor.setAttribute("aria-expanded", String(body.matches(":popover-open")));
    });
    document.body.append(body);
    body.showPopover();
    const rect = anchor.getBoundingClientRect();
    body.style.left = Math.max(8, Math.min(rect.left, window.innerWidth - body.offsetWidth - 8)) + "px";
    body.style.top = (rect.bottom + body.offsetHeight + 8 <= window.innerHeight
      ? rect.bottom + 6 : Math.max(8, rect.top - body.offsetHeight - 6)) + "px";
    anchor.setAttribute("aria-expanded", "true");
    items[0].focus();
  }
  function insertImage() {
    if (!current() || current().type !== "md") {
      toast("Open a Markdown document first.", true);
      return;
    }
    const parent = current().path.includes("/")
      ? current().path.slice(0, current().path.lastIndexOf("/") + 1)
      : "";
    api("/api/assets").then(({ assets }) => {
      const choices = assets.filter((asset) => {
        const from = parent.split("/").filter(Boolean), to = asset.path.split("/");
        let shared = 0;
        while (shared < from.length && from[shared] === to[shared]) shared++;
        asset.relative = [...from.slice(shared).map(() => ".."), ...to.slice(shared)].join("/");
        return true;
      });
      dialog("Insert an image", `<p>Choose an image already in this workspace or upload a new one.</p><label for="asset-search">Filter images</label><input class="input" id="asset-search" placeholder="Search image paths…"><label for="asset-choice">Workspace images</label><select class="input" id="asset-choice" size="7">${choices.map((asset) => `<option value="${escape(asset.path)}">${escape(asset.relative)}</option>`).join("")}</select><label for="asset-alt">Description</label><input class="input" id="asset-alt" placeholder="Describe this image">`, [
        { label: "Cancel", run: (d) => d.close() },
        { label: "Upload new…", run: (d) => { d.close(); uploadImage(parent); } },
        { label: "Insert selected", primary: true, run: (d) => {
          const asset = choices.find((item) => item.path === $("asset-choice").value);
          if (!asset) throw new Error("Choose an image from the list");
          insert("image", `![${$("asset-alt").value.replace(/[\[\]]/g, "")}](${encodeURI(asset.relative).replace(/\(/g, "%28").replace(/\)/g, "%29")})`);
          d.close(); schedulePreview();
        } },
      ]);
      $("asset-search").oninput = () => {
        const q = $("asset-search").value.toLowerCase();
        for (const option of $("asset-choice").options) option.hidden = !option.textContent.toLowerCase().includes(q);
      };
      if (!choices.length) $("asset-choice").replaceChildren(new Option("No images in this workspace", ""));
    }).catch((error) => toast(error.message, true));
  }
  function uploadImage(parent) {
    dialog(
      "Upload an image",
      `<p>The image is copied into the project and referenced by a relative path.</p><label for="image-file">Image</label><input class="input" id="image-file" type="file" accept=".png,.jpg,.jpeg,.gif,.webp"><label for="image-path">Asset destination</label><input class="input" id="image-path" value="${escape(parent)}assets/image.png"><label for="image-alt">Description</label><input class="input" id="image-alt" placeholder="Describe this image">`,
      [
        { label: "Cancel", run: (d) => d.close() },
        {
          label: "Upload and insert",
          primary: true,
          run: async (d) => {
            const file = $("image-file").files[0];
            if (!file) throw new Error("Choose an image file");
            if (file.size > 10 * 1024 * 1024)
              throw new Error("Image exceeds 10 MiB");
            const data = await new Promise((resolve, reject) => {
              const reader = new FileReader();
              reader.onload = () => resolve(reader.result.split(",")[1]);
              reader.onerror = () =>
                reject(new Error("Image could not be read"));
              reader.readAsDataURL(file);
            });
            const destination = $("image-path").value.trim();
            await api("/api/assets", {
              method: "POST",
              body: JSON.stringify({ path: destination, data }),
            });
            const from = parent.split("/").filter(Boolean),
              to = destination.split("/");
            let shared = 0;
            while (shared < from.length && from[shared] === to[shared])
              shared++;
            const relative = [
              ...from.slice(shared).map(() => ".."),
              ...to.slice(shared),
            ].join("/");
            insert(
              "image",
              `![${$("image-alt").value.replace(/[\[\]]/g, "")}](${encodeURI(relative).replace(/\(/g, "%28").replace(/\)/g, "%29")})`,
            );
            d.close();
            schedulePreview();
            toast("Image added to the project");
          },
        },
      ],
    );
    $("image-file").onchange = () => {
      const file = $("image-file").files[0];
      if (file)
        $("image-path").value =
          parent + "assets/" + file.name.replace(/[^a-zA-Z0-9._-]/g, "-");
    };
  }
  // Revisions saved by the editor (one per save), from the per-user database.
  async function showHistory() {
    const buffer = current();
    if (!buffer) {
      toast("Open a file to see its history.", true);
      return;
    }
    const { revisions } = await api("/api/history?path=" + encodeURIComponent(buffer.path));
    const body = el("div");
    const select = el("select", "input");
    const preview = el("textarea", "input");
    preview.readOnly = true;
    const now = el("textarea", "input");
    now.readOnly = true;
    now.value = buffer.content;
    if (!revisions.length)
      body.append(el("p", "inspector-note", "No saved revisions yet. One is kept each time you save."));
    else {
      for (const item of revisions) {
        const option = el(
          "option",
          null,
          new Date(item.created_at * 1000).toLocaleString() + " · " + item.size + " bytes",
        );
        option.value = item.hash;
        select.append(option);
      }
      select.setAttribute("aria-label", "Revision");
      body.append(select, el("label", null, "Saved revision"), preview, el("label", null, "Current text"), now);
    }
    const show = async () => {
      const query = "path=" + encodeURIComponent(buffer.path) + "&hash=" + select.value;
      preview.value = (await api("/api/history/revision?" + query)).content;
    };
    select.onchange = () => show().catch((error) => toast(error.message, true));
    const actions = [{ label: "Close", run: (d) => d.close() }];
    if (revisions.length)
      actions.push({
        label: "Restore into editor",
        primary: true,
        run: (d) => {
          const text = preview.value;
          if (buffer.model) buffer.model.setValue(text);
          else if (state.active === buffer.path) state.fallback.value = text;
          buffer.content = text;
          state.revision++;
          persist();
          schedulePreview();
          d.close();
          toast("Revision restored as an unsaved change. Save to keep it.");
        },
      });
    dialog("History · " + buffer.path, body, actions, true);
    if (revisions.length) await show();
  }
  // Everything deleted from the editor (files and whole folders), newest first.
  // Restore puts an item back where it was; the trash keeps items for 30 days.
  async function showTrash() {
    const { items } = await api("/api/trash");
    const body = el("div", "trash-list");
    const empty = () =>
      el("p", "inspector-note", "The trash is empty. Deleted files and folders are kept for 30 days.");
    if (!items.length) body.append(empty());
    for (const item of items) {
      const folder = item.kind === "folder";
      const row = el("div", "trash-item");
      row.dataset.trashPath = item.path;
      const restore = el("button", "button", "Restore");
      restore.type = "button";
      restore.setAttribute("aria-label", "Restore " + item.path);
      restore.onclick = async () => {
        restore.disabled = true;
        try {
          await restoreFromTrash(item.path, item.id);
          row.remove();
          if (!body.querySelector(".trash-item")) body.append(empty());
          toast("Restored " + item.path);
        } catch (error) {
          restore.disabled = false;
          toast(
            error.status === 409
              ? `${item.path} already exists. Rename or move it, then restore again.`
              : error.message,
            true,
          );
        }
      };
      const name = el("span", "trash-name");
      name.append(icon(folder ? "folder" : "file"), el("strong", null, item.path));
      row.append(
        name,
        el(
          "small",
          null,
          (folder ? "Folder · " : "") + "deleted " + new Date(item.deleted_at * 1000).toLocaleString(),
        ),
        restore,
      );
      body.append(row);
    }
    dialog("Trash", body, [{ label: "Close", run: (d) => d.close() }]);
  }
  // Plugins menu: what `md-doc plugins list` reports for this checkout, with Install and
  // Remove buttons that run `md-doc plugins install|remove` on the server. Installing is
  // allowed only when the editor listens on 127.0.0.1 (or --allow-plugin-install).
  async function showPlugins() {
    const body = el("div", "plugin-manager");
    body.append(el("p", "inspector-note", "Reading plugins…"));
    dialog("Plugins", body, [{ label: "Close", run: (d) => d.close() }], true);
    let data;
    try {
      data = await api("/api/plugin-manager");
    } catch (error) {
      body.replaceChildren(el("p", "inspector-note", error.message));
      return;
    }
    const render = (data) => {
      body.replaceChildren();
      const blocked = !data.allowed ? data.reason : !data.can_install ? data.problem : "";
      if (blocked) body.append(el("p", "plugin-manager-note", blocked));
      if (data.restart?.length)
        body.append(
          el(
            "p",
            "plugin-manager-note plugin-manager-restart",
            "Restart md-doc-edit to load the editor panels of: " + data.restart.join(", ") + ".",
          ),
        );
      for (const [kind, title] of [
        ["plugin", "Plugins"],
        ["feature", "Optional features"],
      ]) {
        const entries = data.components.filter((entry) => entry.kind === kind);
        if (!entries.length) continue;
        body.append(el("h3", "plugin-manager-heading", title));
        for (const entry of entries) {
          const row = el("div", "plugin-item");
          row.dataset.plugin = entry.name;
          row.dataset.state = entry.state;
          const name = el("span", "plugin-name");
          name.append(icon("plug"), el("strong", null, entry.name));
          const badges = [];
          if (entry.state === "installed") badges.push("Installed");
          if (entry.state === "partial") badges.push("Partly installed");
          if (entry.default) badges.push("Default");
          if (entry.status === "failed") badges.push("Failed to load");
          if (entry.status === "disabled") badges.push("Disabled");
          for (const text of badges) name.append(el("span", "plugin-badge", text));
          const installed = entry.state !== "missing";
          const action = installed ? "remove" : "install";
          const button = el("button", "button" + (installed ? "" : " primary"), installed ? "Remove" : "Install");
          button.type = "button";
          button.setAttribute("aria-label", (installed ? "Remove " : "Install ") + entry.name);
          const self = installed && entry.name === "editor";
          button.disabled = Boolean(blocked) || self;
          if (self) button.title = "The editor cannot remove itself; use md-doc plugins remove editor";
          button.onclick = async () => {
            for (const other of body.querySelectorAll(".plugin-item button")) other.disabled = true;
            button.textContent = installed ? "Removing…" : "Installing…";
            try {
              const result = await api("/api/plugin-manager", {
                method: "POST",
                body: JSON.stringify({ action, name: entry.name }),
              });
              toast((installed ? "Removed " : "Installed ") + entry.name);
              render(result);
              if (state.active) schedulePreview();
            } catch (error) {
              toast(error.message, true);
              render(data);
            }
          };
          const details = el("small", null, entry.summary);
          row.append(name, details, button);
          if (entry.installs) row.append(el("small", "plugin-installs", "Installs: " + entry.installs));
          if (entry.error) row.append(el("small", "plugin-error", entry.error));
          body.append(row);
        }
      }
      body.append(
        el(
          "p",
          "inspector-note",
          "The same list and commands are in a terminal: md-doc plugins list, md-doc setup.",
        ),
      );
    };
    render(data);
  }
  // Older editors kept history and trash inside the workspace. They are copied into
  // the per-user database automatically; deleting the old files needs consent.
  async function offerLegacyCleanup() {
    const { sources } = await api("/api/state/legacy");
    const deletable = sources.filter((source) => source.deletable);
    if (!deletable.length) return;
    toast(
      "Editor history and trash from this workspace's .editor-* files were copied into your editor database. Delete the old files?",
      false,
      {
        label: "Delete old files",
        run: async () => {
          try {
            const result = await api("/api/state/legacy/delete", { method: "POST" });
            toast("Deleted " + result.deleted.join(", "));
          } catch (error) {
            toast(error.message, true);
          }
        },
      },
    );
  }
  function settings() {
    dialog(
      "Studio settings",
      `<p>Preferences are saved for this workspace in your editor state database.</p><label for="settings-appearance">Appearance</label><select class="input" id="settings-appearance"><option value="system">Use system setting</option><option value="light">Light</option><option value="dark">Dark</option></select><label for="settings-refresh">Preview updates</label><select class="input" id="settings-refresh"><option value="auto">Automatic after typing pauses</option><option value="manual">Manual refresh</option></select><label for="settings-delay">Preview delay after typing</label><select class="input" id="settings-delay"><option value="1500">1.5 seconds</option><option value="3000">3 seconds</option><option value="5000">5 seconds</option></select><label for="settings-page">PDF reading layout</label><select class="input" id="settings-page"><option value="continuous">Continuous pages</option><option value="single">Single page</option></select><label for="settings-forms">PDF form test mode</label><select class="input" id="settings-forms"><option value="off">Off — show exported appearance</option><option value="on">On — fill fields for testing</option></select><p style="margin-top:15px">Form test values do not change document defaults or downloaded artifacts.</p><p><strong>When importing documents</strong></p><label><input type="checkbox" id="settings-import-frontmatter"> Add starter frontmatter (title, output name, formats)</label><br><label><input type="checkbox" id="settings-import-images"> Save embedded images to an assets folder</label><br><label><input type="checkbox" id="settings-import-fields"> Add merge fields to _merge_fields.yml</label>`,
      [
        {
          label: "Done",
          primary: true,
          run: async (d) => {
            state.appearance = $("settings-appearance").value;
            state.auto = $("settings-refresh").value === "auto";
            state.previewDelay = Number($("settings-delay").value);
            store("previewDelay", state.previewDelay);
            for (const name of ["frontmatter", "images", "fields"])
              store("import-" + name, $("settings-import-" + name).checked);
            $("auto-preview").checked = state.auto;
            store("auto", state.auto);
            applyAppearance();
            if (state.view)
              await state.view.setFormTest($("settings-forms").value === "on");
            state.view?.setSinglePage($("settings-page").value === "single");
            if (state.auto) schedulePreview();
            d.close();
          },
        },
      ],
    );
    $("settings-appearance").value = state.appearance;
    $("settings-refresh").value = state.auto ? "auto" : "manual";
    $("settings-delay").value = String(state.previewDelay);
    for (const name of ["frontmatter", "images", "fields"])
      $("settings-import-" + name).checked = importOption(name);
  }
  function help() {
    dialog(
      "Keyboard shortcuts",
      `<p>A familiar source editor, with a complete document preview.</p><div class="property-row"><span>Quick open</span><span class="toolbar-space"></span><kbd>Ctrl P</kbd></div><br><div class="property-row"><span>Commands</span><span class="toolbar-space"></span><kbd>Ctrl K</kbd></div><br><div class="property-row"><span>Save document</span><span class="toolbar-space"></span><kbd>Ctrl S</kbd></div><br><div class="property-row"><span>New document</span><span class="toolbar-space"></span><kbd>Ctrl N</kbd></div><br><div class="property-row"><span>Rename file or folder (in the Files tree)</span><span class="toolbar-space"></span><kbd>F2</kbd></div><br><div class="property-row"><span>Move file or folder to trash (in the Files tree)</span><span class="toolbar-space"></span><kbd>Delete</kbd></div><br><div class="property-row"><span>Open file (in the Files tree)</span><span class="toolbar-space"></span><kbd>Enter</kbd></div><br><div class="property-row"><span>Context menu (in the Files tree)</span><span class="toolbar-space"></span><kbd>Shift F10</kbd></div><br><div class="property-row"><span>Bold / italic (in the editor)</span><span class="toolbar-space"></span><kbd>Ctrl B / I</kbd></div><br><div class="property-row"><span>Toggle sidebar (outside the editor)</span><span class="toolbar-space"></span><kbd>Ctrl B</kbd></div><br><div class="property-row"><span>Toggle preview</span><span class="toolbar-space"></span><kbd>Ctrl Shift V</kbd></div><br><div class="property-row"><span>Focus next / previous panel</span><span class="toolbar-space"></span><kbd>F6 / Shift F6</kbd></div><br><div class="property-row"><span>Maximise or restore a panel</span><span class="toolbar-space"></span><kbd>Double-click its tab</kbd></div><br><div class="property-row"><span>Close dialog / cancel a name / leave focus mode</span><span class="toolbar-space"></span><kbd>Esc</kbd></div><br><div class="property-row"><span>Resize focused separator</span><span class="toolbar-space"></span><kbd>Arrows</kbd></div><p style="margin-top:20px">Drag a panel's tab to dock it left, right or below another panel, or onto a tab strip to stack it. Change layout → Reset layout restores the original arrangement.</p><p style="margin-top:20px">Use ⌘ on macOS. Source mode preserves all pipeline syntax. Write mode edits supported text blocks and keeps advanced syntax protected.</p>`,
      [{ label: "Got it", primary: true, run: (d) => d.close() }],
    );
  }
  const actions = {
    history: () => showHistory(),
    "trash-view": () => showTrash(),
    plugins: () => showPlugins(),
    "quick-open": () => commandPalette(),
    lint: () => checkWorkspace(),
    "problems-accessibility": () => {
      state.problemsAccessibilityOnly = !state.problemsAccessibilityOnly;
      renderProblems();
    },
    appearance: () => {
      state.appearance =
        document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      applyAppearance();
    },
    help,
    export: exportMenu,
    "export-workspace": exportWorkspace,
    new: () => newDocumentMenu(),
    "new-folder": () => newFolderInline(),
    import: () => chooseImportFiles((files) => importFiles(files)),
    "import-insert": () => chooseImportFiles(importIntoDocument),
    "file-actions": () => fileActions(),
    "refresh-tree": () => loadTree(),
    "root-toggle": () => {
      store("rootCollapsed", !readStorage("rootCollapsed", false));
      renderTree();
    },
    "expand-folders": () => {
      store("rootCollapsed", false);
      store("treeSections", {});
      const paths = [];
      const walk = (nodes) =>
        nodes.forEach((node) => {
          if (node.type === "dir") {
            paths.push(node.path);
            walk(node.children);
          }
        });
      walk(state.tree);
      store("folders", paths);
      renderTree();
    },
    "collapse-folders": () => {
      store("folders", []);
      renderTree();
    },
    "open-sample": async () => {
      const file =
        state.files.find((f) => f.path.endsWith("branded-cover.md")) ||
        state.files.find((f) => f.path.endsWith("alpha-project-report.md")) ||
        state.files.find(
          (f) => f.type === "md" && !/README|CLAUDE|templates\//.test(f.path),
        );
      if (file) {
        const folders = file.path
          .split("/")
          .slice(0, -1)
          .map((_, i) =>
            file.path
              .split("/")
              .slice(0, i + 1)
              .join("/"),
          );
        store("folders", folders);
        await openFile(file.path);
      } else commandPalette("files");
    },
    "editor-find": () => {
      setEditMode("source");
      state.editor?.getAction("actions.find").run();
    },
    "insert-menu": insertionMenu,
    layout: layoutMenu,
    "reset-layout": () => resetLayout(),
    "toggle-preview": () => {
      if (state.panels.isShown("preview")) {
        state.panels.hide("preview");
        state.panels.show("editor");
      } else state.panels.show("preview");
      applyLayout();
    },
    inspector: () => {
      state.panels.toggle("inspector");
      renderInspector();
    },
    "popout-preview": popOutPreview,
    "maximize-preview": () => state.panels.toggleMaximize("preview"),
    focus: () => setFocusMode(!$("studio").classList.contains("focus")),
    settings,
    "nav-toggle": () => {
      state.panels.toggle("explorer");
      applyLayout();
    },
    "focus-next-panel": () => state.panels.focusNext(1),
    diagnostics: () => {
      state.panels.toggle("output");
      renderDiagnostics();
    },
    problems: () => {
      state.panels.toggle("problems");
      renderProblems();
    },
    "refresh-preview": () => schedulePreview(0, true),
    "download-preview": () => {
      if (state.fileView) download(state.fileView);
      else if (state.artifact) download(state.artifact);
      else toast("Render a document before downloading.", true);
    },
    print: () => {
      if (state.artifact) {
        const link = el("a");
        link.href = state.artifact.url;
        link.target = "_blank";
        link.rel = "noopener";
        link.click();
        toast("Opened the PDF. Use the browser’s PDF print control.");
      }
    },
    "pdf-find": () => {
      $("pdf-find-bar").hidden = !$("pdf-find-bar").hidden;
      if (!$("pdf-find-bar").hidden) $("pdf-find-query").focus();
      else state.view?.closeFind();
    },
  };
  function commandPalette(kind = "files") {
    $("command-query").value = kind === "commands" ? "> " : "";
    state.commandKind = kind === "templates" ? "templates" : "quick-open";
    state.commandIndex = 0;
    commandResults();
    if (!$("command-dialog").open) $("command-dialog").showModal();
    $("command-query").focus();
    $("command-query").setSelectionRange(
      $("command-query").value.length,
      $("command-query").value.length,
    );
  }
  function matchScore(value, query) {
    value = value.toLowerCase();
    if (!query) return 0;
    const direct = value.indexOf(query);
    if (direct >= 0) return direct;
    let position = -1,
      score = 100;
    for (const character of query.replace(/\s+/g, "")) {
      const next = value.indexOf(character, position + 1);
      if (next < 0) return Infinity;
      score += next - position - 1;
      position = next;
    }
    return score;
  }
  function commandResults() {
    const input = $("command-query");
    const raw = input.value.trimStart();
    const templates = state.commandKind === "templates";
    const commands = !templates && raw.startsWith(">");
    const query = (commands ? raw.slice(1) : raw).trim().toLowerCase();
    input.placeholder = templates
      ? "Find a template…"
      : "Search files, or type > for commands…";
    $("command-hint").textContent = templates
      ? "Insert template"
      : commands
        ? "Commands · remove > to search files"
        : "Files · type > for commands";
    const commandList = [
      ["Create document", "new", "Ctrl N"],
      ["New folder", "new-folder", ""],
      ["Import documents", "import", ""],
      ["Import into this document", "import-insert", ""],
      ["Export document", "export", ""],
      ["Export workspace", "export-workspace", ""],
      ["Change layout", "layout", ""],
      ["Reset layout", "reset-layout", ""],
      ["Toggle sidebar", "nav-toggle", "Ctrl B"],
      ["Toggle preview", "toggle-preview", "Ctrl Shift V"],
      ["Focus next panel", "focus-next-panel", "F6"],
      ["Show problems", "problems", ""],
      ["Show output and diagnostics", "diagnostics", ""],
      ["Check workspace", "lint", ""],
      ["Refresh preview", "refresh-preview", ""],
      ["Move preview to new window", "popout-preview", ""],
      ["Document inspector", "inspector", ""],
      ["Save document", "save", "Ctrl S"],
      ["Focus mode", "focus", ""],
      ["Studio settings", "settings", ""],
      ["File history", "history", ""],
      ["Trash", "trash-view", ""],
      ["Plugins", "plugins", ""],
      ["Find repeated text", "shared", ""],
      ["Source control", "git", ""],
      ["Insert form or diagram", "insert-menu", ""],
    ];
    const items = [];
    if (commands) {
      for (const command of state.plugins?.commands() || []) {
        const score = matchScore(command.title, query);
        if (!Number.isFinite(score)) continue;
        items.push({
          title: command.title,
          detail: command.plugin,
          icon: "panel",
          shortcut: "",
          score,
          run: () => (state.lastActionEl = null) || command.run(),
        });
      }
      for (const [title, action, shortcut] of commandList) {
        const score = matchScore(title, query);
        if (!Number.isFinite(score)) continue;
        items.push({
          title,
          detail: "Command",
          icon: "settings",
          shortcut,
          score,
          run: () =>
            (state.lastActionEl = null) ||
            (action === "save"
              ? save()
              : action === "git" || action === "shared"
                ? nav(action)
                : actions[action]()),
        });
      }
    } else {
      for (const file of state.files) {
        if (
          templates &&
          !(file.type === "md" && file.path.includes("templates/"))
        )
          continue;
        const filenameScore = matchScore(file.name, query);
        const score = Math.min(
          filenameScore,
          matchScore(file.path, query) + 30,
        );
        if (!Number.isFinite(score)) continue;
        const name = file.path.split("templates/").pop();
        items.push({
          title: file.name,
          detail: file.path,
          score,
          icon:
            file.type === "css"
              ? "code"
              : file.type === "meta"
                ? "settings"
                : "file",
          run: () =>
            templates
              ? insert("include", '{% include "' + name + '" %}')
              : openFile(file.path),
        });
      }
    }
    if (query)
      items.sort((a, b) => a.score - b.score || a.title.localeCompare(b.title));
    state.commands = items.slice(0, 70);
    state.commandIndex = Math.min(
      state.commandIndex,
      Math.max(0, state.commands.length - 1),
    );
    const container = $("command-results");
    container.replaceChildren();
    state.commands.forEach((item, index) => {
      const button = el(
        "button",
        "command-item" + (index === state.commandIndex ? " selected" : ""),
      );
      button.id = "command-option-" + index;
      button.setAttribute("role", "option");
      button.setAttribute(
        "aria-selected",
        index === state.commandIndex ? "true" : "false",
      );
      button.append(icon(item.icon));
      const text = el("span", "command-detail");
      text.append(
        el("strong", null, item.title),
        el("small", null, item.detail),
      );
      button.append(text);
      if (item.shortcut) button.append(el("kbd", null, item.shortcut));
      button.onclick = () => executeCommand(index);
      container.append(button);
    });
    if (state.commands.length)
      input.setAttribute(
        "aria-activedescendant",
        "command-option-" + state.commandIndex,
      );
    else {
      input.removeAttribute("aria-activedescendant");
      container.append(
        el(
          "p",
          "diagnostic-info",
          commands
            ? "No matching commands."
            : templates
              ? "No matching templates."
              : "No matching files. Type > to search commands.",
        ),
      );
    }
  }
  async function executeCommand(index) {
    const command = state.commands[index];
    if (!command) return;
    $("command-dialog").close();
    try {
      await command.run();
    } catch (error) {
      toast(error.message, true);
    }
  }
  // ── Shared content: find repeated text and move it into a template ───────
  const shared = {
    scope: "workspace",
    minDocs: 2,
    minChars: 80,
    similarity: 90,
    headingLevels: false,
    sort: "size",
    result: null,
    history: [],
    busy: false,
    error: "",
    hiddenOpen: false,
  };
  function sharedFolder() {
    const index = (state.active || "").lastIndexOf("/");
    return index > 0 ? state.active.slice(0, index) : "";
  }
  function sharedScanPath() {
    return shared.scope === "folder" ? sharedFolder() : "";
  }
  function sharedQuery() {
    return {
      path: sharedScanPath(),
      min_docs: shared.minDocs,
      min_chars: shared.minChars,
      similarity: shared.similarity / 100,
      heading_levels: shared.headingLevels,
    };
  }
  function openShared() {
    if (!shared.result && !shared.busy) scanShared();
    else renderShared();
  }
  async function loadSharedHistory() {
    try {
      shared.history = (await api("/api/refactor/history")).refactors;
    } catch {
      shared.history = [];
    }
  }
  async function scanShared() {
    shared.busy = true;
    shared.error = "";
    renderShared();
    try {
      shared.result = await api(
        "/api/refactor/scan?" + new URLSearchParams(sharedQuery()),
      );
      await loadSharedHistory();
    } catch (error) {
      shared.error = error.message;
    } finally {
      shared.busy = false;
      renderShared();
    }
  }
  function sharedKind(group) {
    const docs = new Set(group.occurrences.map((o) => o.path)).size;
    const label = {
      existing: "existing template",
      frontmatter: "frontmatter key",
      item: "list items",
      row: "table rows",
      sentence: "sentences",
      block: `${group.copies} copies`,
    }[group.kind];
    return { label, docs };
  }
  function sharedScore(group) {
    return group.score >= 1
      ? "identical"
      : `${Math.round(group.score * 100)}% similar`;
  }
  function renderShared() {
    const container = $("shared-panel");
    container.replaceChildren();
    container.append(
      el(
        "p",
        "inspector-note",
        "Find text repeated across documents, including copies that differ only in a name or an amount, and move it into shared templates.",
      ),
    );
    const scope = el("select", "input");
    scope.setAttribute("aria-label", "Where to look");
    const folder = sharedFolder();
    scope.append(new Option("Whole workspace", "workspace"));
    if (folder) scope.append(new Option("Folder: " + folder, "folder"));
    scope.value = shared.scope === "folder" && folder ? "folder" : "workspace";
    shared.scope = scope.value;
    scope.onchange = () => {
      shared.scope = scope.value;
      shared.result = null;
      scanShared();
    };
    container.append(el("label", "field-label", "LOOK IN"), scope);
    const advanced = el("details", "shared-advanced");
    advanced.append(el("summary", null, "Sensitivity"));
    const row = el("div", "shared-sensitivity");
    for (const [key, label, min, max] of [
      ["minDocs", "Documents at least", 2, 100],
      ["minChars", "Characters at least", 10, 10000],
      ["similarity", "Similarity at least (%)", 50, 100],
    ]) {
      const wrap = el("label", null, label);
      const input = el("input", "input");
      input.type = "number";
      input.min = min;
      input.max = max;
      input.value = shared[key];
      input.onchange = () => {
        shared[key] = Math.min(max, Math.max(min, Number(input.value) || min));
        input.value = shared[key];
        scanShared();
      };
      wrap.append(input);
      row.append(wrap);
    }
    const levels = el("label", "shared-check");
    const levelsBox = el("input");
    levelsBox.type = "checkbox";
    levelsBox.checked = shared.headingLevels;
    levelsBox.onchange = () => {
      shared.headingLevels = levelsBox.checked;
      scanShared();
    };
    levels.append(levelsBox, el("span", null, "Match headings at any level"));
    row.append(levels);
    advanced.append(row);
    container.append(advanced);
    const sort = el("select", "input");
    sort.setAttribute("aria-label", "Sort matches");
    sort.append(
      new Option("Largest first", "size"),
      new Option("Most copies first", "copies"),
    );
    sort.value = shared.sort;
    sort.onchange = () => {
      shared.sort = sort.value;
      renderShared();
    };
    container.append(el("label", "field-label", "SORT"), sort);
    const rescan = el(
      "button",
      "button wide",
      shared.busy ? "Scanning…" : "Scan again",
    );
    rescan.disabled = shared.busy;
    rescan.onclick = () => scanShared();
    container.append(rescan);
    if (shared.error) {
      container.append(el("p", "shared-error", shared.error));
      return;
    }
    if (!shared.result) return;
    const { scanned } = shared.result;
    const groups = [...shared.result.groups].sort((a, b) =>
      shared.sort === "copies"
        ? b.copies - a.copies || b.chars - a.chars
        : b.chars * (b.copies - 1) - a.chars * (a.copies - 1),
    );
    const visible = groups.filter((g) => !g.ignored);
    const hidden = groups.filter((g) => g.ignored);
    const sections = [
      ["MATCHES AN EXISTING TEMPLATE", (g) => g.applicable && g.kind === "existing"],
      [
        "REPEATED TEXT",
        (g) =>
          g.applicable &&
          !["existing", "frontmatter"].includes(g.kind) &&
          g.score >= 1,
      ],
      [
        "SIMILAR TEXT · WITH VALUES",
        (g) => g.applicable && g.kind !== "frontmatter" && g.score < 1,
      ],
      ["FRONTMATTER → _META.YML", (g) => g.applicable && g.kind === "frontmatter"],
      ["OUTPUT WOULD CHANGE · REVIEW ONLY", (g) => !g.applicable],
    ];
    if (!visible.length)
      container.append(
        el(
          "label",
          "field-label",
          `NOTHING NEW · ${scanned} DOCUMENTS`,
        ),
        el(
          "p",
          "inspector-note",
          "No text repeats across documents or duplicates an existing template. Lower the sensitivity to catch shorter or less similar passages.",
        ),
      );
    for (const [label, test] of sections) {
      const list = visible.filter(test);
      if (!list.length) continue;
      container.append(
        el("label", "field-label", `${label} · ${list.length}`),
      );
      for (const group of list) container.append(sharedCard(group));
    }
    if (hidden.length) {
      const details = el("details", "shared-hidden");
      details.open = shared.hiddenOpen;
      details.ontoggle = () => (shared.hiddenOpen = details.open);
      details.append(el("summary", null, `Hidden · ${hidden.length}`));
      for (const group of hidden) {
        const row = el("div", "shared-hidden-row");
        const label = el("div");
        label.append(
          el("strong", null, group.name),
          el("small", null, `${sharedKind(group).label} · ${sharedScore(group)}`),
        );
        const review = el("button", "text-button", "Review");
        review.onclick = () => reviewShared(group);
        const restore = el("button", "text-button", "Restore");
        restore.onclick = () => hideShared(group, false);
        row.append(label, review, restore);
        details.append(row);
      }
      container.append(details);
    }
    if (shared.history.length) {
      const details = el("details", "shared-hidden shared-history");
      details.append(
        el("summary", null, `Recent refactors · ${shared.history.length}`),
      );
      for (const item of shared.history) {
        const row = el("div", "shared-hidden-row");
        const label = el("div");
        label.append(
          el("strong", null, item.summary),
          el(
            "small",
            null,
            `${new Date(item.created_at * 1000).toLocaleString()} · ${item.files} files` +
              (item.undone_at ? " · undone" : ""),
          ),
        );
        row.append(label);
        if (!item.undone_at) {
          const undo = el("button", "text-button", "Undo");
          undo.onclick = () =>
            undoRefactor(item.id).catch((e) => toast(e.message, true));
          row.append(undo);
        }
        details.append(row);
      }
      container.append(details);
    }
  }
  async function hideShared(group, hide) {
    await api("/api/refactor/ignore", {
      method: "POST",
      body: JSON.stringify({
        path: sharedScanPath(),
        key: group.key,
        ignored: hide,
        name: group.name,
      }),
    });
    group.ignored = hide;
    renderShared();
    if (hide)
      toast(`Hidden “${group.name}”. Restore it from the Hidden list below.`, false, {
        label: "Undo",
        run: () => hideShared(group, false).catch((e) => toast(e.message, true)),
      });
  }
  function sharedCard(group) {
    const card = el("div", "shared-card");
    const head = el("div", "shared-card-head");
    const { label, docs } = sharedKind(group);
    head.append(
      el("strong", null, group.name),
      el(
        "span",
        "shared-badge" +
          (group.existing ? " existing" : "") +
          (group.applicable ? "" : " blocked"),
        group.kind === "block" ? sharedScore(group) : label,
      ),
    );
    card.append(
      head,
      el(
        "p",
        "shared-meta",
        group.kind === "frontmatter"
          ? `${docs} documents → ${group.target}` +
              (group.overrides.length
                ? ` · ${group.overrides.length} keep their own value`
                : "")
          : group.existing
            ? `Same text as ${group.target} · found in ${docs} document${docs === 1 ? "" : "s"}`
            : `${label} · ${docs} documents · ${group.lines} lines · ${sharedScore(group)}`,
      ),
      el("pre", "shared-preview", group.preview),
    );
    if (!group.applicable)
      card.append(el("p", "shared-reason", "Not applied: " + group.reason));
    const actions = el("div", "shared-card-actions");
    const review = el(
      "button",
      "button primary",
      !group.applicable
        ? "Review…"
        : group.kind === "frontmatter"
          ? "Review and move…"
          : group.existing
            ? "Review and replace…"
            : "Review and extract…",
    );
    review.onclick = () => reviewShared(group);
    const hide = el("button", "button", "Hide");
    hide.title = "Don't show this match again";
    hide.onclick = () => hideShared(group, true).catch((e) => toast(e.message, true));
    actions.append(review, hide);
    card.append(actions);
    return card;
  }
  function sharedCopy(occurrence, box) {
    const column = el("div", "shared-copy");
    const head = el("div", "shared-copy-head");
    const label = el("label");
    label.append(
      box,
      el("span", null, occurrence.path),
      el(
        "small",
        null,
        box.disabled
          ? "unsaved changes — save first"
          : `lines ${occurrence.line}–${occurrence.endLine}`,
      ),
    );
    const open = el("button", "text-button", "Open");
    open.type = "button";
    open.onclick = () => {
      $("form-dialog").close();
      openFile(occurrence.path, occurrence.line);
    };
    head.append(label, open);
    const text = el("pre", "shared-text");
    for (const [piece, changed] of occurrence.segments)
      text.append(changed ? el("mark", null, piece) : document.createTextNode(piece));
    column.append(head, text);
    const values = Object.entries(occurrence.values || {});
    if (values.length)
      column.append(
        el(
          "p",
          "shared-values",
          values.map(([name, value]) => `${name} = ${value}`).join(" · "),
        ),
      );
    return column;
  }
  function renderSharedPreview(target, files) {
    target.replaceChildren();
    for (const file of files) {
      target.append(
        el(
          "label",
          null,
          (file.new ? "New file · " : "Changes · ") + file.path,
        ),
      );
      const pre = el("pre", "shared-text shared-diff");
      const lines = file.new
        ? file.text.split("\n").map((line) => "+" + line)
        : file.diff.split("\n").slice(2);
      for (const line of lines) {
        const kind = line.startsWith("+")
          ? "add"
          : line.startsWith("-")
            ? "del"
            : line.startsWith("@@")
              ? "hunk"
              : "";
        pre.append(el("span", kind ? "diff-" + kind : null, line + "\n"));
      }
      target.append(pre);
    }
  }
  function reviewShared(group) {
    const fm = group.kind === "frontmatter";
    const newTemplate = !group.existing && !fm;
    const body = el("div", "shared-review");
    body.append(
      el(
        "p",
        null,
        fm
          ? `These documents all set ${group.name}. Move it to ${group.target} so they inherit it; documents with a different value keep their own.`
          : group.existing
            ? "This text is already a template. Replace each copy with an include of it; the rendered output stays the same."
            : group.score < 1
              ? "These copies differ only in the highlighted words. They become one template with a variable for each difference; each document keeps its own values."
              : "This text appears in several documents. Choose where to replace it with an include of one shared template.",
      ),
    );
    if (!group.applicable)
      body.append(
        el(
          "p",
          "shared-reason",
          `Not applied: ${group.reason}. Matches like this are shown for review only; edit the copies by hand if they should be the same.`,
        ),
      );
    const nameInput = el("input", "input");
    nameInput.value = group.name;
    nameInput.setAttribute("aria-label", "Template name");
    const nameRow = el("div", "shared-name-row");
    nameRow.append(nameInput, el("span", null, ".md"));
    // An include only resolves from a templates/ folder in the documents' closest
    // shared folder or above it, so those are the choices (closest first).
    const place = el("select", "input");
    place.setAttribute("aria-label", "Template location");
    let placeTouched = false;
    const syncPlace = (paths) => {
      const dirs = paths.map((p) => p.split("/").slice(0, -1));
      let common = dirs[0] || [];
      for (const d of dirs) {
        const mismatch = common.findIndex((part, i) => d[i] !== part);
        if (mismatch >= 0) common = common.slice(0, mismatch);
      }
      const previous = place.value;
      place.replaceChildren();
      for (let depth = common.length; depth >= 0; depth--) {
        const folder = [...common.slice(0, depth), "templates"].join("/");
        const label =
          (depth === common.length
            ? "Next to the documents"
            : depth === 0
              ? "Workspace root"
              : "Shared parent folder") +
          " · " +
          folder +
          "/";
        place.append(new Option(label, folder));
      }
      place.value =
        placeTouched && [...place.options].some((o) => o.value === previous)
          ? previous
          : place.options[0]?.value;
    };
    const where = el("p", "shared-where");
    const syncWhere = () => {
      const name = nameInput.value.trim();
      where.textContent =
        "Saved as " +
        group.parts
          .map((_, n) => `${place.value}/${n ? `${name}-${n + 1}` : name}.md`)
          .join(" and ");
    };
    nameInput.oninput = syncWhere;
    place.onchange = () => {
      placeTouched = true;
      syncWhere();
    };
    if (fm)
      body.append(
        el("label", null, "Moves to"),
        el("p", "shared-where", `${group.target} · ${group.name}: ${group.value}`),
      );
    else if (group.existing)
      body.append(
        el("label", null, "Existing template"),
        el("p", "shared-where", group.target),
      );
    else if (group.applicable)
      body.append(
        el("label", null, "Template name"),
        nameRow,
        el("label", null, "Location"),
        place,
        where,
      );
    if (group.parts.length > 1 && newTemplate)
      body.append(
        el(
          "p",
          "shared-note",
          "Some copies have an extra paragraph in the middle, so the text is split into two templates around it and that paragraph stays where it is.",
        ),
      );
    if (group.variables.length)
      body.append(
        el("label", null, "Values"),
        el(
          "p",
          "shared-note",
          group.variables
            .map((v) =>
              v.config
                ? `{{ ${v.name} }} reads each document's ${v.name} setting`
                : `{{ ${v.name} }} is passed where the template is included`,
            )
            .join(". ") + ".",
        ),
      );
    body.append(el("label", null, fm ? "Documents" : "Copies side by side"));
    const grid = el("div", "shared-copies");
    const boxes = [];
    const update = () => {
      const count = boxes.filter((box) => box.checked).length;
      const button = group.applicable ? $("dialog-actions").lastElementChild : null;
      if (button) {
        button.disabled = count < (newTemplate ? 2 : 1);
        button.textContent = `${fm ? "Move from" : group.existing ? "Replace in" : "Extract from"} ${count} document${count === 1 ? "" : "s"}`;
      }
      const picked = boxes.filter((box) => box.checked).map((box) => box.dataset.path);
      if (picked.length && newTemplate) {
        syncPlace(picked);
        syncWhere();
      }
    };
    for (const occurrence of group.occurrences) {
      const buffer = state.buffers.get(occurrence.path);
      const unsaved = buffer && dirty(buffer);
      const box = el("input");
      box.type = "checkbox";
      box.checked = !unsaved && group.applicable;
      box.disabled = Boolean(unsaved) || !group.applicable;
      box.dataset.path = occurrence.path;
      box.onchange = update;
      boxes.push(box);
      grid.append(sharedCopy(occurrence, box));
    }
    body.append(grid);
    if (group.overrides?.length)
      body.append(
        el(
          "p",
          "shared-note",
          "Keep their own value: " + group.overrides.join(", "),
        ),
      );
    const previewArea = el("div", "shared-review");
    const chosen = () =>
      group.occurrences.filter((o) =>
        boxes.some((box) => box.checked && box.dataset.path === o.path),
      );
    const request = () => {
      const picked = chosen();
      const blocked = picked.find((o) => {
        const buffer = state.buffers.get(o.path);
        return buffer && dirty(buffer);
      });
      if (blocked) throw new Error("Save or discard changes in " + blocked.path);
      return JSON.stringify({
        ...sharedQuery(),
        key: group.key,
        name: newTemplate ? nameInput.value : "",
        folder: newTemplate ? place.value : undefined,
        documents: picked.map((o) => o.path),
        revisions: Object.fromEntries(picked.map((o) => [o.path, o.revision])),
      });
    };
    if (group.applicable) {
      const previewButton = el("button", "button", "Preview changes");
      previewButton.type = "button";
      previewButton.onclick = async () => {
        previewButton.disabled = true;
        try {
          const data = await api("/api/refactor/preview", {
            method: "POST",
            body: request(),
          });
          renderSharedPreview(previewArea, data.files);
        } catch (error) {
          toast(error.message, true);
        } finally {
          previewButton.disabled = false;
        }
      };
      body.append(previewButton, previewArea);
      body.append(
        el(
          "p",
          "shared-note",
          fm
            ? "Every document under the folder is checked before and after; nothing is written if any output or setting would change. Undo it from Recent refactors."
            : 'Each copy becomes {% include "name.md" %}. Every document is rendered before and after, and nothing is written if any output would change. Undo it from Recent refactors; earlier versions also stay in the file history.',
        ),
      );
    }
    const actions = [{ label: group.applicable ? "Cancel" : "Close", run: (node) => node.close() }];
    if (group.applicable)
      actions.push({
        label: "Extract",
        primary: true,
        run: async (node) => {
          const result = await api("/api/refactor/apply", {
            method: "POST",
            body: request(),
          });
          node.close();
          await finishShared(result);
        },
      });
    dialog(
      fm
        ? "Move frontmatter to _meta.yml"
        : group.existing
          ? "Replace with existing template"
          : group.applicable
            ? "Extract shared text"
            : "Review repeated text",
      body,
      actions,
      true,
    );
    update();
  }
  async function reloadBuffer(buffer) {
    const data = await api("/api/file?path=" + encodeURIComponent(buffer.path));
    buffer.content = buffer.saved = data.content;
    buffer.revision = data.revision;
    buffer.edited = false;
    if (buffer.model) {
      state.switching = true;
      try {
        buffer.model.setValue(data.content);
      } finally {
        state.switching = false;
      }
    }
    if (state.active === buffer.path) {
      if (!buffer.model && state.fallback) state.fallback.value = data.content;
      schedulePreview(0);
    }
  }
  async function reloadChanged(paths) {
    for (const path of paths) {
      const buffer = state.buffers.get(path);
      if (buffer) await reloadBuffer(buffer);
    }
    persist();
    await loadTree();
  }
  function undoAction(id) {
    return id
      ? {
          label: "Undo",
          run: () => undoRefactor(id).catch((e) => toast(e.message, true)),
        }
      : null;
  }
  async function finishShared(result) {
    await reloadChanged(result.changed.map((change) => change.path));
    toast(
      result.kind === "frontmatter"
        ? `Moved the key into ${result.template} for ${result.changed.length} documents`
        : result.existing
          ? `Linked ${result.changed.length} document${result.changed.length === 1 ? "" : "s"} to ${result.template}`
          : `Moved the text into ${result.template} and linked ${result.changed.length} documents`,
      false,
      undoAction(result.undo) || {
        label: "Open template",
        run: () => openFile(result.template),
      },
    );
    scanShared();
  }
  async function undoRefactor(id, force = false) {
    const dirtyPaths = [...state.buffers.values()].filter(dirty).map((b) => b.path);
    let result;
    try {
      result = await api("/api/refactor/undo", {
        method: "POST",
        body: JSON.stringify({ path: sharedScanPath(), id, force }),
      });
    } catch (error) {
      if (error.status === 409 && error.detail?.paths && !force) {
        const choice = await confirmDialog(
          "Files changed since the refactor",
          `${error.detail.paths.join(", ")} changed after the refactor. Undo anyway and lose those changes? They stay in the file history.`,
          [
            { label: "Cancel", value: null },
            { label: "Undo anyway", value: "force", danger: true },
          ],
        );
        if (choice === "force") return undoRefactor(id, true);
        return;
      }
      throw error;
    }
    const restored = result.restored.map((item) => item.path);
    await reloadChanged(restored.filter((path) => !dirtyPaths.includes(path)));
    toast(`Undone: ${restored.length} file${restored.length === 1 ? "" : "s"} restored`);
    if (shared.result) scanShared();
  }
  async function inlineInclude(name) {
    const buffer = current();
    if (!buffer) return;
    if (dirty(buffer)) throw new Error("Save or discard your changes first");
    const choice = await confirmDialog(
      "Inline the template",
      `Replace {% include "${name}" %} in ${buffer.path} with the template's text, so this document can differ from the shared copy? The output stays the same and you can undo it.`,
      [
        { label: "Cancel", value: null },
        { label: "Inline", value: "inline", primary: true },
      ],
    );
    if (choice !== "inline") return;
    const result = await api("/api/refactor/inline", {
      method: "POST",
      body: JSON.stringify({ path: buffer.path, name, revision: buffer.revision }),
    });
    await reloadChanged([buffer.path]);
    toast(`Inlined ${name}`, false, undoAction(result.undo));
  }
  async function loadGit() {
    const data = await api("/api/git/status");
    $("git-branch").lastElementChild.textContent = data.branch || "No Git";
    const container = $("git-panel");
    container.replaceChildren();
    if (!data.available) {
      container.append(
        el(
          "p",
          "inspector-note",
          "This workspace is not inside a Git repository.",
        ),
      );
      return;
    }
    const heading = el("div", "git-heading");
    heading.append(icon("git"), el("span", null, data.branch));
    container.append(heading);
    const controls = el("div", "property-row");
    controls.append(
      option("New branch", "Create from current branch", "git", () =>
        gitBranch(),
      ),
      option("Pull", "Fast-forward only", "refresh", () => gitPull()),
    );
    container.append(controls);
    const staged = data.files.filter((f) => f.staged),
      unstaged = data.files.filter((f) => !f.staged || f.code[1] !== " ");
    for (const [label, list] of [
      ["STAGED CHANGES", staged],
      ["CHANGES", unstaged],
    ]) {
      container.append(el("label", "field-label", label + " · " + list.length));
      for (const item of list) {
        const row = el("div", "git-file");
        const diff = el("button", null, item.path);
        diff.title = item.path;
        diff.onclick = () => gitDiff(item.path, label === "STAGED CHANGES");
        row.append(diff, el("span", "git-code", item.code));
        const stage = el("button", "icon-button small");
        stage.title = label === "STAGED CHANGES" ? "Unstage" : "Stage";
        stage.setAttribute("aria-label", stage.title + " " + item.path);
        stage.append(icon(label === "STAGED CHANGES" ? "undo" : "plus"));
        stage.onclick = async () => {
          try {
            await api("/api/git/action", {
              method: "POST",
              body: JSON.stringify({
                action: label === "STAGED CHANGES" ? "unstage" : "stage",
                path: item.path,
              }),
            });
            await loadGit();
          } catch (error) {
            toast(error.message, true);
          }
        };
        row.append(stage);
        container.append(row);
      }
    }
    if (!data.files.length)
      container.append(
        el("p", "inspector-note", "No changes in this workspace."),
      );
    const message = el("textarea", "input");
    message.placeholder = "Commit message";
    message.setAttribute("aria-label", "Commit message");
    message.style.marginTop = "15px";
    message.style.minHeight = "70px";
    const commit = el("button", "button primary wide", "Commit staged changes");
    commit.disabled = !staged.length;
    commit.style.marginTop = "8px";
    commit.onclick = async () => {
      if (!message.value.trim()) {
        message.focus();
        return;
      }
      try {
        const choice = await confirmDialog(
          "Commit staged changes?",
          `Commit ${staged.length} workspace file(s) on ${data.branch} with message: ${message.value}`,
          [
            { label: "Cancel", value: false },
            { label: "Commit", value: true, primary: true },
          ],
        );
        if (choice) {
          await api("/api/git/action", {
            method: "POST",
            body: JSON.stringify({ action: "commit", message: message.value }),
          });
          await loadGit();
          toast("Committed staged workspace changes");
        }
      } catch (error) {
        toast(error.message, true);
      }
    };
    container.append(
      message,
      commit,
      el("label", "field-label", "RECENT WORKSPACE COMMITS"),
    );
    for (const [hash, subject, ago] of data.history || []) {
      const item = el("div", "git-log");
      item.append(
        el("strong", null, subject),
        el("span", null, hash + " · " + ago),
      );
      container.append(item);
    }
  }
  async function gitDiff(path, staged) {
    const data = await api(
      "/api/git/diff?path=" + encodeURIComponent(path) + "&staged=" + staged,
    );
    const pre = el("pre", "git-diff");
    for (const line of data.diff.split("\n")) {
      const node = el(
        "div",
        line.startsWith("+")
          ? "diff-add"
          : line.startsWith("-")
            ? "diff-remove"
            : "",
        line,
      );
      pre.append(node);
    }
    dialog(
      (staged ? "Staged diff: " : "Diff: ") + path,
      pre,
      [{ label: "Close", run: (d) => d.close() }],
      true,
    );
  }
  function gitBranch() {
    dialog(
      "Create a Git branch",
      `<p>Create and switch to a new branch from the current commit.</p><label for="branch-name">Branch name</label><input class="input" id="branch-name" placeholder="feature/document-update">`,
      [
        { label: "Cancel", run: (d) => d.close() },
        {
          label: "Create branch",
          primary: true,
          run: async (d) => {
            await api("/api/git/action", {
              method: "POST",
              body: JSON.stringify({
                action: "branch",
                branch: $("branch-name").value.trim(),
              }),
            });
            d.close();
            await loadGit();
          },
        },
      ],
    );
  }
  async function gitPull() {
    const choice = await confirmDialog(
      "Pull repository changes?",
      "Fetch and fast-forward the current branch from its configured upstream. Git will stop if a merge is needed.",
      [
        { label: "Cancel", value: false },
        { label: "Pull changes", value: true, primary: true },
      ],
    );
    if (choice) {
      await api("/api/git/action", {
        method: "POST",
        body: JSON.stringify({ action: "pull" }),
      });
      toast("Repository updated");
      await loadTree();
      await loadGit();
    }
  }
  async function checkChanges() {
    if (document.hidden || state.checkingChanges) return;
    state.checkingChanges = true;
    try {
      const data = await api("/api/changes");
      $("connection-dot").classList.remove("offline");
      $("connection-status").textContent = "Connected";
      if (state.pendingFileRefresh || data.signature !== state.changeSignature) {
        state.pendingFileRefresh = false;
        await loadTree();
        for (const [path, buffer] of state.buffers) {
          try {
            const observedRevision = buffer.revision;
            if (buffer.saving) {
              state.pendingFileRefresh = true;
              continue;
            }
            const disk = await api(
              "/api/file?path=" + encodeURIComponent(path),
            );
            if (state.buffers.get(path) !== buffer || buffer.saving ||
                buffer.revision !== observedRevision) {
              state.pendingFileRefresh = true;
              continue;
            }
            if (disk.revision !== buffer.revision) {
              if (!dirty(buffer) || disk.content === buffer.content) {
                const viewState = state.active === path
                  ? state.editor?.saveViewState() : null;
                buffer.saved = disk.content;
                buffer.content = disk.content;
                buffer.revision = disk.revision;
                state.switching = true;
                try {
                  if (buffer.model && buffer.model.getValue() !== disk.content)
                    buffer.model.setValue(disk.content);
                } finally {
                  state.switching = false;
                }
                if (viewState) state.editor.restoreViewState(viewState);
                if (state.active === path && state.fallback)
                  state.fallback.value = disk.content;
                if (state.active === path && state.mode === "write") renderWrite();
              } else if (disk.content === buffer.saved) {
                buffer.revision = disk.revision;
              }
            }
          } catch (error) {
            state.pendingFileRefresh = true;
            if (error.status === 404)
              toast("File removed on disk: " + path, true);
          }
        }
        state.revision++;
        persist();
        schedulePreview();
        if (state.nav === "git") await loadGit();
      }
      state.changeSignature = data.signature;
    } catch {
      $("connection-dot").classList.add("offline");
      $("connection-status").textContent = "Reconnecting…";
    } finally {
      state.checkingChanges = false;
    }
  }
  async function init() {
    hydrate();
    monacoReady = initMonaco();
    $("linked-scroll").onchange = () => {
      state.linkedScroll = $("linked-scroll").checked;
      store("linkedScroll", state.linkedScroll);
      if (state.linkedScroll) scheduleSourceScroll();
      else {
        state.view?.cancelSourceScroll();
        if (state.previewWindow && !state.previewWindow.closed)
          state.previewWindow.postMessage({type: "md-doc-source-scroll-cancel"}, location.origin);
      }
    };
    createPanels();
    wireImportDrop();
    document.addEventListener("click", (event) => {
      const action = event.target.closest("[data-action]");
      if (action) {
        const fn = actions[action.dataset.action];
        state.lastActionEl = action;
        if (fn)
          Promise.resolve()
            .then(fn)
            .catch((error) => toast(error.message, true));
      }
      const tool = event.target.closest("[data-insert]");
      if (tool) insert(tool.dataset.insert);
      const rail = event.target.closest("[data-nav]");
      if (rail) nav(rail.dataset.nav);
      const edit = event.target.closest("[data-edit-mode]");
      if (edit) setEditMode(edit.dataset.editMode);
      const inspection = event.target.closest("[data-inspect]");
      if (inspection) {
        state.inspectTab = inspection.dataset.inspect;
        renderInspector();
      }
    });
    $("md-doc-save-btn").onclick = () => save();
    // Dialog close rules (every dialog() and confirmDialog() shares #form-dialog):
    // Escape, Cancel, the close button or a completed action close it; a click
    // outside never does, so nothing typed is lost. Only quick open (a picker,
    // not a dialog) dismisses on an outside click, as VS Code's does.
    $("dialog-close").onclick = () => $("form-dialog").close();
    $("dialog-form").onsubmit = (event) => event.preventDefault();
    $("command-dialog").addEventListener("click", (event) => {
      const node = $("command-dialog");
      if (event.target !== node) return;
      const rect = node.getBoundingClientRect();
      if (
        event.clientX < rect.left ||
        event.clientX > rect.right ||
        event.clientY < rect.top ||
        event.clientY > rect.bottom
      )
        node.close();
    });
    $("file-filter").oninput = renderTree;
    $("md-doc-tree").addEventListener("keydown", treeKeydown);
    $("auto-preview").onchange = () => {
      state.auto = $("auto-preview").checked;
      store("auto", state.auto);
      if (state.auto) schedulePreview(0);
      else {
        clearTimeout(state.timer);
        if (state.job)
          api("/api/jobs/" + state.job, { method: "DELETE" }).catch(() => {});
        setRenderState("Paused", "stale");
      }
    };
    let searchTimer;
    $("workspace-query").oninput = () => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(async () => {
        const query = $("workspace-query").value;
        try {
          const result = await api(
            "/api/search?q=" + encodeURIComponent(query),
          );
          if (query !== $("workspace-query").value) return;
          $("search-results").replaceChildren();
          for (const item of result.results) {
            const button = el("button", "search-result");
            button.append(
              el("strong", null, item.path + ":" + item.line),
              el("small", null, item.text),
            );
            button.onclick = () => openFile(item.path, item.line);
            $("search-results").append(button);
          }
          if (!result.results.length && query)
            $("search-results").append(
              el("p", "inspector-note", "No matches."),
            );
        } catch (error) {
          toast(error.message, true);
        }
      }, 250);
    };
    $("command-query").oninput = () => {
      state.commandIndex = 0;
      commandResults();
    };
    $("command-query").onkeydown = (event) => {
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        state.commandIndex = Math.max(
          0,
          Math.min(
            state.commands.length - 1,
            state.commandIndex + (event.key === "ArrowDown" ? 1 : -1),
          ),
        );
        commandResults();
        $("command-results").children[state.commandIndex]?.scrollIntoView({
          block: "nearest",
        });
      }
      if (event.key === "Enter") {
        event.preventDefault();
        executeCommand(state.commandIndex);
      }
    };
    document.addEventListener(
      "keydown",
      (event) => {
        if (event.key === "Escape") {
          if (state.inlineTemplate) {
            closeInlineTemplate();
            state.editor.focus();
          }
          if ($("studio").classList.contains("focus")) setFocusMode(false);
        }
        if (event.key === "F6" && !event.ctrlKey && !event.metaKey && !event.altKey) {
          event.preventDefault();
          event.stopPropagation();
          state.panels?.focusNext(event.shiftKey ? -1 : 1);
          return;
        }
        if (event.key === "F1") {
          event.preventDefault();
          event.stopPropagation();
          commandPalette("commands");
          return;
        }
        if (!(event.ctrlKey || event.metaKey)) return;
        const pressed = event.key.toLowerCase();
        // Inside the source or Write editor Ctrl/Cmd+B stays Bold; elsewhere it toggles
        // the sidebar as in VS Code.
        const typing = event.target.closest?.(".monaco-editor, [contenteditable='true'], [contenteditable='']");
        if (pressed === "b" && !event.shiftKey && !event.altKey && !typing) {
          event.preventDefault();
          event.stopPropagation();
          actions["nav-toggle"]();
          return;
        }
        if (pressed === "v" && event.shiftKey && !event.altKey && !event.target.closest?.("[contenteditable='true'], [contenteditable='']")) {
          event.preventDefault();
          event.stopPropagation();
          actions["toggle-preview"]();
          return;
        }
        // Ctrl/Cmd+N as in VS Code; Ctrl/Cmd+Alt+N where the browser keeps Ctrl+N.
        if ((pressed === "n" || event.code === "KeyN") && !event.shiftKey) {
          if ($("form-dialog").open || $("command-dialog").open || state.inlineEdit) return;
          event.preventDefault();
          event.stopPropagation();
          const button = document.querySelector('#sidebar [data-action="new"]');
          newDocumentMenu(button?.offsetParent ? button : menuAnchor());
          return;
        }
        if (["p", "k", "s"].includes(event.key.toLowerCase())) {
          event.preventDefault();
          event.stopPropagation();
          if (event.key.toLowerCase() === "s") save();
          else
            commandPalette(
              event.key.toLowerCase() === "p" && !event.shiftKey
                ? "files"
                : "commands",
            );
        }
      },
      true,
    );
    window.addEventListener("beforeunload", (event) => {
      if ([...state.buffers.values()].some(dirty)) {
        event.preventDefault();
        event.returnValue = "";
      }
    });
    matchMedia("(prefers-color-scheme: dark)").addEventListener(
      "change",
      () => {
        if (state.appearance === "system") applyAppearance();
      },
    );
    try {
      state.workspace = await api("/api/capabilities");
      state.session = state.workspace.session;
      await preloadUiState();
      const badge = document.querySelector(".local-badge");
      badge.replaceChildren(
        el("i"),
        document.createTextNode(state.workspace.remote ? " Remote" : " Local"),
      );
      $("workspace-button").title = state.workspace.workspace;
      state.recoveryDrafts = readStorage("drafts", {});
      $("workspace-name").textContent = state.workspace.name;
      $("tree-root-name").textContent = state.workspace.name;
      $("workspace-button").onclick = openWorkspaceChooser;
      // Plugin scripts register their panels before the saved layout is restored.
      await state.plugins?.load();
      await state.panels.restore();
      syncExplorerTitle();
      state.appearance = readStorage("appearance", "system");
      state.auto = readStorage("auto", true);
      state.linkedScroll = readStorage("linkedScroll", true);
      $("linked-scroll").checked = state.linkedScroll;
      state.previewDelay = readStorage("previewDelay", 1500);
      $("auto-preview").checked = state.auto;
      applyAppearance();
      await loadTree();
      applyLayout();
      const session = readStorage("session", {});
      for (const path of session.paths || [])
        try {
          const restored = await loadBuffer(path);
          restored.edited =
            (session.editedPaths || []).includes(path) || dirty(restored);
        } catch {}
      if (session.pinned && !state.buffers.has(session.pinned))
        try {
          const previewBuffer = await loadBuffer(session.pinned);
          previewBuffer.tabHidden = true;
        } catch {}
      if (session.pinned && state.buffers.has(session.pinned))
        state.pinned = session.pinned;
      if (session.active && state.buffers.has(session.active))
        await openFile(session.active);
      if (session.pinned && state.buffers.has(session.pinned))
        state.pinned = session.pinned;
      await checkChanges();
      loadGit().catch(() => {});
      offerLegacyCleanup().catch(() => {});
      setInterval(checkChanges, 1000);
      window.addEventListener("focus", checkChanges);
      document.addEventListener("visibilitychange", checkChanges);
      const parameters = new URLSearchParams(location.search);
      if (parameters.get("file")) await openFile(parameters.get("file"));
      else if (parameters.get("sample") === "1") await actions["open-sample"]();
    } catch (error) {
      toast("Could not connect to the workspace: " + error.message, true);
      $("connection-status").textContent = "Disconnected";
      if (!state.panels.restored) await state.panels.restore().catch(() => {});
    }
    renderDiagnostics();
    renderProblems();
  }
  // ── Panels ───────────────────────────────────────────────────────────────
  // Each existing view is a dock panel. To add one (e.g. the Styles inspector or an HTML
  // preview from #90), give it a root element in #panel-park and a definition here, or
  // call state.panels.register(definition) later.
  function createPanels() {
    const definitions = [
      {
        id: "editor",
        title: "Editor",
        element: $("editor-pane"),
        closable: false,
        focusTarget: () =>
          document.querySelector("#md-doc-monaco textarea") ||
          (!$("write-editor").hidden && $("write-editor")) ||
          state.fallback,
      },
      {
        id: "preview",
        title: "Preview",
        element: $("preview-pane"),
        placement: (dock) =>
          dock.getPanel("editor")
            ? { position: { referencePanel: "editor", direction: "right" } }
            : {},
        focusTarget: () => $("pdf-container"),
        actions: [
          {
            id: "popout",
            label: "Move preview to new window",
            icon: "external",
            run: () => popOutPreview(),
          },
        ],
      },
      {
        id: "problems",
        title: "Problems",
        element: $("problems-panel"),
        size: { height: 220 },
        hiddenByDefault: true,
        activeByDefault: true,
        placement: (dock) =>
          dock.getPanel("output")
            ? { position: { referencePanel: "output", direction: "within" } }
            : { position: { direction: "below" } },
      },
      {
        id: "output",
        title: "Output",
        element: $("diagnostics-panel"),
        size: { height: 220 },
        hiddenByDefault: true,
        placement: (dock) =>
          dock.getPanel("problems")
            ? { position: { referencePanel: "problems", direction: "within" }, inactive: true }
            : { position: { direction: "below" } },
      },
      {
        id: "explorer",
        title: "Files",
        element: $("sidebar"),
        size: { width: 240 },
        placement: () => ({ position: { direction: "left" } }),
        focusTarget: () =>
          $("sidebar").querySelector(".sidebar-content:not([hidden]) button, .sidebar-content:not([hidden]) input") ||
          $("file-filter"),
      },
      {
        id: "inspector",
        title: "Inspector",
        element: $("inspector"),
        size: { width: 360 },
        hiddenByDefault: true,
        placement: (dock) =>
          dock.getPanel("preview")
            ? { position: { referencePanel: "preview", direction: "right" } }
            : { position: { direction: "right" } },
      },
    ];
    const panels = window.MdDocPanels.createPanelLayout({
      container: $("dock"),
      park: $("panel-park"),
      panels: definitions,
      icon,
      // The server scopes UI state to the workspace, so the key is just "layout".
      loadState: () => loadUiState("layout"),
      saveState: (value) => saveUiState("layout", value),
    });
    const restore = panels.restore;
    panels.restore = async () => {
      const result = await restore();
      panels.restored = true;
      return result;
    };
    panels.onChange(() => applyLayout());
    state.panels = panels;
    // Editor extensions from md-doc plugins (plugin-host.js): window.MdDocEditor.
    state.plugins = window.MdDocPluginHost?.create({
      api,
      el,
      icon,
      toast,
      panels,
      park: $("panel-park"),
      activeFile: () => state.active,
      source: () => {
        const buffer = current();
        return buffer ? (buffer.model ? buffer.model.getValue() : buffer.content) : null;
      },
      editor: () => state.editor || null,
      buffers,
      async readFile(path) {
        const open = state.buffers.get(path);
        if (open) return open.model ? open.model.getValue() : open.content;
        try {
          return (await api("/api/file?path=" + encodeURIComponent(path))).content;
        } catch (error) {
          if (error.status === 404) return null;
          throw error;
        }
      },
      openFile: (path) => openFile(path),
      async replaceSource(path, text) {
        await openFile(path);
        if (state.active !== path) throw new Error(`Could not open ${path}`);
        if (state.editor) state.editor.pushUndoStop();
        sourceValue(text); // one undoable edit; the buffer stays unsaved
        if (state.editor) state.editor.pushUndoStop();
      },
      async createFile(path, text) {
        await api("/api/files/action", {
          method: "POST",
          body: JSON.stringify({ action: "new", path, content: text }),
        });
        await loadTree();
        await openFile(path);
      },
      dialog,
      refreshPreview: () => schedulePreview(0, true),
      lintIssues: () => state.lintIssues || [],
    });
  }
  document.readyState === "loading"
    ? document.addEventListener("DOMContentLoaded", init)
    : init();
})();
