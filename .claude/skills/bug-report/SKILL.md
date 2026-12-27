---
name: bug-report
description: Use when a defect is found (failing test, exploratory finding, eval issue, user report). Defines the bug report template, severity vs priority definitions, evidence rules and the root-cause section with exact file:line, writing to docs/qa/bug-reports/BUG-xxx.md.
---

# Bug report

**Goal:** a developer can reproduce the bug in under 5 minutes and knows where to look in the code.

## Rules
- **Reproduce first.** No report without a reproduction you actually ran (command or steps) and its real output.
- **One bug per report.** Title = *what is wrong where*, e.g. "Chat fails with 422 after 26 messages".
- **Evidence**: exact request/response, error text, screenshot or trace path, test name.
- **Root cause**: use the **codebase-map** skill to link the responsible lines (code-map link format).
  Mark it *confirmed* (you read the code and it explains the behaviour) or *suspected*.
- Never edit product code in a bug report; suggest a fix instead.

## Severity (impact on the user), set by the reporter
| Severity | Meaning |
|---|---|
| Critical | data loss, security issue, app unusable for everyone |
| High | a core feature fails with no workaround |
| Medium | feature fails but a workaround exists, or an edge case of a core feature |
| Low | cosmetic, wording, minor inconvenience |

**Priority** (P1-P4, how soon to fix) is set at triage and may differ: a Low-severity typo on the
landing page can be P1. LLM-quality defects (hallucination, unsupported claims) are at least High.

## Template
```markdown
# BUG-001: <title>
| Field | Value |
|---|---|
| Severity / Priority | High / P2 (proposed) |
| Status | Open / Confirmed / Fixed / Won't fix (planted defect) |
| Found by | bug-hunter (exploratory) / UI agent / eval agent |
| Environment | demo mode, commit <sha>, Chromium |
| Requirement | REQ-xxx (or "none: requirement gap") |

## Steps to reproduce
## Expected result
## Actual result (with evidence)
## Root cause (confirmed | suspected)
[`symbol`](relative/path#Lnn-Lmm): explanation
## Suggested fix
## Regression test
Test name / file that will prove the fix (or `test.fail()` marker documenting the open bug).
```
