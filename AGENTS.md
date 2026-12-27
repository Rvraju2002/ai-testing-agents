# AGENTS.md

Instructions for any AI coding agent (Claude Code, Codex, Copilot, Cursor, Gemini, …) working in
this repository. Humans: see [README.md](README.md).

## What this repo is

An AI-powered quality engineering ecosystem. Four agents test a small demo chatbot:

| Agent | Path | Language | Job |
|---|---|---|---|
| UI Test Agent | `agents/ui-test-agent/` | TypeScript, Playwright | Browser tests (POM), flaky detection, failure analysis → `reports/ui/summary.json` |
| LLM Evaluation Agent | `agents/llm_eval_agent/` | Python, DeepEval | Scores chatbot answers (relevancy, faithfulness, hallucination, correctness) → `reports/llm/eval_results.json` |
| MLflow Tracking | `agents/orchestrator/tracking.py` | Python, MLflow | Logs every run to 3 experiments: `ui-automation`, `llm-evaluation`, `orchestrator` |
| Test Orchestrator | `agents/orchestrator/` | Python | Starts the app, runs agents, isolates failures, writes `reports/combined_report.md` |

System under test: `apps/demo-app/` (FastAPI backend + vanilla TypeScript frontend).

## Commands

```bash
make setup          # install everything (uv, npm, Playwright chromium)
make test-all       # full pipeline in demo mode: the command CI runs
make test-ui        # UI agent only
make test-llm       # eval agent only, heuristic demo mode (no key)
make test-llm-real  # eval agent with real LLM judge (needs LLM_API_KEY)
make test-unit      # pytest (unit + integration)
make lint           # ruff + tsc + code-map link check
make codemap-fix    # repair file:line links after a refactor
make mlflow         # dashboard at http://127.0.0.1:5000
```

Run `make lint test-unit` before declaring Python work done; run `make test-ui` after any change to
the frontend or the UI agent; run `make test-all` before finishing any cross-cutting change.

## QA lifecycle roles

The repo models a QA team. Each role has a definition in `.claude/agents/<role>.md` (readable by any
tool, not only Claude) and uses procedures from `.claude/skills/<skill>/SKILL.md`:

`requirements-analyst` → `test-planner` → `test-case-designer` → `automation-engineer` →
`test-runner` → `bug-hunter` → `code-reviewer`, plus `llm-eval-engineer` and `mlflow-analyst`.
Their outputs live in `docs/qa/` (requirements, test plan, test cases with traceability, bug reports).

**Navigation rule:** before searching the codebase, open `.claude/skills/codebase-map/SKILL.md`. It maps
symptoms and features to exact `file#Lstart-Lend` links, verified in CI by `scripts/check_codemap.py`.
If you move code those links point to, run `make codemap-fix`.

## Architecture rules

- **Agents communicate through files**, not imports across languages: the UI agent writes
  `summary.json`, the eval agent returns/writes an `EvalReport` dict. The orchestrator is the
  only component that knows about all agents.
- **A step never raises.** `steps.run_step` converts exceptions into `StepResult(status="error")`
  so one agent failing never loses another agent's results. Keep it that way.
- **MLflow links across experiments by tags** (`orchestrator_run_id`, `ui_run_id`, `llm_run_id`),
  because MLflow only nests runs inside one experiment.
- **Do not create a top-level `mlflow/` directory**: it would shadow the `mlflow` package.
- Python agents are packages under `agents/` with underscores; the TS agent uses kebab-case.

## Honesty rules (non-negotiable)

- Demo-mode metrics are heuristics. In reports and console output their names end in
  `[heuristic]`; in MLflow (stable metric names) the run has tag `metric_type=heuristic`, param
  `judge=heuristic` and run name `deepeval-demo`. Never present them as LLM judgments.
- Never fabricate screenshots, metrics or results in docs. Regenerate from real runs.
- A judge error is recorded as an error and excluded from aggregates — never as a score.

## Coding conventions

- Python 3.12, type hints everywhere, `ruff` clean (line length 110). `from __future__ import annotations`.
- TypeScript strict mode; only erasable syntax in the UI agent (runs on Node ≥ 24 type stripping).
- Playwright: locate by `data-testid` through `pages/ChatPage.ts` only; no raw selectors in specs.
  New UI elements need a `data-testid` and, if required, an entry in `ChatPage.REQUIRED_TEST_IDS`.
- Tests: new behaviour needs a test that fails first. Python tests in `tests/unit` (fast, no
  network) or `tests/integration` (may start the app on port 8011).
- Keep dependencies minimal. Justify any new one in the PR description.

## Security

- No secrets in code, tests, fixtures or logs. Config comes from env (`.env`, git-ignored;
  template in `.env.example`).
- Never commit `.env`, `mlruns.db`, `mlruns/`, `reports/`, `node_modules/`.
- Default CI must not need credentials. The real-judge workflow is manual (`workflow_dispatch`).
- Demo data is fictional (Acme Cloud). Never send real user data to a free LLM provider.
