"""A small md-doc plugin that extends the browser editor, for the editor's tests.

It adds a route (``/api/plugins/demo/words``) that counts the words of a workspace
file, a dock panel that calls it, a command, syntax colouring for its
``<!-- demo: … -->`` directive and a preview file pattern. Used by
``tests/test_editor_extensions.py`` and ``tests/browser/plugins.cjs``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from md_doc.api import (
    Directive,
    DirectiveCall,
    DocumentContext,
    EditorContext,
    EditorExtension,
    Plugin,
)


def routes(ctx: EditorContext) -> Any:
    from fastapi import APIRouter, Body, HTTPException

    router = APIRouter()

    @router.get("/words")
    def words(path: str) -> dict[str, Any]:
        try:
            target = ctx.resolve(path)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        if not target.is_file():
            raise HTTPException(404, "No such file")
        return {"plugin": ctx.plugin, "path": path, "words": len(target.read_text().split())}

    @router.post("/echo")
    def echo(text: str = Body(embed=True)) -> dict[str, Any]:
        return {"echo": text, "workspace": ctx.workspace.name, "prefix": ctx.prefix}

    return router


def demo(call: DirectiveCall, ctx: DocumentContext) -> str:
    return f"*demo ({ctx.mode}): {call.argument}*"


plugin = Plugin(
    name="demo",
    version="0.1",
    directives={"demo": Directive(demo)},
    editor=EditorExtension(
        routes=routes,
        static_dir=Path(__file__).parent / "static",
        scripts=("demo.js",),
        styles=("demo.css",),
        preview_files=(".demo-cache/*.json",),
    ),
)
