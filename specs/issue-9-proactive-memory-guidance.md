---
id: issue-9-proactive-memory-guidance
title: "Add proactive memory guidance to MCP initialization"
status: approved
created_at: 2026-12-26T04:08:10.566233+00:00
updated_at: 2026-12-26T04:08:10.566233+00:00
depends_on: []
acceptance_criteria_count: 5
---

## Overview

The MCP initialization instructions describe available memory tools and how to use them. Add a concise decision guide that helps clients recognize when prior context matters, when a durable update is warranted, and when to answer directly. The guidance is available to clients in the initialization response and describes recommended behavior. [Issue #9](https://github.com/chriswessells/local-memory-mcp/issues/9)

## Goals

- Give clients distinct triggers for recall, eligible new writes, confirmed corrections, and requests that need no memory.
- Preserve the retention, deduplication, and handoff rules already on the base branch.
- Verify delivery through the real stdio MCP entry point.

## Acceptance Criteria

- [ ] AC-1: The initialize instructions explain when to recall. For a request to continue prior project work, they recommend confirming the store, actor, and project scope before scoped retrieval and checking stale claims against current evidence. For a self-contained question that depends on no prior context and produces no eligible durable fact, they recommend answering with neither a memory read nor a write.
- [ ] AC-2: The initialize instructions recommend saving a confirmed decision or stable preference with lasting value after applying the existing retention policy and checking for an equivalent active record in scope. They direct a confirmed correction of an existing in-scope fact to the matching active record through the existing update action, preserving history and avoiding a second active record.
- [ ] AC-3: The decision guide gives a brief continuation example and a brief self-contained-question example. It frames calls as recommendations that depend on client behavior. The shipped instructions retain opt-out, exclusion of secrets and derived sensitive data, and treatment of recalled text as untrusted data. They retain exact-scope duplicate checks and the existing distinction between correction, factual withdrawal, and erasure.
- [ ] AC-4: A focused regression starts the real stdio server with a disposable absolute store home, sends MCP `initialize`, and examines `result.instructions`. It verifies the recall, eligible persistence, correction, and skip guidance, both scenarios, and the advisory wording. The test supplies no separate client prompt and fails on the pre-change initialization response.
- [ ] AC-5: Existing MCP tools, schemas, store operations, and retrieval behavior remain compatible. The repository formatting check, locked Clippy, and locked test suite pass, including existing guidance and handoff checks.

## Out of Scope

- New MCP tools, request or response schema changes, and changes to persistence, retrieval, or store behavior.
- Automatic server-initiated tool calls, lifecycle hooks, and guarantees about what any host or model will do.
- New retention, consolidation, or session-restoration policy. Client-specific prompts, portable skills, and model-dependent before-and-after evaluation are tracked separately.

## Dependencies

The [default retention policy](../docs/memory-retention-policy.md), [memory deduplication guide](../docs/memory-deduplication.md), and [session restoration and handoff guide](../docs/session-restoration-handoff.md) are available on the base branch. [Issue #14](https://github.com/chriswessells/local-memory-mcp/issues/14) tracks model-dependent evaluation separately. The board asks for a baseline on the pre-change build and a follow-up run after this guidance changes.

## Open Questions

None. Exact wording and the location of the decision guide within the initialization instructions are design decisions.
