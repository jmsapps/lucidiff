"""Build a :class:`Patch` by comparing two texts or two files."""

from __future__ import annotations

import os
from difflib import SequenceMatcher

from .model import DiffLine, FilePatch, Hunk, LineKind, Patch, Status

_TEXT_ENCODINGS = ("utf-8", "utf-8-sig", "latin-1")


def _looks_binary(data: bytes) -> bool:
    return b"\0" in data[:8000]


def read_text(path: str) -> str | None:
    """Read a file as text, or return ``None`` if it looks binary."""
    with open(path, "rb") as fh:
        data = fh.read()
    if _looks_binary(data):
        return None
    for encoding in _TEXT_ENCODINGS:
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


def _split(text: str) -> list[str]:
    return text.splitlines()


def diff_texts(
    old_text: str,
    new_text: str,
    old_path: str | None = None,
    new_path: str | None = None,
    context: int = 3,
    status: Status | None = None,
) -> FilePatch:
    """Diff two strings into a single :class:`FilePatch`."""
    old_lines = _split(old_text)
    new_lines = _split(new_text)

    file = FilePatch(old_path=old_path, new_path=new_path)
    # Differing paths are *not* assumed to be a rename: `lucidiff a.txt b.txt`
    # compares two unrelated files. Callers that know better pass ``status``.
    if status is not None:
        file.status = status
    elif old_path is None:
        file.status = Status.ADDED
    elif new_path is None:
        file.status = Status.DELETED

    sm = SequenceMatcher(None, old_lines, new_lines, autojunk=False)
    for group in sm.get_grouped_opcodes(context):
        hunk = Hunk()
        first, last = group[0], group[-1]
        hunk.old_start = first[1] + 1
        hunk.old_count = last[2] - first[1]
        hunk.new_start = first[3] + 1
        hunk.new_count = last[4] - first[3]
        # An empty side is reported as starting at 0, matching diff(1).
        if hunk.old_count == 0:
            hunk.old_start = first[1]
        if hunk.new_count == 0:
            hunk.new_start = first[3]

        for tag, i1, i2, j1, j2 in group:
            if tag == "equal":
                for offset, text in enumerate(old_lines[i1:i2]):
                    hunk.lines.append(
                        DiffLine(LineKind.CONTEXT, text, i1 + offset + 1, j1 + offset + 1)
                    )
                continue
            for offset, text in enumerate(old_lines[i1:i2]):
                hunk.lines.append(DiffLine(LineKind.DELETE, text, i1 + offset + 1, None))
            for offset, text in enumerate(new_lines[j1:j2]):
                hunk.lines.append(DiffLine(LineKind.INSERT, text, None, j1 + offset + 1))

        if hunk.lines:
            file.hunks.append(hunk)

    if old_text and not old_text.endswith("\n"):
        _mark_no_newline(file, LineKind.DELETE)
    if new_text and not new_text.endswith("\n"):
        _mark_no_newline(file, LineKind.INSERT)

    return file


def _mark_no_newline(file: FilePatch, kind: LineKind) -> None:
    """Flag the last line of the file if it is the final line of a hunk."""
    if not file.hunks:
        return
    last_hunk = file.hunks[-1]
    for line in reversed(last_hunk.lines):
        if line.kind in (kind, LineKind.CONTEXT):
            line.no_newline = True
            return


def diff_files(old_file: str, new_file: str, context: int = 3) -> Patch:
    """Diff two paths on disk."""
    old_missing = not os.path.exists(old_file)
    new_missing = not os.path.exists(new_file)
    if old_missing and new_missing:
        raise FileNotFoundError(f"neither {old_file} nor {new_file} exists")

    old_text = "" if old_missing else read_text(old_file)
    new_text = "" if new_missing else read_text(new_file)

    if old_text is None or new_text is None:
        file = FilePatch(
            old_path=None if old_missing else old_file,
            new_path=None if new_missing else new_file,
            status=Status.BINARY,
            is_binary=True,
            note="binary file",
        )
        return Patch(files=[file])

    file = diff_texts(
        old_text,
        new_text,
        old_path=None if old_missing else old_file,
        new_path=None if new_missing else new_file,
        context=context,
    )
    return Patch(files=[file])
