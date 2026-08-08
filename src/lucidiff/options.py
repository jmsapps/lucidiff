"""Rendering options shared by both renderers."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class RenderOptions:
    view: str = "unified"  # "unified" | "side-by-side"
    theme: str = "dark"  # "dark" | "light" (HTML also honours "auto")
    width: int = 120  # terminal columns, ANSI only
    tabsize: int = 4
    wrap: bool = True  # wrap long lines instead of truncating them
    line_numbers: bool = True
    word_level: bool = True
    color: bool = True  # ANSI only
    title: str = "lucidiff"  # HTML only
    summary: bool = True
