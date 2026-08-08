"""lucidiff — word-level diffs rendered as ANSI or self-contained HTML.

Typical library use::

    from lucidiff import diff_files, refine, render_ansi, RenderOptions

    patch = refine(diff_files("old.py", "new.py"))
    print(render_ansi(patch, RenderOptions(view="side-by-side")))
"""

from __future__ import annotations

__version__ = "0.1.0"

from .generate import diff_files, diff_texts
from .model import DiffLine, FilePatch, Hunk, LineKind, Patch, Segment, Status
from .options import RenderOptions
from .parse import parse_patch
from .refine import refine
from .render_ansi import render as render_ansi
from .render_html import render as render_html
from .sample import sample_patch

__all__ = [
    "DiffLine",
    "FilePatch",
    "Hunk",
    "LineKind",
    "Patch",
    "RenderOptions",
    "Segment",
    "Status",
    "__version__",
    "diff_files",
    "diff_texts",
    "parse_patch",
    "refine",
    "render_ansi",
    "render_html",
    "sample_patch",
]
