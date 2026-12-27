# LLM Evaluation Agent map (DeepEval)

`agents/llm_eval_agent/`: `python -m agents.llm_eval_agent --mode demo|real [--limit N]`.

## Flow

[`run_evaluation`](../../../../agents/llm_eval_agent/runner.py#L165) → for each golden case
[`evaluate_case`](../../../../agents/llm_eval_agent/runner.py#L74-L124) → [`fetch_answer`](../../../../agents/llm_eval_agent/runner.py#L52-L56)
(live `/api/chat`) → build `LLMTestCase` → [`_measure`](../../../../agents/llm_eval_agent/runner.py#L59-L72) each metric
→ verdict vs `expected_verdict` → [`aggregate`](../../../../agents/llm_eval_agent/runner.py#L126-L131) → [`write_reports`](../../../../agents/llm_eval_agent/runner.py#L134-L162).

| Symbol | Notes |
|---|---|
| [`THRESHOLDS`](../../../../agents/llm_eval_agent/runner.py#L31) | relevancy ≥ 0.5, faithfulness ≥ 0.7, **hallucination ≤ 0.3**, correctness ≥ 0.5 |
| [`AGGREGATE_NAMES`](../../../../agents/llm_eval_agent/runner.py#L24-L29) | metric names used in MLflow (a contract, don't rename) |
| [`heuristic_factory`](../../../../agents/llm_eval_agent/runner.py#L36-L42) | demo mode metric set |
| [`real_factory`](../../../../agents/llm_eval_agent/runner.py#L45-L49) | real mode: builds the judge once; raises `MissingApiKeyError` before any work |
| [`GoldenCase`](../../../../agents/llm_eval_agent/dataset.py#L12-L20) | dataset row; `expected_verdict` = pass/fail, `real_mode_subset` = run in real mode |

## Demo mode metrics: `heuristic_metrics.py` (no LLM)

| Metric | Rule |
|---|---|
| [`HeuristicAnswerRelevancy`](../../../../agents/llm_eval_agent/heuristic_metrics.py#L105-L122) | share of question key terms in the answer; a refusal with no context counts as relevant |
| [`HeuristicFaithfulness`](../../../../agents/llm_eval_agent/heuristic_metrics.py#L125-L138) | share of answer claims supported by the retrieved context |
| [`HeuristicHallucination`](../../../../agents/llm_eval_agent/heuristic_metrics.py#L141-L153) | share of claims not in the ground-truth context (lower is better) |
| [`HeuristicCorrectness`](../../../../agents/llm_eval_agent/heuristic_metrics.py#L156-L171) | share of `expected_facts` present; no facts → must refuse |
| [`claim_supported`](../../../../agents/llm_eval_agent/heuristic_metrics.py#L49-L56) | numbers must match exactly, ≥ 60 % word overlap |

## Real mode: `judge.py` (LLM judge via OpenRouter)

| Symbol | Notes |
|---|---|
| [`make_judge`](../../../../agents/llm_eval_agent/judge.py#L68-L80) | `OpenRouterModel` from `LLM_API_KEY`, `LLM_MODEL`, `LLM_BASE_URL` |
| [`real_metrics`](../../../../agents/llm_eval_agent/judge.py#L83-L107) | DeepEval AnswerRelevancy, Faithfulness, HallucinationRate, GEval correctness; sequential, no reasons (fewer calls) |
| [`HallucinationRate`](../../../../agents/llm_eval_agent/judge.py#L24-L62) | **DeepEval 4.x scores Hallucination as agreement (higher is better)**; this wrapper reports 1 − score so both modes mean "contradiction rate" |
| [`DEFAULT_MODEL`](../../../../agents/llm_eval_agent/judge.py#L17) | free models change often; check `https://openrouter.ai/api/v1/models` |

Known real-mode behaviour: DeepEval Faithfulness treats *unsupported* (vs contradicted) claims as
faithful, so invented facts are caught by HallucinationRate (against contradicting context) and GEval, not Faithfulness.
