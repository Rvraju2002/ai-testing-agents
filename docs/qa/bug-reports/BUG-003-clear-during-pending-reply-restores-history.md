# BUG-003: Clear pressed while a reply is pending leaves an orphan reply and refills the cleared history

Found by the `bug-hunter` agent (Claude Code), 2026-12-27.

| Field | Value |
|---|---|
| Severity / Priority | Medium / P3 (proposed) |
| Status | Confirmed |
| Found by | bug-hunter (exploratory), own heuristic "interrupted flows" (Clear during a pending request) |
| Environment | demo mode, commit 25b4b43, Chromium (Playwright, headless), `/api/chat` delayed by 1 s via `page.route` |
| Requirement | REQ-HIST-02 (Clear empties the list and resets history) |

## Steps to reproduce
1. Open the app. Slow down `/api/chat` by 1 s.
2. Send "pricing".
3. While "Assistant is typing…" is shown, click **Clear**.
4. Wait for the reply, then send "storage" and inspect the request body.

## Expected result
After Clear the conversation is empty and stays empty: the late reply is discarded (or the request is
aborted), and the next request is sent with an empty `history`.

## Actual result (with evidence)
The late reply appears as a bot bubble with no user question above it, and the "cleared" exchange is
pushed back into history and sent with the next request.

Playwright probe (`ui_probe.mjs`, scenario D):
```
D right after Clear: bubbles 0
D after reply: user 0 bot 1 bot text ["Acme Cloud has two plans: Free at $0/month and Pro at $12 per user per month."]
D next request history [{"role":"user","content":"pricing"},{"role":"assistant","content":"Acme Cloud has two plans: ..."}]
```

## Root cause (confirmed)
- [`clearButton.addEventListener`](../../../apps/demo-app/frontend/src/app.ts#L135-L139) empties `history` and the list but does not
  cancel or invalidate the in-flight request.
- When the request resolves, [`sendMessage`](../../../apps/demo-app/frontend/src/app.ts#L73-L119) still calls `addMessage` and
  [`history.push`](../../../apps/demo-app/frontend/src/app.ts#L109) for the exchange that was cleared.

## Suggested fix
Use an `AbortController` per request and abort it on Clear, or keep a conversation id/counter that
Clear increments and ignore responses whose id is stale. Alternatively disable Clear while pending.

## Regression test
`agents/ui-test-agent/tests/chat.spec.ts` › "Clear during a pending reply discards the reply": delay
`/api/chat`, send, Clear, wait; expect 0 bubbles and an empty `history` in the next request body.
`test.fail()` until fixed.
