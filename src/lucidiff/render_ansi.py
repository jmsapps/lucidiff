"""ANSI renderer: unified and side-by-side views for the terminal."""

from __future__ import annotations

import os
from collections.abc import Sequence

from .model import DiffLine, FilePatch, Hunk, LineKind, Patch, SegKind, Segment, Status
from .options import RenderOptions
from .text import (
    display_width,
    elide_left,
    elide_right,
    expand_segments,
    truncate_segments,
    wrap_segments,
)
from .theme import Palette, get_palette, hex_to_rgb

RESET = "\x1b[0m"


def supports_truecolor() -> bool:
    return os.environ.get("COLORTERM", "").lower() in ("truecolor", "24bit")


def _to_256(rgb) -> int:
    r, g, b = rgb
    if abs(r - g) < 8 and abs(g - b) < 8:
        if r < 8:
            return 16
        if r > 248:
            return 231
        return 232 + (r - 8) * 24 // 247
    scale = lambda c: (c * 5 + 127) // 255  # noqa: E731
    return 16 + 36 * scale(r) + 6 * scale(g) + scale(b)


class Ink:
    """Emits colour escapes, degrading to 256 colours or to nothing at all."""

    def __init__(self, enabled: bool = True, truecolor: bool | None = None):
        self.enabled = enabled
        self.truecolor = supports_truecolor() if truecolor is None else truecolor

    def style(self, fg: str = "", bg: str = "", bold: bool = False, dim: bool = False) -> str:
        if not self.enabled:
            return ""
        parts: list[str] = []
        if bold:
            parts.append("1")
        if dim:
            parts.append("2")
        if fg:
            r, g, b = hex_to_rgb(fg)
            parts.append(f"38;2;{r};{g};{b}" if self.truecolor else f"38;5;{_to_256((r, g, b))}")
        if bg:
            r, g, b = hex_to_rgb(bg)
            parts.append(f"48;2;{r};{g};{b}" if self.truecolor else f"48;5;{_to_256((r, g, b))}")
        return "\x1b[{}m".format(";".join(parts)) if parts else ""

    def wrap(self, text: str, **kwargs) -> str:
        code = self.style(**kwargs)
        return f"{code}{text}{RESET}" if code else text

    @property
    def reset(self) -> str:
        return RESET if self.enabled else ""


class AnsiRenderer:
    def __init__(self, options: RenderOptions):
        self.opt = options
        self.palette: Palette = get_palette("dark" if options.theme == "auto" else options.theme)
        self.ink = Ink(enabled=options.color)
        self.out: list[str] = []

    # -- helpers ---------------------------------------------------------

    def _line_styles(self, kind: LineKind):
        p = self.palette
        if kind is LineKind.INSERT:
            return p.add_bg, p.add_fg, p.add_word_bg, p.add_sign, "+"
        if kind is LineKind.DELETE:
            return p.del_bg, p.del_fg, p.del_word_bg, p.del_sign, "-"
        return "", p.ctx_fg, "", p.muted, " "

    def _paint(self, segments: Sequence[Segment], bg: str, fg: str, word_bg: str) -> str:
        base = self.ink.style(fg=fg, bg=bg)
        buf = [base]
        for seg in segments:
            if seg.kind is SegKind.CHANGE and word_bg:
                buf.append(self.ink.style(fg=fg, bg=word_bg, bold=True))
                buf.append(seg.text)
                buf.append(self.ink.reset)
                buf.append(base)
            else:
                buf.append(seg.text)
        buf.append(self.ink.reset)
        return "".join(buf)

    def _cell(self, line: DiffLine | None, width: int) -> list[str]:
        """Render one logical line into one or more painted visual rows."""
        if line is None:
            filler = self.ink.wrap(" " * (width + 1), bg=self.palette.bg)
            return [filler]

        bg, fg, word_bg, sign_fg, sign = self._line_styles(line.kind)
        segments = line.segments or [Segment(SegKind.EQUAL, line.text)]
        segments = expand_segments(segments, self.opt.tabsize)

        if self.opt.wrap:
            visual = wrap_segments(segments, width)
        else:
            visual = [truncate_segments(segments, width)]

        rows: list[str] = []
        for index, segs in enumerate(visual):
            pad = width - sum(display_width(s.text) for s in segs)
            if pad > 0:
                segs = [*list(segs), Segment(SegKind.EQUAL, " " * pad)]
            marker = sign if index == 0 else "·"  # continuation of a wrapped line
            rows.append(
                self.ink.wrap(marker, fg=sign_fg, bg=bg or self.palette.bg, bold=True)
                + self._paint(segs, bg or self.palette.bg, fg, word_bg)
            )
        return rows

    def _gutter(self, number: int | None, width: int, kind: LineKind | None) -> str:
        text = "" if number is None else str(number)
        p = self.palette
        fg = p.gutter_fg
        if kind is LineKind.INSERT:
            fg = p.add_sign
        elif kind is LineKind.DELETE:
            fg = p.del_sign
        return self.ink.wrap(text.rjust(width), fg=fg, bg=p.gutter_bg)

    def _write(self, text: str = "") -> None:
        self.out.append(text)

    # -- chrome ----------------------------------------------------------

    def _summary(self, patch: Patch) -> None:
        p = self.palette
        files, adds, dels = patch.stats
        width = self.opt.width
        label = " {} file{} changed ".format(files, "" if files == 1 else "s")
        counts = f" +{adds}  −{dels} "
        pad = max(0, width - display_width(label) - display_width(counts))
        self._write(
            self.ink.wrap(label, fg=p.header_fg, bg=p.header_bg, bold=True)
            + self.ink.wrap(" " * pad, bg=p.header_bg)
            + self.ink.wrap(f" +{adds} ", fg=p.add_sign, bg=p.header_bg, bold=True)
            + self.ink.wrap(f" −{dels} ", fg=p.del_sign, bg=p.header_bg, bold=True)
        )
        self._write()

    def _file_header(self, file: FilePatch) -> None:
        p = self.palette
        adds, dels = file.stats
        status = file.status_label
        status_cell = f" {status} "
        add_cell = f" +{adds}"
        del_cell = f" −{dels} "
        # Keep the tail of an over-long path rather than letting the bar wrap.
        room = self.opt.width - display_width(status_cell + add_cell + del_cell) - 3
        left = f" {elide_left(file.display_path, max(8, room))} "
        pad = max(
            1,
            self.opt.width - display_width(left) - display_width(status_cell + add_cell + del_cell),
        )
        self._write(
            self.ink.wrap(left, fg=p.path_fg, bg=p.header_bg, bold=True)
            + self.ink.wrap(" " * pad, bg=p.header_bg)
            + self.ink.wrap(status_cell, fg=p.muted, bg=p.header_bg)
            + self.ink.wrap(add_cell, fg=p.add_sign, bg=p.header_bg)
            + self.ink.wrap(del_cell, fg=p.del_sign, bg=p.header_bg)
        )

    def _hunk_header(self, hunk: Hunk) -> None:
        p = self.palette
        text = elide_right(f" {hunk.header} {hunk.heading}".rstrip() + " ", self.opt.width)
        pad = max(0, self.opt.width - display_width(text))
        self._write(
            self.ink.wrap(text, fg=p.hunk_fg, bg=p.hunk_bg) + self.ink.wrap(" " * pad, bg=p.hunk_bg)
        )

    def _note(self, text: str) -> None:
        self._write(self.ink.wrap(f"  {text}", fg=self.palette.muted, dim=True))

    def _no_newline(self) -> None:
        self._write(self.ink.wrap("  ╰ no newline at end of file", fg=self.palette.muted, dim=True))

    # -- views -----------------------------------------------------------

    def _gutter_width(self, file: FilePatch) -> int:
        biggest = 1
        for hunk in file.hunks:
            biggest = max(biggest, hunk.old_start + hunk.old_count, hunk.new_start + hunk.new_count)
        return max(3, len(str(biggest)))

    def _render_unified(self, file: FilePatch) -> None:
        gw = self._gutter_width(file) if self.opt.line_numbers else 0
        # Gutter chrome is "old ␠ new ␠" plus the one-column +/- sign.
        chrome = (2 * gw + 2 if self.opt.line_numbers else 0) + 1
        content = max(20, self.opt.width - chrome)

        for hunk in file.hunks:
            self._hunk_header(hunk)
            for line in hunk.lines:
                cells = self._cell(line, content)
                for index, cell in enumerate(cells):
                    if self.opt.line_numbers:
                        first = index == 0
                        old = self._gutter(line.old_no if first else None, gw, line.kind)
                        new = self._gutter(line.new_no if first else None, gw, line.kind)
                        prefix = old + self.ink.wrap(" ", bg=self.palette.gutter_bg) + new + " "
                    else:
                        prefix = ""
                    self._write(prefix + cell)
                if line.no_newline:
                    self._no_newline()

    def _render_side_by_side(self, file: FilePatch) -> None:
        gw = self._gutter_width(file) if self.opt.line_numbers else 0
        # Each side: gutter + space + sign + content.
        chrome = (gw + 1 if self.opt.line_numbers else 0) + 1
        content = max(12, (self.opt.width - 1) // 2 - chrome)

        for hunk in file.hunks:
            self._hunk_header(hunk)
            for row in hunk.rows:
                left_cells = self._cell(row.left, content)
                right_cells = self._cell(row.right, content)
                height = max(len(left_cells), len(right_cells))
                blank = self._cell(None, content)[0]
                for index in range(height):
                    left = left_cells[index] if index < len(left_cells) else blank
                    right = right_cells[index] if index < len(right_cells) else blank
                    parts = []
                    if self.opt.line_numbers:
                        no = row.left.old_no if (row.left and index == 0) else None
                        parts.append(self._gutter(no, gw, row.left.kind if row.left else None))
                        parts.append(self.ink.wrap(" ", bg=self.palette.gutter_bg))
                    parts.append(left)
                    parts.append(self.ink.wrap("│", fg=self.palette.border, bg=self.palette.bg))
                    if self.opt.line_numbers:
                        no = row.right.new_no if (row.right and index == 0) else None
                        parts.append(self._gutter(no, gw, row.right.kind if row.right else None))
                        parts.append(self.ink.wrap(" ", bg=self.palette.gutter_bg))
                    parts.append(right)
                    self._write("".join(parts))
                if (row.left and row.left.no_newline) or (row.right and row.right.no_newline):
                    self._no_newline()

    # -- entry point -----------------------------------------------------

    def render(self, patch: Patch) -> str:
        self.out = []
        if self.opt.summary:
            self._summary(patch)

        for index, file in enumerate(patch.files):
            if index:
                self._write()
            self._file_header(file)
            if file.is_binary:
                self._note(file.note or "binary file")
                continue
            if not file.hunks:
                detail = "no content change"
                if file.status is Status.RENAMED:
                    detail = "renamed without content change"
                elif file.status is Status.MODE:
                    detail = f"mode {file.old_mode} → {file.new_mode}"
                self._note(detail)
                continue
            if self.opt.view == "side-by-side":
                self._render_side_by_side(file)
            else:
                self._render_unified(file)

        return "\n".join(self.out) + "\n"


def render(patch: Patch, options: RenderOptions) -> str:
    return AnsiRenderer(options).render(patch)
