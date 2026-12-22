"""Near-duplicate search: MinHash/LSH candidates, a similarity score and varying slots.

Pure Python, no extra dependency. Each block's normalised tokens are cut into
two-token shingles; a 64-value MinHash signature is split into 16 bands of 4, and
blocks that share a band are candidates. Candidates are confirmed with a token
:class:`difflib.SequenceMatcher` ratio (the *score*, 0-1) against the threshold.

:func:`align` lines several copies up against a reference copy and returns the
*slots*: the spans where the copies differ. Copies are only treated as one
parameterised text when the slots are few and short (a name, a date, an amount),
never a whole sentence or a list marker.
"""

from __future__ import annotations

import hashlib
import random
from collections.abc import Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher

from ._text import Token

_PRIME = (1 << 61) - 1
_PERMS = 64
_BANDS = 16
_ROWS = _PERMS // _BANDS
_rng = random.Random(99)
_COEFFS = [(_rng.randrange(1, _PRIME), _rng.randrange(0, _PRIME)) for _ in range(_PERMS)]

MAX_SLOTS = 6
MAX_SLOT_TOKENS = 8
MIN_TOKENS = 8
_ENDS = {".", "!", "?"}
_JINJA = {"{", "}"}


def _hash(text: str) -> int:
    return int.from_bytes(hashlib.blake2b(text.encode("utf-8"), digest_size=8).digest(), "big")


def signature(canons: Sequence[str]) -> tuple[int, ...]:
    shingles = {_hash(a + "\x1f" + b) for a, b in zip(canons, canons[1:])} or {_hash("")}
    return tuple(min((a * s + b) % _PRIME for s in shingles) for a, b in _COEFFS)


def candidates(signatures: dict[str, tuple[int, ...]]) -> dict[str, set[str]]:
    """Keys that share at least one LSH band with each key."""
    buckets: dict[tuple[int, tuple[int, ...]], list[str]] = {}
    for key, sig in signatures.items():
        for band in range(_BANDS):
            buckets.setdefault((band, sig[band * _ROWS : (band + 1) * _ROWS]), []).append(key)
    out: dict[str, set[str]] = {k: set() for k in signatures}
    for members in buckets.values():
        if len(members) > 1:
            for k in members:
                out[k].update(members)
    for k in out:
        out[k].discard(k)
    return out


def ratio(a: Sequence[str], b: Sequence[str]) -> float:
    if not a and not b:
        return 1.0
    if 2 * min(len(a), len(b)) / (len(a) + len(b)) < 0.5:
        return 0.0
    return SequenceMatcher(None, list(a), list(b), autojunk=False).ratio()


@dataclass
class Slot:
    ref: tuple[int, int]  # token range [start, end) in the reference copy
    copies: list[tuple[int, int]]  # the same slot in each other copy


def align(ref: list[Token], others: list[list[Token]]) -> list[Slot] | None:
    """Slots where ``others`` differ from ``ref``; ``None`` when they differ too much."""
    rc = [t.canon for t in ref]
    maps: list[dict[int, int]] = []
    for other in others:
        oc = [t.canon for t in other]
        mapping: dict[int, int] = {}
        for block in SequenceMatcher(None, rc, oc, autojunk=False).get_matching_blocks():
            for k in range(block.size):
                mapping[block.a + k] = block.b + k
        maps.append(mapping)
    anchors = [i for i in range(len(rc)) if all(i in m for m in maps)]
    bounds = [-1, *anchors, len(rc)]
    ends = [len(o) for o in others]

    def copy_pos(n: int, i: int) -> int:
        if i < 0:
            return -1
        if i >= len(rc):
            return ends[n]
        return maps[n][i]

    raw: list[list[int]] = []  # [ref start, ref end, *copy starts, *copy ends]
    for a, b in zip(bounds, bounds[1:]):
        rs, re_ = a + 1, b
        spans = [(copy_pos(n, a) + 1, copy_pos(n, b)) for n in range(len(others))]
        if all(rc[rs:re_] == [t.canon for t in others[n][s:e]] for n, (s, e) in enumerate(spans)):
            continue
        raw.append([rs, re_, *[s for s, _ in spans], *[e for _, e in spans]])
    if not raw:
        return []
    count = len(others)
    # A slot must hold text in every copy: widen an empty one by a neighbouring token.
    for slot in raw:
        while slot[1] - slot[0] == 0 or any(
            slot[2 + count + n] - slot[2 + n] == 0 for n in range(count)
        ):
            if slot[0] > 0:
                slot[0] -= 1
                for n in range(count):
                    slot[2 + n] -= 1
            elif slot[1] < len(rc):
                slot[1] += 1
                for n in range(count):
                    slot[2 + count + n] += 1
            else:
                return None
    raw.sort()
    merged: list[list[int]] = []
    for slot in raw:
        if merged and slot[0] <= merged[-1][1]:
            last = merged[-1]
            last[1] = max(last[1], slot[1])
            for n in range(count):
                last[2 + count + n] = max(last[2 + count + n], slot[2 + count + n])
        else:
            merged.append(slot)
    if len(merged) > MAX_SLOTS:
        return None
    slots = [
        Slot((s[0], s[1]), [(s[2 + n], s[2 + count + n]) for n in range(count)]) for s in merged
    ]
    for found in slots:
        for tokens, (s, e) in [(ref, found.ref), *zip(others, found.copies)]:
            part = tokens[s:e]
            if not part or len(part) > MAX_SLOT_TOKENS:
                return None
            if any(t.structural or t.canon in _JINJA for t in part):
                return None
            if any(t.canon in _ENDS for t in part[:-1]):
                return None  # a sentence boundary: too much differs
    return slots
