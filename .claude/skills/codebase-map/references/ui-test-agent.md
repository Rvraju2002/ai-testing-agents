# UI Test Agent map (Playwright + TypeScript)

`agents/ui-test-agent/`: run with `npx playwright test` (or `make test-ui` via the orchestrator).

## Configuration: `playwright.config.ts`

| Setting | Value | Why |
|---|---|---|
| [`retries`](../../../../agents/ui-test-agent/playwright.config.ts#L12) | 1 | a test that fails then passes is reported **flaky** |
| [`reporter`](../../../../agents/ui-test-agent/playwright.config.ts#L16-L20) | list + JSON (`results.json`) + HTML | JSON feeds `summarize.ts`; output dir from `PW_REPORT_DIR` |
| [`webServer`](../../../../agents/ui-test-agent/playwright.config.ts#L29-L35) | starts the app if not running (`reuseExistingServer`) | the orchestrator usually starts it first |

## Page object: `pages/ChatPage.ts`

| Member | Use |
|---|---|
| [`REQUIRED_TEST_IDS`](../../../../agents/ui-test-agent/pages/ChatPage.ts#L19-L26) | the UI contract; `missingElements()` reports any that are absent |
| [`goto`](../../../../agents/ui-test-agent/pages/ChatPage.ts#L43-L46) | opens `/` and waits for the mode badge to load |
| [`ask`](../../../../agents/ui-test-agent/pages/ChatPage.ts#L67-L72) | send + wait for exactly one new bot reply; returns its text |
| [`missingElements`](../../../../agents/ui-test-agent/pages/ChatPage.ts#L49-L55) | missing-element detection used by the smoke suite |

## Specs: `tests/`

| Suite | File | Covers |
|---|---|---|
| [`Smoke & navigation`](../../../../agents/ui-test-agent/tests/smoke.spec.ts#L4) | `smoke.spec.ts` | title, required elements, initial state, health |
| [`Chatbot interactions (positive)`](../../../../agents/ui-test-agent/tests/chat.spec.ts#L4) | `chat.spec.ts` | correct answers, Enter key, "I don't know", history, clear |
| [`Form validation (negative & boundary)`](../../../../agents/ui-test-agent/tests/validation.spec.ts#L4) | `validation.spec.ts` | blank, whitespace, 501 / 500 chars, unicode |
| [`API integration from the UI`](../../../../agents/ui-test-agent/tests/api-integration.spec.ts#L4) | `api-integration.spec.ts` | payload shape, real 500, mocked 503 / malformed JSON / network abort, loading state |

## Summarizer: `scripts/summarize.ts`

| Symbol | What it does |
|---|---|
| [`summarise`](../../../../agents/ui-test-agent/scripts/summarize.ts#L78-L107) | `results.json` → `summary.json` (totals, pass rate, flaky list, failures) |
| [`categorise`](../../../../agents/ui-test-agent/scripts/summarize.ts#L65-L68) | maps an error to missing-element / timeout / network / assertion + hint |

Showcase capture (screenshots + video for the README): `scripts/capture-showcase.ts`.
