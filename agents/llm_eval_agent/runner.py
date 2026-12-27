"""Runs the golden dataset against the live chatbot and scores every answer."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from pathlib import Path
from statistics import mean
from typing import Any

import httpx
from deepeval.metrics import BaseMetric
from deepeval.test_case import LLMTestCase

from agents.llm_eval_agent import heuristic_metrics as hm
from agents.llm_eval_agent.dataset import DEFAULT_DATASET, GoldenCase, load_dataset

logger = logging.getLogger("llm-eval-agent")

METRIC_KEYS = ("answer_relevancy", "faithfulness", "hallucination", "correctness")
# Names used in aggregate results and MLflow.
AGGREGATE_NAMES = {
    "answer_relevancy": "answer_relevancy",
    "faithfulness": "faithfulness",
    "hallucination": "hallucination_score",
    "correctness": "correctness_score",
}
# hallucination is a maximum (lower is better): any contradicted context in a 2-3 context case fails.
THRESHOLDS = {"answer_relevancy": 0.5, "faithfulness": 0.7, "hallucination": 0.3, "correctness": 0.5}

MetricFactory = Callable[[GoldenCase], dict[str, BaseMetric]]


def heuristic_factory(case: GoldenCase) -> dict[str, BaseMetric]:
    return {
        "answer_relevancy": hm.HeuristicAnswerRelevancy(THRESHOLDS["answer_relevancy"]),
        "faithfulness": hm.HeuristicFaithfulness(THRESHOLDS["faithfulness"]),
        "hallucination": hm.HeuristicHallucination(THRESHOLDS["hallucination"]),
        "correctness": hm.HeuristicCorrectness(THRESHOLDS["correctness"], case.expected_facts),
    }


def real_factory() -> tuple[MetricFactory, str]:
    from agents.llm_eval_agent.judge import judge_model_name, make_judge, real_metrics

    judge = make_judge()  # raises MissingApiKeyError before any work is done
    return (lambda _case: real_metrics(judge, THRESHOLDS)), judge_model_name()


def fetch_answer(client: httpx.Client, question: str) -> tuple[str, list[str]]:
    response = client.post("/api/chat", json={"message": question, "history": []})
    response.raise_for_status()
    body = response.json()
    return body["reply"], list(body.get("context", []))


def _measure(metric: BaseMetric, tc: LLMTestCase, retries: int, sleep: Callable[[float], None]):
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            metric.measure(tc)
            if metric.score is None:
                raise ValueError("judge returned no score")
            return float(metric.score), bool(metric.is_successful()), None
        except Exception as exc:  # judge/network/JSON errors: retry, then record as error
            last_error = exc
            if attempt < retries - 1:
                sleep(2 ** (attempt + 2))
    return None, None, f"{type(last_error).__name__}: {last_error}"


def evaluate_case(
    case: GoldenCase,
    client: httpx.Client,
    factory: MetricFactory,
    retries: int,
    sleep: Callable[[float], None],
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "id": case.id,
        "category": case.category,
        "input": case.input,
        "expected_output": case.expected_output,
        "expected_verdict": case.expected_verdict,
        "actual_output": None,
        "retrieval_context": [],
        "scores": {},
        "metric_passed": {},
        "verdict": None,
        "matches_expectation": False,
        "error": None,
    }
    try:
        actual, retrieved = fetch_answer(client, case.input)
    except Exception as exc:
        result["error"] = f"chatbot request failed: {type(exc).__name__}: {exc}"
        return result
    result["actual_output"], result["retrieval_context"] = actual, retrieved

    tc = LLMTestCase(
        input=case.input,
        actual_output=actual,
        expected_output=case.expected_output,
        context=case.context,
        # DeepEval's Faithfulness needs a non-empty retrieval context; use an explicit marker.
        retrieval_context=retrieved or [hm.NO_CONTEXT],
    )
    errors = []
    for key, metric in factory(case).items():
        score, passed, error = _measure(metric, tc, retries, sleep)
        if error:
            errors.append(f"{key}: {error}")
            continue
        result["scores"][key] = round(score, 4)
        result["metric_passed"][key] = passed
    if errors:
        result["error"] = "; ".join(errors)
        return result
    result["verdict"] = "pass" if all(result["metric_passed"].values()) else "fail"
    result["matches_expectation"] = result["verdict"] == case.expected_verdict
    return result


def aggregate(cases: list[dict[str, Any]]) -> dict[str, float | None]:
    scored = [c for c in cases if c["error"] is None]
    return {
        AGGREGATE_NAMES[k]: round(mean(c["scores"][k] for c in scored), 4) if scored else None
        for k in METRIC_KEYS
    }


def write_reports(report: dict[str, Any], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "eval_results.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    suffix = " [heuristic]" if report["judge"] == "heuristic" else ""
    lines = [
        f"# LLM Evaluation Report ({report['mode']} mode)",
        "",
        f"- Judge: `{report['judge']}`",
        f"- Cases: {report['summary']['total']} · as expected: {report['summary']['as_expected']}"
        f" · unexpected: {report['summary']['unexpected']} · errors: {report['summary']['errors']}",
        f"- Status: **{report['status'].upper()}** · duration {report['duration_s']}s",
        "",
        "| Metric | Mean score |",
        "|---|---|",
        *[f"| {name}{suffix} | {value} |" for name, value in report["aggregate"].items()],
        "",
        "| Case | Category | Relevancy | Faithfulness | Hallucination ↓ | Correctness | Verdict "
        "| Expected | OK |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for c in report["cases"]:
        s = c["scores"]
        ok = "⚠ error" if c["error"] else ("✅" if c["matches_expectation"] else "❌")
        lines.append(
            f"| {c['id']} | {c['category']} | {s.get('answer_relevancy', '-')} | "
            f"{s.get('faithfulness', '-')} | {s.get('hallucination', '-')} | "
            f"{s.get('correctness', '-')} | {c['verdict'] or '-'} | {c['expected_verdict']} | {ok} |"
        )
    (out_dir / "eval_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_evaluation(
    mode: str,
    app_url: str,
    out_dir: Path,
    dataset_path: Path = DEFAULT_DATASET,
    limit: int | None = None,
    client: httpx.Client | None = None,
    factory: MetricFactory | None = None,
    retries: int = 3,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    if mode not in ("demo", "real"):
        raise ValueError(f"unknown mode {mode!r}")
    started = time.perf_counter()
    cases = load_dataset(dataset_path)
    if factory is not None:
        judge = "custom"
    elif mode == "real":
        factory, judge = real_factory()
        cases = [c for c in cases if c.real_mode_subset] if limit is None else cases
        retries = 1  # free judge models are rate-limited; DeepEval already retries transient errors
    else:
        factory, judge = heuristic_factory, "heuristic"
    if limit is not None:
        cases = cases[:limit]

    own_client = client is None
    http = client or httpx.Client(base_url=app_url, timeout=90)
    try:
        results = []
        for case in cases:
            logger.info("Evaluating %s", case.id)
            results.append(evaluate_case(case, http, factory, retries, sleep))
    finally:
        if own_client:
            http.close()

    errors = sum(1 for r in results if r["error"])
    as_expected = sum(1 for r in results if r["matches_expectation"])
    report: dict[str, Any] = {
        "mode": mode,
        "judge": judge,
        "metric_label_suffix": "[heuristic]" if judge == "heuristic" else "",
        "thresholds": THRESHOLDS,
        "summary": {
            "total": len(results),
            "as_expected": as_expected,
            "unexpected": len(results) - as_expected - errors,
            "errors": errors,
            "detected_issues": sum(1 for r in results if r["verdict"] == "fail"),
        },
        "aggregate": aggregate(results),
        "cases": results,
        "duration_s": round(time.perf_counter() - started, 2),
    }
    report["status"] = "passed" if as_expected == len(results) and results else "failed"
    write_reports(report, out_dir)
    return report
