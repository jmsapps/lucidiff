# Test the SDLC extension with lucidiff

Use this existing project to evaluate Tactable's dev-practices plugin through onboarding and one bounded feature. Judge the working result and the amount of process it takes to get there.

## 1. Prepare an isolated trial

From the lucidiff root, inspect the working tree and create a trial branch. The checkout may be on a detached HEAD; creating a branch gives the trial a named home.

```bash
git status --short --branch
git switch -c trial/dev-practices
```

Keep unrelated work out of the trial. Do not push, open tracker items, or publish a PR unless you explicitly choose to test those integrations.

## 2. Install and start a fresh session

If the marketplace is not registered:

```bash
codex plugin marketplace add tactable/ai-sdlc-extensions
```

For a private-repository authentication failure, if GitHub CLI is already signed in with an account that has repository access:

```bash
gh auth setup-git
```

Retry registration, start Codex, open `/plugins`, select Tactable AI SDLC Extensions, and install dev-practices. Start a fresh session in lucidiff after installation. Ask Codex to confirm the plugin's skills are available before proceeding.

Your personal skills can still be available globally. For this trial, explicitly select dev-practices and avoid invoking execute, exec-iter, harden, or confidence. Higher-priority instructions still apply, so this is not a completely isolated comparison of the two workflows.

## 3. Establish a baseline

Ask Codex:

> Inspect the project's existing test and lint setup. Run its existing checks before making changes and report the baseline. Do not install dependencies without first checking the existing environment.

The project declares pytest and Ruff as development dependencies. With a prepared local virtual environment, the checks are:

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check .
```

Record existing failures separately from failures introduced during the trial.

## 4. Try onboarding

Paste this into the fresh session:

> Use the dev-practices plugin to assess and onboard this existing project with the smallest useful setup. Preserve the existing Python packaging, pytest, and Ruff conventions. For this trial, use local records and local Git only; do not write to external systems. Show me the proposed files, decisions, and process before changing anything. Explain any framework or service you think is necessary and why. Use dev-practices as the workflow rather than my personal execution skills.

Review whether it discovers the project's actual structure, asks questions that affect the work, and keeps the setup proportional to a small CLI tool. Approve only the setup you want to test.

## 5. Deliver one feature

After onboarding, give Codex this task:

> Use dev-practices to specify, plan, implement, verify, and review an optional --exit-code CLI flag. With the flag, return 1 when the input contains differences and 0 when it contains none. Preserve existing exit behavior when the flag is absent. Invalid arguments and unreadable inputs must remain errors and must not be mistaken for differences. Cover both ANSI and HTML output, and differences that contain only metadata, such as a rename or a mode change. Preserve output content. Resolve the meaning of differences for binary inputs, demo input, and stdin explicitly before implementation. Keep the work local; do not create external issues, push branches, or open a PR.

This feature exercises specification, compatibility, edge cases, tests, implementation, and review without requiring a new service or dependency. The missing flag is a proposed feature, not a confirmed defect.

## 6. Evaluate the result

Check these outcomes:

- The agreed behavior is written down clearly, including edge cases.
- Tests exercise CLI exit statuses, errors, and unchanged default behavior.
- The agent reports whether acceptance tests are written independently, and discloses any fallback.
- The existing suite and Ruff checks pass, or remaining failures are explained with evidence.
- The final diff contains only the agreed setup, feature, tests, and necessary documentation.
- The agent reviews its work against the requirements and reports limitations honestly.

Also record elapsed time, interruptions requiring your input, unnecessary files or ceremony, and useful issues caught before implementation. Keep a short record of what helped and what got in the way.

## 7. Optional comparison with your skills

Use a separate worktree from the same starting commit and a fresh Codex session with the same model. Give your personal workflow the same feature requirements and the same restrictions on external writes. Avoid sharing the first trial's implementation or findings until both finish.

Compare correctness, regressions, useful questions, review findings, your intervention time, and the maintenance burden of generated process files. A confidence percentage alone is not the result; observe whether the gating produces better decisions and completed work.

Keep or discard the trial branch after reviewing its diff. Do not merge the onboarding or feature automatically.
