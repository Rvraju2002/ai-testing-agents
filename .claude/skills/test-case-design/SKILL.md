---
name: test-case-design
description: Use when writing or reviewing test cases from requirements. Applies equivalence partitioning, boundary values, state transition and error guessing; produces TC-xxx cases with preconditions, steps, data and expected results, each traced to a REQ and to the automated test that implements it (traceability matrix), at docs/qa/test-cases.md.
---

# Test case design

**Goal:** the smallest set of test cases that proves every requirement, with every case traceable
both up (to a REQ) and down (to the code that automates it).

## Inputs
- `docs/qa/requirements.md` and `docs/qa/test-plan.md` (techniques and priorities per area).
- Existing tests to reuse before writing new ones: the **codebase-map** skill lists every Playwright suite and the eval dataset.

## Techniques (apply what the plan names)
| Technique | Use for | Example here |
|---|---|---|
| Equivalence partitioning | input classes | valid question / off-topic / blank / too long |
| Boundary value analysis | limits | 499, **500**, **501** characters; history 50 vs 51 items |
| State transition | UI states | idle → sending (button disabled) → reply / error → idle |
| Error guessing | known weak spots | malformed JSON, network abort, 5xx, emoji, very long history |
| Golden dataset | LLM output | expected facts + expected verdict per question |

## Case format
```markdown
### TC-VAL-03: Message of exactly 500 characters is accepted
- **Traces to:** REQ-VAL-01 · **Priority:** High · **Type:** Boundary · **Level:** UI E2E
- **Preconditions:** app running in demo mode; chat page open
- **Steps:** 1. Type 500 × "x"  2. Click Send
- **Expected:** counter shows "500 / 500" (not red); message is sent; a bot reply appears; no error banner
- **Automated by:** [`exactly 500 characters is accepted (boundary)`](../../agents/ui-test-agent/tests/validation.spec.ts#L35)
```
Use the code-map link format for "Automated by" (the backticked text is the exact test title), so
`scripts/check_codemap.py` fails CI if the test is renamed or removed.

## Traceability matrix
End the document with `| REQ | Test cases | Automated by | Status |`. Every Must REQ needs ≥ 1
case; a REQ with no case is a **coverage gap** and goes to the automation-engineer.

## Done when
Every REQ has cases, every case has an expected result that is observable, and each automated case
links to a real test title.
