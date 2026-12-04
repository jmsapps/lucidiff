"""Command line interface for lucidiff."""

from __future__ import annotations

import argparse
import contextlib
import os
import shutil
import sys

from . import __version__
from .generate import diff_files
from .model import Patch, Status
from .options import RenderOptions
from .parse import parse_patch
from .refine import refine
from .render_ansi import render as render_ansi
from .render_html import render as render_html
from .sample import sample_patch

_MAX_AUTO_WIDTH = 200


def _terminal_width(default: int = 120) -> int:
    if not sys.stdout.isatty():
        return default
    return max(60, min(_MAX_AUTO_WIDTH, shutil.get_terminal_size((default, 24)).columns))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lucidiff",
        description="Render rich, word-level diffs as ANSI or self-contained HTML.",
        epilog=(
            "examples:\n"
            "  lucidiff old.py new.py\n"
            "  git diff | lucidiff --side-by-side\n"
            "  lucidiff -p changes.patch -f html -o diff.html\n"
            "  lucidiff --demo\n"
            "  lucidiff --demo -f html -o demo.html\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    source = parser.add_argument_group("input")
    source.add_argument("old", nargs="?", help="original file")
    source.add_argument("new", nargs="?", help="changed file")
    source.add_argument("-p", "--patch", metavar="FILE", help="read a unified diff from FILE")
    source.add_argument(
        "--demo",
        "--sample",
        dest="demo",
        action="store_true",
        help="render a built-in sample diff (handy for previewing themes and views)",
    )
    source.add_argument(
        "-U",
        "--context",
        type=int,
        default=3,
        metavar="N",
        help="context lines when diffing two files (default: 3)",
    )

    output = parser.add_argument_group("output")
    output.add_argument(
        "-f",
        "--format",
        choices=("ansi", "html"),
        default="ansi",
        help="output format (default: ansi)",
    )
    output.add_argument(
        "-v",
        "--view",
        choices=("unified", "side-by-side"),
        default="unified",
        help="layout (default: unified)",
    )
    output.add_argument(
        "-s",
        "--side-by-side",
        dest="side_by_side",
        action="store_true",
        help="shorthand for --view side-by-side",
    )
    output.add_argument("-o", "--output", metavar="FILE", help="write to FILE instead of stdout")
    output.add_argument(
        "--open",
        dest="open_browser",
        action="store_true",
        help="open the written HTML file in a browser",
    )

    style = parser.add_argument_group("style")
    style.add_argument(
        "--theme",
        choices=("dark", "light", "auto"),
        default=None,
        help="colour theme (ANSI default: dark; HTML default: auto)",
    )
    style.add_argument("--width", type=int, default=None, metavar="N", help="ANSI output width")
    style.add_argument(
        "--tab-size", type=int, default=4, metavar="N", help="spaces per tab (default: 4)"
    )
    style.add_argument(
        "--no-wrap", action="store_true", help="truncate long lines instead of wrapping"
    )
    style.add_argument("--no-line-numbers", action="store_true", help="hide line-number gutters")
    style.add_argument(
        "--no-word-diff", action="store_true", help="disable intra-line highlighting"
    )
    style.add_argument("--no-summary", action="store_true", help="hide the summary header")
    style.add_argument(
        "--color",
        choices=("auto", "always", "never"),
        default="auto",
        help="ANSI colour usage (default: auto)",
    )
    style.add_argument("--title", default=None, metavar="TEXT", help="HTML page title")

    parser.add_argument(
        "--exit-code",
        action="store_true",
        help="return 1 for differences, 0 for none (input/argument errors remain 2)",
    )
    parser.add_argument("--version", action="version", version=f"lucidiff {__version__}")
    return parser


def _use_color(mode: str, stream_is_tty: bool) -> bool:
    if os.environ.get("NO_COLOR") is not None and mode != "always":
        return False
    if mode == "always":
        return True
    if mode == "never":
        return False
    return stream_is_tty


def _load_patch(args: argparse.Namespace, parser: argparse.ArgumentParser) -> Patch:
    if args.demo:
        return sample_patch()

    if args.patch:
        if args.patch == "-":
            text = sys.stdin.read()
        else:
            with open(args.patch, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        return parse_patch(text)

    if args.old and args.new:
        return diff_files(args.old, args.new, context=args.context)

    if args.old and not args.new:
        parser.error(  # NoReturn
            "two files are required to diff; pass --patch to read a unified diff instead"
        )

    if not sys.stdin.isatty():
        return parse_patch(sys.stdin.read())

    parser.error(  # NoReturn
        "no input: pass two files, --patch FILE, --demo, or pipe a unified diff on stdin"
    )


def _binary_files_differ(old_path: str | None, new_path: str | None) -> bool:
    """Compare binary bytes for exit status without changing their rendered marker.

    A missing side is an addition/deletion. Read in blocks without file-stat
    caching; input errors propagate to the CLI's existing error handler.
    """
    if old_path is None or new_path is None:
        return True
    with open(old_path, "rb") as old, open(new_path, "rb") as new:
        while True:
            old_block, new_block = old.read(65536), new.read(65536)
            if old_block != new_block:
                return True
            if not old_block:
                return False


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.side_by_side:
        args.view = "side-by-side"

    writing_to_file = args.output is not None
    theme = args.theme or ("auto" if args.format == "html" else "dark")
    if args.format == "ansi" and theme == "auto":
        theme = "dark"

    options = RenderOptions(
        view=args.view,
        theme=theme,
        width=args.width or _terminal_width(),
        tabsize=max(1, args.tab_size),
        wrap=not args.no_wrap,
        line_numbers=not args.no_line_numbers,
        word_level=not args.no_word_diff,
        color=_use_color(args.color, sys.stdout.isatty() and not writing_to_file),
        title=args.title or "lucidiff",
        summary=not args.no_summary,
    )

    try:
        patch = _load_patch(args, parser)
        # Match the existing rendering decision, including metadata-only changes.
        has_renderable_changes = any(
            f.hunks or f.is_binary or f.status is not Status.MODIFIED for f in patch.files
        )
        has_changes = has_renderable_changes
        if args.exit_code and not args.demo and not args.patch and args.old and args.new:
            for file in patch.files:
                if file.is_binary:
                    has_changes = _binary_files_differ(file.old_path, file.new_path)
    except OSError as exc:
        parser.exit(2, f"lucidiff: {exc}\n")  # NoReturn

    refine(patch, word_level=options.word_level)

    # A file with no hunks is still worth showing when the change is a rename,
    # a chmod or a binary swap; a plain modification with no hunks is nothing.
    if not has_renderable_changes:
        sys.stderr.write("lucidiff: no changes\n")
        return 0

    text = render_html(patch, options) if args.format == "html" else render_ansi(patch, options)

    if writing_to_file:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(text)
        sys.stderr.write(f"lucidiff: wrote {args.output}\n")
        if args.open_browser:
            import webbrowser

            webbrowser.open("file://" + os.path.abspath(args.output))
    else:
        try:
            sys.stdout.write(text)
        except BrokenPipeError:
            # Downstream closed the pipe (`lucidiff … | head`). Close stdout
            # here so the interpreter does not print "Exception ignored" at exit.
            with contextlib.suppress(OSError):
                sys.stdout.close()
    return int(args.exit_code and has_changes)


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
