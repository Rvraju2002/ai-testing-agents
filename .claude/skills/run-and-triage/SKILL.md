---
name: run-and-triage
description: Use when running any test suite in this repo or interpreting its results. Says which command proves what, where each report lands, how to read pass/fail/flaky/error, and how to route each failure type to the right agent or skill.
---

# Run and triage

## Which command proves what
| Need | Command | Report |
|---|---|---|
| Everything (what CI runs) | `make test-all` | `reports/combined_report.md` + MLflow |
| UI only | `make test-ui` or `cd agents/ui-test-agent && npx playwright test tests/<file>.spec.ts` | `reports/ui/summary.json`, `reports/ui/html/` |
| LLM eval, free | `make test-llm` | `reports/llm/eval_report.md` |
| LLM eval, real judge (once; rate-limited) | `make test-llm-real` (needs `LLM_API_KEY`) | same, `judge=<model>` |
| Python unit + integration | `make test-unit` / `uv run pytest tests/unit/test_x.py -k name` | terminal |
| Lint + types + code-map links | `make lint` | terminal |
| History / trends | `make mlflow` → http://127.0.0.1:5000 | MLflow UI |

Always run the **narrowest** command first, then `make test-all` before declaring done. Quote real output.

## Reading results
- **Step status** (orchestrator): `passed` = all good · `failed` = tests/evals found problems ·
  `error` = infrastructure (app didn't start, no report, missing key). Fix `error` before reading `failed`.
- **UI summary**: `failures[].category` is one of missing-element / timeout / network / assertion,
  with a hint; `flaky_tests` passed only on retry, which is a defect, never "just rerun".
- **Eval report**: a case is OK when `verdict == expected_verdict`. `fail` on a hallucination-trap
  case is *success* (the defect was caught). `error` means the judge or chatbot call failed; it is
  excluded from means.

## Triage routing
| Signal | Next |
|---|---|
| UI assertion/missing-element failure | **bug-hunter** reproduces → **bug-report** skill, or **automation-engineer** if the test is wrong |
| Flaky test | **automation-engineer** (fix the wait/locator) |
| Eval verdict ≠ expected | **llm-eval-engineer** (metric, threshold or dataset) |
| `error` step | **test-runner** (environment), see the codebase-map orchestrator section |
| Metric trend regressed | **mlflow-analyst** |
