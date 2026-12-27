from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

DEFAULT_DATASET = Path(__file__).resolve().parents[2] / "evaluations/datasets/acme_golden.json"


@dataclass(frozen=True)
class GoldenCase:
    id: str
    category: str
    input: str
    expected_output: str
    expected_facts: list[str]
    context: list[str]
    expected_verdict: Literal["pass", "fail"]
    real_mode_subset: bool = False


def load_dataset(path: Path = DEFAULT_DATASET) -> list[GoldenCase]:
    data = json.loads(path.read_text(encoding="utf-8"))
    cases = [GoldenCase(**case) for case in data["cases"]]
    ids = [c.id for c in cases]
    if len(ids) != len(set(ids)):
        raise ValueError(f"Duplicate case ids in {path}")
    return cases
