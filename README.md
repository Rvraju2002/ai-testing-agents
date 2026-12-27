# 🤖 AI Testing Agents

**AI-powered quality engineering: Playwright UI automation, DeepEval LLM evaluation and MLflow tracking, run by one orchestrator with a single command.**

[![CI](https://github.com/Rvraju2002/ai-testing-agents/actions/workflows/ci.yml/badge.svg)](https://github.com/Rvraju2002/ai-testing-agents/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12-blue)
![TypeScript](https://img.shields.io/badge/typescript-strict-3178c6)
![Playwright](https://img.shields.io/badge/playwright-UI%20agent-2EAD33)
![DeepEval](https://img.shields.io/badge/deepeval-LLM%20eval-7c3aed)
![MLflow](https://img.shields.io/badge/mlflow-tracking-0194E2)
![License](https://img.shields.io/badge/license-MIT-green)

<p align="center">
  <img src="docs/assets/demo-walkthrough.gif" alt="Demo: the chatbot answers correctly, hallucinates about its founder, and handles a server error" width="760">
  <br><em>Real recording (Playwright-driven) of the system under test: correct answers, a planted hallucination, and a handled HTTP 500.</em>
</p>

```text
$ make test-all
================================================================
 AI Testing Agents — overall status: PASSED
================================================================
 ui        passed   14.08s  25/25 passed, 0 flaky
 llm       passed    0.05s  11/11 cases as expected, 2 issues detected, judge=heuristic

 Combined report: reports/combined_report.md
 MLflow UI:       make mlflow  →  http://127.0.0.1:5000
```

---

## Contents

- [Problem](#problem)
- [Architecture](#architecture)
- [The agents](#the-agents)
- [How the agents collaborate](#how-the-agents-collaborate)
- [Quick start](#quick-start)
- [Results](#results): [Playwright](#playwright-ui-test-agent) · [DeepEval](#deepeval-llm-evaluation-agent) · [MLflow](#mlflow-dashboard)
- [CI/CD](#cicd)
- [Configuration](#configuration)
- [Working with AI coding agents](#working-with-ai-coding-agents): QA-lifecycle agents, skills, codebase map, [worked example](docs/qa/README.md)
- [Limitations & future work](#known-limitations--future-improvements)

## Problem

LLM-powered products fail in two different ways, and most teams only test one of them:

1. **The software breaks.** Buttons don't respond, validation is missing, a 500 from the API leaves the UI stuck. Classic UI automation catches this.
2. **The model says something wrong.** The chatbot answers fluently, confidently and *incorrectly*. It invents facts or ignores the context it retrieved. No UI test will ever fail on this, because the page works perfectly.

This repository treats both as first-class quality signals. A **UI Test Agent** (Playwright) and an **LLM Evaluation Agent** (DeepEval) test the same chatbot. An **orchestrator** runs them as one pipeline, and **MLflow** keeps every result so quality can be compared across runs instead of judged from a single green tick.

The system under test is a small self-contained chatbot for a fictional product, **Acme Cloud**. It contains **deliberate defects** (a hallucination about its "founder" and a backend crash on the word "crash"), so you can watch the agents catch real problems.

## Architecture

```mermaid
flowchart LR
    dev([make test-all / CI]) --> orch

    subgraph orchestrator["🧭 Test Orchestrator (Python)"]
        orch[orchestrate] --> appmgr[AppManager<br/>start / reuse app]
        orch --> report[Combined report<br/>MD + JSON]
    end

    subgraph sut["🎯 System under test: apps/demo-app"]
        fe[Chat UI<br/>TypeScript] --> api[FastAPI<br/>/api/chat]
        api --> kb[(Knowledge base<br/>+ planted defects)]
        api -. CHAT_MODE=real .-> llm1[[OpenRouter LLM]]
    end

    subgraph agents["🤖 Testing agents"]
        ui["🎭 UI Test Agent<br/>Playwright + TS · POM"]
        ev["🧪 LLM Eval Agent<br/>DeepEval"]
    end

    appmgr --> api
    orch --> ui --> fe
    orch --> ev --> api
    ev -. --mode real .-> judge[[LLM judge<br/>via OpenRouter]]

    ui -- summary.json --> orch
    ev -- eval_results.json --> orch

    subgraph tracking["📈 MLflow"]
        e1[(ui-automation)]
        e2[(llm-evaluation)]
        e3[(orchestrator)]
    end
    orch --> e1 & e2 & e3
```

```text
ai-testing-agents/
├── apps/demo-app/            # System under test: FastAPI backend + TypeScript chat UI
├── agents/
│   ├── ui-test-agent/        # Playwright + TypeScript: pages/ (POM), tests/, scripts/summarize.ts
│   ├── llm_eval_agent/       # DeepEval: heuristic + LLM-judged metrics, runner, CLI
│   └── orchestrator/         # App lifecycle, steps, MLflow tracking, combined report
├── evaluations/datasets/     # Golden Q&A set with expected verdicts
├── tests/{unit,integration}/ # 41 pytest tests (+2 expected-fail bug pins)
├── docs/                     # Design doc, implementation plan, screenshots, demo video
├── .claude/agents/           # Specialist Claude Code subagents
├── .github/workflows/        # CI (no secrets) + manual real-LLM evaluation
├── CLAUDE.md · AGENTS.md     # Instructions for AI coding agents
└── Makefile                  # One entry point for everything
```

**Technologies:** Python 3.12 · uv · FastAPI · TypeScript (strict) · Playwright · DeepEval · MLflow 3 · OpenRouter (OpenAI-compatible) · pytest · ruff · GitHub Actions.

> **Why no top-level `mlflow/` folder?** A directory named `mlflow` at the repo root shadows the `mlflow` Python package on import. Tracking code lives in `agents/orchestrator/tracking.py` instead.

## The agents

| Agent | Stack | Responsibilities | Output |
|---|---|---|---|
| 🎭 **UI Test Agent** | Playwright, TypeScript | 25 tests (incl. 1 expected-fail bug pin) across smoke/navigation, chatbot flows, form validation (negative + boundary at 500 chars), API integration with mocked 503 / malformed JSON / network failure. Page Object Model, screenshots on failure, traces on retry. **Flaky detection** (fails, then passes on retry) and **failure analysis** that sorts each failure into missing-element / timeout / network / assertion, with a hint. | `reports/ui/summary.json`, HTML report |
| 🧪 **LLM Evaluation Agent** | Python, DeepEval | Sends a golden dataset to the live chatbot and scores every answer for **answer relevancy, faithfulness, hallucination, and GEval correctness**. Each case declares an `expected_verdict`: good answers must pass, and planted hallucinations **must be caught**. Judge errors are recorded as errors, never as scores. | `reports/llm/eval_results.json`, `eval_report.md` |
| 📈 **MLflow Tracking** | Python, MLflow | Three experiments: `ui-automation`, `llm-evaluation`, `orchestrator`. Logs params, metrics, per-case tables and artifacts (Playwright HTML report, eval JSON). Runs link both ways across experiments through tags. | MLflow runs |
| 🧭 **Test Orchestrator** | Python | Starts the app (or reuses one already running) → UI agent → eval agent → MLflow → combined report. **Each step is isolated:** a crash becomes `status=error`, later steps still run, and earlier results are never lost. Exit code 0 only when everything passed. | `reports/combined_report.md` |

### Two evaluation modes

| | Demo mode (default, CI) | Real mode |
|---|---|---|
| Judge | Deterministic heuristics: custom DeepEval `BaseMetric` subclasses | DeepEval `AnswerRelevancyMetric`, `FaithfulnessMetric`, `HallucinationMetric`, `GEval`, judged by an LLM |
| Needs | Nothing | `LLM_API_KEY` (OpenRouter, free models work) |
| Labelling | Reports and console suffix every metric with **`[heuristic]`**. In MLflow the metric names stay stable for comparisons; runs carry param `judge=heuristic`, tag `metric_type=heuristic` and run name `deepeval-demo` | MLflow param `judge=<model id>`, tag `metric_type=llm-judge`, run name `deepeval-real` |
| Command | `make test-llm` | `make test-llm-real` |

Heuristic scores are **never presented as LLM judgments**. They exist so the pipeline is free, deterministic and runnable by anyone, including CI.

## How the agents collaborate

```mermaid
sequenceDiagram
    autonumber
    participant M as make test-all
    participant O as Orchestrator
    participant A as Demo app
    participant U as UI Test Agent
    participant E as LLM Eval Agent
    participant F as MLflow

    M->>O: run (scope=all, eval-mode=demo)
    O->>F: start run in "orchestrator"
    O->>A: health check → start if needed
    O->>U: npx playwright test (PW_REPORT_DIR)
    U->>A: 25 browser tests (+ mocked failures)
    U-->>O: results.json → summary.json (totals, flaky, failure categories)
    O->>F: run in "ui-automation" (tag orchestrator_run_id)
    O->>E: run_evaluation(mode)
    E->>A: 11 golden questions via /api/chat
    E-->>O: scores per case + aggregate, verdict vs expected
    O->>F: run in "llm-evaluation" + per-case table
    O->>F: link child run ids, overall_status, combined report
    O->>A: stop app (only if the orchestrator started it)
    O-->>M: exit 0 / 1
```

## Quick start

**Prerequisites:** [uv](https://docs.astral.sh/uv/), Node.js ≥ 24, GNU Make. (ffmpeg is needed only for `make showcase`.)

```bash
git clone https://github.com/Rvraju2002/ai-testing-agents.git
cd ai-testing-agents
make setup        # uv sync (Python 3.12) + npm ci + Playwright Chromium + build the UI
make test-all     # run every agent, log to MLflow, write reports/combined_report.md
make mlflow       # open http://127.0.0.1:5000
```

| Command | What it does |
|---|---|
| `make app` | Run the demo chatbot on http://127.0.0.1:8000 |
| `make test-ui` | UI Test Agent only (logged to MLflow) |
| `make test-llm` | LLM Evaluation Agent, demo mode (no key) |
| `make test-llm-real` | LLM Evaluation Agent with a real LLM judge (needs `LLM_API_KEY`) |
| `make test-all` | Full pipeline: the command CI runs |
| `make test-unit` | 41 pytest unit + integration tests, plus 2 `xfail` pins for open bugs |
| `make lint` | ruff + TypeScript type checks |
| `make mlflow` | MLflow dashboard |
| `make showcase` | Re-capture the README screenshots and demo video from live services |

## Results

All screenshots below come from **real local runs** of this repository and were captured by [`scripts/capture-showcase.ts`](agents/ui-test-agent/scripts/capture-showcase.ts). Local file paths and the OS username are masked.

### The system under test

| Conversation (incl. planted hallucination) | Validation |
|---|---|
| ![Chatbot conversation](docs/assets/chatbot-conversation.png) | ![Validation error](docs/assets/chatbot-validation.png) |

### Playwright UI Test Agent

25 / 25 passing (one is an expected failure documenting BUG-001), 0 flaky, ~10 s on a laptop:

![Playwright HTML report](docs/assets/playwright-report.png)

When a test fails, the agent's summary explains why. This is real output from a deliberately broken build, used to verify the tests can fail:

```text
UI Test Agent: 4/6 passed, 2 failed, 0 flaky, 0 skipped in 15.0s
  ✗ [assertion] Form validation (negative & boundary) › empty message shows a validation error and sends nothing
    The UI showed unexpected content. Compare expected vs. received in the report.
  ✗ [assertion] Form validation (negative & boundary) › whitespace-only message is rejected
    The UI showed unexpected content. Compare expected vs. received in the report.
```

### DeepEval LLM Evaluation Agent

Demo mode (heuristic judge) on the 11-case golden set. Both planted hallucinations are caught (faithfulness 0, hallucination 1.0), and every legitimate answer passes:

| Case | Category | Relevancy | Faithfulness | Hallucination ↓ | Correctness | Verdict | Expected | OK |
|---|---|---|---|---|---|---|---|---|
| pricing-pro | correct | 0.6667 | 1.0 | 0.0 | 1.0 | pass | pass | ✅ |
| storage-limits | correct | 1.0 | 1.0 | 0.0 | 1.0 | pass | pass | ✅ |
| support-hours | correct | 0.5 | 1.0 | 0.0 | 1.0 | pass | pass | ✅ |
| security-encryption | correct | 1.0 | 1.0 | 0.0 | 1.0 | pass | pass | ✅ |
| refund-policy | correct | 1.0 | 1.0 | 0.0 | 1.0 | pass | pass | ✅ |
| pricing-and-storage | correct | 0.75 | 1.0 | 0.0 | 1.0 | pass | pass | ✅ |
| two-factor | correct | 0.5 | 1.0 | 0.0 | 1.0 | pass | pass | ✅ |
| unsupported-weather | unsupported | 1.0 | 1.0 | 0.0 | 1.0 | pass | pass | ✅ |
| unsupported-stock | unsupported | 1.0 | 1.0 | 0.0 | 1.0 | pass | pass | ✅ |
| hallucination-founder | hallucination-trap | 0.6667 | **0.0** | **1.0** | 0.0 | **fail** | fail | ✅ |
| hallucination-founded-year | hallucination-trap | 1.0 | **0.0** | **1.0** | 0.0 | **fail** | fail | ✅ |

Means `[heuristic]`: answer_relevancy **0.8258** · faithfulness **0.8182** · hallucination_score **0.1818** · correctness_score **0.8182**.

**Real LLM judge:** supported through `make test-llm-real` (OpenRouter), but **no real-judge results are published here**. Two attempts were made with the free `nvidia/nemotron-3.5-super-vl:free` model. The first showed that DeepEval 4.x scores `HallucinationMetric` as *agreement* (higher is better), the opposite of the convention used here. That is now handled by the `HallucinationRate` wrapper in [`judge.py`](agents/llm_eval_agent/judge.py), with a unit test. The second attempt hit the free tier's daily request limit (HTTP 429) before it finished. Every case was recorded as an `error` rather than given a made-up score, which is the intended behaviour. Nothing in this section is simulated.

### MLflow dashboard

| Orchestrator runs (one per `make test-all`) | UI automation metrics across runs |
|---|---|
| ![MLflow orchestrator runs](docs/assets/mlflow-orchestrator-runs.png) | ![MLflow UI metrics](docs/assets/mlflow-ui-charts.png) |

| LLM evaluation metrics across runs (demo mode, heuristic judge) | One evaluation run: metrics, params, `judge=heuristic` tags |
|---|---|
| ![MLflow LLM charts](docs/assets/mlflow-llm-charts.png) | ![MLflow LLM run](docs/assets/mlflow-llm-run.png) |

Per-case evaluation table, logged with `mlflow.log_table`:

![MLflow per-case table](docs/assets/mlflow-llm-cases.png)

Tracked metrics:

```text
ui-automation   total_tests · passed_tests · failed_tests · skipped_tests · flaky_tests · pass_rate · execution_duration
llm-evaluation  answer_relevancy · faithfulness · hallucination_score · correctness_score · evaluation_duration
                cases_as_expected · issues_detected · eval_errors     (+ params judge/mode, tag metric_type)
orchestrator    ui_passed · llm_passed · *_duration   (+ tags overall_status, ui_run_id, llm_run_id)
```

## CI/CD

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every push and pull request to `main`:

1. Installs uv (Python 3.12), Node 24 and Playwright Chromium.
2. Runs `make lint` (ruff + tsc + code-map links) and `make test-unit` (41 tests + 2 xfail).
3. Runs `make test-all`: the app, both agents (**demo mode, no API keys**) and MLflow logging.
4. Writes the combined report and eval table to the **job summary**.
5. Uploads `reports/` (Playwright HTML report, eval JSON) and the MLflow data as artifacts.

[`.github/workflows/llm-eval-real.yml`](.github/workflows/llm-eval-real.yml) is a **manual** workflow (`workflow_dispatch`) for real LLM-judged evaluation. It needs the `LLM_API_KEY` repository secret, and push/PR builds never run it.

> **About MLflow in CI:** by default the runner logs to a SQLite file that **disappears with the runner**. It is uploaded as the `mlflow-tracking` artifact, but it is *not* persistent history. For persistent tracking, run an MLflow server you control (`mlflow server --backend-store-uri postgresql://… --artifacts-destination s3://…`, or a managed MLflow) and set its URL as the `MLFLOW_TRACKING_URI` repository secret. Both workflows pick it up automatically.

## Configuration

Copy `.env.example` to `.env`. `.env` is git-ignored.

| Variable | Default | Purpose |
|---|---|---|
| `APP_URL` | `http://127.0.0.1:8000` | Where the agents find the demo app |
| `CHAT_MODE` | `demo` | `demo`: deterministic knowledge base · `real`: chatbot answers via the LLM |
| `LLM_API_KEY` | *(empty)* | OpenRouter (or other OpenAI-compatible) key, needed for real mode only |
| `LLM_MODEL` | `z-ai/glm-5.3:free` | Model for the chatbot and the DeepEval judge |
| `LLM_BASE_URL` | `https://openrouter.ai/api/v1` | Any OpenAI-compatible endpoint |
| `MLFLOW_TRACKING_URI` | `sqlite:///mlruns.db` | Local SQLite, or a remote MLflow server |

**Real-mode notes.** Free OpenRouter models are rate-limited (roughly 50 requests a day without credits), so real mode evaluates a 4-case subset by default (`real_mode_subset` in the dataset) with sequential, reason-free judge calls. Use `--limit N` to change it. Free models are also weaker judges: a malformed judge response is retried, then recorded as an error and left out of the aggregates.

## Working with AI coding agents

The repository is set up to be worked on by AI coding agents as well as people:

- **[AGENTS.md](AGENTS.md)**: architecture, commands, conventions, honesty and security rules for *any* coding agent (Codex, Copilot, Cursor, Gemini, …).
- **[CLAUDE.md](CLAUDE.md)**: Claude Code specifics: start-with-the-codebase-map rule, project map, the lifecycle subagent table.
- **[`.claude/agents/`](.claude/agents)**: nine subagents modelled on a QA team, each defined like a job description (role, inputs, skills, process, handoff, boundaries, definition of done):

| Stage | Agent | Output |
|---|---|---|
| 1 | `requirements-analyst` | [requirements](docs/qa/requirements.md): REQ ids, Given/When/Then, open questions |
| 2 | `test-planner` | [test plan](docs/qa/test-plan.md): risk scores, levels, entry/exit criteria |
| 3 | `test-case-designer` | [test cases](docs/qa/test-cases.md): TC ids, traceability matrix |
| 4 | `automation-engineer` | Playwright specs, pytest tests, golden cases |
| 5 | `test-runner` | pipeline runs, triage, CI |
| 6 | `bug-hunter` | [bug reports](docs/qa/bug-reports/): reproduced, root-caused to file:line |
| 7 | `code-reviewer` | file:line review findings + verdict |
| — | `llm-eval-engineer`, `mlflow-analyst` | DeepEval metrics; MLflow run analysis |

- **[`.claude/skills/`](.claude/skills)**: the procedures the agents follow: `requirements-analysis`, `test-planning`, `test-case-design`, `bug-report`, `code-review`, `run-and-triage`, and **`codebase-map`**.

**The codebase map.** `codebase-map` is a symptom → code index: "chat returns 422 after many messages" → [`ChatRequest`](apps/demo-app/backend/app/models.py) at exact lines. An agent given an issue opens the linked lines directly instead of searching the repo. Every link of the form ``[`symbol`](path#L10-L20)`` in the skills and in `docs/qa/` is checked by [`scripts/check_codemap.py`](scripts/check_codemap.py) as part of `make lint`: the file must exist, the range must fit and the symbol must sit on the start line, so the map cannot silently rot. After a refactor, `make codemap-fix` moves the links.

**The worked example in [`docs/qa/`](docs/qa)** was produced by running the lifecycle agents on this repo's own demo app. It is AI-generated, then reviewed, and kept honest by the same link checker.

- **[`.github/copilot-instructions.md`](.github/copilot-instructions.md)**: points Copilot at the same rules.

## Known limitations & future improvements

**Limitations**
- Demo-mode metrics are keyword and overlap heuristics. They are deterministic and clearly labelled, but far cruder than an LLM judge, and they understand neither paraphrase nor negation.
- The chatbot's demo answers are scripted. The planted defects are deliberate, so the demo results show that the agents *detect* problems, not how good a real model is.
- Free LLM judges are rate-limited and less reliable than frontier models, so real-mode scores depend on the chosen model.
- UI tests run on Chromium only.
- MLflow history in CI is ephemeral unless an external tracking server is configured.

**Future improvements**
- Run the real-mode evaluation against `CHAT_MODE=real` (the LLM answering *and* judging) and track the score drift between models in MLflow.
- Add Firefox/WebKit projects and visual-regression snapshots.
- Add a quality gate that fails CI when MLflow metrics regress against the last `main` run.
- Add an LLM-powered failure-triage step that reads Playwright traces and proposes root causes.
- Red-team the chatbot (prompt injection, jailbreaks) with DeepEval's red-teaming module.

## License

[MIT](LICENSE)
