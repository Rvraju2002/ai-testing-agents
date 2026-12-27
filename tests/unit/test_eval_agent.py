import json
from pathlib import Path

import pytest
from deepeval.metrics import BaseMetric
from deepeval.models import DeepEvalBaseLLM
from deepeval.test_case import LLMTestCase
from fastapi.testclient import TestClient

from agents.llm_eval_agent import heuristic_metrics as hm
from agents.llm_eval_agent.__main__ import EXIT_CONFIG, main
from agents.llm_eval_agent.dataset import load_dataset
from agents.llm_eval_agent.runner import heuristic_factory, run_evaluation
from app.kb import HALLUCINATED_REPLY, UNKNOWN_REPLY
from app.main import app

CONTEXT = ["Acme Cloud offers two plans: Free ($0/month) and Pro ($12 per user per month)."]


def tc(answer: str, question: str = "How much does Pro cost?", context=CONTEXT) -> LLMTestCase:
    return LLMTestCase(input=question, actual_output=answer, context=context,
                       retrieval_context=context or [hm.NO_CONTEXT])


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("CHAT_MODE", "demo")
    return TestClient(app)


def test_faithful_answer_scores_high() -> None:
    m = hm.HeuristicFaithfulness(0.7)
    assert m.measure(tc("The Pro plan costs $12 per user per month.")) == 1.0
    assert m.is_successful()


def test_wrong_number_is_unfaithful() -> None:
    m = hm.HeuristicFaithfulness(0.7)
    assert m.measure(tc("The Pro plan costs $99 per user per month.")) == 0.0
    assert not m.is_successful()


def test_hallucinated_answer_scores_high_hallucination() -> None:
    m = hm.HeuristicHallucination(0.5)
    company = ["Acme Cloud is a file storage and collaboration service."]
    score = m.measure(tc(HALLUCINATED_REPLY, "Who is the founder?", company))
    assert score > 0.5
    assert not m.is_successful()


def test_refusal_is_not_hallucination_and_is_relevant_without_context() -> None:
    assert hm.HeuristicHallucination(0.5).measure(tc(UNKNOWN_REPLY)) == 0.0
    relevancy = hm.HeuristicAnswerRelevancy(0.5)
    assert relevancy.measure(tc(UNKNOWN_REPLY, "weather in London?", context=[])) == 1.0


def test_correctness_counts_expected_facts() -> None:
    m = hm.HeuristicCorrectness(0.5, ["5 GB", "1 TB"])
    assert m.measure(tc("Free has 5 GB.")) == 0.5


def test_metric_names_are_labelled_heuristic() -> None:
    case = load_dataset()[0]
    for metric in heuristic_factory(case).values():
        assert metric.__name__.endswith("[heuristic]")


def test_demo_run_catches_planted_hallucinations(client: TestClient, tmp_path: Path) -> None:
    report = run_evaluation("demo", "http://testserver", tmp_path, client=client)
    by_id = {c["id"]: c for c in report["cases"]}
    assert by_id["hallucination-founder"]["verdict"] == "fail"
    assert by_id["pricing-pro"]["verdict"] == "pass"
    assert by_id["unsupported-weather"]["verdict"] == "pass"
    assert report["status"] == "passed"  # every case got its expected verdict
    assert report["judge"] == "heuristic"
    saved = json.loads((tmp_path / "eval_results.json").read_text())
    assert set(saved["aggregate"]) == {
        "answer_relevancy", "faithfulness", "hallucination_score", "correctness_score"}
    assert "[heuristic]" in (tmp_path / "eval_report.md").read_text()


def test_real_mode_requires_key(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setattr("agents.llm_eval_agent.__main__.load_dotenv", lambda: None)
    assert main(["--mode", "real", "--out", str(tmp_path)]) == EXIT_CONFIG
    assert not (tmp_path / "eval_results.json").exists()  # no fake scores written


class ExplodingMetric(BaseMetric):
    threshold = 0.5

    def measure(self, test_case, *args, **kwargs):
        raise ValueError("judge returned malformed JSON")

    async def a_measure(self, test_case, *args, **kwargs):
        return self.measure(test_case)

    def is_successful(self):
        return False

    @property
    def __name__(self):
        return "exploding"


def test_judge_error_case_excluded(client: TestClient, tmp_path: Path) -> None:
    def factory(case):
        metrics = heuristic_factory(case)
        if case.id == "pricing-pro":
            metrics["faithfulness"] = ExplodingMetric()
        return metrics

    report = run_evaluation("demo", "http://testserver", tmp_path, client=client,
                            factory=factory, limit=2, sleep=lambda _s: None)
    first, second = report["cases"]
    assert "malformed JSON" in first["error"]
    assert first["verdict"] is None and first["scores"].get("faithfulness") is None
    assert second["error"] is None
    assert report["aggregate"]["faithfulness"] == second["scores"]["faithfulness"]
    assert report["summary"]["errors"] == 1
    assert report["status"] == "failed"


def test_chatbot_failure_recorded_as_error(tmp_path: Path) -> None:
    broken = TestClient(app, raise_server_exceptions=False)
    report = run_evaluation("demo", "http://testserver", tmp_path, client=broken,
                            dataset_path=_crash_dataset(tmp_path))
    assert "chatbot request failed" in report["cases"][0]["error"]


def _crash_dataset(tmp_path: Path) -> Path:
    path = tmp_path / "crash.json"
    path.write_text(json.dumps({"cases": [{
        "id": "crash", "category": "failure", "input": "please crash",
        "expected_output": "-", "expected_facts": [], "context": [], "expected_verdict": "pass"}]}))
    return path


def test_real_mode_does_not_retry_judge_calls(monkeypatch: pytest.MonkeyPatch, client: TestClient,
                                              tmp_path: Path) -> None:
    calls = []

    class CountingMetric(ExplodingMetric):
        def measure(self, test_case, *args, **kwargs):
            calls.append(1)
            raise ValueError("rate limited")

    monkeypatch.setattr("agents.llm_eval_agent.runner.real_factory",
                        lambda: ((lambda _c: {"faithfulness": CountingMetric()}), "fake-model"))
    run_evaluation("real", "http://testserver", tmp_path, client=client, limit=1, sleep=lambda _s: None)
    assert len(calls) == 1  # free judge models are rate-limited: one attempt per metric


def test_hallucination_cases_have_contradicting_context() -> None:
    # Real DeepEval HallucinationMetric only flags claims that CONTRADICT the context.
    for case in load_dataset():
        if case.category == "hallucination-trap":
            assert any("not public" in c for c in case.context), case.id


class StubJudge(DeepEvalBaseLLM):
    def __init__(self):
        super().__init__(model="stub")

    def load_model(self):
        return None

    def generate(self, prompt, *args, **kwargs):
        raise AssertionError("not called in this test")

    async def a_generate(self, prompt, *args, **kwargs):
        raise AssertionError("not called in this test")

    def get_model_name(self):
        return "stub"


def test_real_hallucination_metric_reports_contradiction_rate(monkeypatch: pytest.MonkeyPatch) -> None:
    # DeepEval 4.x HallucinationMetric scores the share of contexts the output AGREES with.
    from deepeval.metrics import HallucinationMetric

    from agents.llm_eval_agent.judge import HallucinationRate

    def fake_measure(self, test_case, *args, **kwargs):
        self.score = 0.5  # agrees with 1 of 2 contexts
        return self.score

    monkeypatch.setattr(HallucinationMetric, "measure", fake_measure)
    metric = HallucinationRate(max_rate=0.3, model=StubJudge(), async_mode=False)
    assert metric.measure(tc("x")) == 0.5  # contradicts 1 of 2 contexts
    assert not metric.is_successful()
    monkeypatch.setattr(HallucinationMetric, "measure",
                        lambda self, *a, **k: setattr(self, "score", 1.0) or 1.0)
    assert metric.measure(tc("x")) == 0.0 and metric.is_successful()
    # DeepEval finds its prompt templates by class name: the judged metric must be the real class.
    assert type(metric.inner) is HallucinationMetric
