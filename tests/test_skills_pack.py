"""The agent skills pack in .agents/skills/ stays in step with the handbook."""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / ".agents" / "skills"

_spec = importlib.util.spec_from_file_location("build_skills", ROOT / "tools" / "build_skills.py")
assert _spec and _spec.loader
build_skills = importlib.util.module_from_spec(_spec)
sys.modules["build_skills"] = build_skills
_spec.loader.exec_module(build_skills)


def _skill_dirs() -> list[Path]:
    return sorted(p.parent for p in SKILLS.glob("*/SKILL.md"))


def test_references_are_generated_from_the_current_handbook() -> None:
    stale = [str(p.relative_to(ROOT)) for p in build_skills.stale()]
    assert not stale, f"run `uv run python tools/build_skills.py`; stale: {stale}"


def test_every_handbook_section_is_in_a_skill() -> None:
    missing = build_skills.uncovered_lines()
    assert not missing, (
        f"docs/handbook.md lines {missing[:10]} are in no skill: add their section to PACK "
        "in tools/build_skills.py"
    )


def test_every_top_level_section_starts_a_span() -> None:
    unpacked = build_skills.unpacked_sections()
    assert not unpacked, (
        f"docs/handbook.md sections {unpacked} start no span in PACK (tools/build_skills.py): "
        "a section appended at the end would otherwise be folded into the last skill"
    )


def test_every_packed_skill_has_a_recipe() -> None:
    assert {p.name for p in _skill_dirs()} == set(build_skills.PACK) | set(build_skills.WHOLE_FILES)


def test_skill_frontmatter_is_valid() -> None:
    for skill in _skill_dirs():
        text = (skill / "SKILL.md").read_text()
        m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        assert m, f"{skill.name}: SKILL.md has no frontmatter"
        meta = yaml.safe_load(m.group(1))
        assert meta["name"] == skill.name
        assert re.fullmatch(r"[a-z0-9-]{1,64}", meta["name"])
        assert 0 < len(meta["description"]) <= 1024
        # Agent Skills spec (agentskills.io): only these top-level keys, no tool-specific ones.
        assert set(meta) <= {"name", "description", "license", "compatibility", "metadata"}
        assert len(meta.get("compatibility", "")) <= 500


_LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\((?!https?:|mailto:|#)([^)#\s]+)(?:#[^)]*)?\)")


def test_skill_links_resolve_and_every_reference_is_linked() -> None:
    broken: list[str] = []
    for md in [SKILLS / "README.md", *sorted(SKILLS.glob("*/SKILL.md"))]:
        for target in _LINK_RE.findall(md.read_text()):
            if not (md.parent / target).resolve().exists():
                broken.append(f"{md.relative_to(ROOT)} -> {target}")
    assert not broken, f"broken links: {broken}"
    for skill in _skill_dirs():
        recipe = (skill / "SKILL.md").read_text()
        unlinked = [
            r.name
            for r in (skill / "references").glob("*.md")
            if f"references/{r.name}" not in recipe
        ]
        assert not unlinked, f"{skill.name}/SKILL.md does not link {unlinked}"


def test_generated_cross_links_resolve() -> None:
    broken: list[str] = []
    for md in sorted(SKILLS.glob("*/references/*.md")):
        for target in _LINK_RE.findall(md.read_text()):
            if not (md.parent / target).resolve().exists():
                broken.append(f"{md.relative_to(ROOT)} -> {target}")
    assert not broken, f"broken links: {broken}"


def test_install_links_every_skill(tmp_path: Path) -> None:
    assert build_skills.install(tmp_path) == 0
    linked = sorted(p.name for p in tmp_path.iterdir())
    assert linked == [p.name for p in _skill_dirs()]
    assert all((tmp_path / name / "SKILL.md").exists() for name in linked)
