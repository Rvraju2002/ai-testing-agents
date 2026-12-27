# Test plan: Acme Cloud demo chatbot

Produced by the `test-planner` agent (Claude Code) following `.claude/skills/test-planning`, 2026-12-27.

**Inputs used:** [requirements.md](requirements.md) (54 REQs in 8 areas, fixtures FIX-01/FIX-02,
open questions Q-01..Q-15, assumptions A-01..A-05); the `codebase-map` skill and its references
(existing coverage); `Makefile` and `.github/workflows/ci.yml` (what runs in CI).

**Existing coverage this plan builds on (not re-planned):**

| Asset | Size | Runs in | Covers today |
|---|---|---|---|
| Playwright UI suites (`agents/ui-test-agent/tests/`) | 24 tests in 4 specs | CI (`make test-all`) | smoke, happy-path answers, Enter key, clear, UI validation (blank, 500/501, unicode), mocked 503 / malformed JSON / network abort, loading state |
| pytest (`tests/unit`, `tests/integration`) | 41 tests | CI (`make test-unit`) | backend health, grounded answer, "I don't know", 422 blank/501, 500 boundary, crash 500, real-mode 503 without key, static assets; heuristic metrics, eval runner, orchestrator, code-map checker |
| DeepEval golden dataset (`evaluations/datasets/acme_golden.json`) | 11 cases (9 expected pass, 2 expected fail) | CI in demo (heuristic) mode | answer correctness and grounding incl. FIX-01 hallucination |

## 1 Scope

**In scope** (all 54 REQs): Chat API (REQ-API), input validation (REQ-VAL), answers / knowledge base
(REQ-ANS), conversation history (REQ-HIST), UI states (REQ-UI), error handling (REQ-ERR), real-mode
*configuration and request/response handling* (REQ-LLM, with the provider mocked), non-functional
security, accessibility and reliability (REQ-NFR). Detection of the planted fixtures FIX-01 and FIX-02.

**Out of scope**

| Item | Reason |
|---|---|
| Executing real-LLM mode (live chatbot provider or LLM-judge eval, `make test-llm-real`) | Free judge quota (≈ 50 req/day) is not spent this release; real-mode behaviour is covered by mocked configuration tests instead |
| Performance / load testing | No targets defined (Q-12, blocking); only durations are recorded as a baseline |
| Auth, rate limiting, persistence, multi-user | A-01: single-user local demo |
| History surviving a page reload | A-02: in-memory by design |
| Browsers other than Chromium, mobile viewports | Only Chromium is installed in CI; low risk for a single static page |
| The testing agents, orchestrator, MLflow, CI themselves | Outside the system under test; they keep their own unit tests |
| Fixing FIX-01 / FIX-02 | Planted on purpose; tests assert they are *detected* |

## 2 Risk assessment

Likelihood (L) and Impact (I) are 1-3; score = L × I. **High ≥ 6**, Medium 3-5, Low ≤ 2.

| Area | REQs | L | I | Score | Rationale | Current gaps |
|---|---|---|---|---|---|---|
| Answers / KB (REQ-ANS) | ANS-01..06 | 3 | 3 | **9 High** | Hallucination is the top LLM-app risk and FIX-01 is live in the code ([`HALLUCINATED_REPLY`](../../apps/demo-app/backend/app/kb.py#L72-L75)) | multi-topic (ANS-02), whole-word matching (ANS-04), determinism (ANS-05) |
| Input validation (REQ-VAL) | VAL-01..08 | 3 | 2 | **6 High** | UI and API disagree on length (Q-02, Q-03); history limits in [`ChatRequest`](../../apps/demo-app/backend/app/models.py#L13-L23) untested | VAL-04, VAL-05, VAL-06; trim (VAL-03) |
| Conversation history (REQ-HIST) | HIST-01..03 | 3 | 2 | **6 High** | Long conversations break at the 50-item cap (Q-01) | history independence (HIST-03), cap behaviour |
| Error handling (REQ-ERR + NFR-09) | ERR-01..05, NFR-09 | 2 | 3 | **6 High** | A failure state that freezes or corrupts the UI blocks the user; FIX-02 crash path exists | ERR-04 banner reset, ERR-05 history untouched, NFR-09 recovery after failure |
| Security (REQ-NFR) | NFR-01..04 | 2 | 3 | **6 High** | XSS, source leakage, API-key leakage, `system`-role injection | NFR-01 HTML-injection test, NFR-03 key never in responses/logs, NFR-04 |
| Real-mode configuration (REQ-LLM) | LLM-01..07 | 2 | 3 | **6 High** | Untested provider error mapping and prompt grounding; cannot be exercised live this release | LLM-02..07 (only LLM-01 tested) |
| UI states (REQ-UI) | UI-01..09 | 2 | 2 | 4 Medium | Well covered by Playwright; concurrent sends via Enter (Q-06) raise likelihood for UI-03/04/06 | Shift+Enter (UI-06), offline badge (UI-08), scroll (UI-09), double send |
| Accessibility (REQ-NFR) | NFR-05..07 | 2 | 2 | 4 Medium | Small static page, but no a11y checks exist | all three |
| Chat API contract (REQ-API) | API-01..06 | 1 | 3 | 3 Medium | Core path exercised by every suite | mode selection (API-04, API-05) |
| Reliability (REQ-NFR) | NFR-08, NFR-10 | 1 | 3 | 3 Medium | Demo mode has no external dependency | health in real mode without key, offline run |

**Priority order for design and automation:** ANS → VAL → ERR → Security → LLM config → HIST →
UI → A11y → API → Reliability. Within an area, Must before Should before Could.

## 3 Approach by level

| Level | Tool | Owner agent | Applies to | Planned additions |
|---|---|---|---|---|
| Unit / API | pytest + FastAPI `TestClient` (`tests/unit/test_backend.py`) | automation-engineer | API, VAL (server side), ANS, LLM, NFR-02..04, NFR-08/10 | VAL-04..06 tables; ANS-02/04/05; real-mode tests with the provider mocked via `monkeypatch` on [`chat_completion`](../../apps/demo-app/backend/app/llm.py#L20-L39) and its HTTP client (502 mapping, prompt content, base URL/model, context, trimming, key never echoed) |
| UI end-to-end | Playwright (`agents/ui-test-agent`), `page.route` for mocked statuses | automation-engineer | VAL-07/08, HIST, UI, ERR, NFR-01, NFR-05..07, NFR-09 | HTML-injection message, error-then-success recovery, banner reset, Shift+Enter, offline badge, keyboard-only flow, ARIA names / live regions |
| LLM quality | DeepEval golden dataset, heuristic mode (`make test-llm`) | llm-eval-engineer | ANS-01..06, FIX-01 | cases for multi-topic, plural/synonym miss (Q-13), case-insensitive match; keep every `expected_verdict` matching. Real-judge config only: [`real_factory`](../../agents/llm_eval_agent/runner.py#L45-L49) key check and [`HallucinationRate`](../../agents/llm_eval_agent/judge.py#L24-L62) direction stay under pytest, no live judge calls |
| Exploratory | Time-boxed session charters (60 min) | bug-hunter | HIST (Q-01), UI concurrency (Q-06), VAL boundaries (Q-02/Q-03), security | ≥ 1 charter per High area; findings become BUG-xxx reports |
| Review | Static review of tests and changes | code-reviewer | all new tests | merge gate: no test asserting a planted defect away |

Rule: test each REQ at the **lowest level that can observe it** (API rules in pytest, rendering and
interaction in Playwright); High-risk REQs that are user-visible get one test at each of the two levels.

## 4 Techniques per area

| Area | Techniques (for test-case-designer) |
|---|---|
| ANS | Golden dataset against the `FACTS` oracle (A-04); equivalence partitioning (single topic / several topics / no topic / fixture trigger); error guessing on word forms ("founders", "Founded", plurals, punctuation); repeat-call comparison for determinism |
| VAL | Boundary value analysis on message length (0, 1, 499, 500, 501; padded 498 + spaces per A-03) and history size (49, 50, 51 items; item content 4000/4001); equivalence partitioning on role values and JSON types; decision table for UI vs API length rules per character class (ASCII, BMP, emoji) |
| HIST | State transition (empty → n turns → cap reached → Clear → empty); boundary at 25/26/27 turns (Q-01) |
| ERR | Error guessing + fault injection via route mocks (each status class 4xx/5xx, malformed JSON, missing fields, abort, timeout); state transition failure → success to prove recovery (NFR-09) |
| Security | Error guessing / attack catalogue: `<script>`, `<img onerror>`, HTML entities in messages; path probing for sources (`/src/app.ts`, `package.json`, `.env`); `system` role in history; key value searched in every response body and log line |
| LLM config | Equivalence partitioning on env config (key absent / present, base URL default / custom, model default / custom); fault injection on the mocked provider (timeout, HTTP error, null / blank content) |
| UI | State transition on the send cycle (idle → pending → done / failed); boundary on counter (500 / 501); error guessing on Enter during pending (Q-06) |
| A11y | Checklist review against WCAG 2.2 AA for names, landmarks, `lang`, live regions; keyboard-only walkthrough |
| API / Reliability | Equivalence partitioning on `CHAT_MODE` values (demo, REAL, invalid, unset); health in both modes; run demo suite with network disabled |

## 5 Entry / exit criteria

**Entry (to start execution)**
1. `make build` and `make lint` (ruff, tsc, code-map check) pass.
2. `make test-unit` passes: 41/41.
3. Demo app answers `GET /api/health` with 200 and `mode: "demo"`.
4. `docs/qa/test-cases.md` exists with every in-scope REQ traced to ≥ 1 TC or a recorded deferral.

**Exit (to declare testing done)**
1. Must REQs: 100 % (of those not deferred by a blocking question) covered by ≥ 1 passing automated test.
2. Should REQs: ≥ 80 % covered by ≥ 1 passing test; Could REQs: no target.
3. High-risk REQs (21 listed in requirements handoff): 100 % covered; user-visible ones at both API and UI level.
4. CI on `main`: 100 % of tests pass, 0 tests reported flaky in 3 consecutive runs.
5. Golden dataset (demo mode): 100 % of cases have actual verdict = `expected_verdict` (currently 11/11); both FIX-01 cases flagged with hallucination > 0.3.
6. Bugs: 0 open Critical or High; ≤ 3 open Medium, each with a recorded workaround. FIX-01/FIX-02 are excluded.
7. Exploratory: ≥ 6 charters run (one per High area), 100 % of findings triaged.
8. Blocking questions: 5/5 (Q-01, Q-02, Q-03, Q-06, Q-12) answered, or deferred with a signed risk acceptance in section 9.
9. Traceability: 54/54 REQs appear in the matrix with a TC id or an explicit deferral reason.

## 6 Environments & test data

| Environment | Use | Config |
|---|---|---|
| Local (macOS / Linux, Python 3.12 via uv, Node ≥ 24) | development, exploratory sessions | `make app` on `127.0.0.1:8000`, `CHAT_MODE=demo` |
| CI (`.github/workflows/ci.yml`, ubuntu, Chromium) | regression gate on every push / PR | demo mode, no secrets, `make test-unit` + `make test-all` |
| Real mode (`llm-eval-real.yml`, manual) | **not executed this release** | needs `LLM_API_KEY`; config verified by pytest with mocks only |

**Test data:** the `FACTS` table (expected-answer oracle), `acme_golden.json` (11 cases, extended by
llm-eval-engineer), fixture triggers ("founder", "founded", "crash"), generated strings for length
boundaries (ASCII and emoji), generated history arrays (49/50/51 items), Playwright route mocks for
status codes, a dummy key value (`test-key-…`) for leakage checks. No real credentials anywhere.

## 7 Deliverables & responsibilities

| # | Deliverable | Agent | Depends on |
|---|---|---|---|
| 1 | `docs/qa/requirements.md` (done) | requirements-analyst | — |
| 2 | `docs/qa/test-plan.md` (this document) | test-planner | 1 |
| 3 | `docs/qa/test-cases.md` with traceability matrix, High areas first | test-case-designer | 2 |
| 4 | New pytest tests, Playwright specs, golden cases | automation-engineer (tests), llm-eval-engineer (dataset, metric/judge config) | 3 |
| 5 | Run reports: `reports/ui/summary.json`, `reports/llm/eval_results.json`, `reports/combined_report.md` | test-runner | 4 |
| 6 | Charter notes and `docs/qa/bug-reports/BUG-xxx.md` (reproduced, root-caused) | bug-hunter | 3, 5 |
| 7 | Review verdict on every test change (merge gate) | code-reviewer | 4 |
| 8 | Run comparison vs previous MLflow runs, regressions flagged | mlflow-analyst | 5 |
| 9 | Exit report: criteria in section 5 with actual numbers | test-planner | 5-8 |

## 8 Plan risks & mitigations

| Risk | Mitigation |
|---|---|
| Real-mode quality is unmeasured this release (no judge quota) | Heuristic eval in CI plus mocked real-mode pytest; residual risk recorded in section 9; real eval scheduled when quota allows |
| Heuristic metrics differ from an LLM judge (word overlap, not semantics) | Treat heuristic scores as regression signals only; never relax thresholds in [`THRESHOLDS`](../../agents/llm_eval_agent/runner.py#L31) to pass a case |
| Blocking questions stay open and stall tests | Characterisation tests per section 8.1; escalate to product at the test-case review |
| Planted defects reported as real bugs, or "fixed" | Requirements' fixture table is the reference; code-reviewer rejects changes to `kb.py` fixtures |
| Timing-based UI flakiness (typing indicator, concurrent sends) | Use route mocks with controlled delays, not sleeps; `retries: 1` exposes flaky tests, which block exit criterion 4 |
| Code-map line links drift as tests are added | `make lint` runs `scripts/check_codemap.py`; run `make codemap-fix` after refactors |

### 8.1 Handling blocking open questions

| Q | Impact on testing | Handling until answered |
|---|---|---|
| Q-01 long conversations | No pass/fail oracle beyond 25 turns | Characterisation test documents current behaviour (27th send → 422, UI "Server error (422)"); bug-hunter files it as a candidate defect; final test written after decision |
| Q-02 what a "character" is | Emoji boundary tests have no oracle | Automate ASCII boundaries now (UI and API agree); emoji boundaries automated per side as characterisation, marked pending Q-02 |
| Q-03 whitespace in the limit | Padded-length tests have no oracle | Verify A-03 (raw length counted) with the 498 + spaces case; assertion updated after decision |
| Q-06 Enter while pending | Possible double request via [`keydown`](../../apps/demo-app/frontend/src/app.ts#L126-L131) | Exploratory reproduction first (delayed route mock); if reproduced, BUG report and a regression test that expects one request |
| Q-12 performance targets | No performance test possible | Out of scope; record `execution_duration` / `evaluation_duration` in MLflow as a baseline without pass/fail |

Deadline: answers due before test-case review sign-off; anything still open is listed in section 9
as an accepted risk.

## 9 Approval

| Role | Name | Decision | Date |
|---|---|---|---|
| QA lead | | | |
| Product owner (Q-01, Q-02, Q-03, Q-12) | | | |
| Dev lead (Q-06, real-mode config) | | | |

Accepted residual risks at sign-off: real-LLM mode not executed; performance untested (Q-12); any
blocking question deferred under 8.1.

**Handoff to test-case-designer:** design High areas first in the order of section 2, using the
techniques of section 4; mark every TC with its REQ id and level, and every deferred TC with its Q id.
