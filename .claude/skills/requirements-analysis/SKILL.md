---
name: requirements-analysis
description: Use when turning a feature description, user story, ticket or existing behaviour into testable requirements. Produces numbered requirements (REQ-xxx) with Given/When/Then acceptance criteria, testability notes and an open-questions log, in the template at docs/qa/requirements.md.
---

# Requirements analysis

**Goal:** every behaviour the product must have is written down once, is unambiguous, and can
be proved by a test. Downstream skills (test-planning, test-case-design) consume the REQ ids.

## Inputs (read in this order)
1. The request / ticket / user story.
2. Existing docs: `apps/demo-app/README.md`, `README.md`.
3. The code that implements it: use the **codebase-map** skill to jump to the right lines
   instead of searching. Code is the source of truth for *current* behaviour; the request is the
   source of truth for *intended* behaviour. Record any difference as an open question.

## Method
1. **Decompose** into functional areas (e.g. Chat API, Validation, Answers, UI states, Errors).
2. **Write each requirement** as one sentence with a single "shall". Give it an id `REQ-<AREA>-<nn>`.
3. **Add acceptance criteria** in Given/When/Then. Include at least one negative criterion for every
   input-handling requirement.
4. **Check quality** for each requirement (reject or rewrite any that fails):
   - *Atomic*: one behaviour. *Unambiguous*: no "fast", "user-friendly", "etc.".
   - *Testable*: a pass/fail observation exists. *Traceable*: has a source (ticket, doc, code line).
5. **Classify**: priority (Must / Should / Could) and risk (High / Medium / Low; see test-planning).
6. **Log open questions and assumptions**: anything you had to guess. Never silently invent behaviour.
7. **Non-functional**: list security, accessibility, performance and reliability expectations separately (`REQ-NFR-nn`).

## Output template

```markdown
| ID | Requirement | Acceptance criteria (Given/When/Then) | Priority | Risk | Source |
|---|---|---|---|---|---|
| REQ-VAL-01 | The system shall reject messages longer than 500 characters. | Given the chat page, When I send 501 characters, Then I see "Message is too long" and nothing is sent. | Must | High | [`ChatRequest`](...models.py#L13) |
```
Followed by **Open questions** (`Q-nn`, owner, status) and **Assumptions** (`A-nn`).

## Done when
- Every functional area has requirements; every Must has ≥ 1 negative criterion.
- Every requirement has a source link; code links follow the code-map link format so CI verifies them.
- Open questions are listed rather than guessed.
