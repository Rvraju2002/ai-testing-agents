# BUG-006: UI counts an emoji as 2 characters and blocks messages the API accepts

Found by the `bug-hunter` agent (Claude Code), 2026-12-27.

| Field | Value |
|---|---|
| Severity / Priority | Low / P4 (proposed) |
| Status | Confirmed |
| Found by | bug-hunter (exploratory), charter Q-02 "explore the 500-character boundary with unicode input" |
| Environment | demo mode, commit 25b4b43, Chromium (Playwright, headless) + FastAPI TestClient |
| Requirement | REQ-VAL-01 / REQ-UI-07 (500-character limit); open question Q-02 |

## Steps to reproduce
1. Open the app and paste 300 copies of "😀" into the input.
2. Look at the counter, then press Send.
3. POST the same 300-emoji message straight to `/api/chat`.

## Expected result
Frontend and backend agree on what a "character" is: a message the API accepts is not blocked by the
UI, and the counter matches what the user sees (300 characters).

## Actual result (with evidence)
Playwright probe (`ui_probe.mjs`, scenario B):
```
B Q-02: counter 600 / 500 class counter counter--over
B banner "Message is too long (max 500 characters)." requests 0
```
TestClient probe (`backend_probe.py`):
```
300 emoji: py len 300 utf16 units 600 -> 200
```
Any text with characters outside the Basic Multilingual Plane (emoji, some CJK) hits the UI limit
early. The reverse never happens (JS length is always ≥ Python length), so no invalid request gets through.

## Root cause (confirmed)
- [`updateCounter`](../../../apps/demo-app/frontend/src/app.ts#L45-L49) and [`validate`](../../../apps/demo-app/frontend/src/app.ts#L62-L66) use
  `String.length`, which counts UTF-16 code units (an emoji = 2).
- The API's [`MAX_MESSAGE_LENGTH`](../../../apps/demo-app/backend/app/models.py#L5) is enforced by Pydantic on Python `str` length,
  which counts code points (an emoji = 1).

## Suggested fix
Count code points in the frontend (`[...input.value].length`) for both the counter and `validate`, and
raise the textarea `maxlength` accordingly; or decide (Q-02) that the limit is in UTF-16 units and
enforce the same on the server.

## Regression test
`agents/ui-test-agent/tests/validation.spec.ts` › "300 emoji are accepted": fill 300 emoji, expect the
counter "300 / 500" and a bot reply. `test.fail()` until fixed.
