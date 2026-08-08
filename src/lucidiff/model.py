"""Core data model shared by the parser, the generator and the renderers."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class LineKind(str, Enum):
    CONTEXT = "context"
    DELETE = "delete"
    INSERT = "insert"


class SegKind(str, Enum):
    EQUAL = "equal"
    CHANGE = "change"


class Status(str, Enum):
    MODIFIED = "modified"
    ADDED = "added"
    DELETED = "deleted"
    RENAMED = "renamed"
    COPIED = "copied"
    MODE = "mode changed"
    BINARY = "binary"


_STATUS_LABELS = {
    Status.MODIFIED: "modified",
    Status.ADDED: "added",
    Status.DELETED: "deleted",
    Status.RENAMED: "renamed",
    Status.COPIED: "copied",
    Status.MODE: "mode changed",
    Status.BINARY: "binary",
}


@dataclass
class Segment:
    """A run of characters inside a line, either unchanged or changed."""

    kind: SegKind
    text: str


@dataclass
class DiffLine:
    kind: LineKind
    text: str
    old_no: int | None = None
    new_no: int | None = None
    #: Word-level breakdown; ``None`` means "no intra-line detail available".
    segments: list[Segment] | None = None
    no_newline: bool = False


@dataclass
class Row:
    """One side-by-side row: a left (old) line, a right (new) line, or both."""

    left: DiffLine | None = None
    right: DiffLine | None = None


@dataclass
class Hunk:
    old_start: int = 0
    old_count: int = 0
    new_start: int = 0
    new_count: int = 0
    heading: str = ""
    lines: list[DiffLine] = field(default_factory=list)
    #: Alignment used by the side-by-side renderers, filled in by ``align``.
    rows: list[Row] = field(default_factory=list)

    @property
    def header(self) -> str:
        return f"@@ -{self.old_start},{self.old_count} +{self.new_start},{self.new_count} @@"


@dataclass
class FilePatch:
    old_path: str | None = None
    new_path: str | None = None
    status: Status = Status.MODIFIED
    hunks: list[Hunk] = field(default_factory=list)
    is_binary: bool = False
    old_mode: str | None = None
    new_mode: str | None = None
    similarity: int | None = None
    #: Anything we could not interpret (e.g. ``GIT binary patch`` payloads).
    note: str = ""

    @property
    def display_path(self) -> str:
        if self.status in (Status.RENAMED, Status.COPIED) and self.old_path and self.new_path:
            return f"{self.old_path} → {self.new_path}"
        return self.new_path or self.old_path or "(unknown)"

    @property
    def status_label(self) -> str:
        label = _STATUS_LABELS.get(self.status, self.status.value)
        if self.old_mode and self.new_mode and self.old_mode != self.new_mode:
            label = f"{label}, mode {self.old_mode} → {self.new_mode}"
        return label

    @property
    def stats(self) -> tuple[int, int]:
        """``(additions, deletions)``."""
        adds = dels = 0
        for hunk in self.hunks:
            for line in hunk.lines:
                if line.kind is LineKind.INSERT:
                    adds += 1
                elif line.kind is LineKind.DELETE:
                    dels += 1
        return adds, dels


@dataclass
class Patch:
    files: list[FilePatch] = field(default_factory=list)

    @property
    def stats(self) -> tuple[int, int, int]:
        """``(files, additions, deletions)``."""
        adds = dels = 0
        for f in self.files:
            a, d = f.stats
            adds += a
            dels += d
        return len(self.files), adds, dels
