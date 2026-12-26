---
id: issue-7-filtered-vector-search
title: Rank eligible memories in vector search
status: approved
created_at: 2026-12-26T01:02:42.228883+00:00
updated_at: 2026-12-26T01:04:27.318498+00:00
depends_on: []
acceptance_criteria_count: 9
---

## Overview

Vector search currently ranks a bounded set of neighbors across the entire store, then applies the caller's eligibility filters. Closer records outside the search scope can crowd out eligible memories and make a search appear empty. [Issue #7](https://github.com/chriswessells/local-memory-mcp/issues/7)

A vector query returns the nearest eligible embedded records up to its limit. A record is eligible when it belongs to the requested actor, is valid, and satisfies any supplied namespace or strategy filter. Exact and prefix namespace options keep their existing matching rules.

## Goals

- Preserve actor isolation and all existing eligibility filters while returning complete eligible results up to the requested limit.
- Keep ascending L2 distance at the database layer and the existing vector score conversion in MCP responses.
- Use the corrected vector results in hybrid search while preserving its reciprocal rank fusion and text-query fallback behavior.

## Acceptance Criteria

- [ ] AC-1: With four closer embedded records for actor B and one farther embedded record for actor A, vector search for A returns exactly A's record at both limits 1 and 2.
- [ ] AC-2: With more than 1,000 closer ineligible embeddings and at least two farther eligible ones at different distances, a limit of 2 returns both eligible IDs in ascending L2 distance.
- [ ] AC-3: For each of exact namespace and namespace prefix, a limit of 1 returns a farther eligible embedding when four closer embeddings for the queried actor fail only the namespace predicate. The exact fixture includes excluded child and unrelated namespaces. The prefix fixture includes an eligible descendant and closer lookalikes that would match if an underscore or percent in the supplied prefix acted as a wildcard.
- [ ] AC-4: With four closer valid embeddings for the queried actor that fail only the requested strategy and a farther embedding with that strategy, a limit of 1 returns the farther eligible record.
- [ ] AC-5: With four closer embeddings for the queried actor that fail only the validity predicate and a farther valid embedding, a limit of 1 returns the valid record. A separate record matching the caller's scope and validity rules is excluded from vector-only search when it has no embedding.
- [ ] AC-6: With at least three eligible embeddings whose L2 distances differ, a limit of 2 returns the two nearest IDs in distance order. Vector-only recall preserves the score conversion of one divided by one plus the L2 distance, verified with a known nonzero distance.
- [ ] AC-7: A hybrid query with a matching lexical record and a separate eligible vector-only record returns both with a limit of 2, even when more than 1,000 ineligible vectors are closer than the eligible vector-only record. Results retain reciprocal rank fusion scoring when both branches contribute.
- [ ] AC-8: `memory.retrieve_memory_records` retains its inputs and response shape. A vector query through this entry point honors `top_k` and returns the eligible record with its score.
- [ ] AC-9: The existing suite and the new regression tests pass with `cargo test --locked`.

## Out of Scope

- Changes to the MCP tool schema, on-disk database schema, embedding representation, distance metric, or score conversion.
- Changes to FTS-only ranking, text sanitization, hybrid rank fusion, or the public result-limit policy.
- A new tie-breaking contract for equal vector distances.

## Dependencies

The current search contract and storage model, including the existing 384-dimensional embeddings and sqlite-vec extension. See [Search design](../design/search.md), `src/db.rs`, and `src/search.rs`.

## Open Questions

None for this specification. The implementation strategy for complete filtered retrieval belongs in the design.
