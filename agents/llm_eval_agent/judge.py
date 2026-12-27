"""Real DeepEval metrics judged by an LLM via OpenRouter (any OpenAI-compatible endpoint)."""

from __future__ import annotations

import os

from deepeval.metrics import (
    AnswerRelevancyMetric,
    BaseMetric,
    FaithfulnessMetric,
    GEval,
    HallucinationMetric,
)
from deepeval.models import OpenRouterModel
from deepeval.test_case import SingleTurnParams

DEFAULT_MODEL = "z-ai/glm-5.3:free"


class MissingApiKeyError(RuntimeError):
    pass


class HallucinationRate(BaseMetric):
    """Share of ground-truth contexts the answer CONTRADICTS (lower is better).

    DeepEval 4.x scores HallucinationMetric the other way round: the share of contexts the
    output agrees with (higher is better). This wrapper runs the real DeepEval metric and reports
    the complement, so `hallucination` means the same thing in demo and real mode. It wraps rather
    than subclasses because DeepEval looks up its prompt templates by class name.
    """

    def __init__(self, max_rate: float, **kwargs) -> None:
        self.inner = HallucinationMetric(threshold=1 - max_rate, **kwargs)
        self.max_rate = self.threshold = max_rate
        self.score: float | None = None
        self.reason: str | None = None
        self.error: str | None = None
        self.success: bool | None = None
        self.async_mode = False
        self.strict_mode = False
        self.include_reason = False
        self.verbose_mode = False
        self.evaluation_model = self.inner.evaluation_model

    def measure(self, test_case, *args, **kwargs) -> float:  # type: ignore[override]
        agreement = self.inner.measure(test_case, *args, **kwargs)
        self.error = self.inner.error
        self.score = None if agreement is None else round(1 - agreement, 4)
        self.success = self.is_successful()
        return self.score  # type: ignore[return-value]

    async def a_measure(self, test_case, *args, **kwargs) -> float:  # type: ignore[override]
        return self.measure(test_case)

    def is_successful(self) -> bool:
        return self.error is None and self.score is not None and self.score <= self.max_rate

    @property
    def __name__(self) -> str:  # type: ignore[override]
        return "Hallucination (contradiction rate)"


def judge_model_name() -> str:
    return os.getenv("LLM_MODEL", DEFAULT_MODEL)


def make_judge() -> OpenRouterModel:
    api_key = os.getenv("LLM_API_KEY")
    if not api_key:
        raise MissingApiKeyError(
            "Real evaluation mode needs LLM_API_KEY (an OpenRouter key). "
            "Set it in .env, or run with --mode demo."
        )
    return OpenRouterModel(
        model=judge_model_name(),
        api_key=api_key,
        base_url=os.getenv("LLM_BASE_URL", "https://openrouter.ai/api/v1"),
        temperature=0,
    )


def real_metrics(judge: OpenRouterModel, thresholds: dict[str, float]) -> dict[str, BaseMetric]:
    # async_mode=False + include_reason=False keeps judge calls sequential and few,
    # which matters on rate-limited free models.
    common = {"model": judge, "async_mode": False, "include_reason": False}
    return {
        "answer_relevancy": AnswerRelevancyMetric(threshold=thresholds["answer_relevancy"], **common),
        "faithfulness": FaithfulnessMetric(threshold=thresholds["faithfulness"], **common),
        "hallucination": HallucinationRate(max_rate=thresholds["hallucination"], **common),
        "correctness": GEval(
            name="Correctness",
            criteria=(
                "Determine whether the actual output is factually consistent with the expected "
                "output. Penalise invented facts. An honest 'I don't know' is correct when the "
                "expected output is also a refusal."
            ),
            evaluation_params=[
                SingleTurnParams.INPUT,
                SingleTurnParams.ACTUAL_OUTPUT,
                SingleTurnParams.EXPECTED_OUTPUT,
            ],
            threshold=thresholds["correctness"],
            model=judge,
            async_mode=False,
        ),
    }
