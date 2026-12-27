# Orchestrator, MLflow & CI map

`agents/orchestrator/`: `python -m agents.orchestrator --only all|ui|llm --eval-mode demo|real`.

## Pipeline

| Symbol | What it does | Failure behaviour |
|---|---|---|
| [`main`](../../../../agents/orchestrator/__main__.py#L82) | CLI; real mode without `LLM_API_KEY` exits 2 before starting anything | exit 0 only if every step passed |
| [`orchestrate`](../../../../agents/orchestrator/__main__.py#L23-L65) | parent MLflow run → app → steps → combined report (always written, `finally`) | app start failure becomes a `demo-app` error step |
| [`_run_and_log`](../../../../agents/orchestrator/__main__.py#L68-L79) | runs a step, then logs it to MLflow | MLflow failure is appended to the message; results kept |
| [`run_step`](../../../../agents/orchestrator/steps.py#L35-L44) | wraps any step; exceptions → `StepResult(status="error")` | never raises |
| [`ui_step`](../../../../agents/orchestrator/steps.py#L53-L67) | `npx playwright test` with absolute `PW_REPORT_DIR` → `summarize.ts` | no `results.json` → error |
| [`llm_step`](../../../../agents/orchestrator/steps.py#L70-L76) | calls `run_evaluation` in-process | |
| [`StepResult`](../../../../agents/orchestrator/steps.py#L26-L32) | `name, status (passed/failed/error), duration_s, data, message, mlflow_run_id` | |
| [`AppManager`](../../../../agents/orchestrator/app_manager.py#L26-L61) | reuses a healthy app at `APP_URL`, else starts uvicorn; stops only what it started | startup timeout 30 s |
| [`write_combined_report`](../../../../agents/orchestrator/report.py#L24) | `reports/combined_report.md` + `.json` | |

## MLflow: `tracking.py`

| Symbol | Notes |
|---|---|
| [`EXPERIMENTS`](../../../../agents/orchestrator/tracking.py#L16) | `ui-automation`, `llm-evaluation`, `orchestrator` |
| [`configure`](../../../../agents/orchestrator/tracking.py#L21-L24) | `MLFLOW_TRACKING_URI`, default `sqlite:///mlruns.db` |
| [`_experiment_id`](../../../../agents/orchestrator/tracking.py#L27-L34) | creates experiments, tags `mlflow.experimentKind=custom_model_development` (runs table view) |
| [`log_ui_run`](../../../../agents/orchestrator/tracking.py#L61-L80) | UI metrics + Playwright HTML report artifact |
| [`log_eval_run`](../../../../agents/orchestrator/tracking.py#L82-L118) | LLM metrics, `judge` param, `metric_type` tag, per-case table (`log_table`) |

Cross-experiment links are tags: children have `orchestrator_run_id`; the parent has `ui_run_id`, `llm_run_id`, `overall_status`.

## CI: `.github/workflows/`

- `ci.yml`: push/PR to main: `uv sync --locked` → npm ci → Playwright chromium → `make build` → `make lint` (ruff, tsc, code-map check) → `make test-unit` → `make test-all` (demo mode) → job summary + artifacts.
- `llm-eval-real.yml`: manual only; needs the `LLM_API_KEY` secret; runs `make test-llm-real`.
- Persistent MLflow in CI needs the `MLFLOW_TRACKING_URI` secret (the runner's SQLite file is temporary).
