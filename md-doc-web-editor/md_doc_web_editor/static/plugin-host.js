/* Editor extensions from md-doc plugins (Plugin.editor, md_doc_web_editor/extensions.py).
 *
 * The editor loads each plugin's styles and scripts after it has a session and before
 * it restores the panel layout. A plugin script talks to the editor only through
 * window.MdDocEditor (API version 1):
 *
 *   MdDocEditor.addTokens({ rules, colors })   // syntax colouring, any time
 *   MdDocEditor.plugin("name", (host) => {      // runs once the editor is ready
 *     host.fetch("path", { method, json })       // JSON from /api/plugins/<name>/path
 *     host.registerPanel({ id, title, element, placement, size })  // a dock panel
 *     host.registerCommand({ title, run })       // an entry in the command palette (F1)
 *     host.addTokens({ rules, colors })
 *     host.on("file" | "preview" | "editor", (detail) => …) // active file changed /
 *                                                // preview updated / source editor ready
 *     host.activeFile(), host.source()           // the open document and its text
 *     host.editor()                              // the Monaco source editor, or null
 *     host.buffers()                             // { path: text } of every unsaved file
 *     host.readFile(path)                        // a file's text: its buffer, else disk
 *     host.openFile(path)                        // open a file in the editor
 *     host.replaceSource(path, text)             // open it; replace its text as one undo
 *     host.createFile(path, text)                // create a workspace file and open it
 *     host.dialog(title, body, actions, wide)    // the editor's modal dialog
 *     host.refreshPreview()                      // re-render the pinned preview now
 *     host.lintIssues()                          // the last "Check workspace" results
 *     host.toast(message, isError), host.el(tag, className, text), host.icon(name)
 *   });
 *
 * `rules` are Monarch rules for the Markdown tokenizer, e.g.
 * [/<!--\s*ai:.*?-->/, "directive.ai"]; `colors` are theme rules for those tokens, e.g.
 * { token: "directive.ai", foreground: "8b5cf6", fontStyle: "bold" } (light theme).
 * The full guide is in docs/handbook.md (Plugins › Editor extensions).
 */
(() => {
  "use strict";
  const VERSION = 1;
  const setups = [];
  const MdDocEditor = {
    version: VERSION,
    plugin(name, setup) {
      if (typeof name !== "string" || typeof setup !== "function")
        throw new TypeError("MdDocEditor.plugin(name, setup) needs a name and a function");
      setups.push({ name, setup });
    },
    addTokens(spec) {
      window.addMdDocTokens?.(spec || {});
    },
  };
  window.MdDocEditor = MdDocEditor;

  const placements = {
    left: () => ({ position: { direction: "left" } }),
    right: () => ({ position: { direction: "right" } }),
    bottom: () => ({ position: { direction: "below" } }),
  };

  function loadScript(src) {
    return new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = src;
      script.dataset.plugin = "true";
      script.onload = resolve;
      script.onerror = () => reject(new Error("could not load " + src));
      document.head.append(script);
    });
  }

  /* core: { api, el, icon, toast, panels, park, activeFile, source, editor, buffers,
     readFile, openFile, replaceSource, createFile, dialog, refreshPreview, lintIssues }
     from editor.js. */
  function create(core) {
    const commands = [];
    const listeners = { file: [], preview: [], editor: [] };
    const loaded = [];

    function hostFor(name) {
      const prefix = "/api/plugins/" + encodeURIComponent(name) + "/";
      return {
        name,
        version: VERSION,
        fetch(path, options = {}) {
          const { json, ...rest } = options;
          return core.api(prefix + String(path).replace(/^\/+/, ""), {
            ...rest,
            ...(json !== undefined ? { body: JSON.stringify(json) } : {}),
          });
        },
        registerPanel({ id, title, element, placement = "right", size }) {
          if (!id || !element) throw new TypeError("registerPanel needs an id and an element");
          const panelId = `plugin-${name}-${id}`;
          element.classList.add("plugin-panel");
          if (!element.isConnected) core.park.append(element);
          core.panels.register({
            id: panelId,
            title: title || id,
            element,
            // Not in the default layout: adding a panel there and hiding it would
            // resize its neighbours. It is added the first time it is shown.
            inDefault: false,
            size: size || (placement === "bottom" ? { height: 220 } : { width: 320 }),
            placement: placements[placement] || placements.right,
          });
          const handle = {
            id: panelId,
            show: () => core.panels.show(panelId, { focus: true }),
            hide: () => core.panels.hide(panelId),
            isShown: () => core.panels.isShown(panelId),
          };
          commands.push({ title: `Show ${title || id}`, run: handle.show, plugin: name });
          return handle;
        },
        registerCommand({ title, run }) {
          if (!title || typeof run !== "function")
            throw new TypeError("registerCommand needs a title and a run function");
          commands.push({ title, run, plugin: name });
        },
        addTokens: MdDocEditor.addTokens,
        on(event, handler) {
          if (!listeners[event]) throw new TypeError(`Unknown editor event "${event}"`);
          listeners[event].push(handler);
          // The source editor may be ready before the plugin starts: tell it at once.
          const editor = event === "editor" ? core.editor?.() : null;
          if (editor) handler(editor);
        },
        activeFile: () => core.activeFile(),
        source: () => core.source(),
        editor: () => core.editor?.() || null,
        buffers: () => ({ ...(core.buffers?.() || {}) }),
        readFile: (path) => core.readFile(path),
        openFile: (path) => core.openFile(path),
        replaceSource: (path, text) => core.replaceSource(path, text),
        createFile: (path, text) => core.createFile(path, text),
        dialog: (title, body, actions = [], wide = false) =>
          core.dialog(title, body, actions, wide),
        refreshPreview: () => core.refreshPreview(),
        lintIssues: () => (core.lintIssues?.() || []).map((issue) => ({ ...issue })),
        toast: core.toast,
        el: core.el,
        icon: core.icon,
      };
    }

    async function load() {
      let data;
      try {
        data = await core.api("/api/plugins");
      } catch {
        return loaded; // an editor without plugin support
      }
      for (const plugin of data.plugins || []) {
        if (plugin.error) {
          core.toast(`Plugin ${plugin.name}: ${plugin.error}`, true);
          continue;
        }
        for (const href of plugin.styles || []) {
          const link = document.createElement("link");
          link.rel = "stylesheet";
          link.href = href;
          link.dataset.plugin = plugin.name;
          document.head.append(link);
        }
        try {
          for (const src of plugin.scripts || []) await loadScript(src);
          loaded.push(plugin.name);
        } catch (error) {
          core.toast(`Plugin ${plugin.name}: ${error.message}`, true);
        }
      }
      for (const { name, setup } of setups.splice(0)) {
        try {
          await setup(hostFor(name));
        } catch (error) {
          console.error(error);
          core.toast(`Plugin ${name} failed to start: ${error.message}`, true);
        }
      }
      return loaded;
    }

    function emit(event, detail) {
      for (const handler of listeners[event] || [])
        try {
          handler(detail);
        } catch (error) {
          console.error(error);
        }
    }

    return { load, emit, commands: () => commands.slice() };
  }

  window.MdDocPluginHost = { create };
})();
