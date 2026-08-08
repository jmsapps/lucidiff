"""Terminal-safe text measurement: display width, tabs, wrapping, truncation.

Everything here works on *segment lists* as well as plain strings, so word-level
highlighting survives tab expansion and column wrapping.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence

from .model import SegKind, Segment

_ELLIPSIS = "…"


def char_width(ch: str) -> int:
    if ch == "\t":
        return 1  # Callers expand tabs first; this is only a fallback.
    if unicodedata.combining(ch):
        return 0
    if unicodedata.category(ch) in ("Cc", "Cf"):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def display_width(text: str) -> int:
    return sum(char_width(ch) for ch in text)


def sanitize(text: str) -> str:
    """Replace control characters that would corrupt terminal output."""
    out = []
    for ch in text:
        if ch == "\t":
            out.append(ch)
        elif unicodedata.category(ch) == "Cc":
            out.append("�")
        else:
            out.append(ch)
    return "".join(out)


def elide_left(text: str, width: int) -> str:
    """Trim from the left, keeping the tail — the useful end of a long path."""
    if width <= 0:
        return ""
    if display_width(text) <= width:
        return text
    kept: list[str] = []
    used = 0
    for ch in reversed(text):
        w = char_width(ch)
        if used + w > width - 1:
            break
        kept.append(ch)
        used += w
    return _ELLIPSIS + "".join(reversed(kept))


def elide_right(text: str, width: int) -> str:
    """Trim from the right, keeping the head."""
    if width <= 0:
        return ""
    if display_width(text) <= width:
        return text
    kept: list[str] = []
    used = 0
    for ch in text:
        w = char_width(ch)
        if used + w > width - 1:
            break
        kept.append(ch)
        used += w
    return "".join(kept) + _ELLIPSIS


def expand_segments(segments: Sequence[Segment], tabsize: int = 4) -> list[Segment]:
    """Expand tabs to spaces, keeping tab stops correct across segment borders."""
    col = 0
    out: list[Segment] = []
    for seg in segments:
        buf = []
        for ch in sanitize(seg.text):
            if ch == "\t":
                pad = tabsize - (col % tabsize) or tabsize
                buf.append(" " * pad)
                col += pad
            else:
                buf.append(ch)
                col += char_width(ch)
        out.append(Segment(seg.kind, "".join(buf)))
    return out


def as_segments(text: str, tabsize: int = 4) -> list[Segment]:
    return expand_segments([Segment(SegKind.EQUAL, text)], tabsize)


def segments_width(segments: Sequence[Segment]) -> int:
    return sum(display_width(seg.text) for seg in segments)


def truncate_segments(segments: Sequence[Segment], width: int) -> list[Segment]:
    """Cut segments to ``width`` display columns, appending an ellipsis."""
    if width <= 0:
        return []
    if segments_width(segments) <= width:
        return [Segment(s.kind, s.text) for s in segments]

    limit = width - 1  # room for the ellipsis
    out: list[Segment] = []
    used = 0
    for seg in segments:
        if used >= limit:
            break
        buf = []
        for ch in seg.text:
            w = char_width(ch)
            if used + w > limit:
                break
            buf.append(ch)
            used += w
        if buf:
            out.append(Segment(seg.kind, "".join(buf)))
    out.append(Segment(SegKind.EQUAL, _ELLIPSIS))
    return out


def wrap_segments(segments: Sequence[Segment], width: int) -> list[list[Segment]]:
    """Hard-wrap segments into visual rows of at most ``width`` columns."""
    if width <= 0:
        return [[]]
    rows: list[list[Segment]] = []
    row: list[Segment] = []
    used = 0
    for seg in segments:
        buf = []
        for ch in seg.text:
            w = char_width(ch)
            if used + w > width:
                if buf:
                    row.append(Segment(seg.kind, "".join(buf)))
                    buf = []
                rows.append(row)
                row = []
                used = 0
            buf.append(ch)
            used += w
        if buf:
            row.append(Segment(seg.kind, "".join(buf)))
    rows.append(row)
    return rows or [[]]
