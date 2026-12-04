"""Acceptance tests for docs/work/exit-code.md, derived before implementation."""

import io
import os
import subprocess
import sys
from pathlib import Path

import pytest

from lucidiff.cli import main

TEXT_PATCH = "--- a/f\n+++ b/f\n@@ -1 +1 @@\n-old\n+new\n"
METADATA_PATCHES = [
    "diff --git a/old b/new\nsimilarity index 100%\nrename from old\nrename to new\n",
    "diff --git a/f b/f\nold mode 100644\nnew mode 100755\n",
    "diff --git a/old b/new\nsimilarity index 100%\ncopy from old\ncopy to new\n",
    "diff --git a/f b/f\nnew file mode 100644\n",
    "diff --git a/f b/f\ndeleted file mode 100644\n",
]
BINARY_PATCHES = [
    "diff --git a/f b/f\nBinary files a/f and b/f differ\n",
    "diff --git a/f b/f\nGIT binary patch\nliteral 3\nabc\n",
]


@pytest.mark.parametrize("fmt", ["ansi", "html"])
@pytest.mark.parametrize("view", ["unified", "side-by-side"])
@pytest.mark.parametrize("changed", [False, True])
def test_text_exit_status_and_unchanged_output(tmp_path, capsys, fmt, view, changed):
    old, new = tmp_path / "old", tmp_path / "new"
    old.write_text("old\n")
    new.write_text("new\n" if changed else "old\n")
    args = [str(old), str(new), "-f", fmt, "--view", view, "--color", "never"]
    assert main(args) == 0
    original = capsys.readouterr()
    assert main([*args, "--exit-code"]) == int(changed)
    assert capsys.readouterr() == original


@pytest.mark.parametrize("fmt", ["ansi", "html"])
@pytest.mark.parametrize("patch_text", [TEXT_PATCH, *METADATA_PATCHES, *BINARY_PATCHES])
def test_patch_changes_preserve_output(tmp_path, capsys, fmt, patch_text):
    patch = tmp_path / "input.patch"
    patch.write_text(patch_text)
    args = ["-p", str(patch), "-f", fmt, "--color", "never"]
    assert main(args) == 0
    original = capsys.readouterr()
    assert original.out
    assert main([*args, "--exit-code"]) == 1
    assert capsys.readouterr() == original


@pytest.mark.parametrize("fmt", ["ansi", "html"])
@pytest.mark.parametrize("explicit", [False, True])
@pytest.mark.parametrize(
    ("patch_text", "expected"),
    [
        ("", 0),
        ("--- a/f\n+++ b/f\n", 0),
        (TEXT_PATCH, 1),
        (METADATA_PATCHES[0], 1),
        (BINARY_PATCHES[0], 1),
    ],
)
def test_stdin_changes(monkeypatch, capsys, fmt, explicit, patch_text, expected):
    args = ["-f", fmt, "--color", "never", *(["-p", "-"] if explicit else [])]
    monkeypatch.setattr(sys, "stdin", io.StringIO(patch_text))
    assert main(args) == 0
    original = capsys.readouterr()
    monkeypatch.setattr(sys, "stdin", io.StringIO(patch_text))
    assert main([*args, "--exit-code"]) == expected
    assert capsys.readouterr() == original


@pytest.mark.parametrize("fmt", ["ansi", "html"])
@pytest.mark.parametrize("changed", [False, True])
def test_binary_files_compare_bytes_without_changing_output(tmp_path, capsys, fmt, changed):
    old, new = tmp_path / "old.bin", tmp_path / "new.bin"
    # Differ beyond a normal read block to catch prefix-only comparisons.
    content = b"\x00" + b"a" * 70000
    old.write_bytes(content)
    new.write_bytes(content + (b"b" if changed else b""))
    args = [str(old), str(new), "-f", fmt, "--color", "never"]
    assert main(args) == 0
    original = capsys.readouterr()
    assert "binary" in original.out
    assert main([*args, "--exit-code"]) == int(changed)
    assert capsys.readouterr() == original


@pytest.mark.parametrize("fmt", ["ansi", "html"])
def test_demo_and_output_file(tmp_path, capsys, fmt):
    output = tmp_path / "output"
    args = ["--demo", "-f", fmt, "-o", str(output), "--color", "never"]
    assert main(args) == 0
    original_bytes = output.read_bytes()
    original_streams = capsys.readouterr()
    assert main([*args, "--exit-code"]) == 1
    assert output.read_bytes() == original_bytes
    assert capsys.readouterr() == original_streams


@pytest.mark.parametrize("binary", [False, True])
@pytest.mark.parametrize("missing_old", [False, True])
def test_one_missing_path_is_a_change(tmp_path, binary, missing_old):
    present, absent = tmp_path / "present", tmp_path / "absent"
    present.write_bytes(b"\x00abc" if binary else b"text\n")
    paths = [str(absent), str(present)] if missing_old else [str(present), str(absent)]
    assert main([*paths, "--exit-code"]) == 1


@pytest.mark.parametrize("flag", [[], ["--exit-code"]])
@pytest.mark.parametrize("case", ["unknown", "one-file", "patch", "both-missing", "directory"])
def test_errors_remain_distinct(tmp_path, capsys, flag, case):
    present = tmp_path / "present"
    present.write_text("text\n")
    missing = str(tmp_path / "missing")
    args = {
        "unknown": ["--not-an-option"],
        "one-file": [str(present)],
        "patch": ["-p", missing],
        "both-missing": [missing, missing + "2"],
        "directory": [str(tmp_path), str(present)],
    }[case]
    with pytest.raises(SystemExit) as exc:
        main([*args, *flag])
    assert exc.value.code == 2
    captured = capsys.readouterr()
    assert not captured.out
    assert "lucidiff:" in captured.err


@pytest.mark.parametrize("fmt", ["ansi", "html"])
def test_output_failure_is_not_a_differences_result(tmp_path, fmt):
    with pytest.raises(OSError):
        main(["--demo", "--exit-code", "-f", fmt, "-o", str(tmp_path)])


@pytest.mark.parametrize("fmt", ["ansi", "html"])
@pytest.mark.parametrize(("patch_text", "expected"), [("", 0), (TEXT_PATCH, 1)])
def test_module_process_exit_code(fmt, patch_text, expected):
    env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"))
    result = subprocess.run(
        [sys.executable, "-m", "lucidiff", "--exit-code", "-f", fmt],
        input=patch_text,
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )
    assert result.returncode == expected


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("other", [b"\x00abd", b"text"])
def test_binary_and_mixed_inputs_are_different(tmp_path, reverse, other):
    old, new = tmp_path / "old", tmp_path / "new"
    old.write_bytes(b"\x00abc")
    new.write_bytes(other)
    paths = [str(old), str(new)]
    if reverse:
        paths.reverse()
    assert main([*paths, "--exit-code"]) == 1


def test_module_input_error_is_status_two(tmp_path):
    env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"))
    result = subprocess.run(
        [sys.executable, "-m", "lucidiff", "--exit-code", "-p", str(tmp_path / "missing")],
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )
    assert result.returncode == 2
    assert not result.stdout
    assert "lucidiff:" in result.stderr
