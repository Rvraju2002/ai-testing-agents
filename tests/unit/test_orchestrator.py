from pathlib import Path

import mlflow
import pytest

from agents.orchestrator import app_manager
from agents.orchestrator.__main__ import orchestrate
from agents.orchestrator.report import overall_status
from agents.orchestrator.steps import StepResult, ui_step

UI_SUMMARY = {"total": 3, "passed": 3, "failed": 0, "skipped": 0, "flaky": 0, "duration_ms": 1200,
              "pass_rate": 1.0, "flaky_tests": [], "failures": []}


class FakeApp:
    def __init__(self, url: str) -> None:
        self.url = url

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return None


def tracking_uri(tmp_path: Path) -> str:
    return f"sqlite:///{tmp_path / 'mlruns.db'}"


def runs(uri: str, experiment: str):
    mlflow.set_tracking_uri(uri)
    return mlflow.search_runs(experiment_names=[experiment], output_format="list")


def test_reuses_running_app(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(app_manager, "is_healthy", lambda *_a, **_k: True)
    started = []
    monkeypatch.setattr(app_manager.subprocess, "Popen", lambda *a, **k: started.append(a))
    with app_manager.AppManager("http://127.0.0.1:8000") as manager:
        assert manager.reused
    assert started == []


def test_step_failure_isolated(tmp_path: Path) -> None:
    def broken_ui() -> StepResult:
        raise RuntimeError("playwright crashed")

    llm_called = []

    def fake_llm() -> StepResult:
        llm_called.append(True)
        return StepResult("llm", "passed", message="ok")

    uri = tracking_uri(tmp_path)
    status, results = orchestrate("all", "demo", "http://x", tmp_path / "reports", uri,
                                  ui_fn=broken_ui, llm_fn=fake_llm, app_manager=FakeApp)
    assert [r.status for r in results] == ["error", "passed"]
    assert "playwright crashed" in results[0].message
    assert llm_called == [True]
    assert status == "error"
    report = (tmp_path / "reports/combined_report.md").read_text()
    assert "playwright crashed" in report
    parent = runs(uri, "orchestrator")[0]
    assert parent.data.tags["overall_status"] == "error"


def test_ui_results_logged_to_mlflow_and_linked(tmp_path: Path) -> None:
    uri = tracking_uri(tmp_path)
    status, results = orchestrate("ui", "demo", "http://x", tmp_path / "reports", uri,
                                  ui_fn=lambda: StepResult("ui", "passed", data=UI_SUMMARY),
                                  app_manager=FakeApp)
    assert status == "passed"
    ui_run = runs(uri, "ui-automation")[0]
    assert ui_run.data.metrics["total_tests"] == 3
    assert ui_run.data.metrics["execution_duration"] == 1.2
    parent = runs(uri, "orchestrator")[0]
    assert ui_run.data.tags["orchestrator_run_id"] == parent.info.run_id
    assert parent.data.tags["ui_run_id"] == ui_run.info.run_id
    experiment = mlflow.get_experiment_by_name("ui-automation")
    assert experiment.tags["mlflow.experimentKind"] == "custom_model_development"


def test_app_start_failure_still_reports(tmp_path: Path) -> None:
    class BrokenApp(FakeApp):
        def __enter__(self):
            raise RuntimeError("port in use")

    status, results = orchestrate("all", "demo", "http://x", tmp_path / "r", tracking_uri(tmp_path),
                                  app_manager=BrokenApp)
    assert status == "error"
    assert results[0].name == "demo-app" and "port in use" in results[0].message
    assert (tmp_path / "r/combined_report.md").exists()


def test_ui_step_without_report_is_error(tmp_path: Path) -> None:
    result = ui_step("http://x", tmp_path / "ui", runner=lambda *_a: 1)
    assert result.status == "error"
    assert "no report" in result.message


def test_ui_step_passes_absolute_report_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    seen: list[dict[str, str]] = []

    def runner(cmd, cwd, env):
        seen.append({"cmd": " ".join(cmd), **env})
        return 1

    ui_step("http://x", Path("reports/ui"), runner=runner)
    assert Path(seen[0]["PW_REPORT_DIR"]).is_absolute()
    assert seen[0]["PW_REPORT_DIR"] == str(tmp_path / "reports/ui")


def test_overall_status() -> None:
    assert overall_status([StepResult("a", "passed"), StepResult("b", "failed")]) == "failed"
    assert overall_status([]) == "error"


def test_real_mode_without_key_fails_fast(monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    from agents.orchestrator import __main__ as orch_main

    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setattr(orch_main, "load_dotenv", lambda: None)
    monkeypatch.setattr(orch_main, "orchestrate", lambda *a, **k: pytest.fail("must not start"))
    assert orch_main.main(["--only", "llm", "--eval-mode", "real"]) == 2
    assert "LLM_API_KEY" in capsys.readouterr().err
