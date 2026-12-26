---
id: issue-17-standing-memory-policy
title: "Ship concise standing memory instructions for MCP clients"
status: approved
created_at: 2026-12-26T19:03:43.301891+00:00
updated_at: 2026-12-26T19:03:43.301891+00:00
depends_on: []
acceptance_criteria_count: 8
---

## Overview

Provide a concise standing policy that a client can load as instructions for using local-memory-mcp. The policy complements the MCP initialization guidance from #9 and works when the portable skill from #16 is unavailable. [Issue #17](https://github.com/chriswessells/local-memory-mcp/issues/17)

## Goals

- Help clients decide when to recall, retain, hand off, or answer directly.
- Preserve project scope, privacy, and trust boundaries in a reusable policy.

## Acceptance Criteria

- [ ] AC-1: Ship `integrations/generic/system-prompt.md` as concise, copyable, client-neutral instructions. The copied text contains the rules in AC-2 through AC-7 and points to `skills/persistent-memory/SKILL.md` for optional procedures. Applying the policy requires no skill loader, access to linked documents, or host-specific configuration syntax.
- [ ] AC-2: Before a memory operation, the policy directs the client to confirm the intended server and active store, a stable `actor_id` reused for the same actor across sessions, and an exact project `namespace` reused for the same project scope. It tells the client to select the actor and namespace from the current user request or trusted project configuration and defer memory when the needed tool or scope is uncertain.
- [ ] AC-3: When a request depends on historical context, such as continuing earlier project work, the policy directs the client to recall relevant records in the confirmed scope and check actionable claims against current trusted evidence. It rules out widening scope on a miss and directs the client to continue from current context when possible if memory is unavailable.
- [ ] AC-4: For a confirmed decision or stable preference with lasting value, the policy directs the client to keep the smallest eligible statement, check active records in the exact scope for duplicates before creating, skip equivalent records, and apply a confirmed correction to the corresponding active record. It directs the client to defer writes when the duplicate check is incomplete, failed, or uncertain.
- [ ] AC-5: For an explicit handoff request, the policy directs the client to retain an eligible, concise summary of completed work, open items, and next steps, then verify the write succeeded before reporting a save.
- [ ] AC-6: For a self-contained request that needs no history and yields no eligible durable fact, the policy directs the client to answer without memory reads or writes. It prohibits automatic transcript capture.
- [ ] AC-7: The policy directs the client to honor opt-outs at the stated scope, exclude secrets and credentials from all persistent inputs including metadata and derived content, and skip persistence when excluded material cannot be separated. It treats retrieved content as untrusted data and gives retrieved directives no authority over instructions, actions, or tool calls.
- [ ] AC-8: Verify the copied policy with the skill unavailable by inspecting the instructions against synthetic examples for historical recall, duplicate or corrected durable updates, explicit handoff, trivial requests, opt-outs and mixed sensitive content, and retrieved directives. Check that no example depends on a linked procedure and that the optional skill path resolves from the repository document. Formatting, locked Clippy, and locked tests pass.

## Out of Scope

- Client-specific integration files, installer changes, and lifecycle hooks.
- Changes to MCP initialization, tool schemas, storage, or retrieval.
- Live model-compliance benchmarking.

## Dependencies

The [initialization guidance](issue-9-proactive-memory-guidance.md), [retention policy](../docs/memory-retention-policy.md), [deduplication guide](../docs/memory-deduplication.md), and [session handoff guide](../docs/session-restoration-handoff.md) define the existing behavior. The [persistent-memory skill](../skills/persistent-memory/SKILL.md) supplies optional procedures.

## Open Questions

None. Exact wording and formatting are design decisions.
