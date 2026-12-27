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

DEFAULT_MODEL = "meta-llama/llama-3.3-70b-instruct:free"


class MissingApiKeyError(RuntimeError):
    pass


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
        "hallucination": HallucinationMetric(threshold=thresholds["hallucination"], **common),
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
