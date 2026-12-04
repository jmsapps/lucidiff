# Optional CLI exit status

Status: verified and ready for user review; not yet accepted.
User accepted both recommended semantic options on 2026-12-04.
AI-authored local work record. Existing branch: `trial/dev-practices`.

## Purpose and scope

Add an optional `--exit-code` flag for scripts consuming lucidiff. This is a new
feature, not a defect. Keep setuptools packaging, Python 3.9 compatibility, the
standard-library runtime, existing renderers, pytest, and Ruff conventions.
No external issues, pushes, PRs, service setup, or automatic merge.

## Expected and unchanged behavior

- Without the flag, preserve existing exit behavior and output.
- With the flag, successful comparison returns 1 for differences and 0 for none.
- Text changes and metadata-only changes count, including renames, copies, mode
  changes, and added/deleted empty files. Header-only plain modifications do not.
- ANSI and HTML, unified and side-by-side, stdout and output files retain their
  content and diagnostics. Compute the result without suppressing rendering.
- Invalid arguments and unreadable inputs remain errors with status 2; never
  translate an error into a differences result. Preserve the existing convention
  that a single missing comparison path represents an addition or deletion.
- Keep permissive patch parsing: the flag does not introduce patch validation or
  byte-exact text comparison. Text differences follow the existing diff model.

## Accepted decisions

- Binary: compare actual bytes for two binary file inputs, so
  identical bytes return 0 and differing bytes return 1, while preserving the
  existing binary marker output. Binary-difference records supplied in patches
  count as differences.
- Demo: the sample contains differences, so return 1 with the flag.
- Stdin: implicit piped stdin and explicit `--patch -` both use
  parsed changes; empty/no-change input returns 0, and text, metadata, or binary
  changes return 1.

## Acceptance criteria and examples

### Text and default behavior

Different text files return 1 with the flag and 0 without it. Identical text
files return 0 either way. Check both output formats and views; compare output
with and without the flag directly.

### Metadata

Rename-only, mode-only, copy-only, and empty added/deleted file patches return 1
with the flag even without content hunks. Plain headers with no change return 0.

### Input sources

Patch files, explicit stdin, implicit stdin, and demo follow the resolved
semantics above. Cover binary patches and two binary files, including identical
binary bytes if that recommendation is accepted.

### Errors and process status

Unknown options, missing second positional argument, missing patch file,
unreadable existing input, and both comparison paths missing remain errors.
Exercise the `python -m lucidiff` entry point to verify real process status.
Output failures must not be reported as a successful differences result.

## Verification approach

Write acceptance tests from the agreed criteria before implementation and record
the expected failure. Then choose the implementation plan, implement, update
README usage, and run the complete pytest suite plus Ruff lint and format checks.
Use the approved single-agent fallback: acceptance tests are authored by the
implementer from the spec, not independently. No claim of independent review.
The user reviews the specification and accepts the final local diff.

## Evidence

Before implementation on 2026-12-04, at base commit `30c756c` with the approved
onboarding files in the working tree:

- `.venv/bin/python -m pytest -q`: exit 0; 52 passed in 0.17s.
- `.venv/bin/ruff check .`: exit 0; all checks passed.
- `.venv/bin/ruff format --check .`: exit 0; 21 files already formatted.

## Plan and review

After the user settled the semantics, acceptance tests were written before the
implementation plan. The red run of
`.venv/bin/python -m pytest -q tests/test_exit_code.py --tb=no` exited 1:
60 failed, 10 passed. Failures are due to the unrecognized `--exit-code` option;
existing error-status checks already pass. Acceptance assertions remain fixed.

Plan: add the parser flag, reuse the existing renderability predicate for text
and metadata status, and override only binary file-comparison status with a
bounded-memory byte comparison. Do not alter the generated patch or renderers.
Catch byte-comparison input errors using the existing status-2 path. Return the
differences status only after output completes. Update README and run all checks.

Spec/plan review: defaults, formats, metadata and source precedence remain intact;
no new dependency or public library API is needed. The byte comparison costs an
extra read only for binary files with the flag. Existing permissive parsing and
text normalization remain outside scope. A concurrent mutation during input reads
is not given snapshot semantics. This is a same-context review, not independent.

Early finding: the existing binary loader emits a binary record even when both
files contain identical bytes; deriving status only from that record would not
implement byte equality. Release commitments remain unknown; preserve defaults.

## Final evidence and review

On 2026-12-04, at base commit `30c756c` plus the uncommitted local changes:

- `.venv/bin/python -m pytest -q`: exit 0; 127 passed in 1.12s
  (52 original cases and 75 new parameterized cases).
- `.venv/bin/ruff check .`: exit 0; all checks passed.
- `.venv/bin/ruff format --check .`: exit 0; 23 files already formatted.
- `git diff --check`: exit 0.
- Plugin `doctor.py record`: exit 0; record valid. Its unimplemented service,
  permissions, telemetry, and provider checks are not claimed as passing.

The original 70 acceptance cases failed/passed as recorded above before code
changes, then all passed. Five additional review cases cover equal-length binary
differences, binary/text input in either order, and a real process input error.
No acceptance assertion was weakened or removed; Ruff only reformatted tests.

Focused same-context review findings:

- Conformance: flag absent still returns 0 for successful diffs; the renderability
  predicate and renderer calls are preserved. Binary equality affects status only.
  Source precedence (demo, patch, files, implicit stdin) is unchanged.
- Tests: both formats and text views, metadata without hunks, binary patch forms,
  binary equality beyond one block, explicit/implicit stdin, demo file output,
  errors, and the module process entry point are covered. Output comparisons use
  the exact same inputs with and without the flag.
- Correctness/design: the byte helper uses bounded blocks without metadata
  caching; input read errors follow status 2. A missing side remains a change.
  No new runtime dependency, renderer change, or library API was introduced.
- Documentation/scope: README states the flag's semantics and binary-output
  exception. Only CLI, README, acceptance tests, and this work record belong to
  the feature. Approved onboarding files and unrelated TESTING-SDLC.md remain
  separate and untouched by this feature.

No blocking findings. Limitations: tests and review were authored by the same
agent, not independently. Only the installed Python 3.13 environment was executed;
Python 3.9 compatibility follows existing syntax/tool configuration, not a 3.9 run.
Existing output-write errors still propagate as exceptions (a subprocess can
therefore exit 1 with a traceback); this flag does not redesign output errors or
the existing handling of broken pipes. Input and argument errors remain status 2.
No snapshot guarantee is added for files modified concurrently while reading.

No dependencies installed, commits created, external issues opened, pushes made,
or PRs opened. User acceptance of the local diff remains outstanding.
