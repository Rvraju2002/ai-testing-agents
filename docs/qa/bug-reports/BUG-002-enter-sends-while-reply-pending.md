# BUG-002: Enter key sends a second message while a reply is still pending

Found by the `bug-hunter` agent (Claude Code), 2026-12-27.

| Field | Value |
|---|---|
| Severity / Priority | Medium / P2 (proposed) |
| Status | Confirmed |
| Found by | bug-hunter (exploratory), charter Q-06 "explore interrupted flows / double submit while waiting" |
| Environment | demo mode, commit 25b4b43, Chromium (Playwright, headless), `/api/chat` delayed by 1 s via `page.route` |
| Requirement | REQ-UI-03 (Send disabled while pending; no second request) |

## Steps to reproduce
1. Open the app. Slow down `/api/chat` (Playwright `page.route` adding a 1 s delay, or a slow network).
2. Type "pricing" and press Enter.
3. While "Assistant is typing…" is shown (Send is disabled), type "storage" and press Enter.

## Expected result
No second request starts while a reply is pending, exactly as with the disabled Send button.

## Actual result (with evidence)
Two concurrent requests are sent; the second one is sent with an empty history (it does not include
the first exchange), and Send is re-enabled when the first reply arrives while the second is still in flight.

Playwright probe (`ui_probe.mjs`, scenario C; C2 is the control with the Send button):
```
C send disabled? true
C Q-06: requests 2 [["pricing",0],["storage",0]] user 2 bot 2 typing left 0
C2 (Send button control): requests 1
```
(`[message, history.length]` per request.) With a slower or uneven backend the replies can also
arrive and be appended to history out of order.

## Root cause (confirmed)
- [`form.requestSubmit()`](../../../apps/demo-app/frontend/src/app.ts#L129) in the Enter handler
  ([`input.addEventListener`](../../../apps/demo-app/frontend/src/app.ts#L126-L131)) fires a submit event even though the submit button is
  disabled; disabling the button ([`sendButton.disabled = true`](../../../apps/demo-app/frontend/src/app.ts#L84)) only blocks clicks.
- [`sendMessage`](../../../apps/demo-app/frontend/src/app.ts#L73-L119) has no "request in flight" guard, and its `finally` block
  ([`sendButton.disabled = false`](../../../apps/demo-app/frontend/src/app.ts#L116)) re-enables Send as soon as *any* request ends.

## Suggested fix
Keep a module-level `pending` flag: return early from `sendMessage` (or the Enter handler) while it is
set, and clear it in `finally`. Optionally also disable the textarea while pending.

## Regression test
`agents/ui-test-agent/tests/chat.spec.ts` › "Enter does not send while a reply is pending": delay
`/api/chat` with `page.route`, press Enter twice, expect exactly 1 request. `test.fail()` until fixed.
