---
id: issue-13-initialization-schema-guidance
title: "Align MCP initialization guidance with tool schemas"
status: approved
created_at: 2026-12-26T02:00:59.724619+00:00
updated_at: 2026-12-26T02:00:59.724619+00:00
depends_on: []
acceptance_criteria_count: 6
---

## Overview

The MCP initialization response misstates which tools need an actor, which records namespace deletion affects, and whether memory listing accepts a metadata filter. Align the instructions clients receive with the published tool schemas and existing store behavior. [Issue #13](https://github.com/chriswessells/local-memory-mcp/issues/13)

## Goals

- Explain actor-scoped operations, the active store's shared namespace registry, and expiration cleanup across actors in the active store.
- Describe metadata as stored with the record and advertise only supported listing filters.
- Verify the initialization text and tool schemas through the stdio MCP interface.

## Acceptance Criteria

- [ ] AC-1: The `initialize` response names `memory.create_namespace`, `memory.list_namespaces`, and `memory.delete_expired_events` as the non-store tools that do not require `actor_id`. Compare this exception set with the `required` fields in the non-store `tools/list` schemas and verify that store tools continue to omit that requirement.
- [ ] AC-2: The initialization text describes namespace creation and listing as operations on the shared registry in the active store. A protocol check confirms explicitly registered entries are listed without an actor argument and a path used only by memory records is absent from the registry.
- [ ] AC-3: The initialization text describes expiration cleanup as deleting expired events across actors in the active store. A temporary-store test verifies cleanup removes expired events from two actors and retains an unexpired event.
- [ ] AC-4: The initialization text describes namespace deletion as deleting records belonging to the supplied actor in the exact named namespace and removing the shared registration. Verify `memory.delete_namespace` requires `actor_id`, another actor's same-path records survive, and the shared entry is absent after successful deletion.
- [ ] AC-5: The initialization text describes metadata as stored with a memory record and makes clear that `memory.list_memory_records` has no metadata filter. Compare the guidance with the listing schema, which requires `actor_id`, exposes `namespace`, `namespace_prefix`, `strategy`, and `valid_only` as filters and `limit` and `offset` for pagination, and exposes neither `metadata` nor `metadata_filter` as an input property.
- [ ] AC-6: The regression checks read the actual MCP `initialize` and `tools/list` responses over stdio against a disposable store. The repository's formatting, Clippy, and locked test checks pass.

## Out of Scope

- Tool renames, input or output schema changes, and changes to storage or query behavior.
- New metadata filters or proactive recall, persistence, and handoff policy.

## Dependencies

Uses the current MCP instructions and tool schemas and the existing namespace, event, and memory handlers. See [LLM Harness Discoverability](../design/llm-discoverability.md).

## Open Questions

None.
