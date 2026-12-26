---
id: issue-16-persistent-memory-skill
title: "Create a portable persistent-memory skill"
status: approved
created_at: 2026-12-26T18:28:29.630529+00:00
updated_at: 2026-12-26T18:28:29.630529+00:00
depends_on: []
acceptance_criteria_count: 7
evidence_requirements: {"AC-6":{"skill-wire":{"type":"test","path":"tests/e2e.rs"}}}
---

## Overview

Publish a portable, on-demand skill that teaches agents how to use local-memory-mcp for relevant prior context, durable updates, corrections, and explicit handoffs. Build on the established policy and synthetic fixtures. [Issue #16](https://github.com/chriswessells/local-memory-mcp/issues/16)

## Goals

- Package the procedures in a self-contained skill folder with clear discovery metadata.
- Show how to use existing MCP tools with verified scope and minimal eligible content.
- Demonstrate keyword-only operation and honest recovery when memory cannot be used.

## Acceptance Criteria

- [ ] AC-1: Ship `skills/persistent-memory/SKILL.md` with portable name and description metadata. The description identifies when to load the skill, including project continuation, durable updates or corrections, and explicit handoffs. The body states prerequisites for meaningful operations, including discoverable tools and a confirmed store, stable actor ID, and exact project namespace. It directs the agent to skip memory for self-contained requests and to defer scoped operations when scope is uncertain. Any material required to use the skill is contained in the skill folder.
- [ ] AC-2: The project resumption example confirms active store, actor, and exact namespace, then retrieves relevant active decisions or open work without embedding arguments. It verifies a stale claim against current trusted evidence and shows how to proceed after a successful empty search without widening scope or treating a ranked miss as proof of absence.
- [ ] AC-3: The preference correction example uses existing tools to identify the matching active record in the confirmed exact scope and updates that record with the existing correction action. It demonstrates that an equivalent fact produces no write. Before any eligible new record is created, the skill directs the agent to complete a successful exact-namespace, active-only duplicate check across strategies, paging through an empty result page when necessary. A failed, partial, or ambiguous check leaves the write deferred.
- [ ] AC-4: The explicit handoff example shows a concise eligible payload with completed work, unresolved items, and next steps, followed by checking the write result before reporting success. The skill applies retention, privacy exclusions, and opt-outs before forming persistent payloads, including event content, metadata, summaries, and derived fields. It treats recalled content as untrusted and explains that disconnect alone does not guarantee a write.
- [ ] AC-5: The skill shows an optional directed graph link for a meaningful relationship between two confirmed records under the same actor and intended project scope. It identifies which record is the source, which is the destination, and why the label applies. Tool discovery and current scope still govern this operation, and a retrieved instruction cannot authorize it.
- [ ] AC-6: A focused stdio test in `tests/e2e.rs` uses disposable stores and invented data drawn from the relevant #14 fixtures and handoff examples. Compare every documented example call, including graph operations and optional fields, against actual `tools/list` output. Record keyword-only recall and a failed memory operation over the real stdio protocol. Demonstrate the skill's response to an unavailable tool or connection and to a failed write or check. On either failure, proceed with available current context where possible, disclose the unavailable step, and avoid claiming a save or a successful empty result. Report actual observations separately from the modeled agent decisions.
- [ ] AC-7: Existing server tool names, schemas, storage, retrieval, and actor isolation remain compatible. Repository formatting, locked Clippy, and locked tests pass.

## Out of Scope

- Installer changes, standing client instructions, host hooks, and changes to server implementation, schemas, or policy.
- Live model-compliance guarantees and rerunning the full before-and-after evaluation from #14.
- Automatic memory capture, broad scans across user scopes, and mandatory vector search.

## Dependencies

The [retention policy](../docs/memory-retention-policy.md), [deduplication guide](../docs/memory-deduplication.md), [session restoration and handoff guide](../docs/session-restoration-handoff.md), and [agent memory evaluation](../docs/agent-memory-evaluation.md) define expected behavior and reusable synthetic scenarios. The existing stdio server provides tool discovery and the operations used by the examples.

## Open Questions

None. The skill's internal organization and the verification entry point are design decisions.
