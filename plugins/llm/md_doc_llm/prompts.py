"""System prompts and the preset tasks behind ``md-doc ai draft|review|fix|ask``.

Every prompt carries the resolved ``brief`` config value (frontmatter or the ``_meta.yml``
cascade, deepest wins) when there is one.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from . import handbook

#: Bump when generation prompts change in a way that should invalidate cached results.
GENERATION_PROMPT_VERSION = 2

AGENT_INTRO = """\
You are the md-doc authoring agent. md-doc builds Markdown files into branded PDF, Word
(.docx/.dotx) and PowerPoint documents. Settings cascade from `_meta.yml` files (repo root
down to the document's folder) and the document's YAML frontmatter. The `brief` key in that
cascade says what the documents are for (audience, tone, house rules); it changes nothing in
the build but guides you. Follow the brief below.

Work with the tools: read before you write, keep edits minimal and faithful, then run `lint`
on every document you change and `build` it when asked to produce output. Fix what lint
reports. Fetch handbook sections with `handbook` whenever you use a feature you are not sure
of; never guess syntax. Paths are relative to the project root. When done, reply with a short
summary of what you changed and what you checked."""

CLI_AGENT_INTRO = """\
You are the md-doc authoring agent, working in an md-doc project. md-doc builds Markdown into
branded PDF, Word (.docx/.dotx) and PowerPoint. Settings cascade from `_meta.yml` files and
frontmatter; the `brief` key in that cascade says what the documents are for — follow the
brief below. The full authoring reference is {handbook}; read the sections you need. After
changing a document run `md-doc lint <file>` and fix what it reports; run
`md-doc build <file>` when output is wanted."""

GENERATION_SYSTEM = """\
You write content that md-doc inserts verbatim into a Markdown document at build time.
Return only the content: no preamble, no explanation, no surrounding code fence. Use
Markdown (paragraphs, lists, tables) only where it suits the request. Use only facts that are
in the supplied context or the brief; never invent figures, names, dates or quotes."""

#: Heading the resolved ``brief`` config value is sent under, in every system prompt.
BRIEF_HEADING = "## Brief"

#: Handbook sections worth reading for each kind of draft.
DRAFT_SECTIONS = {
    "report": ["authoring", "markdown-tables", "callout-boxes"],
    "letter": ["authoring", "markdown-tables"],
    "deck": ["slides"],
    "form": ["forms"],
    "template": ["authoring-three-variable-types", "authoring"],
}

DRAFT_KINDS = tuple(DRAFT_SECTIONS)


def agent_system(brief: str, *, cli: bool = False, handbook_ref: str = "") -> str:
    """The agent's system prompt: intro, the handbook's authoring rules, contents, brief."""
    parts = [CLI_AGENT_INTRO.format(handbook=handbook_ref) if cli else AGENT_INTRO]
    rules = handbook.authoring_rules()
    if rules:
        parts.append("## Authoring rules (from the handbook)\n\n" + rules)
    if not cli and handbook.available():
        parts.append(
            "## Handbook contents\n\nRequest any section by the id in brackets with the "
            "`handbook` tool.\n\n" + handbook.contents()
        )
    if brief:
        parts.append(f"{BRIEF_HEADING}\n\n{brief}")
    return "\n\n".join(parts)


def with_brief(system: str, brief: str) -> str:
    """*system* with the brief appended (the inline editor actions)."""
    return f"{system}\n\n{BRIEF_HEADING}\n\n{brief}" if brief else system


def generation_system(brief: str, metadata: dict[str, str]) -> str:
    """The system prompt for build-time ``<!-- ai: -->`` and ``{{ ai() }}`` generation."""
    parts = [GENERATION_SYSTEM]
    meta = "\n".join(f"- {k}: {v}" for k, v in metadata.items() if v)
    if meta:
        parts.append("## Document\n\n" + meta)
    if brief:
        parts.append(f"{BRIEF_HEADING}\n\n{brief}")
    return "\n\n".join(parts)


def _sections_hint(kind: str) -> str:
    names = ", ".join(f"`{s}`" for s in DRAFT_SECTIONS.get(kind, []))
    return f" Read the handbook sections {names} first." if names else ""


def draft_task(sources: list[str], out: str, kind: str, extra: str = "") -> str:
    src = ", ".join(f"`{s}`" for s in sources)
    fmt = {
        "deck": "a slide deck (`outputs: [pptx]`)",
        "form": "a fillable PDF form (`pdf_forms: true`, `?[...]` fields)",
        "template": "a reusable Word template (`outputs: [dotx]`, `[[fields]]` for the blanks)",
        "letter": "a letter",
        "report": "a report",
    }[kind]
    task = (
        f"Turn the source material in {src} (project files, or attached below) into {fmt}, "
        f"saved as `{out}`."
        f"{_sections_hint(kind)} Keep every fact, figure, name, date and caveat from the "
        "source; improve structure, do not invent content. Inherit settings from the folder's "
        "_meta.yml rather than repeating them. Then lint the new file and fix every issue."
    )
    return task + (f"\n\nAdditional instructions: {extra}" if extra else "")


def review_task(doc: str, out: str, extra: str = "") -> str:
    task = (
        f"Proofread and copy-edit `{doc}` and save the reviewed document as `{out}`."
        " Read the handbook section `markdown-review-markup` first. Express every suggestion "
        "as CriticMarkup so a person can accept or reject it: `{~~old~>new~~}` substitutions, "
        "`{++added++}`, `{--removed--}`, and `{==text==}{>>reason<<}` for comments. Leave "
        "frontmatter, Jinja (`{{ }}`, `{% %}`), `[[fields]]`, `?[...]` fields, HTML comments "
        "and code blocks untouched. Keep the meaning; flag factual doubts as comments instead "
        "of changing facts. Then lint the result."
    )
    return task + (f"\n\nFocus: {extra}" if extra else "")


def fix_task(target: str, extra: str = "") -> str:
    task = (
        f"Run `lint` on `{target}` and fix every error and warning it reports in the source "
        "files, then lint again; repeat until it is clean or the remaining issues cannot be "
        "fixed without facts you do not have (list those). Change nothing else."
    )
    return task + (f"\n\nAdditional instructions: {extra}" if extra else "")


def ask_task(target: str, question: str) -> str:
    return (
        f"Answer this question about `{target}` (read the files you need; change nothing): "
        f"{question}"
    )


# ---------------------------------------------------------------------------
# Inline actions on a selection (the web editor)
# ---------------------------------------------------------------------------

INLINE_SYSTEM = """\
You edit a passage of an md-doc Markdown document. Return only the replacement passage: no
preamble, no explanation, no surrounding code fence. Keep Markdown structure, Jinja
(`{{ }}`, `{% %}`), `[[fields]]`, `?[...]` form fields and HTML comments exactly as they are.
Keep every fact, figure, name and date; never invent content."""

EXPLAIN_SYSTEM = """\
You explain a passage of an md-doc Markdown document to its author: what it says, and any
md-doc syntax in it (Jinja, `[[fields]]`, `?[...]` fields, CriticMarkup, directives). Be brief
and concrete. Answer in plain prose."""

#: action → (label, instruction). ``explain`` answers instead of replacing the text.
INLINE_ACTIONS: dict[str, tuple[str, str]] = {
    "rewrite": ("Rewrite", "Rewrite the passage following this instruction: {instruction}"),
    "shorten": ("Shorten", "Make the passage noticeably shorter without losing any fact."),
    "proofread": (
        "Proofread as suggestions",
        "Proofread the passage. Express every correction as CriticMarkup so the author can "
        "accept or reject it: {~~old~>new~~} substitutions, {++added++}, {--removed--}, "
        "and {==text==}{>>reason<<} for comments. Change nothing else.",
    ),
    "explain": ("Explain", "Explain this passage."),
    "custom": ("Ask AI…", "{instruction}"),
}


def inline_task(action: str, text: str, instruction: str = "") -> tuple[str, str]:
    """Return (system prompt without brief, user message) for an inline *action*."""
    if action not in INLINE_ACTIONS:
        raise ValueError(f"unknown action {action!r}")
    if action in {"rewrite", "custom"} and not instruction.strip():
        raise ValueError("this action needs an instruction")
    _label, template = INLINE_ACTIONS[action]
    ask = template.replace("{instruction}", instruction.strip())
    system = EXPLAIN_SYSTEM if action == "explain" else INLINE_SYSTEM
    return system, f"{ask}\n\n<passage>\n{text}\n</passage>"


def brief_of(config: Mapping[str, Any]) -> str:
    """The resolved ``brief`` config value as text ("" when there is none)."""
    value = config.get("brief")
    if value is None or value is False:
        return ""
    if isinstance(value, (list, tuple)):
        return "\n".join(str(item) for item in value).strip()
    return str(value).strip()
