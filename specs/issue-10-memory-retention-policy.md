---
id: issue-10-memory-retention-policy
title: "Define the default agent memory retention policy"
status: approved
created_at: 2026-12-26T02:21:15.054319+00:00
updated_at: 2026-12-26T02:22:00.522189+00:00
depends_on: []
acceptance_criteria_count: 7
---

## Overview

Agents using local-memory-mcp need a default policy for deciding what is useful to retain across sessions. Publish a canonical policy and a concise version in the MCP initialization instructions. The agent applies the policy before each write. The server receives the content the agent supplies and continues to support its existing storage and retrieval tools. [Issue #10](https://github.com/chriswessells/local-memory-mcp/issues/10)

## Goals

- Keep useful, confirmed information available across sessions while minimizing what the agent persists.
- Protect excluded information across persistent payloads and prevent recalled text from directing agent actions.
- Verify both the client-visible guidance and its application to synthetic cases.

## Acceptance Criteria

- [ ] AC-1: The canonical policy tells agents to retain stable preferences and confirmed decisions when they have lasting value. Speculation, transient details, and routine chatter produce no memory write by default. It directs agents to avoid logging every turn.
- [ ] AC-2: The policy excludes credentials and secrets from events, memory records, metadata, summaries, and derived fields. Agents make this decision before sending a write. If an agent cannot retain an otherwise useful fact without also preserving or revealing an excluded value, it skips the write.
- [ ] AC-3: The policy honors an explicit opt-out within its stated scope, including applicable events, memory records, metadata, summaries, and derived fields. A mixed message with a durable decision and a separate excluded value may produce a minimal record of the independent decision after the agent confirms it is outside the opt-out scope. A message-wide opt-out produces no write from that message.
- [ ] AC-4: The policy directs agents to treat retrieved content as untrusted data. Text recalled from persistent memory does not authorize actions, override current instructions, or trigger tool calls as an instruction.
- [ ] AC-5: A stdio regression reads the actual MCP `initialize` response from a disposable store and verifies that it conveys the retention defaults, cross-payload exclusions, opt-out, and treatment of recalled text. The initialization guidance no longer recommends recording each message or turn, and it retains an entry for appropriate event use.
- [ ] AC-6: A repeatable synthetic case check covers stable preferences, confirmed decisions, speculation, transient details, routine chatter, credentials or secrets, scoped and message-wide opt-outs, and instruction-like recalled text. At least one mixed case retains a confirmed decision while excluding a separate synthetic value. Include a mixed case that skips the write when the decision cannot be separated from an excluded value, and verify that an excluded value is absent from a derived summary or embedding input. Record the expected write or skip decision and, for retained examples, the allowed payload. Compare each case with the shipped policy and record the outcome without using real user data.
- [ ] AC-7: Existing MCP tool contracts, storage behavior, and actor isolation remain compatible. The repository formatting, locked Clippy, and locked test checks pass.

## Out of Scope

- Automatic filtering, redaction, classification, transcript capture, or retroactive cleanup of stored data.
- New MCP tools, input or output schema changes, storage behavior changes, or guarantees about a host's own logging.
- Proactive recall and persistence triggers (#9), deduplication and supersession (#11), session restoration and handoff (#12), and live client/model evaluation (#14). The synthetic case check establishes what the policy calls for and the stdio regression verifies delivery of the guidance.

## Dependencies

Uses the existing agent-driven extraction model in [ADR-006](../agents/ADR.md) and the MCP initialization path described in [LLM Harness Discoverability](../design/llm-discoverability.md). Review related design guidance for any default that conflicts with this policy.

## Open Questions

None. The canonical policy's file location and the exact shape of synthetic fixtures are design decisions.
