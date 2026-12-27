# CLAUDE.md

Guidance for Claude Code in this repository. Read [AGENTS.md](AGENTS.md) first: it holds the
architecture, commands, conventions and security rules shared by all coding agents. This file
adds what is specific to Claude Code.

## Specialist subagents (`.claude/agents/`)

Delegate by domain:

| Subagent | Use for |
|---|---|
| `ui-test-engineer` | Playwright specs, the `ChatPage` page object, flaky tests, UI failure triage |
| `llm-eval-engineer` | Golden dataset, DeepEval metrics, heuristic metrics, judge configuration |
| `mlflow-analyst` | Reading MLflow runs, comparing runs, explaining metric trends (read-only) |
| `test-orchestrator` | Running the full pipeline, diagnosing step failures, CI workflow changes |

## Project map

```
apps/demo-app/backend/app/   main.py (API) · kb.py (demo answers + planted failures) · llm.py (real mode)
apps/demo-app/frontend/      index.html · styles.css · src/app.ts (compiled to dist/ by `make build`)
agents/ui-test-agent/        playwright.config.ts · pages/ChatPage.ts · tests/*.spec.ts · scripts/summarize.ts
agents/llm_eval_agent/       dataset.py · heuristic_metrics.py · judge.py · runner.py · __main__.py
agents/orchestrator/         app_manager.py · steps.py · tracking.py · report.py · __main__.py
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
