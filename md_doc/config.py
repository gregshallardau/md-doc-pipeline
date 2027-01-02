"""
Cascading _meta.yml config inheritance system.

Walks from repo root to document directory, merging all _meta.yml files.
Deeper files override parent values. Document-level frontmatter overrides everything.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

import yaml

logger = logging.getLogger(__name__)

# Strings YAML doesn't parse as booleans but users (and rendered Jinja values)
# routinely mean as booleans.  `cover_page: "{{ want_cover }}"` renders to the
# string "false", and Python's ``bool("false")`` is ``True`` — so config bools
# must be coerced through :func:`coerce_bool` rather than ``bool()``.
_TRUE_STRINGS = frozenset({"true", "1", "yes", "on", "y", "t"})
_FALSE_STRINGS = frozenset({"false", "0", "no", "off", "n", "f", ""})


def coerce_bool(value: Any, default: bool = False) -> bool:
    """Interpret a config value as a boolean.

    Accepts real bools, ``None`` (→ *default*), and common string/int spellings
    (``"true"``/``"false"``/``"yes"``/``"no"``/``1``/``0`` …, case-insensitive).
    Unrecognised non-empty values fall back to Python truthiness. This is the
    correct way to read a boolean config key — plain ``bool(value)`` treats the
    string ``"false"`` as ``True``.
    """
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    if isinstance(value, str):
        v = value.strip().lower()
        if v in _TRUE_STRINGS:
            return True
        if v in _FALSE_STRINGS:
            return False
    return bool(value)


def is_boolish(value: Any) -> bool:
    """True if *value* is a real bool or a recognised bool-like string/int."""
    if isinstance(value, bool):
        return True
    if isinstance(value, int):
        return value in (0, 1)
    if isinstance(value, str):
        return value.strip().lower() in (_TRUE_STRINGS | _FALSE_STRINGS)
    return False


def _load_yaml_file(path: Path) -> dict[str, Any]:
    """Load a YAML file, returning an empty dict on missing or parse error."""
    if not path.is_file():  # missing, or a directory of the same name
        return {}
    try:
        text = path.read_text(encoding="utf-8")
        data = yaml.safe_load(text)
        return data if isinstance(data, dict) else {}
    except FileNotFoundError:
        return {}
    except yaml.YAMLError as exc:
        logger.warning("Ignoring malformed YAML in %s: %s", path, exc)
        return {}


def _merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Shallow merge: override values take precedence over base values."""
    result = dict(base)
    result.update(override)
    return result


#: Core keys whose cascade levels combine instead of replacing each other.
#: ``build_stages`` toggles one stage per entry, so a folder that turns off
#: ``diagrams`` keeps its parent's ``lint: false``.
_APPEND_KEYS = frozenset({"build_stages"})


def _merge_strategy(key: str) -> str:
    """``replace`` for core keys (bar :data:`_APPEND_KEYS`); plugin keys may ``append``."""
    if key in _APPEND_KEYS:
        return "append"
    from .plugins import registry

    spec = registry().config_key(key)
    return spec.merge if spec is not None else "replace"


def _append(base: Any, override: Any) -> Any:
    """Combine two levels of an ``append`` key (root first); ``None`` resets."""
    if override is None:
        return None
    if base is None:
        return override
    if isinstance(base, dict) and isinstance(override, dict):
        return {**base, **override}
    if isinstance(base, list) or isinstance(override, list):
        head = base if isinstance(base, list) else [base]
        tail = override if isinstance(override, list) else [override]
        return [*head, *tail]
    if isinstance(base, str) and isinstance(override, str):
        return f"{base.rstrip()}\n\n{override.lstrip()}" if base and override else base or override
    return override


def _merge_config(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Merge one cascade level: override wins, except plugin keys that ``append``."""
    result = dict(base)
    for key, value in override.items():
        if key == "build_hooks" and key in result:
            # Two levels deep: per event, then per hook name (``name: false`` turns
            # an inherited hook off; see md_doc.hooks.merge_levels).
            from .hooks import merge_levels

            result[key] = merge_levels(result[key], value)
        elif key in result and _merge_strategy(key) == "append":
            result[key] = _append(result[key], value)
        else:
            result[key] = value
    return result


def _extract_frontmatter(md_path: Path) -> dict[str, Any]:
    """
    Extract YAML frontmatter from a Markdown file.

    Frontmatter is delimited by ``---`` lines at the start of the file.
    Returns an empty dict if no frontmatter is present.
    """
    try:
        text = md_path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}

    pattern = re.compile(r"^---\s*\n(.*?)\n---\s*(?:\n|$)", re.DOTALL)
    match = pattern.match(text)
    if not match:
        return {}

    try:
        data = yaml.safe_load(match.group(1))
        return data if isinstance(data, dict) else {}
    except yaml.YAMLError as exc:
        logger.warning("Ignoring malformed frontmatter in %s: %s", md_path, exc)
        return {}


def _find_repo_root(start: Path) -> Path:
    """
    Walk up from *start* looking for a project-root marker.

    A ``.git`` directory or ``pyproject.toml`` is the strongest signal and wins
    immediately.  Failing that, the **topmost** ancestor containing a
    ``_meta.yml`` marks the ceiling of the config cascade — this lets md-doc
    projects that don't live in a VCS repo (just a tree of ``_meta.yml`` files)
    resolve the same root whether you build the whole directory *or a single
    file inside it*.  Without this, a single-file build in a non-git project
    would fall back to the document's own directory and silently drop every
    parent ``_meta.yml`` (author, theme, outputs …) from the cascade.

    Falls back to *start* itself if no marker is found anywhere.
    """
    current = start.resolve()
    topmost_meta: Path | None = None
    while True:
        if (current / ".git").exists() or (current / "pyproject.toml").exists():
            return current
        if (current / "_meta.yml").is_file():
            topmost_meta = current  # keep climbing — we want the *highest* one
        parent = current.parent
        if parent == current:
            # Reached filesystem root without a VCS marker; use the highest
            # _meta.yml if we saw one, else the starting point.
            return topmost_meta or start.resolve()
        current = parent


def load_config(doc_path: Path, repo_root: Path | None = None) -> dict[str, Any]:
    """
    Build the merged config for *doc_path* (a Markdown file or directory).

    Resolution order (later overrides earlier):
      1. ``_meta.yml`` at repo root
      2. ``_meta.yml`` files in each directory between root and doc_path
      3. YAML frontmatter inside doc_path (if it is a .md file)

    Parameters
    ----------
    doc_path:
        Path to the target Markdown file or the directory containing it.
    repo_root:
        Optional override for the repo root. Auto-detected if not supplied.

    Returns
    -------
    dict
        Merged configuration. Key fields to expect:

        - ``title``           – document title
        - ``product``         – product / client name
        - ``version``         – version string
        - ``outputs``         – list of output formats, e.g. ``["pdf", "docx"]``
        - ``output_filename``  – output filename stem (no extension); supports Jinja2 variables;
                               extension is appended automatically per format
        - ``include_md_in_share`` – bool, whether to include .md source in sync
    """
    doc_path = Path(doc_path).resolve()

    if doc_path.is_file():
        doc_dir = doc_path.parent
    else:
        doc_dir = doc_path

    if repo_root is None:
        repo_root = _find_repo_root(doc_dir)
    else:
        repo_root = Path(repo_root).resolve()

    # Collect all directories from root → doc_dir (inclusive)
    try:
        rel = doc_dir.relative_to(repo_root)
        parts = [repo_root] + [
            repo_root / Path(*rel.parts[:i]) for i in range(1, len(rel.parts) + 1)
        ]
    except ValueError:
        # doc_dir is not under repo_root – just use doc_dir alone
        parts = [doc_dir]

    # Merge _meta.yml files from shallowest to deepest
    merged: dict[str, Any] = {}
    for directory in parts:
        meta_file = directory / "_meta.yml"
        layer = _load_yaml_file(meta_file)
        merged = _merge_config(merged, layer)

    # Document frontmatter overrides everything
    if doc_path.is_file() and doc_path.suffix == ".md":
        frontmatter = _extract_frontmatter(doc_path)
        merged = _merge_config(merged, frontmatter)

    return merged


def load_merge_fields(doc_path: Path, repo_root: Path | None = None) -> dict[str, Any]:
    """
    Build the merged ``[[field]]`` schema for *doc_path*.

    Walks from repo root to the document's directory, loading each
    ``_merge_fields.yml`` file it finds and merging them additively.
    Deeper files override shallower ones when the same key appears.

    Parameters
    ----------
    doc_path:
        Path to the target Markdown file or its directory.
    repo_root:
        Optional repo root override.  Auto-detected if not supplied.

    Returns
    -------
    dict
        Mapping of field name → description string.
    """
    doc_path = Path(doc_path).resolve()
    doc_dir = doc_path.parent if doc_path.is_file() else doc_path

    if repo_root is None:
        repo_root = _find_repo_root(doc_dir)
    else:
        repo_root = Path(repo_root).resolve()

    try:
        rel = doc_dir.relative_to(repo_root)
        parts = [repo_root] + [
            repo_root / Path(*rel.parts[:i]) for i in range(1, len(rel.parts) + 1)
        ]
    except ValueError:
        parts = [doc_dir]

    merged: dict[str, Any] = {}
    for directory in parts:
        layer = _load_yaml_file(directory / "_merge_fields.yml")
        merged = _merge(merged, layer)

    return merged


def get_output_formats(config: dict[str, Any]) -> list[str]:
    """Return the list of output formats from config (defaults to ['pdf'])."""
    outputs = config.get("outputs", ["pdf"])
    if isinstance(outputs, str):
        return [outputs]
    return list(outputs)


def should_sync_md(config: dict[str, Any]) -> bool:
    """Return True if .md source files should be included in sync output."""
    return bool(config.get("include_md_in_share", False))


def document_date(
    doc_path: Path | None,
    config: dict[str, Any],
    *,
    repo_root: Path | None = None,
    trace: Any = None,
) -> Any:
    """The date every builder shows for *doc_path*: a :class:`DocumentDate`.

    An explicit ``date`` wins, then ``SOURCE_DATE_EPOCH``, then the latest
    change across the document's content inputs (its body, the templates it
    includes and the config keys it reads). See :mod:`md_doc.document_date`.
    """
    from .document_date import resolve

    return resolve(doc_path, config, repo_root=repo_root, trace=trace)
