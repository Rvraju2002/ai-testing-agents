"""MLflow Tracking Agent: one experiment per agent plus an orchestrator experiment linking them.

MLflow nests runs only inside one experiment, so cross-experiment links are tags:
child runs carry `orchestrator_run_id`; the orchestrator run carries `ui_run_id` / `llm_run_id`.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import mlflow

EXPERIMENTS = {"ui": "ui-automation", "llm": "llm-evaluation", "orchestrator": "orchestrator"}
DEFAULT_TRACKING_URI = "sqlite:///mlruns.db"
EXPERIMENT_KIND_TAG, EXPERIMENT_KIND = "mlflow.experimentKind", "custom_model_development"


def configure(tracking_uri: str | None = None) -> str:
    uri = tracking_uri or os.getenv("MLFLOW_TRACKING_URI") or DEFAULT_TRACKING_URI
    mlflow.set_tracking_uri(uri)
    return uri


def _experiment_id(key: str) -> str:
    name = EXPERIMENTS[key]
    existing = mlflow.get_experiment_by_name(name)
    experiment_id = existing.experiment_id if existing else mlflow.create_experiment(name)
    if not existing or EXPERIMENT_KIND_TAG not in existing.tags:
        # Makes the MLflow 3 UI open these experiments in the runs table (not the GenAI view).
        mlflow.MlflowClient().set_experiment_tag(experiment_id, EXPERIMENT_KIND_TAG, EXPERIMENT_KIND)
    return experiment_id


def start_orchestrator_run(run_name: str, params: dict[str, Any]) -> str:
    run = mlflow.start_run(experiment_id=_experiment_id("orchestrator"), run_name=run_name)
    mlflow.log_params(params)
    return run.info.run_id


def end_orchestrator_run(
    status: str, metrics: dict[str, float], tags: dict[str, str], artifacts: list[Path]
) -> None:
    mlflow.log_metrics(metrics)
    mlflow.set_tags({**tags, "overall_status": status})
    for path in artifacts:
        if path.exists():
            mlflow.log_artifact(str(path))
    mlflow.end_run(status="FINISHED" if status == "passed" else "FAILED")


def _child_run(key: str, run_name: str, parent_id: str | None):
    tags = {"orchestrator_run_id": parent_id} if parent_id else {}
    return mlflow.start_run(
        experiment_id=_experiment_id(key), run_name=run_name, nested=True, tags=tags
    )


def log_ui_run(summary: dict[str, Any], report_dir: Path, parent_id: str | None, status: str) -> str:
    with _child_run("ui", "playwright-ui-tests", parent_id) as run:
        mlflow.log_params({"framework": "playwright", "browser": "chromium", "retries": 1})
        mlflow.log_metrics({
            "total_tests": summary["total"],
            "passed_tests": summary["passed"],
            "failed_tests": summary["failed"],
            "skipped_tests": summary["skipped"],
            "flaky_tests": summary["flaky"],
            "pass_rate": summary["pass_rate"],
            "execution_duration": summary["duration_ms"] / 1000,
        })
        mlflow.set_tag("status", status)
        for name in ("summary.json", "results.json"):
            if (report_dir / name).exists():
                mlflow.log_artifact(str(report_dir / name))
        if (report_dir / "html").is_dir():
            mlflow.log_artifacts(str(report_dir / "html"), artifact_path="playwright-report")
        return run.info.run_id


def log_eval_run(report: dict[str, Any], report_dir: Path, parent_id: str | None, status: str) -> str:
    with _child_run("llm", f"deepeval-{report['mode']}", parent_id) as run:
        mlflow.log_params({
            "mode": report["mode"],
            "judge": report["judge"],
            "cases": report["summary"]["total"],
            **{f"threshold_{k}": v for k, v in report["thresholds"].items()},
        })
        mlflow.set_tags({"status": status, "judge": report["judge"],
                         "metric_type": "heuristic" if report["judge"] == "heuristic" else "llm-judge"})
        metrics = {k: v for k, v in report["aggregate"].items() if v is not None}
        mlflow.log_metrics({
            **metrics,
            "evaluation_duration": report["duration_s"],
            "cases_as_expected": report["summary"]["as_expected"],
            "issues_detected": report["summary"]["detected_issues"],
            "eval_errors": report["summary"]["errors"],
        })
        rows = report["cases"]
        mlflow.log_table(
            data={
                "id": [c["id"] for c in rows],
                "category": [c["category"] for c in rows],
                "input": [c["input"] for c in rows],
                "actual_output": [c["actual_output"] or "" for c in rows],
                **{k: [c["scores"].get(k) for c in rows]
                   for k in ("answer_relevancy", "faithfulness", "hallucination", "correctness")},
                "verdict": [c["verdict"] or "error" for c in rows],
                "expected_verdict": [c["expected_verdict"] for c in rows],
            },
            artifact_file="eval_cases.json",
        )
        for name in ("eval_results.json", "eval_report.md"):
            if (report_dir / name).exists():
                mlflow.log_artifact(str(report_dir / name))
        return run.info.run_id


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
