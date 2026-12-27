# BUG-007: Clear leaves a blank message list (no empty-state hint) and keeps the typed text

Found by the `bug-hunter` agent (Claude Code), 2026-12-27.

| Field | Value |
|---|---|
| Severity / Priority | Low / P4 (proposed) |
| Status | Confirmed |
| Found by | bug-hunter (exploratory), charter Q-07 "explore the state after Clear" |
| Environment | demo mode, commit 25b4b43, Chromium (Playwright, headless) |
| Requirement | REQ-UI-01 (empty state), REQ-HIST-02 (Clear); open question Q-07 |

## Steps to reproduce
1. Open the app, send "pricing" and wait for the reply.
2. Type "half typed" in the input (do not send).
3. Click **Clear**.

## Expected result
The chat looks like a fresh page: the empty-state text "No messages yet. Try “How much is the Pro
plan?”" is shown again. Whether the input is also cleared is a product decision (Q-07), but the
behaviour should be consistent with "start a new conversation".

## Actual result (with evidence)
Playwright probe (`ui_probe.mjs`, scenario E):
```
E Q-07: empty-state count 0 input "half typed" counter 10 / 500
```
The message area is completely blank with no hint, and the draft text stays in the input.

## Root cause (confirmed)
[`clearButton.addEventListener`](../../../apps/demo-app/frontend/src/app.ts#L135-L139) sets `list.innerHTML = ""`, which also
deletes the static `empty-state` element; [`addMessage`](../../../apps/demo-app/frontend/src/app.ts#L51-L60) removes it on the first message
and nothing ever re-creates it. The handler does not touch `input` or the counter.

## Suggested fix
In the Clear handler, re-insert the empty-state paragraph (keep a reference or clone of it at
startup), and if product agrees, reset `input.value` and call `updateCounter()`.

## Regression test
`agents/ui-test-agent/tests/chat.spec.ts` › "Clear restores the empty state": send, Clear, expect
`empty-state` visible. `test.fail()` until fixed.
