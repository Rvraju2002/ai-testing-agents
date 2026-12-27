# Bug reports: Acme Cloud demo chatbot

Found by the `bug-hunter` agent (Claude Code), 2026-12-27, following `.claude/agents/bug-hunter.md`
and the `bug-report`, `codebase-map` and `run-and-triage` skills.

**Session:** exploratory testing of `apps/demo-app/` in demo mode (commit 25b4b43). Charters: the open
questions Q-01..Q-15 in [requirements.md](../requirements.md#open-questions) plus own heuristics
(interrupted flows, unicode, HTML injection, very long words, static-file paths, LLM-style probes).
Every report was reproduced by a script that was actually run: FastAPI `TestClient` for the API,
Playwright (Chromium, headless, app on port 8020) for the UI. Real mode was exercised only with a
stubbed provider; no real LLM was called.

## Index

| ID | Title | Severity / Priority | Status | Found via charter |
|---|---|---|---|---|
| [BUG-001](BUG-001-history-cap-422-after-26-exchanges.md) | Chat fails with "Server error (422)" on the 27th message of a conversation | Medium / P2 | Confirmed | Q-01 long conversations |
| [BUG-002](BUG-002-enter-sends-while-reply-pending.md) | Enter key sends a second message while a reply is still pending | Medium / P2 | Confirmed | Q-06 double submit |
| [BUG-003](BUG-003-clear-during-pending-reply-restores-history.md) | Clear during a pending reply leaves an orphan reply and refills the cleared history | Medium / P3 | Confirmed | heuristic: interrupted flows |
| [BUG-004](BUG-004-long-real-reply-breaks-all-later-requests.md) | A real-mode reply over 4000 characters makes every later message fail with 422 | Medium / P3 | Confirmed (stubbed provider) | Q-11 long model replies |
| [BUG-005](BUG-005-validation-422-shown-as-server-error.md) | Validation errors (422) are shown as "Server error (422)" | Low / P3 | Confirmed | Q-09 error messages |
| [BUG-006](BUG-006-ui-counts-emoji-as-two-characters.md) | UI counts an emoji as 2 characters and blocks messages the API accepts | Low / P4 | Confirmed | Q-02 unicode boundary |
| [BUG-007](BUG-007-clear-leaves-blank-list-and-keeps-input.md) | Clear leaves a blank list (no empty-state hint) and keeps the typed text | Low / P4 | Confirmed | Q-07 state after Clear |
| [BUG-008](BUG-008-mode-badge-undefined-on-health-error.md) | Mode badge shows "undefined mode" when /api/health returns a JSON error | Low / P4 | Confirmed | Q-15 health failures |

Priorities are proposed; final priority is set at triage. Handoff: each open bug →
`automation-engineer` for a `test.fail()` regression test; BUG-001, BUG-004, BUG-005, BUG-006 and
BUG-007 also need the product answer to their Q-item (→ `requirements-analyst`).

## Planted defects (won't fix)

These are deliberate test fixtures (see [requirements.md](../requirements.md#deliberate-defects--test-fixtures)),
re-observed in this session and **not** filed as bugs:

| Fixture | Observed | Code |
|---|---|---|
| Founder hallucination | demo mode, "founder"/"founded" → invented story "founded in 1998 by Dr. Jane Smith in Zurich…" with context that does not support it. The eval agent must flag it. | [`HALLUCINATED_REPLY`](../../../apps/demo-app/backend/app/kb.py#L72-L75) |
| Crash → 500 | any message with the word "crash" → `500 {"detail": "Simulated backend failure"}`, UI banner "Server error (500). Please try again." (also fires in real mode). UI tests rely on it. | [`is_crash_request`](../../../apps/demo-app/backend/app/kb.py#L101-L102) |

## Charters explored with no bug found

| Charter | Result | Why no bug |
|---|---|---|
| Q-03 whitespace and the 500 limit | `"pricing"` + 493 spaces (500) → 200; + 494 spaces (501) → 422 "String should have at most 500 characters"; the UI also counts raw length. | UI and API agree; matches REQ-VAL-03 negative criterion. Product question stays open. |
| Q-04 invalid `CHAT_MODE` | `CHAT_MODE=prod` → health `mode: demo`; `CHAT_MODE=REAL` → `mode: real`. | Intended per REQ-API-04. |
| Q-05 health in real mode without key | health 200 `{"status":"ok","mode":"real"}`; chat → 503 "CHAT_MODE=real requires LLM_API_KEY". | Intended per REQ-NFR-08. |
| Q-08 failed send | after a 500 the input is empty, one user bubble, no bot bubble, banner shown. | Matches REQ-ERR-05; restoring the text is a UX question for product. |
| Q-10 empty real-mode reply | stubbed provider returning `content=None` → 200 `reply: ""`. | Matches REQ-LLM-07 negative criterion. |
| Q-12 performance | not testable. | No targets are defined; needs a product answer first. |
| Q-13 whole-word matching | "What are the prices?" and "Is there a free trial?" → "I don't know" reply. | Intended per REQ-ANS-04. |
| Q-14 crash fixture in real mode | real mode, "crash" → 500 before the mode check. | Fixture behaviour; decision for the QA lead. |
| Heuristic: HTML injection | `<img src=x onerror=alert(1)> <b>pricing</b>` is rendered as plain text, 0 `<img>` elements, 0 dialogs. | Bubbles use `textContent`. |
| Heuristic: static-file paths | `/static/dist/../src/app.ts`, `%2e%2e` variant and `../../package.json` → 404. | Only `dist/` is served. |
| Heuristic: very long word | a 400-character word wraps inside the bubble; no horizontal overflow of the message list. | `word-break: break-word`. |
| Heuristic: generic keywords | "Can you help me understand the storage quota?" returns the storage answer **plus** the support answer, because "help" is a support keyword. | Follows REQ-ANS-02 (multi-topic join) and `FACTS`; noted for `requirements-analyst` as a possible Q-13 follow-up, not a defect. |
