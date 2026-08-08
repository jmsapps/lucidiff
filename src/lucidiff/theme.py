"""Colour palettes shared by the ANSI and HTML renderers."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Palette:
    name: str
    bg: str
    fg: str
    muted: str
    border: str

    header_bg: str
    header_fg: str
    path_fg: str

    gutter_bg: str
    gutter_fg: str

    hunk_bg: str
    hunk_fg: str

    ctx_fg: str

    add_bg: str
    add_word_bg: str
    add_fg: str
    add_sign: str

    del_bg: str
    del_word_bg: str
    del_fg: str
    del_sign: str


DARK = Palette(
    name="dark",
    bg="#0d1117",
    fg="#c9d1d9",
    muted="#7d8590",
    border="#30363d",
    header_bg="#161b22",
    header_fg="#e6edf3",
    path_fg="#79c0ff",
    gutter_bg="#0d1117",
    gutter_fg="#6e7681",
    hunk_bg="#151b2c",
    hunk_fg="#a5a2ff",
    ctx_fg="#adbac7",
    add_bg="#12261e",
    add_word_bg="#1f6f3f",
    add_fg="#d4f5e0",
    add_sign="#3fb950",
    del_bg="#25171c",
    del_word_bg="#8b2c34",
    del_fg="#ffdce0",
    del_sign="#f85149",
)

LIGHT = Palette(
    name="light",
    bg="#ffffff",
    fg="#1f2328",
    muted="#636c76",
    border="#d0d7de",
    header_bg="#f6f8fa",
    header_fg="#1f2328",
    path_fg="#0969da",
    gutter_bg="#f6f8fa",
    gutter_fg="#8c959f",
    hunk_bg="#eef1ff",
    hunk_fg="#4b45c7",
    ctx_fg="#24292f",
    add_bg="#e6ffec",
    add_word_bg="#abf2bc",
    add_fg="#0b3c1c",
    add_sign="#1a7f37",
    del_bg="#ffebe9",
    del_word_bg="#ffc1bc",
    del_fg="#5c1a17",
    del_sign="#cf222e",
)

PALETTES: dict[str, Palette] = {"dark": DARK, "light": LIGHT}


def get_palette(name: str) -> Palette:
    try:
        return PALETTES[name]
    except KeyError:
        known = ", ".join(PALETTES)
        raise ValueError(f"unknown theme {name!r}; choose from {known}") from None


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)
