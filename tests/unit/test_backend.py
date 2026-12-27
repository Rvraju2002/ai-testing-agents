import pytest
from fastapi.testclient import TestClient

from app import kb
from app.main import app


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("CHAT_MODE", "demo")
    return TestClient(app)


def chat(client: TestClient, message: str, **extra):
    return client.post("/api/chat", json={"message": message, **extra})


def test_health(client: TestClient) -> None:
    assert client.get("/api/health").json() == {"status": "ok", "mode": "demo"}


def test_known_question_is_grounded_in_context(client: TestClient) -> None:
    body = chat(client, "How much does the Pro plan cost?").json()
    assert "$12 per user per month" in body["reply"]
    assert any("$12 per user per month" in c for c in body["context"])
    assert body["mode"] == "demo"


def test_unknown_question_says_dont_know(client: TestClient) -> None:
    body = chat(client, "What is the weather in Paris?").json()
    assert body["reply"] == kb.UNKNOWN_REPLY
    assert body["context"] == []


def test_hallucination_trigger_returns_unsupported_claim(client: TestClient) -> None:
    body = chat(client, "Who is the founder of Acme Cloud?").json()
    assert "1998" in body["reply"]
    assert all("1998" not in c for c in body["context"])


@pytest.mark.parametrize("message", ["", "   ", "\n\t"])
def test_empty_message_rejected(client: TestClient, message: str) -> None:
    assert chat(client, message).status_code == 422


def test_message_over_500_chars_rejected(client: TestClient) -> None:
    assert chat(client, "a" * 501).status_code == 422


def test_chat_boundary_500(client: TestClient) -> None:
    assert chat(client, "a" * 500).status_code == 200


def test_chat_unicode(client: TestClient) -> None:
    resp = chat(client, "Pricing? 💰 ¿Cuánto cuesta?")
    assert resp.status_code == 200
    assert "$12" in resp.json()["reply"]


def test_crash_trigger_returns_500(client: TestClient) -> None:
    assert chat(client, "please crash now").status_code == 500


def test_history_accepted(client: TestClient) -> None:
    history = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}]
    assert chat(client, "storage?", history=history).status_code == 200


def test_real_mode_without_key_returns_503(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CHAT_MODE", "real")
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    resp = TestClient(app).post("/api/chat", json={"message": "pricing"})
    assert resp.status_code == 503


def test_static_serves_only_built_assets(client: TestClient) -> None:
    assert client.get("/static/styles.css").status_code == 200
    assert client.get("/static/dist/app.js").status_code == 200
    for private in ("/static/package.json", "/static/src/app.ts", "/static/node_modules/.package-lock.json"):
        assert client.get(private).status_code == 404, private
