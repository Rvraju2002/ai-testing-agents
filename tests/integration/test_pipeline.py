"""Integration: orchestrator starts the real demo app, runs the eval agent, logs to MLflow."""

from pathlib import Path

import mlflow

from agents.orchestrator.__main__ import orchestrate
from agents.orchestrator.app_manager import is_healthy

APP_URL = "http://127.0.0.1:8011"  # separate port so a locally running app is not reused


def test_llm_pipeline_end_to_end(tmp_path: Path) -> None:
    uri = f"sqlite:///{tmp_path / 'mlruns.db'}"
    status, results = orchestrate("llm", "demo", APP_URL, tmp_path / "reports", uri)

    assert status == "passed", results
    assert not is_healthy(APP_URL), "orchestrator must stop the app it started"
    mlflow.set_tracking_uri(uri)
    run = mlflow.search_runs(experiment_names=["llm-evaluation"], output_format="list")[0]
    assert run.data.params["judge"] == "heuristic"
    assert run.data.tags["metric_type"] == "heuristic"
    for metric in ("answer_relevancy", "faithfulness", "hallucination_score", "correctness_score",
                   "evaluation_duration"):
        assert metric in run.data.metrics
    assert run.data.metrics["issues_detected"] == 2
    assert (tmp_path / "reports/llm/eval_report.md").exists()
