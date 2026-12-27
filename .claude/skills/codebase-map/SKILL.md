---
name: codebase-map
description: Use FIRST whenever a bug, failing test, question or change request mentions any part of this repo (chat API, validation, chatbot answers, Playwright tests, DeepEval metrics, MLflow, orchestrator, CI). Maps symptoms and features to the exact file and line to read, so you open the right code directly instead of searching the whole codebase.
---

# Codebase map

**How to use:** find the symptom or area below, open the linked lines directly (`Read` with
offset/limit around the line), and only fall back to searching if the map has no entry.
Every link is `file#Lstart-Lend` and is verified by `scripts/check_codemap.py` in CI, so line
numbers are current. If you change code that a link points to, run
`uv run python scripts/check_codemap.py --fix`.

## Symptom → where to look

| Symptom / question | Read first | Then |
|---|---|---|
| Chat returns **422** unexpectedly | [`ChatRequest`](../../../apps/demo-app/backend/app/models.py#L13-L23) (max 500 chars, blank check, history ≤ 50) | [`HistoryItem`](../../../apps/demo-app/backend/app/models.py#L8-L10) |
| Chat returns **500** | [`is_crash_request`](../../../apps/demo-app/backend/app/kb.py#L101-L102) (planted defect: word "crash") | [`chat`](../../../apps/demo-app/backend/app/main.py#L36-L55) |
| Chat returns **502 / 503** in real mode | [`chat_completion`](../../../apps/demo-app/backend/app/llm.py#L20-L39) (needs `LLM_API_KEY`) | error mapping in [`chat`](../../../apps/demo-app/backend/app/main.py#L36-L55) |
| Wrong / made-up chatbot answer | [`demo_answer`](../../../apps/demo-app/backend/app/kb.py#L90-L98) and the facts table [`FACTS`](../../../apps/demo-app/backend/app/kb.py#L31-L67) | planted [`HALLUCINATED_REPLY`](../../../apps/demo-app/backend/app/kb.py#L72-L75) |
| UI shows wrong error text | [`sendMessage`](../../../apps/demo-app/frontend/src/app.ts#L73-L119) (status → message mapping) | [`validate`](../../../apps/demo-app/frontend/src/app.ts#L62-L66) |
| Counter / Enter key / Clear button misbehaves | [`updateCounter`](../../../apps/demo-app/frontend/src/app.ts#L45-L49) | event listeners from [`form.addEventListener`](../../../apps/demo-app/frontend/src/app.ts#L121-L139) |
| Playwright test can't find an element | [`REQUIRED_TEST_IDS`](../../../agents/ui-test-agent/pages/ChatPage.ts#L19-L26) and locators in `ChatPage` | `data-testid`s in `apps/demo-app/frontend/index.html` |
| Playwright report / video / retries settings | [`retries`](../../../agents/ui-test-agent/playwright.config.ts#L12) and [`reporter`](../../../agents/ui-test-agent/playwright.config.ts#L16-L20) | [`webServer`](../../../agents/ui-test-agent/playwright.config.ts#L29-L35) |
| Failure category / flaky detection wrong | [`categorise`](../../../agents/ui-test-agent/scripts/summarize.ts#L65-L68) | [`summarise`](../../../agents/ui-test-agent/scripts/summarize.ts#L78-L107) |
| Eval score looks wrong (demo mode) | [`HeuristicFaithfulness`](../../../agents/llm_eval_agent/heuristic_metrics.py#L125-L138) and siblings | [`claim_supported`](../../../agents/llm_eval_agent/heuristic_metrics.py#L49-L56) |
| Eval score looks wrong (real mode) | [`real_metrics`](../../../agents/llm_eval_agent/judge.py#L83-L107) | [`HallucinationRate`](../../../agents/llm_eval_agent/judge.py#L24-L62) (score direction!) |
| Case verdict / pass-fail logic | [`evaluate_case`](../../../agents/llm_eval_agent/runner.py#L74-L124) and [`THRESHOLDS`](../../../agents/llm_eval_agent/runner.py#L31) | dataset `evaluations/datasets/acme_golden.json` |
| Judge errors / retries / rate limits | [`_measure`](../../../agents/llm_eval_agent/runner.py#L59-L72) | [`make_judge`](../../../agents/llm_eval_agent/judge.py#L68-L79) |
| Orchestrator step crashed / status wrong | [`run_step`](../../../agents/orchestrator/steps.py#L35-L44) | [`orchestrate`](../../../agents/orchestrator/__main__.py#L23-L65) |
| App not starting / port in use | [`AppManager`](../../../agents/orchestrator/app_manager.py#L26-L61) | [`is_healthy`](../../../agents/orchestrator/app_manager.py#L19-L23) |
| MLflow metric missing or misnamed | [`log_ui_run`](../../../agents/orchestrator/tracking.py#L61-L80) / [`log_eval_run`](../../../agents/orchestrator/tracking.py#L82-L118) | [`EXPERIMENTS`](../../../agents/orchestrator/tracking.py#L16) |
| CI failing | `.github/workflows/ci.yml` (step names match `make` targets) | [orchestrator & CI map](references/orchestrator-and-ci.md) |

## Detailed maps (open only the one you need)

- [references/demo-app.md](references/demo-app.md): the system under test (API, knowledge base, frontend)
- [references/ui-test-agent.md](references/ui-test-agent.md): Playwright config, page object, specs, summarizer
- [references/llm-eval-agent.md](references/llm-eval-agent.md): dataset, heuristic and real metrics, runner
- [references/orchestrator-and-ci.md](references/orchestrator-and-ci.md): app lifecycle, steps, MLflow, reports, CI

## Data flow in one line

`make test-all` → [`orchestrate`](../../../agents/orchestrator/__main__.py#L23) → AppManager →
`npx playwright test` → `reports/ui/summary.json` → [`run_evaluation`](../../../agents/llm_eval_agent/runner.py#L165)
→ `reports/llm/eval_results.json` → MLflow (3 experiments) → `reports/combined_report.md`.
