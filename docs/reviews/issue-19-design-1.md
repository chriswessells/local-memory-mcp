---
id: issue-19-design-review-1
title: Kiro integration design review
status: complete
created_at: 2026-12-26T19:32:00Z
---

## Review Verdict

**Principal engineer verdict:** NEEDS_CHANGES

**Architect verdict:** ARCHITECTURE_VIOLATION

**Overall Severity:** high

**Iteration:** 1 of 5

Both reviewers found that direct MCP seeding followed by a single Kiro launch would show server persistence and a cold start. Issue #19 requires an actual Kiro restart. They requested distinct Kiro launches and traces, confirmed exit of the first process and its MCP children, and a neutral fresh-conversation recall prompt in the second process.

Both reviewers recommended limiting the effective test profile to the two local MCP tools and distinguishing V2 permissions from V3 permissions. If the guide describes `includeMcpJson`, it must explain that it includes both user and workspace server definitions.
