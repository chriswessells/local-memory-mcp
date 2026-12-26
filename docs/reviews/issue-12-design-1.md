---
id: issue-12-design-1
title: Issue 12 independent design reviews
status: approved
created_at: 2026-12-26T03:19:00Z
---

## Principal engineer

**Verdict:** APPROVED
**Overall Severity:** medium
**Iteration:** 1 of 5

The reviewer verified the MCP envelopes, scope filters, and stdio helpers against AC-1 through AC-6. The guide should document dedicated connections or serialization of store switches and scoped calls. The fixture should explicitly shut down both processes, use the success-checking tool helper, and use the same query and result cap for the isolation controls.

## Architect

**Verdict:** APPROVED
**Overall Severity:** medium
**Iteration:** 1 of 5

The reviewer verified that the six criteria fit the existing caller-owned memory workflow and that the guide and fixture have disjoint write paths. Verify the configured server and store home when establishing trusted scope. The machine provenance builder requires `src/` or `infra/` implementation paths. The run must preserve the completion gate and report a provenance blocker if the builder cannot trace the guide.

## Execution plan

**Verdict:** APPROVED
**Overall Severity:** none
**Iteration:** 1 of 5

The architect independently validated digest `2043ded7ed89dfb4d9e2ed97bf1bbd6ae87a788357fbe6e2641e9c0df109e1df`. The plan has one dependency-free wave for issue #12. The coder owns the guide and README. Quality starts afterward, owns the stdio fixture, and reports test results for the principal engineer's review. Passing provenance is required for completion.

## Named run execution plan

**Verdict:** APPROVED
**Overall Severity:** none
**Iteration:** 1 of 5

The architect independently validated `issue-12` at digest `41807effb6d584de82928d0746d20b0a7c286dcd98ec87e85ce8c16a52bfe2b0`. The single wave selects the existing #12 spec and design and declares `README.md` and `docs/session-restoration-handoff.md` as deliverables. The coder verifies the existing handoff, quality reruns the checks, and the principal engineer reviews the current artifacts. Completion requires fresh run-bound evidence and passing named provenance. The earlier run and its evidence remain in place.
