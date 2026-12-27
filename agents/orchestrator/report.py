"""Combined execution report (Markdown + JSON) across all agents."""

from __future__ import annotations

from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agents.orchestrator.steps import StepResult
from agents.orchestrator.tracking import write_json

ICONS = {"passed": "✅", "failed": "❌", "error": "⚠️"}


def overall_status(results: list[StepResult]) -> str:
    if not results:
        return "error"
    if any(r.status == "error" for r in results):
        return "error"
    return "passed" if all(r.status == "passed" for r in results) else "failed"


def write_combined_report(
    results: list[StepResult], out_dir: Path, meta: dict[str, Any]
) -> tuple[Path, Path]:
    status = overall_status(results)
    lines = [
        "# Combined Test Execution Report",
        "",
        f"- Generated: {datetime.now(UTC).strftime('%Y-%m-%d %H:%M:%S UTC')}",
        f"- Overall status: {ICONS.get(status, '')} **{status.upper()}**",
        *[f"- {k}: `{v}`" for k, v in meta.items()],
        "",
        "| Agent | Status | Duration | Result | MLflow run |",
        "|---|---|---|---|---|",
    ]
    for r in results:
        lines.append(f"| {r.name} | {ICONS[r.status]} {r.status} | {r.duration_s}s | {r.message} "
                     f"| `{r.mlflow_run_id or '-'}` |")

    ui = next((r for r in results if r.name == "ui" and r.data), None)
    if ui:
        d = ui.data
        lines += ["", "## UI Test Agent (Playwright)", "",
                  f"Total {d['total']} · passed {d['passed']} · failed {d['failed']} · "
                  f"skipped {d['skipped']} · flaky {d['flaky']} · {d['duration_ms'] / 1000:.1f}s"]
        lines += [f"- ❌ [{f['category']}] {f['title']}: {f['hint']}" for f in d["failures"]]
        lines += [f"- ⚠️ flaky: {t}" for t in d["flaky_tests"]]

    llm = next((r for r in results if r.name == "llm" and r.data), None)
    if llm:
        d = llm.data
        suffix = " [heuristic]" if d["judge"] == "heuristic" else ""
        lines += ["", f"## LLM Evaluation Agent (DeepEval, {d['mode']} mode, judge `{d['judge']}`)", "",
                  "| Metric | Mean |", "|---|---|",
                  *[f"| {k}{suffix} | {v} |" for k, v in d["aggregate"].items()], ""]
        flagged = [c for c in d["cases"] if c["verdict"] == "fail"]
        if flagged:
            lines.append("Issues detected in chatbot answers:")
            lines += [f"- `{c['id']}` ({c['category']}): \"{(c['actual_output'] or '')[:120]}\""
                      for c in flagged]

    out_dir.mkdir(parents=True, exist_ok=True)
    md_path, json_path = out_dir / "combined_report.md", out_dir / "combined_report.json"
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    write_json(json_path, {"status": status, "meta": meta,
                           "steps": [{**asdict(r), "data": None} for r in results]})
    return md_path, json_path
