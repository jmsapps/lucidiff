from lucidiff import parse_patch
from lucidiff.model import LineKind, Status

GIT_PATCH = """diff --git a/src/app.py b/src/app.py
index 85c3040..418a74a 100644
--- a/src/app.py
+++ b/src/app.py
@@ -1,4 +1,5 @@ def main():
 import os
-import sys
+import sys as system

 VALUE = 1
+EXTRA = 2
"""


def test_parses_paths_and_status():
    patch = parse_patch(GIT_PATCH)
    assert len(patch.files) == 1
    file = patch.files[0]
    assert file.old_path == "src/app.py"
    assert file.new_path == "src/app.py"
    assert file.status is Status.MODIFIED
    assert file.stats == (2, 1)


def test_parses_hunk_header_and_line_numbers():
    hunk = parse_patch(GIT_PATCH).files[0].hunks[0]
    assert (hunk.old_start, hunk.old_count) == (1, 4)
    assert (hunk.new_start, hunk.new_count) == (1, 5)
    assert hunk.heading == "def main():"

    kinds = [line.kind for line in hunk.lines]
    assert kinds == [
        LineKind.CONTEXT,
        LineKind.DELETE,
        LineKind.INSERT,
        LineKind.CONTEXT,
        LineKind.CONTEXT,
        LineKind.INSERT,
    ]
    assert hunk.lines[0].old_no == 1 and hunk.lines[0].new_no == 1
    assert hunk.lines[1].old_no == 2 and hunk.lines[1].new_no is None
    assert hunk.lines[2].old_no is None and hunk.lines[2].new_no == 2
    assert hunk.lines[-1].new_no == 5


def test_new_and_deleted_files():
    patch = parse_patch(
        "diff --git a/new.txt b/new.txt\n"
        "new file mode 100644\n"
        "--- /dev/null\n"
        "+++ b/new.txt\n"
        "@@ -0,0 +1 @@\n"
        "+hello\n"
        "diff --git a/old.txt b/old.txt\n"
        "deleted file mode 100644\n"
        "--- a/old.txt\n"
        "+++ /dev/null\n"
        "@@ -1 +0,0 @@\n"
        "-bye\n"
    )
    assert [f.status for f in patch.files] == [Status.ADDED, Status.DELETED]
    assert patch.files[0].new_path == "new.txt"
    assert patch.files[1].old_path == "old.txt"


def test_rename_without_content_change():
    patch = parse_patch(
        "diff --git a/a.txt b/b.txt\nsimilarity index 100%\nrename from a.txt\nrename to b.txt\n"
    )
    file = patch.files[0]
    assert file.status is Status.RENAMED
    assert file.similarity == 100
    assert file.display_path == "a.txt → b.txt"
    assert file.hunks == []


def test_mode_change_with_content_is_still_a_modification():
    patch = parse_patch(
        "diff --git a/s.sh b/s.sh\n"
        "old mode 100644\n"
        "new mode 100755\n"
        "--- a/s.sh\n"
        "+++ b/s.sh\n"
        "@@ -1 +1 @@\n"
        "-echo hi\n"
        "+echo bye\n"
    )
    file = patch.files[0]
    assert file.status is Status.MODIFIED
    assert file.status_label == "modified, mode 100644 → 100755"


def test_bare_mode_change_keeps_mode_status():
    patch = parse_patch("diff --git a/s.sh b/s.sh\nold mode 100644\nnew mode 100755\n")
    assert patch.files[0].status is Status.MODE


def test_binary_file():
    patch = parse_patch(
        "diff --git a/logo.png b/logo.png\n"
        "index 170e26c..7c20a6d 100644\n"
        "Binary files a/logo.png and b/logo.png differ\n"
    )
    file = patch.files[0]
    assert file.is_binary
    assert file.status is Status.BINARY
    assert file.new_path == "logo.png"


def test_git_binary_patch_payload_is_skipped():
    patch = parse_patch(
        "diff --git a/a.bin b/a.bin\n"
        "GIT binary patch\n"
        "literal 8\n"
        "zcmZQ$U|<4rVBigo\n"
        "\n"
        "diff --git a/b.txt b/b.txt\n"
        "--- a/b.txt\n"
        "+++ b/b.txt\n"
        "@@ -1 +1 @@\n"
        "-x\n"
        "+y\n"
    )
    assert len(patch.files) == 2
    assert patch.files[0].is_binary
    assert patch.files[1].stats == (1, 1)


def test_plain_diff_u_with_timestamps():
    patch = parse_patch(
        "--- a.txt\t2024-01-01 10:00:00.000000000 +0000\n"
        "+++ b.txt\t2024-01-02 10:00:00.000000000 +0000\n"
        "@@ -1 +1 @@\n"
        "-one\n"
        "+two\n"
    )
    file = patch.files[0]
    assert file.old_path == "a.txt"
    assert file.new_path == "b.txt"


def test_no_newline_marker():
    patch = parse_patch("--- a/x\n+++ b/x\n@@ -1 +1 @@\n-one\n+two\n\\ No newline at end of file\n")
    assert patch.files[0].hunks[0].lines[-1].no_newline


def test_empty_input():
    assert parse_patch("").files == []
