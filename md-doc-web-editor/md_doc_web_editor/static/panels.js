/* Dockable panel layout for the studio (VS Code style), built on the vendored dockview-core.
 *
 * The studio's views keep their own DOM nodes and ids. Each one is registered here as a
 * panel; dockview only decides where the node is shown. A panel that is closed goes back
 * to a hidden "park" element, so document.getElementById keeps finding it and the rest of
 * the editor never needs to know whether a view is on screen.
 *
 * Extension point: call `layout.register({...})` with a new definition (see `definitions`
 * in editor.js) to add a panel, e.g. the Styles inspector or an HTML preview (#90). A
 * registered panel that a saved layout does not mention stays closed until `show(id)`.
 */
(() => {
  const LAYOUT_VERSION = 1;

  function createPanelLayout(options) {
    const DV = window["dockview-core"];
    if (!DV) throw new Error("The panel layout library did not load.");
    const { container, park, loadState, saveState, icon } = options;
    const definitions = new Map();
    const order = [];
    const unknown = new Set();
    let api,
      saveTimer,
      restoring = false,
      detached = new Set(),
      changeListener = () => {};

    function register(definition) {
      if (!definitions.has(definition.id)) order.push(definition.id);
      definitions.set(definition.id, definition);
      definition.element.dataset.panel = definition.id;
    }
    for (const definition of options.panels) register(definition);

    // ── Renderers ───────────────────────────────────────────────────────────
    function createComponent({ name }) {
      const definition = definitions.get(name);
      const host = document.createElement("div");
      host.className = "dock-panel-host";
      return {
        element: host,
        init(params) {
          host.dataset.panelHost = params.api.id;
          if (definition) host.append(definition.element);
          else unknown.add(params.api.id);
        },
        dispose() {
          // A newer host may already own the node (e.g. after fromJSON); leave it there.
          if (definition && definition.element.parentElement === host)
            park.append(definition.element);
        },
      };
    }
    function createTabComponent() {
      const tab = new DV.DefaultTab();
      return {
        element: tab.element,
        init(params) {
          tab.init(params);
          const definition = definitions.get(params.api.id);
          tab.element.dataset.panelTab = params.api.id;
          tab.element.title = params.title + " (double-click to maximise)";
          if (definition && definition.closable === false)
            tab.element.classList.add("dock-tab-fixed");
          tab.element.addEventListener("dblclick", (event) => {
            if (event.target.closest(".dv-default-tab-action")) return;
            toggleMaximize(params.api.id);
          });
        },
        dispose() {
          tab.dispose();
        },
      };
    }

    function createRightHeaderActionComponent(group) {
      const element = document.createElement("div");
      element.className = "dock-header-actions";
      const disposables = [];
      const render = () => {
        element.replaceChildren();
        const panel = group.activePanel;
        const definition = panel && definitions.get(panel.id);
        for (const action of definition?.actions || []) {
          const button = document.createElement("button");
          button.type = "button";
          button.className = "icon-button small";
          button.title = action.label;
          button.setAttribute("aria-label", action.label);
          button.dataset.panelAction = action.id;
          button.append(icon(action.icon));
          button.onclick = () => action.run();
          element.append(button);
        }
        const maximized = group.api.isMaximized();
        const toggle = document.createElement("button");
        toggle.type = "button";
        toggle.className = "icon-button small";
        const label = maximized ? "Restore panel size" : "Maximise panel";
        toggle.title = label;
        toggle.setAttribute("aria-label", label);
        toggle.dataset.panelAction = "maximize";
        toggle.append(icon(maximized ? "minimize" : "maximize"));
        toggle.onclick = () => panel && toggleMaximize(panel.id);
        element.append(toggle);
      };
      return {
        element,
        init() {
          disposables.push(group.api.onDidActivePanelChange(render));
          disposables.push(api.onDidMaximizedGroupChange(render));
          render();
        },
        dispose() {
          disposables.forEach((item) => item.dispose());
        },
      };
    }

    api = DV.createDockview(container, {
      theme: { ...DV.themeLight, className: "dockview-theme-light dockview-theme-mddoc" },
      defaultRenderer: "always",
      defaultTabComponent: "studio-tab",
      disableFloatingGroups: true,
      createComponent,
      createTabComponent,
      createRightHeaderActionComponent,
    });

    // ── Queries ─────────────────────────────────────────────────────────────
    const panel = (id) => api.getPanel(id);
    function isShown(id) {
      const item = panel(id);
      if (!item || !item.group.api.isVisible) return false;
      if (item.group.activePanel !== item) return false;
      if (api.hasMaximizedGroup() && !item.group.api.isMaximized()) return false;
      return true;
    }
    // The group's own element is laid out synchronously; panel contents follow a frame later.
    function box(id) {
      return isShown(id) ? panel(id).group.element.getBoundingClientRect() : null;
    }

    // ── Mutations ───────────────────────────────────────────────────────────
    function add(id) {
      const definition = definitions.get(id);
      const placement = definition.placement?.(api) || {};
      const item = api.addPanel({
        id,
        component: id,
        title: definition.title,
        ...placement,
      });
      if (definition.size) {
        // A fresh group takes the size it is given; an existing group keeps its size.
        if (item.group.panels.length === 1) item.group.api.setSize(definition.size);
      }
      return item;
    }
    function show(id, { focus = false } = {}) {
      if (!definitions.has(id)) return;
      if (api.hasMaximizedGroup() && !panel(id)?.group.api.isMaximized())
        api.exitMaximizedGroup();
      let item = panel(id);
      if (!item) item = add(id);
      if (!item.group.api.isVisible) item.group.api.setVisible(true);
      if (item.group.activePanel !== item) item.api.setActive();
      if (focus) focusPanel(id);
      changed();
    }
    function hide(id) {
      const item = panel(id);
      if (!item) return;
      if (item.group.api.isMaximized()) api.exitMaximizedGroup();
      // Closing the editor's tab group would hide the editor; close just this panel there.
      const sharesEditor = id !== "editor" && item.group.panels.some((p) => p.id === "editor");
      if (sharesEditor) item.api.close();
      else item.group.api.setVisible(false);
      changed();
    }
    function toggle(id, options) {
      if (isShown(id)) hide(id);
      else show(id, options);
    }
    function move(id, referenceId, position) {
      show(id);
      show(referenceId);
      const item = panel(id),
        reference = panel(referenceId);
      if (item.group === reference.group && item.group.panels.length === 1) return;
      item.api.moveTo({ group: reference.group, position });
      changed();
    }
    function toggleMaximize(id) {
      const item = panel(id);
      if (!item) return;
      if (item.group.api.isMaximized()) api.exitMaximizedGroup();
      else {
        show(id);
        item.api.maximize();
      }
      changed();
    }
    function setTitle(id, title) {
      panel(id)?.api.setTitle(title);
    }
    function focusPanel(id) {
      const definition = definitions.get(id);
      const target =
        definition.focusTarget?.() ||
        definition.element.querySelector(
          "input:not([hidden]), textarea, [tabindex='0'], button:not([disabled])",
        ) ||
        definition.element;
      if (!target.hasAttribute("tabindex") && target === definition.element)
        target.tabIndex = -1;
      panel(id)?.api.setActive();
      target.focus();
    }
    // F6 order: visible panels from left to right, then top to bottom (VS Code's parts).
    function focusNext(step = 1) {
      const visible = order
        .filter(isShown)
        .map((id) => ({ id, rect: box(id) }))
        .filter((item) => item.rect)
        .sort((a, b) => a.rect.top - b.rect.top || a.rect.left - b.rect.left);
      if (!visible.length) return null;
      const active = document.activeElement;
      let index = visible.findIndex((item) =>
        definitions.get(item.id).element.contains(active),
      );
      index = index < 0 ? (step > 0 ? -1 : 0) : index;
      const next = visible[(index + step + visible.length) % visible.length].id;
      focusPanel(next);
      return next;
    }

    // ── Default layout, persistence and reset ──────────────────────────────
    function buildDefault() {
      api.clear();
      for (const id of order) {
        const definition = definitions.get(id);
        if (definition.inDefault === false) continue;
        add(id);
      }
      for (const id of order)
        if (definitions.get(id).hiddenByDefault && panel(id)) panel(id).group.api.setVisible(false);
      for (const id of order) {
        const definition = definitions.get(id);
        if (definition.activeByDefault && panel(id)) panel(id).api.setActive();
      }
      // The editor and the preview start with equal shares of the space between them.
      const editor = panel("editor"),
        preview = panel("preview");
      if (editor && preview && editor.group !== preview.group) {
        const horizontal = Math.abs(editor.group.api.height - preview.group.api.height) < 2;
        const key = horizontal ? "width" : "height";
        editor.group.api.setSize({
          [key]: (editor.group.api[key] + preview.group.api[key]) / 2,
        });
      }
      editor?.api.setActive();
    }
    function serialize() {
      return { version: LAYOUT_VERSION, dock: api.toJSON(), detached: [...detached] };
    }
    function save() {
      clearTimeout(saveTimer);
      saveTimer = setTimeout(() => {
        saveTimer = null;
        Promise.resolve(saveState(serialize())).catch(() => {});
      }, 250);
    }
    async function restore() {
      restoring = true;
      let saved = null;
      try {
        saved = await loadState();
      } catch {}
      let restored = false;
      if (saved?.version === LAYOUT_VERSION && saved.dock) {
        try {
          unknown.clear();
          api.fromJSON(saved.dock);
          for (const id of unknown) panel(id)?.api.close();
          restored = !!panel("editor");
        } catch {
          restored = false;
        }
      }
      if (!restored) buildDefault();
      // A panel that was moved to its own window comes back when the editor reloads.
      for (const id of saved?.detached || []) if (restored) show(id);
      detached.clear();
      restoring = false;
      changed();
      return restored;
    }
    async function reset() {
      detached.clear();
      buildDefault();
      changed();
    }
    function setDetached(id, value) {
      if (value) detached.add(id);
      else detached.delete(id);
      save();
    }

    // ── Keyboard access to the dock's resize handles ───────────────────────
    function decorateSashes() {
      for (const sash of container.querySelectorAll(".dv-sash")) {
        if (sash.dataset.decorated) continue;
        sash.dataset.decorated = "true";
        const vertical = !!sash.closest(".dv-split-view-container.dv-horizontal");
        sash.tabIndex = 0;
        sash.setAttribute("role", "separator");
        sash.setAttribute("aria-orientation", vertical ? "vertical" : "horizontal");
        sash.setAttribute("aria-label", "Resize panels");
        sash.addEventListener("keydown", (event) => {
          const directions = { ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1 };
          if (!(event.key in directions)) return;
          const horizontalKey = ["ArrowLeft", "ArrowRight"].includes(event.key);
          if (horizontalKey !== vertical) return;
          event.preventDefault();
          dragSash(sash, directions[event.key] * (event.shiftKey ? 64 : 16), vertical);
        });
        sash.addEventListener("dblclick", () => equalizeAround(sash, vertical));
      }
    }
    // dockview resizes on pointer events only, so a keyboard step replays a short drag.
    function dragSash(sash, delta, vertical) {
      const rect = sash.getBoundingClientRect();
      const x = rect.left + rect.width / 2,
        y = rect.top + rect.height / 2;
      const init = (cx, cy) => ({
        bubbles: true,
        cancelable: true,
        pointerId: 91,
        isPrimary: true,
        button: 0,
        buttons: 1,
        clientX: cx,
        clientY: cy,
      });
      const end = vertical ? [x + delta, y] : [x, y + delta];
      sash.dispatchEvent(new PointerEvent("pointerdown", init(x, y)));
      sash.ownerDocument.dispatchEvent(new PointerEvent("pointermove", init(...end)));
      sash.ownerDocument.dispatchEvent(new PointerEvent("pointerup", init(...end)));
      sash.focus();
    }
    // Double-click a handle: the sidebar returns to its default width; elsewhere the two
    // neighbours share the space equally.
    function equalizeAround(sash, vertical) {
      const rect = sash.getBoundingClientRect();
      const edge = vertical ? rect.left + rect.width / 2 : rect.top + rect.height / 2;
      const before = api.groups.find((group) => {
        if (!group.api.isVisible) return false;
        const r = group.element.getBoundingClientRect();
        const overlaps = vertical
          ? r.top < rect.bottom && r.bottom > rect.top
          : r.left < rect.right && r.right > rect.left;
        return overlaps && Math.abs((vertical ? r.right : r.bottom) - edge) < 4;
      });
      const after = api.groups.find((group) => {
        if (!group.api.isVisible) return false;
        const r = group.element.getBoundingClientRect();
        const overlaps = vertical
          ? r.top < rect.bottom && r.bottom > rect.top
          : r.left < rect.right && r.right > rect.left;
        return overlaps && Math.abs((vertical ? r.left : r.top) - edge) < 4;
      });
      if (!before) return;
      const defaultSize = before.panels
        .map((p) => definitions.get(p.id)?.size)
        .find((size) => size && (vertical ? size.width : size.height));
      if (defaultSize && before.panels.some((p) => p.id === "explorer"))
        before.api.setSize(defaultSize);
      else if (after) {
        const a = before.element.getBoundingClientRect(),
          b = after.element.getBoundingClientRect();
        before.api.setSize(
          vertical ? { width: (a.width + b.width) / 2 } : { height: (a.height + b.height) / 2 },
        );
      }
    }

    // ── Change notification ────────────────────────────────────────────────
    function changed() {
      decorateSashes();
      if (restoring) return;
      changeListener();
      save();
    }
    api.onDidLayoutChange(() => changed());
    // Save now instead of after the debounce. A reload straight after a resize must not
    // lose it: the page calls this from its own pagehide handler before it sends its
    // UI state, and this listener covers pages that do not.
    function flush() {
      if (!saveTimer || restoring) return;
      clearTimeout(saveTimer);
      saveTimer = null;
      Promise.resolve(saveState(serialize())).catch(() => {});
    }
    window.addEventListener("pagehide", flush);
    api.onDidActivePanelChange(() => changed());
    api.onDidMaximizedGroupChange(() => changed());

    return {
      api,
      register,
      restore,
      reset,
      flush,
      show,
      hide,
      toggle,
      move,
      isShown,
      box,
      setTitle,
      toggleMaximize,
      focusNext,
      focusPanel,
      setDetached,
      isMaximized: (id) => !!panel(id)?.group.api.isMaximized(),
      onChange(listener) {
        changeListener = listener;
      },
    };
  }

  window.MdDocPanels = { createPanelLayout };
})();
