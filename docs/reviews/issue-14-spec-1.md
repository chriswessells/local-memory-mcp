---
id: issue-14-spec-1
title: Issue 14 specification review
status: approved
created_at: 2026-12-26T04:44:00Z
---

## Review Verdict

**Verdict:** APPROVED
**Overall Severity:** medium
**Iteration:** 1 of 5

## Findings

- **Medium · AC-2 and AC-3.** Allow only the operations declared for the fixture, including appropriate alternatives for scoped reads. A tool call outside that set is a deviation even when it fails or leaves memory unchanged. Record discovery separately.
- **Medium · AC-5.** Pin full server revisions and record comparability separately from individual scenario results. Differences in client, model, or configuration can invalidate a before-and-after comparison.

## Summary

All six criteria trace to the requested fixture coverage, scope and state checks, independent deterministic and live procedures, and repeatable synthetic evidence. The before-and-after sample from #9 supports both scoped listing and scoped retrieval as continuation alternatives.
