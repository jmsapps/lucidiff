"""Parser for unified diffs, including git's extended headers."""

from __future__ import annotations

import contextlib
import re

from .model import DiffLine, FilePatch, Hunk, LineKind, Patch, Status

_HUNK_RE = re.compile(
    r"^@@ -(?P<old_start>\d+)(?:,(?P<old_count>\d+))? "
    r"\+(?P<new_start>\d+)(?:,(?P<new_count>\d+))? @@(?P<heading>.*)$"
)
_DIFF_GIT_RE = re.compile(r"^diff --git (?P<a>.+?) (?P<b>.+)$")
_BINARY_RE = re.compile(r"^Binary files (?P<a>.+) and (?P<b>.+) differ$")

_FILE_START_PREFIXES = ("diff --git ", "diff -", "Index: ", "=== ")


class DiffParseError(ValueError):
    pass


def _unquote(path: str) -> str:
    """Git quotes paths containing unusual bytes; undo that."""
    if len(path) >= 2 and path.startswith('"') and path.endswith('"'):
        try:
            return path[1:-1].encode("latin-1", "backslashreplace").decode("unicode_escape")
        except (UnicodeDecodeError, UnicodeEncodeError):
            return path[1:-1]
    return path


def _strip_prefix(path: str) -> str | None:
    """Drop the ``a/`` / ``b/`` prefix; ``/dev/null`` becomes ``None``."""
    path = _unquote(path.strip())
    # A trailing timestamp is legal in plain `diff -u` output.
    path = path.split("\t", 1)[0].strip()
    if path == "/dev/null":
        return None
    if len(path) > 2 and path[1] == "/" and path[0] in "abciwo":
        return path[2:]
    return path


def parse_patch(text: str) -> Patch:
    """Parse unified-diff text into a :class:`Patch`.

    Unknown or unsupported constructs are preserved as notes rather than
    raising, so real-world ``git diff`` output round-trips even when it
    contains things we do not render specially.
    """
    lines = text.splitlines()
    patch = Patch()
    current: FilePatch | None = None
    hunk: Hunk | None = None
    old_no = new_no = 0
    explicit_status: Status | None = None

    def start_file() -> FilePatch:
        nonlocal current, hunk, explicit_status
        finish_status()  # settle the file we are leaving behind
        current = FilePatch()
        patch.files.append(current)
        hunk = None
        explicit_status = None
        return current

    def finish_status() -> None:
        """Infer a status once both paths of the current file are known."""
        if current is None:
            return
        if explicit_status is not None:
            current.status = explicit_status
        elif current.is_binary:
            current.status = Status.BINARY
        elif current.old_path is None and current.new_path is not None:
            current.status = Status.ADDED
        elif current.new_path is None and current.old_path is not None:
            current.status = Status.DELETED
        else:
            current.status = Status.MODIFIED

    i = 0
    while i < len(lines):
        line = lines[i]

        m = _DIFF_GIT_RE.match(line)
        if m:
            f = start_file()
            f.old_path = _strip_prefix(m.group("a"))
            f.new_path = _strip_prefix(m.group("b"))
            i += 1
            continue

        if line.startswith(_FILE_START_PREFIXES):
            start_file()
            i += 1
            continue

        if line.startswith("--- "):
            if current is None or current.hunks:
                start_file()
            assert current is not None
            current.old_path = _strip_prefix(line[4:])
            i += 1
            continue

        if line.startswith("+++ "):
            if current is None:
                start_file()
            assert current is not None
            current.new_path = _strip_prefix(line[4:])
            finish_status()
            i += 1
            continue

        if current is not None:
            if line.startswith("new file mode "):
                current.new_mode = line[len("new file mode ") :].strip()
                explicit_status = Status.ADDED
                current.old_path = None
                i += 1
                continue
            if line.startswith("deleted file mode "):
                current.old_mode = line[len("deleted file mode ") :].strip()
                explicit_status = Status.DELETED
                current.new_path = None
                i += 1
                continue
            if line.startswith("old mode "):
                current.old_mode = line[len("old mode ") :].strip()
                explicit_status = explicit_status or Status.MODE
                i += 1
                continue
            if line.startswith("new mode "):
                current.new_mode = line[len("new mode ") :].strip()
                i += 1
                continue
            if line.startswith("rename from "):
                current.old_path = _strip_prefix(line[len("rename from ") :])
                explicit_status = Status.RENAMED
                i += 1
                continue
            if line.startswith("rename to "):
                current.new_path = _strip_prefix(line[len("rename to ") :])
                explicit_status = Status.RENAMED
                i += 1
                continue
            if line.startswith("copy from "):
                current.old_path = _strip_prefix(line[len("copy from ") :])
                explicit_status = Status.COPIED
                i += 1
                continue
            if line.startswith("copy to "):
                current.new_path = _strip_prefix(line[len("copy to ") :])
                explicit_status = Status.COPIED
                i += 1
                continue
            if line.startswith("similarity index "):
                with contextlib.suppress(ValueError):
                    current.similarity = int(line.rstrip("%").rsplit(" ", 1)[-1])
                i += 1
                continue
            if line.startswith("index "):
                i += 1
                continue

            bm = _BINARY_RE.match(line)
            if bm:
                current.is_binary = True
                if current.old_path is None and current.new_path is None:
                    current.old_path = _strip_prefix(bm.group("a"))
                    current.new_path = _strip_prefix(bm.group("b"))
                current.note = "binary file"
                if explicit_status is None:
                    current.status = Status.BINARY
                i += 1
                continue

            if line.startswith("GIT binary patch"):
                current.is_binary = True
                current.note = "binary patch omitted"
                if explicit_status is None:
                    current.status = Status.BINARY
                # Swallow the payload up to the next file header.
                i += 1
                while i < len(lines) and not lines[i].startswith(_FILE_START_PREFIXES):
                    i += 1
                continue

        hm = _HUNK_RE.match(line)
        if hm:
            if current is None:
                start_file()
            assert current is not None
            hunk = Hunk(
                old_start=int(hm.group("old_start")),
                old_count=int(hm.group("old_count") or 1),
                new_start=int(hm.group("new_start")),
                new_count=int(hm.group("new_count") or 1),
                heading=hm.group("heading").strip(),
            )
            current.hunks.append(hunk)
            old_no = hunk.old_start
            new_no = hunk.new_start
            finish_status()
            i += 1
            continue

        if hunk is not None:
            if line.startswith("\\"):  # "\ No newline at end of file"
                if hunk.lines:
                    hunk.lines[-1].no_newline = True
                i += 1
                continue

            tag, body = (line[0], line[1:]) if line else (" ", "")
            if tag == " ":
                hunk.lines.append(DiffLine(LineKind.CONTEXT, body, old_no, new_no))
                old_no += 1
                new_no += 1
            elif tag == "-":
                hunk.lines.append(DiffLine(LineKind.DELETE, body, old_no, None))
                old_no += 1
            elif tag == "+":
                hunk.lines.append(DiffLine(LineKind.INSERT, body, None, new_no))
                new_no += 1
            else:
                # Not diff content — the hunk has ended.
                hunk = None
                continue
            i += 1
            continue

        i += 1

    finish_status()  # settle the last file

    # A chmod alongside real content changes is a modification, not a bare
    # mode change; "mode changed" is only the whole story when nothing else is.
    for f in patch.files:
        if f.status is Status.MODE and (f.hunks or f.is_binary):
            f.status = Status.BINARY if f.is_binary else Status.MODIFIED

    # Drop header-only shells that carried no information at all.
    patch.files = [
        f for f in patch.files if f.hunks or f.is_binary or f.old_path or f.new_path or f.note
    ]
    return patch
