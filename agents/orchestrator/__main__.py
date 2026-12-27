"""CLI: python -m agents.orchestrator --only all|ui|llm --eval-mode demo|real"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from agents.orchestrator import tracking
from agents.orchestrator.app_manager import AppManager
from agents.orchestrator.report import overall_status, write_combined_report
from agents.orchestrator.steps import StepResult, llm_step, run_step, ui_step

logger = logging.getLogger("orchestrator")


def orchestrate(
    only: str,
    eval_mode: str,
    app_url: str,
    report_root: Path,
    tracking_uri: str | None = None,
    ui_fn: Callable[[], StepResult] | None = None,
    llm_fn: Callable[[], StepResult] | None = None,
    app_manager: Callable[[str], AppManager] = AppManager,
    video: str = "retain-on-failure",
) -> tuple[str, list[StepResult]]:
    ui_dir, llm_dir = report_root / "ui", report_root / "llm"
    ui_fn = ui_fn or (lambda: ui_step(app_url, ui_dir, video=video))
    llm_fn = llm_fn or (lambda: llm_step(app_url, eval_mode, llm_dir))
    uri = tracking.configure(tracking_uri)
    meta = {"scope": only, "eval_mode": eval_mode, "app_url": app_url, "mlflow_tracking_uri": uri}

    results: list[StepResult] = []
    parent_id = tracking.start_orchestrator_run(
        f"run-{datetime.now():%Y%m%d-%H%M%S}", {"scope": only, "eval_mode": eval_mode})
    try:
        try:
            manager = app_manager(app_url)
            manager.__enter__()
        except Exception as exc:
            results.append(StepResult("demo-app", "error", message=str(exc)))
            manager = None
        if manager is not None:
            try:
                if only in ("all", "ui"):
                    results.append(_run_and_log("ui", ui_fn, ui_dir, parent_id))
                if only in ("all", "llm"):
                    results.append(_run_and_log("llm", llm_fn, llm_dir, parent_id))
            finally:
                manager.__exit__(None, None, None)
    finally:
        status = overall_status(results)
        md, js = write_combined_report(results, report_root, {**meta, "orchestrator_run_id": parent_id})
        metrics = {f"{r.name}_passed": float(r.status == "passed") for r in results}
        metrics.update({f"{r.name}_duration": r.duration_s for r in results})
        tags = {f"{r.name}_run_id": r.mlflow_run_id for r in results if r.mlflow_run_id}
        tracking.end_orchestrator_run(status, metrics, tags, [md, js])
    return status, results


def _run_and_log(name: str, fn: Callable[[], StepResult], report_dir: Path, parent_id: str) -> StepResult:
    result = run_step(name, fn)
    logger.info("%s: %s %s", name, result.status, result.message)
    if not result.data:
        return result
    try:  # a tracking failure must not lose the test results already collected
        log = tracking.log_ui_run if name == "ui" else tracking.log_eval_run
        result.mlflow_run_id = log(result.data, report_dir, parent_id, result.status)
    except Exception as exc:
        logger.exception("MLflow logging failed for %s", name)
        result.message += f" (MLflow logging failed: {exc})"
    return result


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Test Orchestrator")
    parser.add_argument("--only", choices=["all", "ui", "llm"], default="all")
    parser.add_argument("--eval-mode", choices=["demo", "real"], default="demo")
    parser.add_argument("--app-url", default=os.getenv("APP_URL", "http://127.0.0.1:8000"))
    parser.add_argument("--reports", type=Path, default=Path("reports"))
    parser.add_argument("--video", default="retain-on-failure",
                        help="Playwright video mode: on | off | retain-on-failure")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    for noisy in ("httpx", "alembic", "mlflow"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    if args.eval_mode == "real" and args.only in ("all", "llm") and not os.getenv("LLM_API_KEY"):
        print("ERROR: --eval-mode real needs LLM_API_KEY (an OpenRouter key) in .env. "
              "Use --eval-mode demo for the key-free heuristic mode.", file=sys.stderr)
        return 2

    status, results = orchestrate(args.only, args.eval_mode, args.app_url, args.reports,
                                  video=args.video)
    print("\n" + "=" * 64)
    print(f" AI Testing Agents — overall status: {status.upper()}")
    print("=" * 64)
    for r in results:
        print(f" {r.name:<9} {r.status:<7} {r.duration_s:>6}s  {r.message}")
    print(f"\n Combined report: {args.reports / 'combined_report.md'}")
    print(" MLflow UI:       make mlflow  →  http://127.0.0.1:5000")
    return 0 if status == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
