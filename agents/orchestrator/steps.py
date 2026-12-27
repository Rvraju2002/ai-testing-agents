"""Each agent run is a step. A step never raises: failures become StepResult(status='error')."""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from agents.llm_eval_agent.runner import run_evaluation

logger = logging.getLogger("orchestrator.steps")
REPO_ROOT = Path(__file__).resolve().parents[2]
UI_AGENT_DIR = REPO_ROOT / "agents/ui-test-agent"

Status = Literal["passed", "failed", "error"]


@dataclass
class StepResult:
    name: str
    status: Status
    duration_s: float = 0.0
    data: dict[str, Any] = field(default_factory=dict)
    message: str = ""
    mlflow_run_id: str | None = None


def run_step(name: str, fn: Callable[[], StepResult]) -> StepResult:
    started = time.perf_counter()
    try:
        result = fn()
    except Exception as exc:
        logger.exception("Step %s crashed", name)
        result = StepResult(name=name, status="error", message=f"{type(exc).__name__}: {exc}")
    result.duration_s = round(time.perf_counter() - started, 2)
    return result


CommandRunner = Callable[[list[str], Path, dict[str, str]], int]


def subprocess_runner(cmd: list[str], cwd: Path, env: dict[str, str]) -> int:
    return subprocess.run(cmd, cwd=cwd, env={**os.environ, **env}, check=False).returncode


def ui_step(app_url: str, report_dir: Path, runner: CommandRunner = subprocess_runner,
            video: str = "retain-on-failure") -> StepResult:
    report_dir = report_dir.resolve()  # Playwright runs from the agent dir; paths must be absolute
    if report_dir.exists():
        shutil.rmtree(report_dir)  # never report stale results from a previous run
    npx = shutil.which("npx") or "npx"
    exit_code = runner([npx, "playwright", "test"], UI_AGENT_DIR,
                       {"APP_URL": app_url, "PW_VIDEO": video, "PW_REPORT_DIR": str(report_dir)})
    if not (report_dir / "results.json").exists():
        return StepResult("ui", "error", message=f"Playwright produced no report (exit {exit_code})")
    runner(["node", "scripts/summarize.ts", str(report_dir)], UI_AGENT_DIR, {})
    summary = json.loads((report_dir / "summary.json").read_text(encoding="utf-8"))
    status: Status = "passed" if summary["failed"] == 0 and exit_code == 0 else "failed"
    message = f"{summary['passed']}/{summary['total']} passed, {summary['flaky']} flaky"
    return StepResult("ui", status, data=summary, message=message)


def llm_step(app_url: str, mode: str, report_dir: Path) -> StepResult:
    report = run_evaluation(mode, app_url, report_dir)
    s = report["summary"]
    message = (f"{s['as_expected']}/{s['total']} cases as expected, "
               f"{s['detected_issues']} issues detected, judge={report['judge']}")
    status: Status = "passed" if report["status"] == "passed" else "failed"
    return StepResult("llm", status, data=report, message=message)
