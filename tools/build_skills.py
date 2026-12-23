"""Split docs/handbook.md into the reference files of the agent skills pack.

The handbook stays the single source of truth (the docs-coverage tests read it).
Each skill in ``.agents/skills/<name>/`` has a hand-written ``SKILL.md`` recipe and
a ``references/`` folder that this script generates from handbook sections, so an
agent loads only the part of the handbook its task needs.

    uv run python tools/build_skills.py          # regenerate the references
    uv run python tools/build_skills.py --check  # exit 1 if they are stale
    uv run python tools/build_skills.py --install ~/.codex/skills  # link the skills into
                                                 # any agent's skills folder

``tests/test_skills_pack.py`` runs the check and also fails when a handbook
section is not assigned to any skill, so new handbook content cannot be left out.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HANDBOOK = ROOT / "docs" / "handbook.md"
THEME_UPGRADE = ROOT / "docs" / "theme_upgrade.md"
SKILLS_DIR = ROOT / ".agents" / "skills"

# Lines before this anchor are the handbook's title, agent preamble and contents.
# The preamble's rules are restated in the SKILL.md recipes.
BODY_START = "getting-started"

END = None  # marker meaning "to the end of the handbook"

# A marker is an ``<a id="...">`` anchor id, or an exact heading line ("### ...").
Span = tuple[str, "str | None"]

# skill -> reference file -> handbook spans (start marker inclusive, end marker exclusive).
PACK: dict[str, dict[str, list[Span]]] = {
    "md-doc-workspace": {
        "getting-started.md": [("getting-started", "authoring")],
        "workspace-setup.md": [("workspace-setup", END)],
        "configuration.md": [
            ("configuration", "configuration-cover-page"),
            ("configuration-sync--registry", "configuration-cover-layout-recipes"),
            ("configuration-output-path-base", "commands"),
        ],
        "commands.md": [("commands", "exporting")],
        "exporting.md": [("exporting", "extracting")],
        "troubleshooting.md": [("troubleshooting", "python-api")],
        "python-api.md": [("python-api", "plugins")],
        "plugins.md": [("plugins", "llm")],
        "llm.md": [("llm", "workspace-setup")],
    },
    "md-doc-authoring": {
        "authoring.md": [("authoring", "markdown")],
        "markdown.md": [
            ("markdown", "### Concentric rings figure"),
            ("### Captions and lists", "markdown-review-markup"),
            ("markdown-page-breaks-and-sections", "markdown-charts-vega"),
        ],
        "templates-and-logic.md": [("markdown-values-and-placeholders", "forms")],
        "pdf-features.md": [("pdf-features", "accessibility")],
        "accessibility.md": [("accessibility", "configuration")],
    },
    "md-doc-editing": {
        "review-markup.md": [("markdown-review-markup", "markdown-page-breaks-and-sections")],
        "extracting.md": [("extracting", "troubleshooting")],
        "editing-commands.md": [
            ("commands-build", "commands-fields"),
            ("commands-extract", "commands-sync"),
        ],
        "troubleshooting.md": [("troubleshooting", "python-api")],
    },
    "md-doc-charts-diagrams": {
        "diagram-components.md": [("### Concentric rings figure", "### Captions and lists")],
        "charts.md": [("markdown-charts-vega", "markdown-diagrams-mermaid")],
        "mermaid.md": [("markdown-diagrams-mermaid", "markdown-diagram-gallery")],
        "diagram-gallery.md": [("markdown-diagram-gallery", "markdown-values-and-placeholders")],
        "diagram-colours.md": [("themes-diagram-colours", "themes-page-setup")],
    },
    "md-doc-forms-templates": {
        "forms.md": [("forms", "slides")],
        "word-templates.md": [
            ("authoring-_merge_fieldsyml", "authoring-three-variable-types"),
            (
                "authoring-field_name--word-template-fields",
                "authoring--include----template-fragments",
            ),
            ("commands-fields", "commands-new"),
            ("extracting-merge-fields", "extracting-minimal-example"),
        ],
        "form-styling.md": [("themes-forms", "themes-quick-recipes")],
    },
    "md-doc-slides": {
        "slides.md": [("slides", "themes")],
    },
    "md-doc-theming": {
        "themes.md": [("themes", "word-and-pdf")],
        "page-furniture.md": [
            ("configuration-cover-page", "configuration-sync--registry"),
            ("configuration-cover-layout-recipes", "configuration-output-path-base"),
        ],
        "word-and-pdf.md": [("word-and-pdf", "pdf-features")],
    },
}

# Whole guides copied into a skill (frontmatter dropped).
WHOLE_FILES: dict[str, dict[str, Path]] = {
    "md-doc-theming": {"theme-upgrade.md": THEME_UPGRADE},
}

HEADER = (
    "<!-- Generated from docs/{source} by tools/build_skills.py. "
    "Edit the source and rerun the script; do not edit this file. -->\n\n"
)

_ANCHOR_RE = re.compile(r'<a id="([^"]+)"></a>')
_LINK_RE = re.compile(r"(?<!!)\]\(([^)\s]+)\)")
_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")


@dataclass(frozen=True)
class Reference:
    skill: str
    name: str
    source: Path
    lines: tuple[int, ...]  # handbook line indexes (empty for whole files)
    text: str

    @property
    def path(self) -> Path:
        return SKILLS_DIR / self.skill / "references" / self.name


def _marker_index(lines: list[str], marker: str | None) -> int:
    if marker is None:
        return len(lines)
    if marker.startswith("#"):
        hits = [i for i, line in enumerate(lines) if line.rstrip() == marker]
    else:
        hits = [i for i, line in enumerate(lines) if f'<a id="{marker}"></a>' in line]
    if len(hits) != 1:
        raise SystemExit(f"handbook marker {marker!r} found {len(hits)} times (need exactly 1)")
    return hits[0]


def _is_raw_tag(line: str) -> bool:
    return line.strip() in {"{% raw %}", "{% endraw %}"}


def _strip_frontmatter(text: str) -> str:
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        if end != -1:
            return text[end + 5 :].lstrip("\n")
    return text


def _slug(heading: str) -> str:
    text = re.sub(r"[`*_]", "", heading.lower())
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"\s+", "-", text.strip())


def _anchors(text: str) -> set[str]:
    found = set(_ANCHOR_RE.findall(text))
    for line in text.splitlines():
        m = re.match(r"^#{1,6}\s+(.*)$", line)
        if m:
            found.add(_slug(m.group(1)))
    return found


def collect() -> list[Reference]:
    lines = HANDBOOK.read_text().splitlines()
    refs: list[Reference] = []
    for skill, files in PACK.items():
        for name, spans in files.items():
            idx: list[int] = []
            for start, end in spans:
                a, b = _marker_index(lines, start), _marker_index(lines, end)
                if b <= a:
                    raise SystemExit(f"{skill}/{name}: span {start}..{end} is empty")
                idx.extend(range(a, b))
            body = "\n".join(lines[i] for i in idx if not _is_raw_tag(lines[i]))
            refs.append(Reference(skill, name, HANDBOOK, tuple(idx), body.strip("\n") + "\n"))
    for skill, whole in WHOLE_FILES.items():
        for name, src in whole.items():
            body = _strip_frontmatter(src.read_text())
            refs.append(Reference(skill, name, src, (), body.strip("\n") + "\n"))
    return refs


def _rewrite_links(
    ref: Reference, refs: list[Reference], anchors: dict[Reference, set[str]]
) -> str:
    """Point handbook links at the reference file that now holds the target."""
    here = ref.path.parent

    def rel(target: Path) -> str:
        return Path(os.path.relpath(target, here)).as_posix()

    def target_for(anchor: str) -> str:
        if anchor in anchors[ref]:
            return f"#{anchor}"
        same_skill = [r for r in refs if r.skill == ref.skill and anchor in anchors[r]]
        other = [r for r in refs if anchor in anchors[r]]
        for r in same_skill or other:
            return f"{rel(r.path)}#{anchor}"
        return f"{rel(HANDBOOK)}#{anchor}"

    def fix(match: re.Match[str]) -> str:
        url = match.group(1)
        if re.match(r"^[a-z]+:", url):
            return match.group(0)
        if url.startswith("#"):
            return f"]({target_for(url[1:])})"
        # A relative link from docs/ (e.g. theme_upgrade.md, images/x.png).
        page, _, frag = url.partition("#")
        local = [r for r in refs if r.source.name == page and r.path.parent == here]
        new = local[0].name if local else rel(HANDBOOK.parent / page)
        return f"]({new}{'#' + frag if frag else ''})"

    out: list[str] = []
    fence: str | None = None
    for line in ref.text.splitlines():
        m = _FENCE_RE.match(line)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
            out.append(line)
            continue
        if m:
            fence = m.group(1)
            out.append(line)
            continue
        # Leave inline code spans (syntax demos) alone.
        parts = re.split(r"(`+[^`]*`+)", line)
        out.append("".join(p if p.startswith("`") else _LINK_RE.sub(fix, p) for p in parts))
    return "\n".join(out) + "\n"


def render() -> dict[Path, str]:
    refs = collect()
    anchors = {r: _anchors(r.text) for r in refs}
    rendered: dict[Path, str] = {}
    for ref in refs:
        source = ref.source.relative_to(ROOT / "docs").as_posix()
        rendered[ref.path] = HEADER.format(source=source) + _rewrite_links(ref, refs, anchors)
    return rendered


def uncovered_lines() -> list[int]:
    """1-based handbook body lines (non-blank) that no skill reference includes."""
    lines = HANDBOOK.read_text().splitlines()
    start = _marker_index(lines, BODY_START)
    covered = {i for r in collect() for i in r.lines}
    return [
        i + 1
        for i in range(start, len(lines))
        if i not in covered and lines[i].strip() and not _is_raw_tag(lines[i])
    ]


def unpacked_sections() -> list[str]:
    """Top-level (``##``) handbook sections whose anchor starts no span in PACK.

    A section appended after the last packed one is otherwise swallowed by that span's
    ``END`` and lands in the wrong skill without any check noticing.
    """
    lines = HANDBOOK.read_text().splitlines()
    starts = {start for files in PACK.values() for spans in files.values() for start, _ in spans}
    out = []
    for i, line in enumerate(
        lines[_marker_index(lines, BODY_START) :], _marker_index(lines, BODY_START)
    ):
        m = re.fullmatch(r'<a id="([^"]+)"></a>', line.strip())
        if not m:
            continue
        nxt = next((x for x in lines[i + 1 :] if x.strip()), "")
        if nxt.startswith("## ") and m.group(1) not in starts:
            out.append(m.group(1))
    return out


def stale() -> list[Path]:
    """Generated files that are missing or out of date, plus orphans to delete."""
    wanted = render()
    bad = [p for p, text in wanted.items() if not p.exists() or p.read_text() != text]
    existing = set(SKILLS_DIR.glob("*/references/*.md"))
    return bad + sorted(existing - set(wanted))


def install(target: Path, *, copy: bool = False) -> int:
    """Make the pack available to an agent that reads skills from *target*.

    Skills are linked (or copied) side by side, so links between skills keep working.
    Links from the references back to ``docs/`` resolve only through a symlink.
    """
    import shutil

    target.mkdir(parents=True, exist_ok=True)
    for skill in sorted(p.parent for p in SKILLS_DIR.glob("*/SKILL.md")):
        dest = target / skill.name
        if dest.is_symlink() or dest.is_file():
            dest.unlink()
        elif dest.is_dir():
            shutil.rmtree(dest)
        if copy:
            shutil.copytree(skill, dest)
        else:
            dest.symlink_to(skill.resolve(), target_is_directory=True)
        print(f"{'copied' if copy else 'linked'} {dest}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if the references are stale")
    parser.add_argument(
        "--install",
        metavar="DIR",
        type=Path,
        help="symlink every skill into DIR (an agent's skills folder); --copy to copy instead",
    )
    parser.add_argument("--copy", action="store_true", help="with --install, copy, not symlink")
    args = parser.parse_args()

    if args.install:
        return install(args.install.expanduser(), copy=args.copy)

    if args.check:
        problems = stale()
        for p in problems:
            print(f"stale: {p.relative_to(ROOT)}")
        missing = uncovered_lines()
        if missing:
            print(f"handbook lines in no skill: {missing[:20]}{' …' if len(missing) > 20 else ''}")
        unpacked = unpacked_sections()
        for anchor in unpacked:
            print(f"handbook section #{anchor} starts no span in PACK")
        if problems or missing or unpacked:
            print("run: uv run python tools/build_skills.py")
            return 1
        return 0

    wanted = render()
    for orphan in set(SKILLS_DIR.glob("*/references/*.md")) - set(wanted):
        orphan.unlink()
    for path, text in wanted.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists() or path.read_text() != text:
            path.write_text(text)
            print(f"wrote {path.relative_to(ROOT)}")
    missing = uncovered_lines()
    if missing:
        print(f"warning: handbook lines in no skill: {missing[:20]}", file=sys.stderr)
    for anchor in unpacked_sections():
        print(f"warning: handbook section #{anchor} starts no span in PACK", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
