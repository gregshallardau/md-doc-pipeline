/* The demo plugin's editor script: a "Word count" dock panel that calls the plugin's
   route, a palette command and colouring for <!-- demo: … --> (see plugin-host.js). */
MdDocEditor.addTokens({
  rules: [[/<!--\s*demo:.*?-->/, "directive.demo"]],
  colors: [{ token: "directive.demo", foreground: "0e7490", fontStyle: "bold" }],
});

MdDocEditor.plugin("demo", (host) => {
  const root = host.el("div", "demo-panel");
  const count = host.el("button", "button", "Count words");
  count.id = "demo-count";
  const result = host.el("p", "demo-result", "Open a document");
  result.id = "demo-result";
  count.onclick = async () => {
    const path = host.activeFile();
    if (!path) return;
    try {
      const data = await host.fetch("words?path=" + encodeURIComponent(path));
      result.textContent = `${data.path}: ${data.words} words`;
    } catch (error) {
      result.textContent = "Error: " + error.message;
    }
  };
  root.append(count, result);
  const panel = host.registerPanel({ id: "words", title: "Word count", element: root });
  host.registerCommand({ title: "Count words in this document", run: () => { panel.show(); count.click(); } });
  host.on("file", (path) => (root.dataset.file = path));
  window.demoPluginLoaded = true;
});
