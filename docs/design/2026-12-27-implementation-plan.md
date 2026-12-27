# ai-testing-agents Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Checkbox steps.

**Goal:** Build the repo described in the design doc, with real runs, screenshots and GIF.
**Architecture:** FastAPI demo chatbot ← Playwright TS agent + DeepEval Python agent, both driven
by a Python orchestrator that logs to MLflow (3 experiments, parent/child runs).
**Tech Stack:** Python 3.12 (uv, FastAPI, DeepEval, MLflow, pytest, ruff), Node 22 (Playwright, TypeScript).
**Spec:** `docs/design/2026-12-27-ai-testing-agents-design.md`

## Global Constraints
- No secrets committed; `.env`, `mlruns*`, `reports/`, `node_modules`, `.venv`, `test-results` git-ignored.
- Heuristic metric names end in `[heuristic]` in reports; MLflow keeps stable names and marks runs with param `judge=heuristic` / tag `metric_type=heuristic`.
- Real LLM: env `LLM_BASE_URL` (default `https://openrouter.ai/api/v1`), `LLM_API_KEY`, `LLM_MODEL`.
- App port `8000` (`APP_URL` env override). MLflow UI port `5000`; tracking URI default `sqlite:///mlruns.db`.
- Message max length 500 chars; empty/whitespace rejected with 422.
- CI never needs secrets.

## Review Focus
1. App already running on 8000 when orchestrator starts → reuse it, don't fail on port bind. (orchestrator test: `test_reuses_running_app`)
2. Playwright crashes / no JSON report → orchestrator records step `error`, still runs eval + logs. (`test_step_failure_isolated`)
3. Real mode with no `LLM_API_KEY` → clear error message, exit code 2, no fake scores. (`test_real_mode_requires_key`)
4. Judge returns malformed output for one case → that case marked `error`, aggregate excludes it. (`test_judge_error_case_excluded`)
5. Unicode / emoji messages and exactly-500-char messages accepted. (`test_chat_unicode`, `test_chat_boundary_500`)

---

### Task 1: Scaffold + demo backend
Files: `pyproject.toml`, `.gitignore`, `.env.example`, `Makefile`, `apps/demo-app/backend/app/{main.py,kb.py,llm.py,models.py}`, `tests/unit/test_backend.py`
Interfaces: `POST /api/chat {message:str, history:list[{role,content}]}` → `{reply:str, context:list[str], mode:"demo"|"real"}`; `GET /api/health` → `{status:"ok", mode}`. `kb.retrieve(q:str)->list[str]`; `kb.demo_answer(q)->(reply, context)`. Trigger phrases: contains "founder" → hallucinated reply (invented fact, context unrelated); contains "crash" → HTTP 500.
- [ ] Tests: health 200; known question returns fact from context; unknown → "I don't know"; empty → 422; 501 chars → 422; 500 chars OK; unicode OK; "crash" → 500.
- [ ] Implement; `uv run pytest tests/unit -q` passes; commit.

### Task 2: Demo frontend
Files: `apps/demo-app/frontend/{index.html,styles.css,src/app.ts,tsconfig.json,package.json}`; built `dist/app.js` served by FastAPI at `/`.
Stable `data-testid`s: `chat-input`, `send-button`, `message-list`, `message-user`, `message-bot`, `error-banner`, `char-counter`, `clear-button`, `mode-badge`.
- [ ] Build with `tsc`; open in browser via Playwright MCP screenshot; commit.

### Task 3: UI Test Agent
Files: `agents/ui-test-agent/{package.json,playwright.config.ts,tsconfig.json,pages/ChatPage.ts,tests/*.spec.ts,scripts/summarize.ts}`
Produces: `reports/ui/results.json`, `reports/ui/html/`, `reports/ui/summary.json` = `{total,passed,failed,skipped,flaky,duration_ms,failures:[{title,error}],flaky_tests:[...]}`.
Suites: smoke, chat-happy, negative, boundary, api-integration (route mocks 500/malformed), history. Video on, retries 1.
- [ ] `npm test` green against running app; summary written; commit.

### Task 4: LLM Eval Agent
Files: `agents/llm_eval_agent/{__init__,dataset.py,heuristic_metrics.py,judge.py,runner.py,__main__.py}`, `evaluations/datasets/acme_golden.json`, `tests/unit/test_eval_agent.py`
Interfaces: `run_evaluation(mode:str, app_url:str, out_dir:Path) -> EvalReport` (dict: `{mode, judge, cases:[{id,input,actual,expected,scores:{metric:float},passed,error}], aggregate:{answer_relevancy,faithfulness,hallucination_score,correctness_score}, duration_s}`). CLI `python -m agents.llm_eval_agent --mode demo|real`.
- [ ] Tests: heuristic metrics on fixed strings; hallucination case scores high hallucination; real mode no key → exit 2; judge error case excluded.
- [ ] Implement; run demo against app; commit.

### Task 5: MLflow tracking + orchestrator
Files: `agents/orchestrator/{__init__,app_manager.py,steps.py,tracking.py,report.py,__main__.py}`, `tests/unit/test_orchestrator.py`, `tests/integration/test_pipeline.py`
Interfaces: `tracking.log_ui(summary, artifacts_dir, parent_id)`, `tracking.log_eval(report, artifacts_dir, parent_id)`; `steps.StepResult{name,status:"passed"|"failed"|"error",duration_s,data}`. CLI `python -m agents.orchestrator --only ui|llm|all --eval-mode demo|real`.
- [ ] Tests for review focus 1–2; `make test-all` end-to-end; MLflow UI shows 3 experiments; commit.

### Task 6: CI + agent docs
Files: `.github/workflows/ci.yml`, `.github/copilot-instructions.md`, `CLAUDE.md`, `AGENTS.md`, `.claude/agents/{ui-test-engineer,llm-eval-engineer,mlflow-analyst,test-orchestrator}.md`
- [ ] Validate workflow YAML parses; commit.

### Task 7: Showcase + README
- [ ] Real runs → screenshots (app, Playwright report, MLflow list/compare/metrics, combined report) in `docs/assets/`; GIF from Playwright video via ffmpeg.
- [ ] One real-mode run with OpenRouter key (owner provides) → screenshot.
- [ ] README with Mermaid diagrams, real output excerpts; fresh clone `make setup && make test-all` check; commit.
