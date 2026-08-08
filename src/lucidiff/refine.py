"""Turn a flat hunk into aligned rows with word-level highlighting.

Two things happen here, and they have to agree with each other:

* **Alignment** — decide which deleted line "became" which inserted line, so the
  side-by-side view can put them on the same row.
* **Intra-line diffing** — for each aligned pair, work out which words actually
  changed, so both views can highlight just those.

Doing them together means the unified and side-by-side renderings never
disagree about what got paired with what.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from difflib import SequenceMatcher

from .model import DiffLine, Hunk, LineKind, Patch, Row, SegKind, Segment

#: Below this similarity two lines are considered unrelated: they get paired for
#: layout purposes but not word-highlighted, because "everything changed" noise
#: is worse than no highlighting at all.
SIMILARITY_THRESHOLD = 0.32

#: Alignment is O(n*m) in line-similarity computations. Past this many lines on
#: either side of a change block we fall back to positional pairing.
MAX_ALIGN_DIM = 60

#: Words, whitespace runs, then anything else one character at a time.
_TOKEN_RE = re.compile(r"\w+|\s+|.", re.UNICODE)


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text)


def _similarity(a: str, b: str) -> float:
    sm = SequenceMatcher(None, a, b, autojunk=False)
    # Cheap upper bounds first; ratio() is the expensive one.
    if sm.real_quick_ratio() < SIMILARITY_THRESHOLD:
        return 0.0
    if sm.quick_ratio() < SIMILARITY_THRESHOLD:
        return 0.0
    return sm.ratio()


def align_block(
    dels: Sequence[DiffLine], adds: Sequence[DiffLine]
) -> list[tuple[int | None, int | None, float]]:
    """Pair deletions with insertions, preserving order.

    Returns a list of ``(del_index, add_index, similarity)`` rows. Either index
    may be ``None`` when a line has no counterpart.
    """
    n, m = len(dels), len(adds)
    rows: list[tuple[int | None, int | None, float]] = []

    if n == 0 or m == 0:
        rows.extend((i, None, 0.0) for i in range(n))
        rows.extend((None, j, 0.0) for j in range(m))
        return rows

    if n > MAX_ALIGN_DIM or m > MAX_ALIGN_DIM:
        for i in range(max(n, m)):
            if i < n and i < m:
                rows.append((i, i, _similarity(dels[i].text, adds[i].text)))
            elif i < n:
                rows.append((i, None, 0.0))
            else:
                rows.append((None, i, 0.0))
        return rows

    sim = [[_similarity(d.text, a.text) for a in adds] for d in dels]

    # Longest-common-subsequence style DP maximising total similarity. The
    # epsilon makes a zero-similarity pairing still beat two separate rows, so
    # unrelated replacements stay compact instead of stair-stepping.
    eps = 1e-6
    best = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            best[i][j] = max(
                best[i - 1][j - 1] + sim[i - 1][j - 1] + eps,
                best[i - 1][j],
                best[i][j - 1],
            )

    i, j = n, m
    while i > 0 and j > 0:
        if best[i][j] == best[i - 1][j - 1] + sim[i - 1][j - 1] + eps:
            rows.append((i - 1, j - 1, sim[i - 1][j - 1]))
            i -= 1
            j -= 1
        elif best[i][j] == best[i - 1][j]:
            rows.append((i - 1, None, 0.0))
            i -= 1
        else:
            rows.append((None, j - 1, 0.0))
            j -= 1
    while i > 0:
        rows.append((i - 1, None, 0.0))
        i -= 1
    while j > 0:
        rows.append((None, j - 1, 0.0))
        j -= 1
    rows.reverse()
    return rows


def _merge(segments: list[Segment]) -> list[Segment]:
    merged: list[Segment] = []
    for seg in segments:
        if not seg.text:
            continue
        if merged and merged[-1].kind is seg.kind:
            merged[-1].text += seg.text
        else:
            merged.append(Segment(seg.kind, seg.text))
    return merged


def intraline(old: str, new: str) -> tuple[list[Segment], list[Segment]]:
    """Word-level diff of two lines, as segment lists for each side."""
    a, b = tokenize(old), tokenize(new)
    sm = SequenceMatcher(None, a, b, autojunk=False)
    left: list[Segment] = []
    right: list[Segment] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        old_text = "".join(a[i1:i2])
        new_text = "".join(b[j1:j2])
        if tag == "equal":
            left.append(Segment(SegKind.EQUAL, old_text))
            right.append(Segment(SegKind.EQUAL, new_text))
        else:
            left.append(Segment(SegKind.CHANGE, old_text))
            right.append(Segment(SegKind.CHANGE, new_text))
    return _merge(left), _merge(right)


def refine_hunk(hunk: Hunk, word_level: bool = True) -> None:
    """Fill in ``hunk.rows`` and, optionally, per-line word segments."""
    rows: list[Row] = []
    lines = hunk.lines
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.kind is LineKind.CONTEXT:
            rows.append(Row(left=line, right=line))
            i += 1
            continue

        dels: list[DiffLine] = []
        adds: list[DiffLine] = []
        while i < len(lines) and lines[i].kind is LineKind.DELETE:
            dels.append(lines[i])
            i += 1
        while i < len(lines) and lines[i].kind is LineKind.INSERT:
            adds.append(lines[i])
            i += 1

        for di, ai, sim in align_block(dels, adds):
            left = dels[di] if di is not None else None
            right = adds[ai] if ai is not None else None
            # Only highlight words when the two lines are recognisably the same
            # line; below the threshold every token would light up.
            related = sim >= SIMILARITY_THRESHOLD
            if word_level and related and left is not None and right is not None:
                left.segments, right.segments = intraline(left.text, right.text)
            rows.append(Row(left=left, right=right))

    hunk.rows = rows


def refine(patch: Patch, word_level: bool = True) -> Patch:
    for file in patch.files:
        for hunk in file.hunks:
            refine_hunk(hunk, word_level=word_level)
    return patch
