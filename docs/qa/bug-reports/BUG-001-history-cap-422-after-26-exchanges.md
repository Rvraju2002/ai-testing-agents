# BUG-001: Chat fails with "Server error (422)" on the 27th message of a conversation

Found by the `bug-hunter` agent (Claude Code), 2026-12-27.

| Field | Value |
|---|---|
| Severity / Priority | Medium / P2 (proposed) |
| Status | Confirmed |
| Found by | bug-hunter (exploratory), charter Q-01 "explore long conversations to discover limits on history handling" |
| Environment | demo mode, commit 25b4b43, Chromium (Playwright, headless) + FastAPI TestClient |
| Requirement | REQ-HIST-01 (send full history) conflicts with REQ-API history limit; open question Q-01 |

## Steps to reproduce
1. Start the app in demo mode and open it.
2. Send "How much is the Pro plan?" and wait for the reply. Repeat.
3. On the 27th send, look at the error banner.

API-only variant (no browser): POST `/api/chat` 27 times, each time sending the full history the UI
would have built (2 items per successful exchange).

## Expected result
A long conversation keeps working. Either the client sends only the most recent turns, or the server
accepts and truncates the history. The user never sees an error caused by conversation length.

## Actual result (with evidence)
Messages 1-26 succeed; message 27 (history = 52 items) fails, and so does every later message until
Clear is pressed.

Playwright probe (`ui_probe.mjs`, scenario A):
```
A Q-01: failed at message 27 banner= "Server error (422). Please try again." user bubbles 27 bot bubbles 26
A after Clear: banner visible false
```
TestClient probe (`backend_probe.py`):
```
message #27: history len 52 -> 422 {"detail": [{"type": "too_long", "loc": ["body", "history"],
"msg": "List should have at most 50 items after validation, not 52", ...
```
The only workaround (Clear) throws away the whole conversation.

## Root cause (confirmed)
- [`history.push`](../../../apps/demo-app/frontend/src/app.ts#L109): every successful exchange appends 2 items, and the whole
  array is sent on every request ([`sendMessage`](../../../apps/demo-app/frontend/src/app.ts#L73-L119), body built at line 93). Nothing ever trims it.
- [`history`](../../../apps/demo-app/backend/app/models.py#L15) in `ChatRequest` has `max_length=50`, so 26 exchanges (52 items)
  is rejected by validation with 422.
- Real mode only uses the last 10 turns anyway ([`history[-10:]`](../../../apps/demo-app/backend/app/llm.py#L31)), so the extra items
  carry no value.

## Suggested fix
Send only the most recent N items from the client (for example `history.slice(-20)`), and/or have the
server accept a longer list and keep the last N instead of rejecting it. Keep the two limits in one
documented place, like `MAX_MESSAGE_LENGTH`. Product needs to answer Q-01 to choose N.

## Regression test
**Added (expected to fail until fixed):** [`test_bug_001_long_conversation_keeps_working`](../../../tests/unit/test_known_bugs.py#L19) (API, `xfail(strict=True)`) and [`BUG-001: a conversation keeps working past 26 messages`](../../../agents/ui-test-agent/tests/chat.spec.ts#L60) (UI, `test.fail()`).

- UI: `agents/ui-test-agent/tests/chat.spec.ts` › "long conversation keeps working past 26 exchanges"
  (send 30 messages, expect 30 bot bubbles and no error banner). Add as `test.fail()` until fixed.
- API: `tests/integration` test that POSTs 52+ history items and expects 200 (if the server truncates).
