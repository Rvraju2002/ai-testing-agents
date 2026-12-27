# ai-testing-agents — Design

Date: 2026-12-27 · Status: awaiting owner approval

## 1. Intent

A public GitHub portfolio repo proving the owner can build **working** AI testing agents
(not prompt files): Playwright UI testing, DeepEval LLM evaluation, MLflow tracking, and an
orchestrator that ties them together with one command. Audience: recruiters, SDET hiring
managers, QA architects. Success = a visitor sees a clean README with real screenshots, a short
GIF of the agents running, green CI, and can clone + run it locally with no paid keys.

## 2. Goals / non-goals / anti-goals

- **Goals:** one-command run (`make test-all`); real, honest results; clean modular code;
  CLAUDE.md + AGENTS.md + 4 `.claude/agents/` specialists; GitHub Actions CI with no secrets.
- **Non-goals:** production chatbot, auth, databases, deployment, a permanent hosted MLflow.
- **Anti-goals:** fake screenshots or metrics; heuristic scores presented as LLM judgments;
  overengineering (each folder must earn its place); committed secrets or `mlruns/` data.

## 3. Constraints

- Real LLM mode is run **once** locally with an OpenRouter free key (owner's `.env`) to
  produce showcase results. Never required again; CI never uses it.
- Local Python is 3.15 → project pins **Python 3.12 via uv**. Node 25 locally, Node 20/22 in CI.
- `gh` CLI not installed → Claude makes local git commits; owner pushes (commands provided).
- GitHub READMEs don't play committed MP4s inline → demo video ships as a **GIF**
  (Playwright video → ffmpeg), plus the MP4 for optional drag-drop upload.

## 4. Approaches considered (demo-mode evaluation)

| Approach | Trade-off | Decision |
|---|---|---|
| **A. Custom heuristic DeepEval metrics** (subclass `BaseMetric`) for no-key mode; real DeepEval metrics via OpenRouter when key set | Free, deterministic, fast CI; scores are rule-based and labelled so | **Chosen** |
| B. Local Ollama judge | Free real LLM, but GBs of download, slow + nondeterministic CI | Rejected |
| C. Only real LLM mode | Needs a key for CI; violates "no paid credentials" | Rejected |

## 5. Design

### Stack (Claude's calls)
- **Demo app:** FastAPI backend + static HTML/CSS/vanilla TypeScript frontend (compiled with
  `tsc`, served by FastAPI). No React/bundler — fewer deps.
- **UI agent:** Playwright Test + TypeScript, Page Object Model.
- **Eval agent / MLflow / orchestrator:** Python 3.12, uv, pytest, ruff, mypy.
- **LLM access:** one OpenAI-compatible client pointed at OpenRouter
  (`LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`); same client for chatbot and DeepEval judge
  (custom `DeepEvalBaseLLM`).

### Layout (spec structure, trimmed)
```
ai-testing-agents/
  CLAUDE.md  AGENTS.md  README.md  Makefile  .env.example  .gitignore  pyproject.toml
  apps/demo-app/{backend,frontend}/
  agents/ui-test-agent/        # Playwright TS: pages/, tests/, playwright.config.ts
  agents/llm-eval-agent/       # Python: metrics (heuristic + real), runner, report
  agents/orchestrator/         # Python: start app, run agents, MLflow logging, combined report
  evaluations/datasets/        # golden Q&A + context JSON
  tests/{unit,integration}/    # pytest for backend, eval agent, orchestrator
  docs/{design,assets}/        # this doc; real screenshots + GIF
  .claude/agents/              # ui-test-engineer, llm-eval-engineer, mlflow-analyst, test-orchestrator
  .github/workflows/ci.yml     .github/copilot-instructions.md
```
Changes from spec, with reasons: `mlflow/` folder dropped (MLflow logic lives in the
orchestrator; a top-level `mlflow/` dir also shadows the `mlflow` package on import);
`evaluations/metrics` lives in the eval agent's code; `tests/e2e` = the Playwright agent itself;
`reports/` is generated and git-ignored (sample copied into `docs/assets/`).

### Demo app behaviour
- `POST /api/chat {message, history}` → `{reply, context, mode}`; `GET /api/health`.
- **Demo mode:** a small knowledge base (fictional product "Acme Cloud"). Keyword-matched answers
  return the retrieved context. Unsupported question → polite "I don't know". Deliberate
  trigger phrases produce a **hallucinated** answer and a **backend 500**, so tests and evals
  have real failure cases to catch.
- Validation: empty/whitespace → 422; over 500 chars → 422. UI shows errors and history.
- **Real mode:** forwards to OpenRouter with the retrieved context as the system prompt.

### UI Test Agent
POM pages (`ChatPage`). Suites: smoke/navigation, chat happy path, negative (empty, too long),
boundary (exactly 500 chars), API integration (intercept + mocked 500 / malformed JSON via
`page.route`), history. Config: retries=1 (a test that passes on retry = **flaky**, reported),
screenshot on failure, trace on first retry, video on, JSON + HTML reporters. A small TS
post-processor writes `summary.json` (totals, flaky list, failure reasons).

### LLM Eval Agent
Dataset of ~12 cases (correct, unsupported, hallucination-trap). Two modes:
- `--mode demo`: heuristic metrics (keyword relevancy, context-overlap faithfulness,
  hallucination = unsupported-claim ratio, expected-fact correctness). Names are suffixed
  `[heuristic]` in every report and MLflow param `judge=heuristic`.
- `--mode real`: DeepEval `AnswerRelevancyMetric`, `FaithfulnessMetric`, `HallucinationMetric`,
  `GEval` correctness with the OpenRouter judge. Retries with backoff; failed judge calls
  recorded as errors, not scores. MLflow param `judge=<model id>`.
Outputs `eval_results.json` (per case and aggregate).

### MLflow + Orchestrator
- Experiments: `ui-automation`, `llm-evaluation`, `orchestrator` (parent run; child runs carry
  `parent_run_id` tag). Metrics per spec; artifacts = Playwright HTML report, summaries,
  eval JSON, combined report.
- Local store: `sqlite:///mlruns.db` (git-ignored); `MLFLOW_TRACKING_URI` overrides it for an external server.
- Orchestrator: health-check or start app → UI agent → eval agent → log → `reports/combined.md`.
  Each step is isolated: a failure is recorded and the next step still runs. Exit code
  nonzero if any step failed.
- Make: `setup`, `app`, `test-ui`, `test-llm`, `test-llm-real`, `test-unit`, `mlflow`, `test-all`.

### CI
`ci.yml` on push/PR to main: uv + Node setup → unit tests + lint → `make test-all` (demo mode)
→ upload Playwright report, eval JSON, combined report, `mlruns.db` as artifacts. README states
the runner's MLflow is ephemeral, and explains how to set `MLFLOW_TRACKING_URI` to an external server.

### Showcase assets (all from real runs)
Screenshots: chatbot UI, Playwright HTML report, MLflow experiments list, run comparison,
metrics chart, combined report. GIF: ~10–15 s from Playwright video of the chat suite.
Real-mode run once with OpenRouter → separate screenshot labelled with the model id.

### Validation
After each phase, run the relevant tests and fix failures before moving on. Final check:
fresh clone → `make setup && make test-all` passes.

## 6. Left to the builder
Exact heuristic formulas, dataset wording, CSS styling, Mermaid diagram details.
