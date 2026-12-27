# QA lifecycle: worked example

These documents were produced on 2026-12-27 by running the repo's own QA-lifecycle agents
(`.claude/agents/`) against the Acme Cloud demo chatbot. Each agent followed its skill in
`.claude/skills/`. The output is AI-generated and was reviewed afterwards: the most important finding (BUG-001)
was reproduced again by hand, and every `file:line` link is checked in CI by `scripts/check_codemap.py`.

| Stage | Agent | Document | Result |
|---|---|---|---|
| 1 | `requirements-analyst` | [requirements.md](requirements.md) | 54 requirements in 8 areas, 15 open questions |
| 2 | `test-planner` | [test-plan.md](test-plan.md) | 6 High-risk areas, 9 measurable exit criteria |
| 3 | `test-case-designer` | [test-cases.md](test-cases.md) | 108 test cases, traceability matrix: 9 Covered · 24 Partial · 21 GAP |
| 4 | `automation-engineer` | [`tests/unit/test_known_bugs.py`](../../tests/unit/test_known_bugs.py), [`chat.spec.ts`](../../agents/ui-test-agent/tests/chat.spec.ts) | regression tests for BUG-001 / BUG-004, marked expected-to-fail |
| 6 | `bug-hunter` | [bug-reports/](bug-reports/README.md) | 8 reproduced bugs (4 Medium, 4 Low), root-caused to file:line |

## What this shows honestly
- **The plan's exit criteria are not met.** 21 requirements have no automated test (see the GAP list
  at the end of `test-cases.md`). That is the intended outcome of the exercise: the lifecycle shows
  *where* the existing 24 UI tests and 11 golden cases fall short.
- **The open questions found real bugs.** Q-01 in the requirements (UI sends the full history, API
  caps it at 50 items) became BUG-001: message 27 of any conversation fails with HTTP 422.
- **Open bugs are pinned by tests.** `xfail(strict=True)` / `test.fail()` keep CI green while the
  bug is open and turn it red the moment someone fixes it, so the marker cannot be forgotten.
- The planted defects (founder hallucination, `crash` → 500) are test fixtures, not bugs.

## Re-running a stage
Ask Claude Code, for example: *"Use the bug-hunter agent to explore the chat history limits."*
The agent loads its skills, opens the code through the `codebase-map` skill and writes to this folder.
