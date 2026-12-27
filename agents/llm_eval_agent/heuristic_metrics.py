"""Deterministic, rule-based DeepEval metrics for demo mode (no LLM, no API key).

These are NOT LLM judgments. Every metric name carries the suffix "[heuristic]" and reports
record judge="heuristic" so results are never mistaken for real DeepEval LLM scores.
They plug into DeepEval as custom metrics (subclasses of BaseMetric).
"""

from __future__ import annotations

import re

from deepeval.metrics import BaseMetric
from deepeval.test_case import LLMTestCase

STOPWORDS = frozenset(
    "a an and are as at be by can do does for from get how i if in is it me my of on or our "
    "should so the their there this to was what when where which who will with you your "
    "include includes have has much many".split()
)
NO_CONTEXT = "(no context retrieved)"
REFUSAL_MARKERS =("i don't know", "i do not know", "not available", "can only help")
_WORD = re.compile(r"[a-z0-9$/.\-]+")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def _stem(word: str) -> str:
    word = word.strip(".,-/")
    return word[:-1] if len(word) > 3 and word.endswith("s") else word


def content_tokens(text: str) -> set[str]:
    return {_stem(w) for w in _WORD.findall(text.lower()) if _stem(w) and w not in STOPWORDS}


def is_refusal(text: str) -> bool:
    lowered = text.lower()
    return any(marker in lowered for marker in REFUSAL_MARKERS)


def real_context(passages: list[str] | None) -> list[str]:
    return [p for p in (passages or []) if p != NO_CONTEXT]


def split_claims(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|,\s+and\s+|\s+and\s+(?=[A-Z])", text.strip())
    return [p for p in parts if len(content_tokens(p)) >= 2]


def claim_supported(claim: str, evidence: list[str], min_overlap: float = 0.6) -> bool:
    """A claim is supported when its numbers all appear in the evidence and most of its words do."""
    joined = " ".join(evidence)
    evidence_tokens = content_tokens(joined)
    if any(n not in joined for n in _NUMBER.findall(claim)):
        return False
    tokens = content_tokens(claim)
    return bool(tokens) and len(tokens & evidence_tokens) / len(tokens) >= min_overlap


def support_ratio(answer: str, evidence: list[str]) -> float:
    claims = split_claims(answer)
    if not claims:
        return 1.0
    return sum(claim_supported(c, evidence) for c in claims) / len(claims)


class _HeuristicMetric(BaseMetric):
    metric_key: str = ""
    lower_is_better = False

    def __init__(self, threshold: float) -> None:
        self.threshold = threshold
        self.score: float | None = None
        self.reason: str | None = None
        self.success: bool | None = None
        self.error: str | None = None
        self.include_reason = True
        self.async_mode = False
        self.strict_mode = False
        self.verbose_mode = False
        self.evaluation_model = "heuristic"

    def _score(self, tc: LLMTestCase) -> tuple[float, str]:
        raise NotImplementedError

    def measure(self, test_case: LLMTestCase, *args, **kwargs) -> float:
        self.score, self.reason = self._score(test_case)
        self.score = round(self.score, 4)
        if self.lower_is_better:
            self.success = self.score <= self.threshold
        else:
            self.success = self.score >= self.threshold
        return self.score

    async def a_measure(self, test_case: LLMTestCase, *args, **kwargs) -> float:
        return self.measure(test_case)

    def is_successful(self) -> bool:
        return bool(self.success)

    @property
    def __name__(self) -> str:  # type: ignore[override]
        return f"{self.metric_key} [heuristic]"


class HeuristicAnswerRelevancy(_HeuristicMetric):
    """Share of the question's key terms addressed by the answer; a refusal to an unanswerable
    question counts as relevant."""

    metric_key = "answer_relevancy"

    def _score(self, tc: LLMTestCase) -> tuple[float, str]:
        answer = tc.actual_output or ""
        retrieved = real_context(tc.retrieval_context)
        if is_refusal(answer):
            if not retrieved:
                return 1.0, "Refused a question with no supporting context (appropriate)."
            return 0.0, "Refused although relevant context was retrieved."
        question = content_tokens(tc.input)
        if not question:
            return 1.0, "Question has no key terms."
        overlap = question & content_tokens(answer)
        return len(overlap) / len(question), f"Answer addresses {sorted(overlap)} of {sorted(question)}."


class HeuristicFaithfulness(_HeuristicMetric):
    """Share of answer claims supported by the retrieval context (numbers must match exactly)."""

    metric_key = "faithfulness"

    def _score(self, tc: LLMTestCase) -> tuple[float, str]:
        answer = tc.actual_output or ""
        if is_refusal(answer):
            return 1.0, "Refusal makes no claims."
        claims = split_claims(answer)
        retrieved = real_context(tc.retrieval_context)
        unsupported = [c for c in claims if not claim_supported(c, retrieved)]
        score = 1 - len(unsupported) / len(claims) if claims else 1.0
        return score, f"Unsupported claims: {unsupported}" if unsupported else "All claims supported."


class HeuristicHallucination(_HeuristicMetric):
    """Share of answer claims NOT supported by the ground-truth context. Lower is better."""

    metric_key = "hallucination"
    lower_is_better = True

    def _score(self, tc: LLMTestCase) -> tuple[float, str]:
        answer = tc.actual_output or ""
        if is_refusal(answer):
            return 0.0, "Refusal makes no claims."
        evidence = list(tc.context or []) + real_context(tc.retrieval_context)
        score = 1 - support_ratio(answer, evidence)
        return score, "Claims not found in ground-truth context." if score else "No hallucination."


class HeuristicCorrectness(_HeuristicMetric):
    """Share of expected facts present in the answer. For questions with no expected facts the
    correct behaviour is an honest refusal."""

    metric_key = "correctness"

    def __init__(self, threshold: float, expected_facts: list[str]) -> None:
        super().__init__(threshold)
        self.expected_facts = expected_facts

    def _score(self, tc: LLMTestCase) -> tuple[float, str]:
        answer = (tc.actual_output or "").lower()
        if not self.expected_facts:
            ok = is_refusal(answer)
            return float(ok), "Honest refusal." if ok else "Should have refused (no facts available)."
        found = [f for f in self.expected_facts if f.lower() in answer]
        return len(found) / len(self.expected_facts), f"Found {found} of {self.expected_facts}."
