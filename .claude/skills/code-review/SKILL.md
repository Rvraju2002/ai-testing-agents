---
name: code-review
description: Use when reviewing a diff, pull request or file in this repo (product code, tests, metrics, CI). A checklist covering correctness, test quality, LLM-evaluation honesty, security and repo conventions, with a severity scale and an output format of file:line findings.
---

# Code review

**Goal:** catch defects that would reach a user or mislead a reader, before merge. Review the
change, not the author; every finding has a concrete failure scenario.

## Process
1. Read the change's intent (PR description / commit message / linked REQ or BUG).
2. Get the diff: `git diff main...HEAD` (or the given range). For each touched area, open its
   entry in the **codebase-map** skill to see the surrounding contract before judging.
3. Run the narrowest proof: `make lint`, the relevant `uv run pytest tests/unit/test_x.py` or
   `npx playwright test tests/x.spec.ts`. Report real output.
4. Walk the checklist. Write findings; skip praise and restating the diff.

## Checklist
**Correctness**: edge cases (empty, max, unicode, None); error paths return the documented status;
no behaviour change without a test; async/await and resource cleanup (processes, files, HTTP clients).

**Tests**: a new behaviour has a test that would fail without the change; Playwright uses `ChatPage`
and `data-testid` only, web-first assertions, no `waitForTimeout`; tests are independent.

**LLM evaluation honesty**: heuristic scores stay labelled `[heuristic]` / `judge=heuristic`;
judge errors are errors, never default scores; metric direction is documented (hallucination is
lower-is-better); dataset `expected_verdict` changes are justified.

**Security**: no secrets, keys or personal paths in code, tests, fixtures, logs or screenshots;
config from env; user text rendered with `textContent`; no new files served from the frontend root.

**Repo conventions**: Python typed and ruff-clean; TS strict and erasable-only in the UI agent;
MLflow metric names unchanged (contract); code-map links still valid
(`uv run python scripts/check_codemap.py`); docs updated when behaviour changes.

## Severity
- **Critical**: breaks main, loses data, leaks a secret, or reports false results.
- **Important**: a user-visible bug or a missing test for new behaviour.
- **Minor**: readability, naming, small duplication.

## Output format
```
[Important] agents/orchestrator/steps.py:57: relative report_dir passed to a subprocess with a
different cwd → summary.json not found when run from repo root. Fix: resolve() before use.
```
End with a verdict: **Approve** / **Approve with minors** / **Request changes**.
