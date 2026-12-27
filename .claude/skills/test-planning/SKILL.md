---
name: test-planning
description: Use when deciding what to test, how, in what order and when testing is done, for a release, feature or this whole repo. Produces a risk-based test plan (scope, approach per test level, entry/exit criteria, environments, risks) in the IEEE 829 / ISO 29119-3 style used by QA teams, at docs/qa/test-plan.md.
---

# Test planning

**Goal:** a one-page agreement on *what* will be tested, *how deeply* and *when we stop*,
driven by risk rather than by habit.

## Inputs
- `docs/qa/requirements.md` (REQ ids, priority, risk). Run **requirements-analysis** first if missing.
- Architecture: **codebase-map** skill, `README.md` architecture section.
- Existing automation: the UI agent specs, eval dataset, unit tests (what is already covered).

## Method
1. **Scope**: list in-scope features (by REQ area) and explicitly *out of scope* items with a reason.
2. **Risk analysis**: for each area score Likelihood (1-3) × Impact (1-3). Risk ≥ 6 = High:
   test first, test deepest, automate. Typical high risks for LLM apps: hallucination, unsafe
   input handling, failure states that freeze the UI.
3. **Approach per level** (choose tools that already exist in this repo):
   | Level | Tool here | Owner agent |
   |---|---|---|
   | Unit / API | pytest (`tests/unit`) | automation-engineer |
   | UI end-to-end | Playwright (`agents/ui-test-agent`) | automation-engineer |
   | LLM quality | DeepEval (`agents/llm_eval_agent`) | llm-eval-engineer |
   | Exploratory | session charters | bug-hunter |
4. **Test design techniques** to apply per area: equivalence partitioning, boundary value analysis,
   state transition, error guessing, golden datasets for LLM output. Name them, so the test case designer follows.
5. **Entry criteria** (e.g. app builds, `make lint` green) and **exit criteria** (e.g. 100 % of Must
   REQs covered by ≥ 1 passing test, 0 open Critical/High bugs, eval verdicts all as expected).
6. **Environments & data**: local + CI (demo mode, no secrets); real-LLM mode manual only.
7. **Deliverables & schedule**: which docs and reports, produced by which agent, in what order.
8. **Risks to the plan itself**: e.g. rate-limited free judge models, flaky network.

## Output skeleton
`1 Scope · 2 Risk assessment (table) · 3 Approach by level · 4 Techniques · 5 Entry/Exit criteria ·
6 Environments & test data · 7 Deliverables & responsibilities · 8 Plan risks & mitigations · 9 Approval`

## Done when
Every in-scope REQ area has a risk score, a test level and a technique; exit criteria are measurable
(numbers, not adjectives).
