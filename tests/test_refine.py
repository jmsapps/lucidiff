from lucidiff import diff_texts, parse_patch, refine
from lucidiff.model import DiffLine, LineKind, Patch, SegKind
from lucidiff.refine import align_block, intraline


def changed(segments):
    return [seg.text for seg in segments if seg.kind is SegKind.CHANGE]


def test_intraline_isolates_the_changed_word():
    left, right = intraline("total = item.price * qty", "total = item.unit_price * qty")
    assert "".join(seg.text for seg in left) == "total = item.price * qty"
    assert "".join(seg.text for seg in right) == "total = item.unit_price * qty"
    assert changed(right) == ["unit_price"]
    assert changed(left) == ["price"]


def test_unrelated_lines_are_not_word_highlighted():
    patch = Patch(files=[diff_texts("aaa bbb ccc\n", "zzz yyy xxx\n", "f", "f")])
    refine(patch)
    for line in patch.files[0].hunks[0].lines:
        assert line.segments is None


def test_word_level_can_be_disabled():
    patch = Patch(files=[diff_texts("x = 1\n", "x = 2\n", "f", "f")])
    refine(patch, word_level=False)
    for line in patch.files[0].hunks[0].lines:
        assert line.segments is None


def test_alignment_pairs_similar_lines_across_uneven_blocks():
    file = diff_texts(
        "keep\nalpha one\nbeta two\n",
        "keep\ninserted line\nalpha ONE\nbeta two point five\n",
        "f",
        "f",
    )
    patch = Patch(files=[file])
    refine(patch)
    rows = patch.files[0].hunks[0].rows

    paired = [
        (row.left.text, row.right.text)
        for row in rows
        if row.left and row.right and row.left.kind is LineKind.DELETE
    ]
    assert ("alpha one", "alpha ONE") in paired
    assert ("beta two", "beta two point five") in paired

    orphans = [row.right.text for row in rows if row.left is None and row.right]
    assert orphans == ["inserted line"]


def test_align_block_handles_empty_sides():
    removed = DiffLine(LineKind.DELETE, "a", old_no=1)
    added = DiffLine(LineKind.INSERT, "b", new_no=1)

    assert align_block([removed], []) == [(0, None, 0.0)]
    assert align_block([], [added]) == [(None, 0, 0.0)]


def test_rows_cover_every_line_exactly_once():
    patch = parse_patch(
        "--- a/f\n+++ b/f\n@@ -1,5 +1,5 @@\n ctx\n-one\n-two\n+ONE\n+two too\n ctx2\n"
    )
    refine(patch)
    hunk = patch.files[0].hunks[0]

    seen = []
    for row in hunk.rows:
        if row.left is not None:
            seen.append(id(row.left))
        if row.right is not None and row.right is not row.left:
            seen.append(id(row.right))
    assert sorted(seen) == sorted(id(line) for line in hunk.lines)
