# BUG-004: A real-mode reply over 4000 characters makes every later message fail with 422

Found by the `bug-hunter` agent (Claude Code), 2026-12-27.

| Field | Value |
|---|---|
| Severity / Priority | Medium / P3 (proposed) |
| Status | Confirmed (with a stubbed provider; no real LLM was called) |
| Found by | bug-hunter (exploratory), charter Q-11 "explore long model replies vs history limits" |
| Environment | `CHAT_MODE=real`, dummy `LLM_API_KEY`, `llm.chat_completion` stubbed in-process, FastAPI TestClient, commit 25b4b43 |
| Requirement | none: requirement gap (Q-11) |

## Steps to reproduce
1. Run the backend in real mode with `llm.chat_completion` replaced by a stub returning 4500 characters
   (any verbose model answer has the same effect).
2. POST `/api/chat` `{"message": "pricing", "history": []}`: note `reply` length.
3. POST the next message with the history the UI builds from step 2:
   `[{"role":"user","content":"pricing"},{"role":"assistant","content":<reply from step 2>}]`.

## Expected result
The server never returns a reply that it will itself refuse in the next request's history; the
conversation continues.

## Actual result (with evidence)
TestClient probe (`backend_probe.py`):
```
== Q-11 stubbed provider long reply
first 200 4500
second 422 {"detail": [{"type": "string_too_long", "loc": ["body", "history", 1, "content"],
"msg": "String should have at most 4000 characters", ...
```
The UI stores the reply unchanged ([`history.push`](../../../apps/demo-app/frontend/src/app.ts#L109)), so every following message shows
"Server error (422). Please try again." until the user presses Clear.

## Root cause (confirmed)
- [`chat_completion`](../../../apps/demo-app/backend/app/llm.py#L20-L39) returns the model content with no length cap (no
  `max_tokens`, no truncation).
- [`HistoryItem`](../../../apps/demo-app/backend/app/models.py#L8-L10) caps `content` at 4000 characters, so the server's own
  reply becomes invalid input one turn later.

## Suggested fix
Cap the reply (e.g. `max_tokens` on the provider call plus truncation to 4000 characters in
`chat_completion`), and/or truncate over-long history items server-side instead of rejecting them.

## Regression test
**Added (expected to fail until fixed):** [`test_bug_004_long_real_reply_can_be_sent_back_as_history`](../../../tests/unit/test_known_bugs.py#L26) (`xfail(strict=True)`, stubbed LLM, no network).

`tests/unit` test with a stubbed `chat_completion` returning 4500 characters: assert the reply is
≤ 4000 characters, and that sending it back as history returns 200.
