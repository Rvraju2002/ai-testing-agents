"""Regression tests for open bugs in docs/qa/bug-reports/.

Each test describes the *correct* behaviour and is marked xfail(strict=True): CI stays green while
the bug is open, and turns red the moment the bug is fixed, which is the signal to drop the marker.
"""

import pytest
from fastapi.testclient import TestClient

from app import llm
from app.main import app


def _exchange(n: int) -> list[dict[str, str]]:
    return [{"role": r, "content": "pricing"} for _ in range(n) for r in ("user", "assistant")]


@pytest.mark.xfail(strict=True, reason="BUG-001: API rejects history > 50 items; UI sends all of it")
def test_bug_001_long_conversation_keeps_working(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CHAT_MODE", "demo")
    resp = TestClient(app).post("/api/chat", json={"message": "storage?", "history": _exchange(26)})
    assert resp.status_code == 200


@pytest.mark.xfail(strict=True, reason="BUG-004: a >4000-char real reply poisons every later request")
def test_bug_004_long_real_reply_can_be_sent_back_as_history(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CHAT_MODE", "real")
    monkeypatch.setenv("LLM_API_KEY", "test-key-not-real")
    monkeypatch.setattr(llm, "chat_completion", lambda *a, **k: "x" * 4500)
    client = TestClient(app)
    reply = client.post("/api/chat", json={"message": "pricing"}).json()["reply"]
    history = [{"role": "user", "content": "pricing"}, {"role": "assistant", "content": reply}]
    assert client.post("/api/chat", json={"message": "storage?", "history": history}).status_code == 200
