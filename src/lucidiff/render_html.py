"""HTML renderer: a single self-contained page, no external assets."""

from __future__ import annotations

from collections.abc import Sequence
from html import escape

from .model import DiffLine, FilePatch, Hunk, LineKind, Patch, SegKind, Segment, Status
from .options import RenderOptions
from .theme import DARK, LIGHT, Palette

_KIND_CLASS = {
    LineKind.CONTEXT: "ctx",
    LineKind.INSERT: "add",
    LineKind.DELETE: "del",
}

_SIGN = {LineKind.CONTEXT: " ", LineKind.INSERT: "+", LineKind.DELETE: "-"}


def _vars(palette: Palette) -> str:
    return "\n".join(
        "    --{}: {};".format(key.replace("_", "-"), value)
        for key, value in vars(palette).items()
        if key != "name"
    )


def _stylesheet(theme: str) -> str:
    light, dark = _vars(LIGHT), _vars(DARK)
    if theme == "light":
        scheme_blocks = ":root {\n" + light + "\n}"
        color_scheme = "light"
    elif theme == "dark":
        scheme_blocks = ":root {\n" + dark + "\n}"
        color_scheme = "dark"
    else:
        scheme_blocks = (
            ":root {\n" + light + "\n}\n"
            "@media (prefers-color-scheme: dark) {\n"
            '  :root:not([data-theme="light"]) {\n' + dark + "\n  }\n}\n"
            ':root[data-theme="dark"] {\n' + dark + "\n}"
        )
        color_scheme = "light dark"

    # Plain substitution rather than %-formatting: the CSS below is full of
    # literal % signs (color-mix percentages, width: 1%).
    return _CSS_TEMPLATE.replace("__SCHEME__", color_scheme).replace("__BLOCKS__", scheme_blocks)


_CSS_TEMPLATE = """:root { color-scheme: __SCHEME__; }
__BLOCKS__

* { box-sizing: border-box; }
body {
  margin: 0;
  padding: 1.5rem 1rem 4rem;
  background: var(--bg);
  color: var(--fg);
  font-family: ui-sans-serif, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  font-size: 14px;
  line-height: 1.5;
}
.page { max-width: 1400px; margin: 0 auto; }

.topbar {
  display: flex; align-items: center; gap: 1rem; flex-wrap: wrap;
  margin-bottom: 1.25rem;
}
.topbar h1 { font-size: 1.05rem; margin: 0; font-weight: 600; letter-spacing: -0.01em; }
.spacer { flex: 1 1 auto; }
.chip {
  font-size: 0.75rem; padding: 0.15rem 0.5rem; border-radius: 999px;
  border: 1px solid var(--border); color: var(--muted); white-space: nowrap;
}
.chip.add {
  color: var(--add-sign);
  border-color: color-mix(in srgb, var(--add-sign) 40%, transparent);
}
.chip.del {
  color: var(--del-sign);
  border-color: color-mix(in srgb, var(--del-sign) 40%, transparent);
}
button.toggle {
  font: inherit; font-size: 0.78rem; cursor: pointer;
  background: var(--header-bg); color: var(--fg);
  border: 1px solid var(--border); border-radius: 6px; padding: 0.25rem 0.6rem;
}
button.toggle:hover { border-color: var(--muted); }

.file {
  border: 1px solid var(--border); border-radius: 8px;
  overflow: hidden; margin-bottom: 1.25rem; background: var(--bg);
}
.file > summary {
  display: flex; align-items: center; gap: 0.6rem; flex-wrap: wrap;
  padding: 0.5rem 0.75rem; cursor: pointer; list-style: none;
  background: var(--header-bg); border-bottom: 1px solid var(--border);
  position: sticky; top: 0; z-index: 2;
}
.file > summary::-webkit-details-marker { display: none; }
.file > summary::before {
  content: "▾"; color: var(--muted); font-size: 0.7rem; transform: translateY(-1px);
}
.file:not([open]) > summary { border-bottom: 0; }
.file:not([open]) > summary::before { content: "▸"; }
.file .path {
  font-family: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, monospace;
  font-size: 0.82rem; font-weight: 600; color: var(--path-fg); word-break: break-all;
}
.file .status {
  font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted);
}

.scroller { overflow-x: auto; }
table.diff {
  border-collapse: collapse; width: 100%;
  font-family: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, monospace;
  font-size: 0.8rem; line-height: 1.55;
}
table.diff td { padding: 0 0.35rem; vertical-align: top; }
td.num {
  width: 1%; min-width: 2.75rem; text-align: right;
  color: var(--gutter-fg); background: var(--gutter-bg);
  user-select: none; -webkit-user-select: none;
  border-right: 1px solid var(--border); font-variant-numeric: tabular-nums;
}
td.sign {
  width: 1ch; padding: 0 0.25rem 0 0.5rem; text-align: center;
  user-select: none; -webkit-user-select: none; font-weight: 700;
}
td.code { white-space: pre-wrap; overflow-wrap: anywhere; }
table.diff.side td.code { width: 50%; }
tr.ctx td.code, td.code.ctx { color: var(--ctx-fg); }
tr.add td.code, td.code.add { background: var(--add-bg); color: var(--add-fg); }
tr.del td.code, td.code.del { background: var(--del-bg); color: var(--del-fg); }
tr.add td.sign, td.sign.add { background: var(--add-bg); color: var(--add-sign); }
tr.del td.sign, td.sign.del { background: var(--del-bg); color: var(--del-sign); }
td.code.blank, td.sign.blank { background: var(--gutter-bg); opacity: 0.45; }
td.code .w { border-radius: 3px; padding: 0.5px 1px; font-weight: 600; }
tr.add td.code .w, td.code.add .w { background: var(--add-word-bg); }
tr.del td.code .w, td.code.del .w { background: var(--del-word-bg); }

tr.hunk td {
  background: var(--hunk-bg); color: var(--hunk-fg);
  padding: 0.2rem 0.6rem; font-size: 0.76rem;
  border-top: 1px solid var(--border); border-bottom: 1px solid var(--border);
}
tr.hunk:first-child td { border-top: 0; }
tr.nonewline td { color: var(--muted); font-size: 0.72rem; padding: 0.15rem 0.6rem; }
.note { padding: 0.75rem; color: var(--muted); font-size: 0.8rem; }

td.mid { width: 0; padding: 0; border-left: 1px solid var(--border); }
"""


_SCRIPT = """
(function () {
  var root = document.documentElement;
  var btn = document.getElementById('theme-toggle');
  if (!btn) return;
  try {
    var saved = localStorage.getItem('lucidiff-theme');
    if (saved) root.setAttribute('data-theme', saved);
  } catch (e) {}
  btn.addEventListener('click', function () {
    var isDark = root.getAttribute('data-theme') === 'dark'
      || (!root.hasAttribute('data-theme')
          && window.matchMedia('(prefers-color-scheme: dark)').matches);
    var next = isDark ? 'light' : 'dark';
    root.setAttribute('data-theme', next);
    try { localStorage.setItem('lucidiff-theme', next); } catch (e) {}
  });
})();
"""


class HtmlRenderer:
    def __init__(self, options: RenderOptions):
        self.opt = options

    # -- pieces ----------------------------------------------------------

    def _code(self, line: DiffLine | None) -> str:
        if line is None:
            return ""
        segments: Sequence[Segment] = line.segments or [Segment(SegKind.EQUAL, line.text)]
        parts = []
        for seg in segments:
            text = escape(seg.text.expandtabs(self.opt.tabsize))
            parts.append(f'<span class="w">{text}</span>' if seg.kind is SegKind.CHANGE else text)
        return "".join(parts) or "&nbsp;"

    def _unified_rows(self, hunk: Hunk, out: list[str]) -> None:
        for line in hunk.lines:
            cls = _KIND_CLASS[line.kind]
            out.append(f'<tr class="{cls}">')
            if self.opt.line_numbers:
                out.append('<td class="num">{}</td>'.format(line.old_no or ""))
                out.append('<td class="num">{}</td>'.format(line.new_no or ""))
            out.append(f'<td class="sign">{escape(_SIGN[line.kind])}</td>')
            out.append(f'<td class="code">{self._code(line)}</td>')
            out.append("</tr>")
            if line.no_newline:
                span = 4 if self.opt.line_numbers else 2
                out.append(
                    f'<tr class="nonewline"><td colspan="{span}">'
                    "\\ No newline at end of file</td></tr>"
                )

    def _side_rows(self, hunk: Hunk, out: list[str]) -> None:
        for row in hunk.rows:
            out.append("<tr>")
            for line, side in ((row.left, "old"), (row.right, "new")):
                if side == "new":
                    out.append('<td class="mid"></td>')
                cls = _KIND_CLASS[line.kind] if line else "blank"
                number = (line.old_no if side == "old" else line.new_no) if line else None
                if self.opt.line_numbers:
                    out.append('<td class="num">{}</td>'.format(number or ""))
                sign = _SIGN[line.kind] if line else " "
                out.append(f'<td class="sign {cls}">{escape(sign)}</td>')
                out.append(f'<td class="code {cls}">{self._code(line)}</td>')
            out.append("</tr>")

    def _file(self, file: FilePatch, out: list[str]) -> None:
        adds, dels = file.stats
        status = file.status_label
        out.append('<details class="file" open>')
        out.append("<summary>")
        out.append(f'<span class="path">{escape(file.display_path)}</span>')
        out.append(f'<span class="status">{escape(status)}</span>')
        out.append('<span class="spacer"></span>')
        out.append(f'<span class="chip add">+{adds}</span>')
        out.append(f'<span class="chip del">&minus;{dels}</span>')
        out.append("</summary>")

        if file.is_binary or not file.hunks:
            if file.is_binary:
                note = file.note or "binary file"
            elif file.status is Status.RENAMED:
                note = "renamed without content change"
            elif file.status is Status.MODE:
                note = f"mode {file.old_mode} → {file.new_mode}"
            else:
                note = "no content change"
            out.append(f'<div class="note">{escape(note)}</div>')
            out.append("</details>")
            return

        table_class = "diff side" if self.opt.view == "side-by-side" else "diff"
        out.append(f'<div class="scroller"><table class="{table_class}">')
        for hunk in file.hunks:
            span = 4 if self.opt.line_numbers else 2
            if self.opt.view == "side-by-side":
                span = 7 if self.opt.line_numbers else 5
            heading = f" {hunk.heading}" if hunk.heading else ""
            label = escape(hunk.header) + escape(heading)
            out.append(f'<tr class="hunk"><td colspan="{span}">{label}</td></tr>')
            if self.opt.view == "side-by-side":
                self._side_rows(hunk, out)
            else:
                self._unified_rows(hunk, out)
        out.append("</table></div>")
        out.append("</details>")

    # -- entry point -----------------------------------------------------

    def render(self, patch: Patch) -> str:
        files, adds, dels = patch.stats
        out: list[str] = []
        out.append("<!doctype html>")
        out.append('<html lang="en">')
        out.append("<head>")
        out.append('<meta charset="utf-8">')
        out.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
        out.append(f"<title>{escape(self.opt.title)}</title>")
        out.append(f"<style>{_stylesheet(self.opt.theme)}</style>")
        out.append("</head>")
        out.append("<body>")
        out.append('<div class="page">')

        if self.opt.summary:
            out.append('<div class="topbar">')
            out.append(f"<h1>{escape(self.opt.title)}</h1>")
            plural = "" if files == 1 else "s"
            out.append(f'<span class="chip">{files} file{plural} changed</span>')
            out.append(f'<span class="chip add">+{adds}</span>')
            out.append(f'<span class="chip del">&minus;{dels}</span>')
            out.append('<span class="spacer"></span>')
            if self.opt.theme == "auto":
                out.append(
                    '<button class="toggle" id="theme-toggle" type="button">Toggle theme</button>'
                )
            out.append("</div>")

        for file in patch.files:
            self._file(file, out)

        out.append("</div>")
        if self.opt.theme == "auto":
            out.append(f"<script>{_SCRIPT}</script>")
        out.append("</body></html>")
        return "\n".join(out) + "\n"


def render(patch: Patch, options: RenderOptions) -> str:
    return HtmlRenderer(options).render(patch)
