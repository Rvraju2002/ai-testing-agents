# CLAUDE.md

Guidance for Claude Code in this repository. Read [AGENTS.md](AGENTS.md) first: it holds the
architecture, commands, conventions and security rules shared by all coding agents. This file
adds what is specific to Claude Code.

## Start here: the codebase map

For any bug, question or change, load the **`codebase-map`** skill first. Its symptom → `file:line`
table takes you straight to the code. Open those lines; search only if the map has no entry.
Every link is verified by `scripts/check_codemap.py` (part of `make lint`); after moving code run
`make codemap-fix`.

## QA lifecycle subagents (`.claude/agents/`)

| Stage | Subagent | Produces | Skills it uses |
|---|---|---|---|
| 1 | `requirements-analyst` | `docs/qa/requirements.md` (REQ-xxx, Given/When/Then) | requirements-analysis, codebase-map |
| 2 | `test-planner` | `docs/qa/test-plan.md` (risk-based strategy, exit criteria) | test-planning, codebase-map |
| 3 | `test-case-designer` | `docs/qa/test-cases.md` (TC-xxx + traceability matrix) | test-case-design, codebase-map |
| 4 | `automation-engineer` | Playwright specs, pytest tests, golden cases | codebase-map, test-case-design, run-and-triage |
| 5 | `test-runner` | run reports; owns orchestrator, Makefile, CI | run-and-triage, codebase-map |
| 6 | `bug-hunter` | `docs/qa/bug-reports/BUG-xxx.md` (reproduced, root-caused) | bug-report, codebase-map, run-and-triage |
| 7 | `code-reviewer` | file:line findings + verdict (merge gate) | code-review, codebase-map |
| — | `llm-eval-engineer` | DeepEval metrics, dataset, judge config | codebase-map, run-and-triage |
| — | `mlflow-analyst` | run comparisons, regressions (read-only) | run-and-triage |

Skills live in `.claude/skills/<name>/SKILL.md`: procedures and templates shared by agents and people.

## Project map

```
apps/demo-app/backend/app/   main.py (API) · kb.py (demo answers + planted failures) · llm.py (real mode)
apps/demo-app/frontend/      index.html · styles.css · src/app.ts (compiled to dist/ by `make build`)
agents/ui-test-agent/        playwright.config.ts · pages/ChatPage.ts · tests/*.spec.ts · scripts/summarize.ts
agents/llm_eval_agent/       dataset.py · heuristic_metrics.py · judge.py · runner.py · __main__.py
agents/orchestrator/         app_manager.py · steps.py · tracking.py · report.py · __main__.py
.claude/agents/ .claude/skills/   lifecycle agents and skills (codebase-map = file:line index)
docs/qa/                     requirements · test plan · test cases · bug reports (worked example)
scripts/check_codemap.py     verifies file:line links in skills and docs/qa
evaluations/datasets/        acme_golden.json (expected_verdict: pass|fail per case)
tests/unit, tests/integration
.github/workflows/           ci.yml (push/PR, demo mode) · llm-eval-real.yml (manual, needs secret)
```

## Working rules

1. **Verify, don't assume.** After a change, run the narrowest command that proves it
   (`uv run pytest tests/unit/test_x.py`, `cd agents/ui-test-agent && npx playwright test tests/x.spec.ts`),
   then `make test-all` for cross-cutting changes. Report the actual output.
2. **Test first** for new behaviour; watch the test fail before implementing.
3. **Planted failures are features.** `kb.py` deliberately hallucinates on "founder"/"founded"
   and returns HTTP 500 on "crash". The eval agent must flag the former (`expected_verdict: fail`);
   UI tests rely on the latter. Don't "fix" them.
4. **Golden dataset changes** must keep `make test-llm` green: every case's actual verdict must
   match `expected_verdict`.
5. **MLflow metric names are a contract** (README, dashboards): `total_tests`, `passed_tests`,
   `failed_tests`, `skipped_tests`, `execution_duration`, `answer_relevancy`, `faithfulness`,
   `hallucination_score`, `correctness_score`, `evaluation_duration`. Don't rename casually.
6. Never run `make test-llm-real` in loops: free judge models are rate-limited (≈ 50 req/day).
7. Never commit generated files or secrets; check `git status` before committing.

## Environment notes

- Python is pinned to 3.12 via uv (`uv sync`). Use `uv run …`, not a global Python.
- The UI agent's helper scripts run with Node ≥ 24 (native TypeScript type stripping).
- Set `MLFLOW_DISABLE_AGENT_HINT=1` to silence MLflow's agent hint banner (the Makefile does).
