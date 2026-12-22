"""Find repeated text: the matching passes behind :func:`find_shared_sections`."""

from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import _similar
from ._text import (
    JINJA_INCLUDE,
    Doc,
    Unit,
    balanced,
    collapse,
    discover,
    read_doc,
    shadowing,
    suggest_name,
)

_MAX_RUN = 60
_LEVELS = ("block", "item", "row", "sentence")


@dataclass
class Part:
    """One fragment of a match (a match split around an inserted paragraph has two)."""

    name: str
    target: Path  # fragment file
    include: str  # string used in {% include "..." %}
    text: str  # fragment content
    existing: bool = False  # ``target`` is a template that already exists
    variables: list[str] = field(default_factory=list)  # {{ variables }} the fragment reads


@dataclass
class Variable:
    """A slot where the copies differ, filled per document."""

    name: str
    config: bool = False  # an existing config key holds each document's value


@dataclass
class Occurrence:
    doc: Doc
    units: list[list[Unit]]  # the units of each part, in order
    inline: str = ""  # "start" / "end": the run is only the start or end of a paragraph
    values: dict[str, str] = field(default_factory=dict)  # variable -> this copy's text
    score: float = 1.0

    @property
    def spans(self) -> list[tuple[int, int]]:
        """Character span of each part in the document."""
        return [(units[0].start, units[-1].end) for units in self.units]

    @property
    def start_line(self) -> int:
        """First line of the copy, 1-based."""
        return self.doc.line_of(self.spans[0][0]) + 1

    @property
    def end_line(self) -> int:
        """Last line of the copy, 1-based."""
        return self.doc.line_of(max(self.spans[-1][1] - 1, self.spans[-1][0])) + 1

    @property
    def text(self) -> str:
        """The copy as written, from its first part to its last (gaps included)."""
        return self.doc.content[self.spans[0][0] : self.spans[-1][1]].replace("\r", "")

    # Kept for callers of the first version (block indices of the run).
    @property
    def first(self) -> int:
        return self.units[0][0].block

    @property
    def last(self) -> int:
        return self.units[-1][-1].block


@dataclass
class Group:
    """A match: text repeated across documents, or a frontmatter key they share.

    ``kind`` is ``existing`` (duplicates a template), ``block`` (whole blocks),
    ``item`` (list items), ``row`` (table rows), ``sentence`` (the start or end of
    a paragraph) or ``frontmatter``.
    """

    kind: str
    parts: list[Part]
    occurrences: list[Occurrence]
    chars: int
    key: str  # stable id of the match, to find it again on a rescan
    score: float = 1.0  # 1.0: identical once normalised; lower: near-duplicates
    applicable: bool = True  # False: applying would change some document's output
    reason: str = ""  # why it cannot be applied
    variables: list[Variable] = field(default_factory=list)
    # frontmatter matches
    field_name: str = ""
    value: Any = None
    overrides: list[Path] = field(default_factory=list)  # documents that keep their own value

    @property
    def name(self) -> str:
        return self.parts[0].name

    @name.setter
    def name(self, value: str) -> None:
        self.parts[0].name = value

    @property
    def target(self) -> Path:
        return self.parts[0].target

    @target.setter
    def target(self, value: Path) -> None:
        self.parts[0].target = value

    @property
    def include(self) -> str:
        return self.parts[0].include

    @include.setter
    def include(self, value: str) -> None:
        self.parts[0].include = value

    @property
    def text(self) -> str:
        return self.parts[0].text

    @property
    def existing(self) -> bool:
        return self.kind == "existing"

    @property
    def docs(self) -> list[Path]:
        return sorted({o.doc.path for o in self.occurrences})

    @property
    def id(self) -> str:
        """Short id for the command line (a prefix of ``key``)."""
        return self.key[:8]

    def rename(self, name: str, directory: Path | None = None) -> None:
        """Name the new fragment(s) ``name`` (``name-2`` ... for later parts)."""
        if self.existing or self.kind == "frontmatter":
            return
        for n, part in enumerate(self.parts):
            stem = name if n == 0 else f"{name}-{n + 1}"
            folder = directory or part.target.parent
            prefix = part.include.rsplit("/", 1)[0] + "/" if "/" in part.include else ""
            part.name = stem
            part.target = folder / f"{stem}.md"
            part.include = f"{prefix}{stem}.md" if directory is None else f"{stem}.md"


def html_of(text: str) -> str:
    """Whitespace-collapsed HTML of a Markdown snippet (the PDF builder's extensions)."""
    from ..builders.pdf import _MD_EXTENSIONS
    from ..math import markdown_html

    return collapse(markdown_html(text, list(_MD_EXTENSIONS)))


def _digest(*parts: str) -> str:
    return hashlib.sha256("\x1e".join(parts).encode()).hexdigest()


def template_dirs(root: Path, top: Path | None = None) -> list[Path]:
    """``templates/`` folders inside ``root`` and in its parents up to the repo root."""
    from ..config import _find_repo_root

    found: set[Path] = set()
    for dirpath, dirnames, _ in os.walk(root):
        dirnames[:] = sorted(
            d
            for d in dirnames
            if d not in {"Exports", "node_modules", "__pycache__"} and not d.startswith(".")
        )
        if os.path.basename(dirpath) == "templates":
            found.add(Path(dirpath))
    repo = top or _find_repo_root(root)
    for parent in [root, *root.parents]:
        if (parent / "templates").is_dir():
            found.add(parent / "templates")
        if parent == repo:
            break
    return sorted(d for d in found if not any(o != d and d.is_relative_to(o) for o in found))


def template_files(folders: list[Path]) -> list[tuple[Path, Path]]:
    out: list[tuple[Path, Path]] = []
    for folder in folders:
        for file in sorted(folder.rglob("*.md")):
            rel = file.relative_to(folder)
            if not any(part.startswith((".", "_")) for part in rel.parts):
                out.append((file, folder))
    return out


class _Search:
    """State of one scan: documents, which units are taken, and the clusters."""

    def __init__(
        self,
        docs: list[Doc],
        focus: set[int],
        min_docs: int,
        min_chars: int,
        similarity: float,
    ) -> None:
        self.docs = docs
        self.focus = focus
        self.min_docs = min_docs
        self.min_chars = min_chars
        self.similarity = similarity
        self.blocked: set[tuple[int, int]] = set()
        self.sub_taken: set[tuple[int, int, int]] = set()
        self.cluster: dict[str, str] = {}  # block key -> cluster id (its representative key)
        self.rejected: set[tuple[str, tuple[str, ...]]] = set()
        self.configs: dict[Path, dict[str, Any]] = {}

    # ── masks ────────────────────────────────────────────────────────────

    def block_free(self, d: int, b: int) -> bool:
        if (d, b) in self.blocked:
            return False
        return not any(
            (d, b, s) in self.sub_taken for s in range(len(self.docs[d].subs.get(b, [])))
        )

    def take(self, unit: Unit) -> None:
        if unit.sub < 0:
            self.blocked.add((unit.doc, unit.block))
        else:
            self.sub_taken.add((unit.doc, unit.block, unit.sub))

    # ── clusters ─────────────────────────────────────────────────────────

    def build_clusters(self) -> None:
        """Group block keys: equal keys, plus near-duplicates above the threshold."""
        reps: dict[str, Unit] = {}
        for doc in self.docs:
            for unit in doc.blocks:
                reps.setdefault(unit.key, unit)
        for key in reps:
            self.cluster[key] = key
        if self.similarity >= 1:
            return
        eligible = {
            k: u
            for k, u in reps.items()
            if u.kind in {"paragraph", "list", "quote", "table"}
            and len(u.tokens) >= _similar.MIN_TOKENS
        }
        sigs = {k: _similar.signature([t.canon for t in u.tokens]) for k, u in eligible.items()}
        near = _similar.candidates(sigs)
        assigned: set[str] = set()
        for key in eligible:  # first appearance order
            if key in assigned:
                continue
            assigned.add(key)
            ref = eligible[key]
            for other in sorted(near[key]):
                if other in assigned:
                    continue
                cand = eligible[other]
                score = _similar.ratio(
                    [t.canon for t in ref.tokens], [t.canon for t in cand.tokens]
                )
                if score >= self.similarity and _similar.align(ref.tokens, [cand.tokens]):
                    self.cluster[other] = key
                    assigned.add(other)

    # ── run search ───────────────────────────────────────────────────────

    def _sequences(self, level: str) -> list[tuple[int, list[Unit]]]:
        seqs: list[tuple[int, list[Unit]]] = []
        for d, doc in enumerate(self.docs):
            if level == "block":
                seqs.append((d, doc.blocks))
                continue
            for b, subs in doc.subs.items():
                kind = subs[0].kind
                if (level, kind) in {("item", "item"), ("row", "row"), ("sentence", "sentence")}:
                    if (d, b) not in self.blocked:
                        seqs.append((d, subs))
        return seqs

    def _id(self, level: str, unit: Unit) -> str:
        return self.cluster.get(unit.key, unit.key) if level == "block" else unit.key

    def _free(self, unit: Unit) -> bool:
        if unit.sub < 0:
            return self.block_free(unit.doc, unit.block)
        return (unit.doc, unit.block) not in self.blocked and (
            unit.doc,
            unit.block,
            unit.sub,
        ) not in self.sub_taken

    def best(
        self,
    ) -> tuple[str, tuple[str, ...], dict[int, list[list[int]]], list[list[Unit]]] | None:
        best: tuple[Any, ...] | None = None
        for rank, level in enumerate(_LEVELS):
            seqs = self._sequences(level)
            holders: dict[str, set[int]] = {}
            for d, seq in seqs:
                for u in seq:
                    if self._free(u):
                        holders.setdefault(self._id(level, u), set()).add(d)
            cand = {k for k, who in holders.items() if len(who) >= self.min_docs}
            windows: dict[tuple[str, ...], dict[int, list[list[int]]]] = {}
            for s, (d, seq) in enumerate(seqs):
                ids = [self._id(level, u) for u in seq]
                n = len(seq)

                def ok(i: int) -> bool:
                    u = seq[i]
                    return (
                        ids[i] in cand
                        and self._free(u)
                        and not (u.kind == "jinja" and JINJA_INCLUDE.match(u.raw))
                    )

                for i in range(n):
                    if not ok(i):
                        continue
                    positions = [i]
                    j = i
                    while True:
                        key = tuple(ids[p] for p in positions)
                        if level != "sentence" or positions[0] == 0 or positions[-1] == n - 1:
                            windows.setdefault(key, {}).setdefault(s, []).append(list(positions))
                        if len(positions) >= _MAX_RUN:
                            break
                        if j + 1 < n and ok(j + 1):
                            j += 1
                        elif (
                            level == "block"
                            and j + 2 < n
                            and ids[j + 1] not in cand
                            and self._free(seq[j + 1])
                            and seq[j + 1].kind not in {"heading", "jinja"}
                            and ok(j + 2)
                        ):
                            j += 2
                        else:
                            break
                        positions.append(j)
            for key, per_seq in windows.items():
                if (level, key) in self.rejected:
                    continue
                docs_with = {seqs[s][0] for s in per_seq}
                if len(docs_with) < self.min_docs or not docs_with & self.focus:
                    continue
                if level != "block" and all(
                    len(p) == len(seqs[s][1]) for s, spans in per_seq.items() for p in spans
                ):
                    continue  # whole blocks everywhere: the block level reports it
                first_seq, first_spans = next(iter(per_seq.items()))
                units = [seqs[first_seq][1][p] for p in first_spans[0]]
                chars = sum(u.chars for u in units)
                if chars < self.min_chars or not balanced(" ".join(u.raw for u in units)):
                    continue
                copies = sum(len(v) for v in per_seq.values())
                score = (chars * (copies - 1), -rank, len(key))
                if best is None or score > best[0]:
                    best = (score, level, key, per_seq, seqs)
        if best is None:
            return None
        _, level, key, per_seq, seqs = best
        chosen: dict[int, list[list[int]]] = {}
        units_of: list[list[Unit]] = []
        for s, spans in per_seq.items():
            last_end = -1
            for positions in spans:
                if positions[0] <= last_end:
                    continue
                chosen.setdefault(s, []).append(positions)
                units_of.append([seqs[s][1][p] for p in positions])
                last_end = positions[-1]
        return level, key, {s: v for s, v in chosen.items()}, units_of


def _split_parts(level: str, runs: list[list[Unit]]) -> list[list[list[Unit]]]:
    """Split each run into parts at every position where any copy skipped a block."""
    cuts: set[int] = set()
    if level == "block":
        for units in runs:
            for k in range(len(units) - 1):
                if units[k + 1].block - units[k].block > 1:
                    cuts.add(k + 1)
    bounds = [0, *sorted(cuts), len(runs[0])]
    return [[units[a:b] for a, b in zip(bounds, bounds[1:])] for units in runs]


def _common(occurrences: list[Occurrence]) -> Path:
    return Path(os.path.commonpath([o.doc.path.parent for o in occurrences]))


def _row_context(occ: Occurrence) -> str:
    """Header and separator lines of the table a row run belongs to."""
    unit = occ.units[0][0]
    head = occ.doc.blocks[unit.block]
    lines = head.raw.replace("\r", "").split("\n")
    return "\n".join(lines[:2]) + "\n"


def _snippet_html(occ: Occurrence, text: str, kind: str) -> str:
    return html_of((_row_context(occ) if kind == "row" else "") + text)


def find_shared_sections(
    root: Path,
    min_docs: int = 2,
    min_chars: int = 80,
    templates_dir: Path | None = None,
    *,
    within: Path | None = None,
    similarity: float = 0.9,
    heading_levels: bool = False,
    frontmatter: bool = True,
) -> list[Group]:
    """Return the matches under ``root``: text that duplicates an existing template,
    then text repeated in at least ``min_docs`` documents.

    Documents are compared with every document under ``within`` (default: ``root``
    itself); a match is reported when at least one copy is under ``root``.
    ``similarity`` (0-1) is the lowest score for near-duplicates (copies that
    differ in a few words); ``1`` matches only text that is identical once the
    Markdown is normalised. ``heading_levels`` matches headings of any level.
    ``frontmatter`` adds frontmatter keys the documents of a folder share, to move
    into that folder's ``_meta.yml``.

    Runs are chosen greedily by ``characters * (copies - 1)`` (the amount of
    duplicated text removed), so the biggest shared section is claimed first and
    smaller overlaps are found from what remains.
    """
    root = Path(root).resolve()
    scope = Path(within).resolve() if within is not None else root
    if not root.is_relative_to(scope):
        scope = root
    paths = discover(scope)
    docs = [read_doc(p, i, heading_levels) for i, p in enumerate(paths)]
    focus = {i for i, p in enumerate(paths) if p.is_relative_to(root)}
    search = _Search(docs, focus, min_docs, min_chars, similarity)

    template_groups = _match_templates(search, root, scope)
    search.build_clusters()
    groups: list[Group] = []
    taken: set[Path] = set()

    while True:
        found = search.best()
        if found is None:
            break
        level, key, _, runs = found
        group = _build_group(search, level, key, runs, templates_dir, taken)
        if group is None:
            search.rejected.add((level, key))
            continue
        for occ in group.occurrences:
            for units in occ.units:
                for unit in units:
                    search.take(unit)
        groups.append(group)
        if not group.applicable and len(runs[0]) > 1:
            # Report the whole run for review, and offer the parts of it whose
            # output would not change as matches of their own.
            groups += _applicable_parts(search, level, key, runs, templates_dir, taken)

    groups.sort(key=lambda g: g.chars * (len(g.occurrences) - 1), reverse=True)
    template_groups.sort(key=lambda g: g.chars * len(g.occurrences), reverse=True)
    meta_groups: list[Group] = []
    if frontmatter:
        from ._frontmatter import frontmatter_groups

        meta_groups = frontmatter_groups(docs, root, min_docs)
    return template_groups + groups + meta_groups


def _applicable_parts(
    search: _Search,
    level: str,
    key: tuple[str, ...],
    runs: list[list[Unit]],
    templates_dir: Path | None,
    taken: set[Path],
) -> list[Group]:
    """Applicable matches made of the positions of a run that render the same."""

    def ok(p: int) -> bool:
        probe = _build_group(
            search, level, key[p : p + 1], [r[p : p + 1] for r in runs], None, set()
        )
        return probe is not None and probe.applicable

    good = [ok(p) for p in range(len(runs[0]))]
    out: list[Group] = []
    a = 0
    while a < len(good):
        if not good[a]:
            a += 1
            continue
        b = a
        while b < len(good) and good[b]:
            b += 1
        sub_runs = [r[a:b] for r in runs]
        if sum(u.chars for u in sub_runs[0]) >= search.min_chars:
            sub = _build_group(search, level, key[a:b], sub_runs, templates_dir, taken)
            if sub is not None and sub.applicable:
                out.append(sub)
        a = b
    return out


def _build_group(
    search: _Search,
    level: str,
    key: tuple[str, ...],
    runs: list[list[Unit]],
    templates_dir: Path | None,
    taken: set[Path],
) -> Group | None:
    docs = search.docs
    if len({docs[r[0].doc].path for r in runs}) < search.min_docs:
        return None
    split = _split_parts(level, runs)
    occurrences: list[Occurrence] = []
    for units, pieces in zip(runs, split):
        inline = ""
        if level == "sentence":
            count = len(docs[units[0].doc].subs[units[0].block])
            if units[0].sub > 0:
                inline = "end"
            elif units[-1].sub < count - 1:
                inline = "start"
        occurrences.append(Occurrence(docs[units[0].doc], pieces, inline))
    # The fragment is written from a copy in the scanned folder, in its own style.
    occurrences.sort(key=lambda o: (o.units[0][0].doc not in search.focus, str(o.doc.path)))
    ref = occurrences[0]

    # Near-duplicates: line every copy up with the first, position by position.
    weights = [float(u.chars) for part in ref.units for u in part]
    flat_ref = [u for part in ref.units for u in part]
    differs = False
    for occ in occurrences[1:]:
        flat = [u for part in occ.units for u in part]
        weighted = 0.0
        for r, u, w in zip(flat_ref, flat, weights):
            if r.key == u.key:
                weighted += w
                continue
            differs = True
            if _similar.align(r.tokens, [u.tokens]) is None:
                return None
            weighted += w * _similar.ratio([t.canon for t in r.tokens], [t.canon for t in u.tokens])
        occ.score = round(weighted / max(1.0, sum(weights)), 3)

    # Where the copies differ, the fragment gets a {{ variable }} per slot.
    subs: dict[int, list[tuple[int, int, str]]] = {}  # part -> (start, end, variable)
    variables: list[Variable] = []
    if differs:
        found = _variables(search, occurrences)
        if found is None:
            return None
        subs, variables = found

    common = _common(occurrences)
    directory = templates_dir.resolve() if templates_dir else common / "templates"
    parts: list[Part] = []
    base = ""
    for n, units in enumerate(ref.units):
        source = ref.doc.content
        used: list[str] = []
        for start, end, var in sorted(subs.get(n, []), reverse=True):
            source = source[:start] + "{{ " + var + " }}" + source[end:]
            used.append(var)
        shift = sum(len("{{ " + v + " }}") - (e - s) for s, e, v in subs.get(n, []))
        text = source[units[0].start : units[-1].end + shift].replace("\r", "")
        own = suggest_name(text)
        if n == 0:
            base = own
            stem = own
        else:
            stem = own if text.lstrip().startswith("#") else f"{base}-{n + 1}"
        name, k = stem, 2
        while (
            (directory / f"{name}.md").exists()
            or directory / f"{name}.md" in taken
            or any(
                shadowing(f"{name}.md", o.doc.path, directory / f"{name}.md") for o in occurrences
            )
        ):
            name, k = f"{stem}-{k}", k + 1
        taken.add(directory / f"{name}.md")
        body = text.rstrip("\n") + ("" if level == "sentence" else "\n")
        parts.append(
            Part(name, directory / f"{name}.md", f"{name}.md", body, variables=sorted(set(used)))
        )

    group = Group(
        kind=level,
        parts=parts,
        occurrences=occurrences,
        chars=int(sum(weights)),
        key=_digest(level, *key)[:16],
        score=min((o.score for o in occurrences), default=1.0),
        variables=variables,
    )
    _check_output(group)
    return group


_AMOUNT = re.compile(r"[$€£]?\d[\d,.]*%?")
_DATE = re.compile(
    r"\d{4}-\d{2}-\d{2}|\d{1,2}(?:st|nd|rd|th)? [A-Z][a-z]+,? \d{4}|[A-Z][a-z]+ \d{1,2},? \d{4}"
)
_RESERVED = {"and", "or", "not", "in", "is", "if", "else", "true", "false", "none", "loop"}


def _invent_name(values: list[str], after: str, avoid: set[str]) -> str:
    if all(_AMOUNT.fullmatch(v) for v in values):
        base = after.lower() if after.isalpha() and len(after) <= 12 else "amount"
    elif all(_DATE.fullmatch(v) for v in values):
        base = "date"
    elif all(v.strip("\"'*_`")[:1].isupper() for v in values):
        base = "name"
    else:
        base = "text"
    name, n = base, 2
    while name in avoid or name in _RESERVED:
        name, n = f"{base}_{n}", n + 1
    return name


def _config_keys(search: _Search, path: Path) -> dict[str, Any]:
    cache = search.configs
    if path not in cache:
        from ..config import load_config

        try:
            cache[path] = dict(load_config(path))
        except Exception:  # noqa: BLE001 - an unreadable config only loses key matching
            cache[path] = {}
    return cache[path]


def _variables(
    search: _Search, occurrences: list[Occurrence]
) -> tuple[dict[int, list[tuple[int, int, str]]], list[Variable]] | None:
    """Slots of a near-duplicate match, each named after a config key or invented.

    Fills ``values`` on every occurrence and returns, per part, the reference
    copy's character spans to replace with ``{{ variable }}``.
    """
    ref = occurrences[0]
    subs: dict[int, list[tuple[int, int, str]]] = {}
    variables: list[Variable] = []
    configs = [_config_keys(search, o.doc.path) for o in occurrences]
    avoid = {k for c in configs for k in c}
    for n, units in enumerate(ref.units):
        for p, unit in enumerate(units):
            others = [o.units[n][p] for o in occurrences[1:]]
            if all(u.key == unit.key for u in others):
                continue
            slots = _similar.align(unit.tokens, [u.tokens for u in others])
            if slots is None:
                return None
            for slot in slots:
                spans = [(unit, slot.ref)] + [(u, r) for u, r in zip(others, slot.copies)]
                values = [
                    collapse(u.raw[u.tokens[a].start : u.tokens[b - 1].end]) for u, (a, b) in spans
                ]
                keys = [
                    k
                    for k in sorted(configs[0])
                    if k.isidentifier()
                    and all(
                        isinstance(c.get(k), (str, int, float))
                        and not isinstance(c.get(k), bool)
                        and str(c.get(k)).strip() == v
                        for c, v in zip(configs, values)
                    )
                ]
                same = [
                    v
                    for v in variables
                    if all(o.values.get(v.name) == val for o, val in zip(occurrences, values))
                ]
                if same:
                    var = same[0]
                elif keys:
                    var = Variable(keys[0], config=True)
                else:
                    after = unit.tokens[slot.ref[1]].canon if slot.ref[1] < len(unit.tokens) else ""
                    name = _invent_name(values, after, avoid | {v.name for v in variables})
                    var = Variable(name)
                if all(v.name != var.name for v in variables):
                    variables.append(var)
                for occ, value in zip(occurrences, values):
                    if occ.values.get(var.name, value) != value:
                        return None  # one config key, two different values in one copy
                    occ.values[var.name] = value
                a, b = slot.ref
                subs.setdefault(n, []).append(
                    (
                        unit.start + unit.tokens[a].start,
                        unit.start + unit.tokens[b - 1].end,
                        var.name,
                    )
                )
    return subs, variables


def expected_text(group: Group, part: int, occ: Occurrence) -> str:
    """The fragment of ``part`` with this copy's values filled in."""
    text = group.parts[part].text
    for name, value in occ.values.items():
        text = text.replace("{{ " + name + " }}", value)
    return text


def _check_output(group: Group) -> None:
    """Mark the group as not applicable when a copy would render differently."""
    for n in range(len(group.parts)):
        for occ in group.occurrences:
            units = occ.units[n]
            text = occ.doc.content[units[0].start : units[-1].end]
            html = _snippet_html(occ, text, group.kind)
            if html != _snippet_html(occ, expected_text(group, n, occ), group.kind):
                group.applicable = False
                group.reason = f"the output of {occ.doc.path.name} would change"
                return


def _match_templates(search: _Search, root: Path, scope: Path) -> list[Group]:
    """Groups for text that already exists as a template fragment."""
    from ._text import read_doc as _read

    templates: list[tuple[Path, Path, Doc]] = []
    for file, folder in template_files(template_dirs(root, None)):
        tpl = _read(file)
        text = " ".join(collapse(b.raw) for b in tpl.blocks)
        if tpl.blocks and len(text) >= search.min_chars and balanced(text):
            templates.append((file, folder, tpl))
    templates.sort(key=lambda t: sum(b.chars for b in t[2].blocks), reverse=True)

    groups: list[Group] = []
    for file, folder, tpl in templates:
        keys = [b.key for b in tpl.blocks]
        k = len(keys)
        occurrences: list[Occurrence] = []
        for di, doc in enumerate(search.docs):
            if di not in search.focus or not doc.path.parent.is_relative_to(folder.parent):
                continue  # outside the scan, or the include would not resolve from here
            doc_keys = [b.key for b in doc.blocks]
            i = 0
            while i + k <= len(doc_keys):
                if doc_keys[i : i + k] == keys and all(
                    search.block_free(di, j) for j in range(i, i + k)
                ):
                    occurrences.append(Occurrence(doc, [doc.blocks[i : i + k]]))
                    for j in range(i, i + k):
                        search.blocked.add((di, j))
                    i += k
                else:
                    i += 1
        if not occurrences:
            continue
        text = tpl.content[tpl.blocks[0].start : tpl.blocks[-1].end].replace("\r", "")
        include = file.relative_to(folder).as_posix()
        group = Group(
            kind="existing",
            parts=[Part(include, file, include, text.rstrip("\n") + "\n", existing=True)],
            occurrences=occurrences,
            chars=sum(b.chars for b in tpl.blocks),
            key="t" + _digest(str(file), *keys)[:15],
        )
        _check_output(group)
        groups.append(group)
    return groups
