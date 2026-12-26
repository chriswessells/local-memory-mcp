---
id: issue-11-memory-deduplication
title: Guide agents to deduplicate and supersede memories
status: approved
created_at: 2026-12-26T02:40:35.013826+00:00
updated_at: 2026-12-26T02:42:15.193512+00:00
depends_on: []
acceptance_criteria_count: 7
---

## Overview

Repeated facts can create duplicate active records, and corrections can leave conflicting records active. Publish a canonical guide and a concise version in MCP initialization so agents can check for existing records before deciding whether to create, skip, update, or invalidate a memory. The workflow applies to information eligible under the default retention policy. [Issue #11](https://github.com/chriswessells/local-memory-mcp/issues/11)

## Goals

- Compare eligible facts with active records in the intended store, actor, and exact namespace.
- Preserve prior records and their history when correcting or withdrawing an active fact.
- Verify the guidance, the synthetic decision cases, and the existing operations independently.

## Acceptance Criteria

- [ ] AC-1: Before creating a memory, the canonical guide directs the agent to check active records for the intended actor and exact namespace. For enumeration, it uses `memory.list_memory_records` with the exact `namespace`, active-only results, and `limit` and `offset` across pages when needed. Use a supported positive page size, advance by the number of rows returned, and stop on an empty page. A partial, bounded, or unstable listing cannot establish absence. It explains that an omitted create namespace becomes the literal `default` and that an omitted list namespace supplies no exact namespace filter. The default namespace example explicitly lists `namespace: "default"`. It keeps the check across strategies and excludes descendant namespaces from an exact match.
- [ ] AC-2: The guide explains that the filtered vector recall fix in #7 returns eligible embedded results up to the requested limit and that ranked recall finds candidates. A keyword or semantic miss alone cannot establish absence because ranking, query matches, and embedding availability affect results. For example, the agent checks exact-scope active listings before creating after a miss and defers a write when the relevant existing state cannot be checked.
- [ ] AC-3: The guide shows three policy decisions with concrete expected tool calls. An equivalent active fact in scope produces no write. A confirmed change to the same fact calls `memory.update_memory_record` with the intended `actor_id`, active `memory_record_id`, `action: "update"`, and `new_content`. A confirmed withdrawal calls the same tool with `action: "invalidate"` and no replacement. These actions preserve history and apply only to a confirmed in-scope record. The guide distinguishes factual withdrawal from requests to erase content or from private content the retention policy excludes. Invalidation retains the original record and cannot fulfill erasure. The guide refers erasure to the existing deletion workflow. A stale, ambiguous, or failed check does not authorize a fallback create or a write against another record.
- [ ] AC-4: A repeatable synthetic exercise uses invented inputs for repeat, correction, and withdrawal and records the expected decision and proposed call or absence of a write. It includes a ranked miss with a matching record found through exact-scope listing, and distinguishes a matching fact of another actor or namespace from an in-scope match.
- [ ] AC-5: A disposable stdio MCP regression reads the actual `initialize` response and verifies that the shipped guidance conveys scoped duplicate checks, the ranked miss caveat and exact-scope enumeration, and the skip, update with `new_content`, and invalidate decisions.
- [ ] AC-6: A disposable MCP sequence checks that ranked search can miss an in-scope active record that exact-scope enumeration finds, including when pagination is needed. It models the repeat by checking the match and issuing no additional write. For correction, the update returns the full valid replacement record with a new ID. The replacement is the only active version of that fact, while history retains the original content and links it to the replacement through `superseded_by`. For withdrawal, invalidation returns the same record ID with `is_valid: false` and `superseded_by: null`, and the record stays readable in history. Another actor's record and other namespace entries are untouched. Verify active and historical results through existing MCP reads.
- [ ] AC-7: MCP tool input and output schemas, store behavior, and retrieval behavior remain compatible. Repository formatting, locked Clippy, and the locked test suite pass.

## Out of Scope

- Server-side duplicate detection, semantic equivalence classifiers, automatic consolidation, and race-free check-and-create guarantees.
- Changes to tools, tool schemas, database migrations, ranking, or failure behavior. This guide uses existing scoped queries and mutation actions.
- Hard-deletion or retroactive privacy policy, proactive memory triggers (#9), session restoration and handoffs (#12), and live client or model behavior (#14). Synthetic exercises check decisions against the guide. Protocol tests check shipped instructions and existing operations.

## Dependencies

The [default agent memory retention policy](../docs/memory-retention-policy.md) from [issue #10](https://github.com/chriswessells/local-memory-mcp/issues/10), the [filtered vector search fix](issue-7-filtered-vector-search.md), and existing [memory tools](../design/memory-tools.md) and [search](../design/search.md) contracts are already available on the base branch.

## Open Questions

None. The guide's location and fixture details are design decisions.
