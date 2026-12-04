# lucidiff

Word-level diffs rendered as coloured ANSI for the terminal, or as a single
self-contained HTML file. Pure standard library — `difflib` plus a renderer.

```
 src/orders/pricing.py                                          modified  +21 −12
 @@ -1,25 +1,34 @@
  3     -from decimal import Decimal
      3 +from decimal import ROUND_HALF_UP, Decimal
  5     -TAX_RATE = Decimal("0.07")
      5 +DEFAULT_TAX_RATE = Decimal("0.0825")
```

Highlighted above in real output: only `ROUND_HALF_UP, `, `DEFAULT_`, and `0825`
carry the word-level background — not the whole line.

## What it does

- **Word-level highlighting.** Changed lines are paired up and diffed again at
  token granularity, so you see the word that moved rather than a wall of red
  and green.
- **Smart pairing.** Deletions and insertions inside a change block are aligned
  by similarity, so side-by-side rows line up even when the block sizes differ.
- **Two views.** Unified or side-by-side, in both output formats.
- **Two formats.** ANSI (truecolor, degrading to 256 colours, degrading to plain
  text) and HTML (one file, no CDN, no external fonts, light/dark aware).
- **Real inputs.** Two files on disk, a `.patch`/`.diff` file, or a unified diff
  piped on stdin — including git's extended headers (renames, copies, mode
  changes, new/deleted files, binary markers).
- **Correct widths.** East-Asian wide characters, combining marks and tabs are
  measured properly, so columns stay aligned and nothing overflows.

## Install

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e .
```

That puts `lucidiff` on the venv's path, and `python -m lucidiff` works from
any directory. There are no runtime dependencies; `pyproject.toml` declares only
a `dev` extra (`pytest`, `ruff`).

## Usage

```bash
# See what it looks like — no input needed
.venv/bin/lucidiff --demo
.venv/bin/lucidiff --demo --side-by-side --theme light
.venv/bin/lucidiff --demo -f html -o demo.html

# Two files
.venv/bin/lucidiff old.py new.py

# A patch file, or anything that emits a unified diff
.venv/bin/lucidiff -p changes.patch
git diff | .venv/bin/lucidiff --side-by-side
git show HEAD | .venv/bin/lucidiff -f html -o review.html
```

### Options

| Flag | Meaning |
| --- | --- |
| `--demo`, `--sample` | Render a built-in sample diff |
| `-f`, `--format` | `ansi` (default) or `html` |
| `-v`, `--view` | `unified` (default) or `side-by-side` |
| `-s`, `--side-by-side` | Shorthand for `--view side-by-side` |
| `-p`, `--patch FILE` | Read a unified diff from `FILE` (`-` for stdin) |
| `-o`, `--output FILE` | Write to `FILE` instead of stdout |
| `--open` | Open the written HTML file in a browser |
| `-U`, `--context N` | Context lines when diffing two files (default 3) |
| `--theme` | `dark`, `light`, or `auto` (HTML default; adds a toggle) |
| `--width N` | ANSI output width (defaults to the terminal) |
| `--tab-size N` | Spaces per tab (default 4) |
| `--no-wrap` | Truncate long lines instead of wrapping them |
| `--no-line-numbers` | Hide the line-number gutters |
| `--no-word-diff` | Disable intra-line highlighting |
| `--no-summary` | Hide the summary header |
| `--color` | `auto` (default), `always`, `never` — `NO_COLOR` is honoured |
| `--exit-code` | Return `1` for differences, `0` for none; input/argument errors remain `2` |

Without `--exit-code`, successful commands return `0` whether differences exist
or not. With it, text changes and metadata-only changes (including renames,
copies, mode changes, and empty added/deleted files) return `1`. Output is
unchanged in ANSI and HTML, including when written to a file.

Two binary files are compared by bytes for the exit status: identical bytes
return `0`, differing bytes return `1`. The existing binary marker is still
rendered in either case. Binary-difference records in a patch count as changes.
The demo contains changes and returns `1`. Piped stdin and `--patch -` follow the
same rules as patch files; empty input or a patch with no recognized changes
returns `0`. Existing permissive patch parsing and text comparison rules apply.
Unreadable inputs and invalid arguments remain errors, distinct from differences.

Colour is off automatically whenever the destination is not a terminal — both
`lucidiff a b > out.txt` and `lucidiff a b -o out.txt` give you clean text.
To keep the escape codes in a file, ask for them explicitly:

```bash
lucidiff --demo --color always -o output.ansi
cat output.ansi
```

## Library use

```python
from lucidiff import RenderOptions, diff_files, refine, render_ansi, render_html

patch = refine(diff_files("old.py", "new.py"))
print(render_ansi(patch, RenderOptions(view="side-by-side", width=140)))
open("diff.html", "w").write(render_html(patch, RenderOptions(theme="auto")))
```

`parse_patch(text)` builds the same `Patch` object from unified-diff text.
`refine()` is what fills in the word-level segments and the side-by-side row
alignment; skip it and you get a plain line diff.

## Layout

| Module | Role |
| --- | --- |
| `model.py` | `Patch` → `FilePatch` → `Hunk` → `DiffLine` / `Row` / `Segment` |
| `parse.py` | Unified diff + git extended headers → `Patch` |
| `generate.py` | Two texts or two files → `Patch` |
| `refine.py` | Line pairing (similarity DP) and word-level segmentation |
| `text.py` | Display width, tab expansion, wrapping, truncation |
| `theme.py` | The light and dark palettes, shared by both renderers |
| `render_ansi.py` | Terminal output |
| `render_html.py` | Self-contained HTML page |
| `sample.py` | The `--demo` fixture, built through `generate.py` |

## Tests and linting

```bash
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m pytest
.venv/bin/ruff check .
.venv/bin/ruff format --check .
```

Ruff config lives in `pyproject.toml` (`E`, `W`, `F`, `I`, `UP`, `B`, `C4`,
`SIM`, `PIE`, `RUF`; 100-column lines). The one confusable allowed globally is
U+2212 MINUS SIGN, used in the stat bars to balance the `+` counter — removed
lines still use a plain ASCII `-`.

`[tool.pyright]` pins the same settings Pylance uses in the editor (standard
mode, `.venv` as the interpreter, Python 3.9 as the floor). The tree is clean
under it; `pip install pyright` if you want to check that from the CLI too.
