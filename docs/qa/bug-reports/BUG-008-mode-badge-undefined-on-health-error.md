# BUG-008: Mode badge shows "undefined mode" when /api/health returns a JSON error

Found by the `bug-hunter` agent (Claude Code), 2026-12-27.

| Field | Value |
|---|---|
| Severity / Priority | Low / P4 (proposed) |
| Status | Confirmed |
| Found by | bug-hunter (exploratory), charter Q-15 "explore the mode badge with failing health checks" |
| Environment | demo mode, commit 25b4b43, Chromium (Playwright, headless), `/api/health` stubbed via `page.route` |
| Requirement | REQ-UI-08 ("offline" when the health request fails) |

## Steps to reproduce
1. Make `/api/health` return HTTP 500 with body `{"detail":"Internal Server Error"}` (Playwright
   `page.route`, or any proxy/server error that answers with JSON).
2. Load the page and read the mode badge.

## Expected result
The badge reads "offline" (REQ-UI-08), as it does when the server is unreachable.

## Actual result (with evidence)
Playwright probe (`ui_probe.mjs`, scenario F):
```
F Q-15: badge (500 json) "undefined mode"
F Q-15: badge (503 html) "offline"
```
Only non-JSON error bodies fall back to "offline"; a JSON error body (FastAPI's default shape) shows
"undefined mode".

## Root cause (confirmed)
[`loadMode`](../../../apps/demo-app/frontend/src/app.ts#L141-L149) never checks `response.ok` and casts any JSON body to
`{ mode: string }`, so [`data.mode`](../../../apps/demo-app/frontend/src/app.ts#L145) is `undefined` for an error body.

## Suggested fix
Treat `!response.ok` or a missing/unknown `mode` (not `"demo"`/`"real"`) as a failure and show
"offline".

## Regression test
`agents/ui-test-agent/tests/smoke.spec.ts` › "badge shows offline when health returns 500 JSON":
`page.route('**/api/health')` → 500 JSON, expect the badge text "offline". `test.fail()` until fixed.
