"""CLI: python -m agents.llm_eval_agent --mode demo|real"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from agents.llm_eval_agent.judge import MissingApiKeyError
from agents.llm_eval_agent.runner import run_evaluation

EXIT_OK, EXIT_FAILED, EXIT_CONFIG = 0, 1, 2


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    parser = argparse.ArgumentParser(description="LLM Evaluation Agent (DeepEval)")
    parser.add_argument("--mode", choices=["demo", "real"], default="demo",
                        help="demo = heuristic metrics, no key; real = DeepEval LLM judge")
    parser.add_argument("--app-url", default=os.getenv("APP_URL", "http://127.0.0.1:8000"))
    parser.add_argument("--out", type=Path, default=Path("reports/llm"))
    parser.add_argument("--limit", type=int, default=None,
                        help="evaluate only the first N cases (real mode defaults to a small subset)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    try:
        report = run_evaluation(args.mode, args.app_url, args.out, limit=args.limit)
    except MissingApiKeyError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return EXIT_CONFIG

    s = report["summary"]
    label = " [heuristic]" if report["judge"] == "heuristic" else ""
    print(f"\nLLM Eval Agent ({report['mode']} mode, judge={report['judge']})")
    for name, value in report["aggregate"].items():
        print(f"  {name}{label}: {value}")
    print(f"  cases: {s['total']} · as expected: {s['as_expected']} · unexpected: {s['unexpected']}"
          f" · errors: {s['errors']} · issues detected: {s['detected_issues']}")
    print(f"  status: {report['status'].upper()}  → {args.out}/eval_report.md")
    return EXIT_OK if report["status"] == "passed" else EXIT_FAILED


if __name__ == "__main__":
    sys.exit(main())
