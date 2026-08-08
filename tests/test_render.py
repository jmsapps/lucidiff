import re

import pytest

from lucidiff import RenderOptions, refine, render_ansi, render_html, sample_patch
from lucidiff.model import SegKind, Segment
from lucidiff.text import display_width, expand_segments, truncate_segments, wrap_segments

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


@pytest.fixture
def patch():
    return refine(sample_patch())


def strip(text):
    return ANSI_RE.sub("", text)


@pytest.mark.parametrize("view", ["unified", "side-by-side"])
def test_ansi_rows_all_fit_the_requested_width(patch, view):
    options = RenderOptions(view=view, width=100, color=True)
    for line in strip(render_ansi(patch, options)).splitlines():
        assert display_width(line) <= 100, line


@pytest.mark.parametrize("view", ["unified", "side-by-side"])
def test_ansi_never_truncates_when_wrapping(patch, view):
    options = RenderOptions(view=view, width=70, color=False, wrap=True)
    assert "…" not in render_ansi(patch, options)


def test_ansi_truncates_when_wrapping_is_off(patch):
    options = RenderOptions(width=60, color=False, wrap=False)
    assert "…" in render_ansi(patch, options)


def test_color_can_be_switched_off(patch):
    plain = render_ansi(patch, RenderOptions(color=False))
    assert "\x1b[" not in plain
    assert "src/orders/pricing.py" in plain


def test_ansi_reports_every_file(patch):
    plain = strip(render_ansi(patch, RenderOptions(width=140, color=False)))
    for path in (
        "src/orders/pricing.py",
        "tests/test_pricing.py",
        "src/orders/legacy_tax.py",
        "docs/PRICING.md → docs/pricing.md",
        "assets/logo.png",
    ):
        assert path in plain
    assert "6 files changed" in plain


@pytest.mark.parametrize("view", ["unified", "side-by-side"])
@pytest.mark.parametrize("theme", ["dark", "light", "auto"])
def test_html_is_self_contained(patch, view, theme):
    html = render_html(patch, RenderOptions(view=view, theme=theme))
    assert html.startswith("<!doctype html>")
    assert html.rstrip().endswith("</html>")
    # No external requests of any kind.
    assert "http://" not in html and "https://" not in html
    assert "<link" not in html
    assert 'src="' not in html
    assert "__SCHEME__" not in html and "__BLOCKS__" not in html


def test_html_escapes_content():
    from lucidiff import diff_texts
    from lucidiff.model import Patch

    patch = refine(Patch(files=[diff_texts("a\n", "<script>x&y</script>\n", "f", "f")]))
    html = render_html(patch, RenderOptions())
    assert "<script>x&y</script>" not in html.split("<body>")[1]
    assert "&lt;script&gt;x&amp;y&lt;/script&gt;" in html


def test_html_colspans_match_column_counts(patch):
    for view, expected in (("unified", 4), ("side-by-side", 7)):
        html = render_html(patch, RenderOptions(view=view))
        assert f'colspan="{expected}"' in html


def test_html_word_highlight_markup(patch):
    html = render_html(patch, RenderOptions())
    assert '<span class="w">' in html


# -- text helpers ------------------------------------------------------


def test_display_width_counts_wide_characters():
    assert display_width("abc") == 3
    assert display_width("日本語") == 6
    assert display_width("é") == 1  # combining accent adds no width


def test_tabs_expand_to_tab_stops_across_segments():
    segments = [Segment(SegKind.EQUAL, "a\t"), Segment(SegKind.CHANGE, "b\tc")]
    out = expand_segments(segments, tabsize=4)
    assert "".join(seg.text for seg in out) == "a   b   c"


def test_wrap_preserves_all_text_and_respects_width():
    segments = [Segment(SegKind.EQUAL, "abcdefghij"), Segment(SegKind.CHANGE, "klmno")]
    rows = wrap_segments(segments, 4)
    assert "".join(s.text for row in rows for s in row) == "abcdefghijklmno"
    assert all(display_width("".join(s.text for s in row)) <= 4 for row in rows)


def test_long_paths_and_headings_do_not_overflow_the_width():
    from lucidiff import parse_patch

    long_path = "a/" + "very-long-directory-name/" * 8 + "file.py"
    long_heading = "def " + "x" * 200 + "():"
    patch = refine(
        parse_patch(f"--- {long_path}\n+++ {long_path}\n@@ -1 +1 @@ {long_heading}\n-x\n+y\n")
    )
    for view in ("unified", "side-by-side"):
        rendered = render_ansi(patch, RenderOptions(view=view, width=80, color=False))
        for line in rendered.splitlines():
            assert display_width(line) <= 80, line
    # The tail of the path — the part that identifies the file — survives.
    assert "file.py" in strip(render_ansi(patch, RenderOptions(width=80, color=False)))


def test_truncate_adds_an_ellipsis_only_when_needed():
    segments = [Segment(SegKind.EQUAL, "abcdef")]
    assert "".join(s.text for s in truncate_segments(segments, 10)) == "abcdef"
    cut = "".join(s.text for s in truncate_segments(segments, 4))
    assert cut == "abc…" and display_width(cut) == 4
