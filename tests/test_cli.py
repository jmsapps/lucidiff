import re

import pytest

from lucidiff.cli import main

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")

OLD = "alpha\nbeta\ngamma\n"
NEW = "alpha\nBETA changed\ngamma\ndelta\n"


@pytest.fixture
def files(tmp_path):
    old = tmp_path / "old.txt"
    new = tmp_path / "new.txt"
    old.write_text(OLD)
    new.write_text(NEW)
    return str(old), str(new)


def test_diffs_two_files(files, capsys):
    assert main([files[0], files[1], "--color", "never", "--width", "100"]) == 0
    out = capsys.readouterr().out
    assert "-beta" in out
    assert "+BETA changed" in out
    assert "+delta" in out


def test_demo_renders_without_input(capsys):
    assert main(["--demo", "--color", "never", "--width", "100"]) == 0
    out = capsys.readouterr().out
    assert "6 files changed" in out
    assert "src/orders/pricing.py" in out


def test_demo_html_to_file(tmp_path, capsys):
    target = tmp_path / "demo.html"
    assert main(["--demo", "-f", "html", "-o", str(target)]) == 0
    html = target.read_text()
    assert html.startswith("<!doctype html>")
    assert "src/orders/pricing.py" in html
    assert str(target) in capsys.readouterr().err


def test_ansi_to_a_file_is_plain_text_unless_colour_is_forced(tmp_path):
    plain = tmp_path / "plain.ansi"
    coloured = tmp_path / "coloured.ansi"

    # -o is treated as "not a terminal", so auto mode drops the escapes.
    assert main(["--demo", "-o", str(plain), "--width", "100"]) == 0
    assert "\x1b[" not in plain.read_text()

    assert main(["--demo", "--color", "always", "-o", str(coloured), "--width", "100"]) == 0
    assert "\x1b[" in coloured.read_text()


def test_side_by_side_shorthand(files, capsys):
    assert main([files[0], files[1], "-s", "--color", "never", "--width", "120"]) == 0
    out = capsys.readouterr().out
    assert "│" in out


def test_reads_a_patch_file(tmp_path, capsys):
    patch = tmp_path / "x.patch"
    patch.write_text("--- a/f\n+++ b/f\n@@ -1 +1 @@\n-x\n+y\n")
    assert main(["-p", str(patch), "--color", "never"]) == 0
    out = capsys.readouterr().out
    assert "-x" in out and "+y" in out


def test_reads_a_patch_from_stdin(monkeypatch, capsys):
    import io
    import sys

    stdin = io.StringIO("--- a/f\n+++ b/f\n@@ -1 +1 @@\n-x\n+y\n")
    stdin.isatty = lambda: False
    monkeypatch.setattr(sys, "stdin", stdin)
    assert main(["--color", "never"]) == 0
    assert "+y" in capsys.readouterr().out


def test_no_color_env_is_respected(files, monkeypatch, capsys):
    monkeypatch.setenv("NO_COLOR", "1")
    assert main([files[0], files[1], "--color", "auto"]) == 0
    assert "\x1b[" not in capsys.readouterr().out


def test_color_always_emits_escapes(files, capsys):
    assert main([files[0], files[1], "--color", "always"]) == 0
    assert "\x1b[" in capsys.readouterr().out


def test_missing_second_file_is_an_error(files, capsys):
    with pytest.raises(SystemExit) as exc:
        main([files[0], "--color", "never"])
    assert exc.value.code == 2
    assert "two files are required" in capsys.readouterr().err


def test_unreadable_patch_exits_cleanly(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["-p", "/definitely/not/here.patch"])
    assert exc.value.code == 2
    assert "lucidiff:" in capsys.readouterr().err


def test_identical_files_report_no_changes(tmp_path, capsys):
    a = tmp_path / "a.txt"
    b = tmp_path / "b.txt"
    a.write_text(OLD)
    b.write_text(OLD)
    assert main([str(a), str(b), "--color", "never"]) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "no changes" in captured.err


def test_binary_input_is_reported_not_dumped(tmp_path, capsys):
    a = tmp_path / "a.bin"
    b = tmp_path / "b.bin"
    a.write_bytes(b"\x00\x01\x02")
    b.write_bytes(b"\x00\x01\x03")
    assert main([str(a), str(b), "--color", "never"]) == 0
    out = capsys.readouterr().out
    assert "binary" in out
    assert "\x00" not in out


def test_context_option_changes_hunk_size(tmp_path, capsys):
    a = tmp_path / "a.txt"
    b = tmp_path / "b.txt"
    a.write_text("".join(f"line {i}\n" for i in range(20)))
    b.write_text("".join("line {}\n".format(i if i != 10 else "TEN") for i in range(20)))

    main([str(a), str(b), "--color", "never", "-U", "1"])
    narrow = ANSI_RE.sub("", capsys.readouterr().out)
    main([str(a), str(b), "--color", "never", "-U", "5"])
    wide = ANSI_RE.sub("", capsys.readouterr().out)

    assert len(wide.splitlines()) > len(narrow.splitlines())
