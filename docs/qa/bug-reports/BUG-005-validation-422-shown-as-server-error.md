# BUG-005: Validation errors (422) are shown to the user as "Server error (422)"

Found by the `bug-hunter` agent (Claude Code), 2026-12-27.

| Field | Value |
|---|---|
| Severity / Priority | Low / P3 (proposed) |
| Status | Confirmed |
| Found by | bug-hunter (exploratory), charter Q-09 "explore error messages per status code" |
| Environment | demo mode, commit 25b4b43, Chromium (Playwright, headless) |
| Requirement | REQ-ERR-01 (generic text for every non-2xx); open question Q-09 |

## Steps to reproduce
1. Trigger any server-side 422 from the UI. The easiest one is BUG-001: send 27 messages in one
   conversation.
2. Read the error banner.

## Expected result
A message that tells the user what to do, e.g. "This conversation is too long. Press Clear to start a
new one." A 422 is a request problem, not a server error, and "Please try again" cannot succeed.

## Actual result (with evidence)
Playwright probe (`ui_probe.mjs`, scenario A):
```
A Q-01: failed at message 27 banner= "Server error (422). Please try again." user bubbles 27 bot bubbles 26
```
Retrying gives the same 422 every time. The same generic text is used for 503 "not configured"
(real mode without a key), so the user cannot tell configuration problems from transient ones.

## Root cause (confirmed)
[`response.ok`](../../../apps/demo-app/frontend/src/app.ts#L95-L97): every non-2xx status is mapped to the same
`Server error (<status>). Please try again.` text; the response's `detail` is never read.

## Suggested fix
Map statuses to specific messages in `sendMessage`: 422 → a validation message (use the `detail[].loc`
to tell "message too long" from "conversation too long"), 503 → "The assistant is not available right
now", keep the generic text for 500/502. Needs a product answer to Q-09 for the exact wording.

## Regression test
`agents/ui-test-agent/tests/chat.spec.ts` › "422 shows a validation message": `page.route` `/api/chat`
to return 422 and assert the banner does not contain "Server error". `test.fail()` until fixed.
