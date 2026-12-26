---
id: design-issue-7-filtered-vector-search
spec: issue-7-filtered-vector-search
title: Complete filtered vector search
status: approved
created_at: 2026-12-26T01:05:46Z
depends_on: [design-issue-8-store-switch]
components: [vector-query, recall-regression-tests]
---

## Architecture

Keep sqlite-vec's bounded nearest-neighbor query as the fast path. Return its results when it fills the requested limit with eligible records. The candidate window contains the nearest global vectors, so no vector outside the window can be strictly closer than the last result of a full eligible page. Equal-distance order remains unspecified.

When the fast path underfills, replace the partial result with an exact query over all eligible embedded records. Select records by actor, validity, namespace and strategy, look up their embeddings, compute L2 distance, then apply the requested limit. The fallback has no nearest-neighbor candidate cap. Both steps run on the existing SQLite connection. Returning one query's results avoids mixing two snapshots or keeping duplicate records.

## Component Breakdown

### Vector query

- Keep the existing 384-dimensional and finite-value validation in `Connection::search_vector`. After validation, return an empty result for a direct database call with limit zero. The MCP layer continues to clamp its public limit.
- Build the eligibility predicates and bind values once for both query paths. Preserve actor equality, `is_valid = 1`, exact namespace equality, escaped namespace prefix matching with the existing `escape_like`, and strategy equality. Interpolate only fixed SQL fragments and placeholder numbers. Bind the embedding bytes, actor, optional filters and limits as values.
- Use the existing capped global KNN window, with saturating multiplication before the cap. Skip it if the requested limit exceeds the cap and a full result is impossible. Use one row decoder and keep the existing query error mapping.
- The fallback starts from `memories AS m CROSS JOIN memory_vec AS v ON v.memory_id = m.id`. The join order puts the actor-scoped relational search before sqlite-vec's ID lookups, and the inner join excludes records with no embedding. Use `vec_distance_l2(v.embedding, ?1)` as the distance column, `ORDER BY distance ASC`, and the bound result limit. Rank IDs and distances in a bounded inner query, then load full records for those IDs and order the outer result by distance. This keeps text and metadata out of the ranking sort. sqlite-vec uses the same float32 L2 routine in the scalar function and the current KNN branch.

### Recall integration

Keep `Db::search_vector`, `SearchVectorParams` and the MCP tool contract unchanged. Update the over-fetch comments to describe a fast-path bound. The vector-only score conversion and hybrid reciprocal rank fusion consume the complete eligible results from the database without changes.

## Mapping to Acceptance Criteria

| AC | Component | Approach |
|---|---|---|
| AC-1 | Vector query | Query the five-record cross-actor fixture at limits 1 and 2 and compare result IDs. |
| AC-2 | Vector query | Seed more than 1,000 closer ineligible embeddings and assert both farther eligible IDs in L2 order. |
| AC-3 | Vector query | Independently starve the exact and prefix cases with four closer records that fail only the namespace filter. Include namespace children and literal underscore and percent lookalikes as specified. |
| AC-4 | Vector query | Use four closer same-actor embeddings of another strategy and expect the eligible result at limit 1. |
| AC-5 | Vector query | Use four closer invalid embedded records and an eligible record without an embedding. Assert the sole valid embedded result. |
| AC-6 | Vector query and recall | Assert L2 top-k order among eligible records and the existing vector-only score for a known nonzero distance, including a query that underfills the bounded pass. |
| AC-7 | Hybrid recall | Assert the lexical and separate vector-only hit survive fusion under the more-than-1,000-exclusion fixture, with RRF scores. |
| AC-8 | MCP tool | Exercise the existing retrieve-memory-records method with an embedding and `top_k`. Assert eligible record IDs and score in the unchanged result shape. |
| AC-9 | Validation | Run the focused regression tests and the full locked Cargo suite. |

## Design Decisions

An exact query alone would be simpler, but point-reading every vector costs more for dense matching scopes. In a scratch SQLite database with 20,000 embeddings, the existing bounded path took about 7 ms for the dense case and the exact scalar query took about 167 ms. The exact query took about 0.5 ms for a scope with only 20 eligible records. These measurements guide the path selection and do not set a latency guarantee. The implementation should verify with a representative query plan that the fallback searches by actor and uses ID point lookup on the vector table.

An adaptive window alone still underfills at the engine limit. A vec0 `memory_id IN` query proved unreliable when its eligible IDs included a record without an embedding in the bundled version. The scalar join excludes these rows directly and needs no migration, dependency change or auxiliary vector metadata.

## Risks and Mitigations

- An underfilled query pays for the fast scan and a filtered exact scan. The fallback must inspect all vectors eligible for ranking. Use the indexed relational scope first and return only the requested number of rows.
- Different filter construction would risk actor leakage or inconsistent eligibility. Use one predicate string and one ordered set of bindings for both paths, then use targeted fixtures for each filter.
- A caller can pass a very large direct database limit. Skip the capped KNN branch when it cannot fill the limit, bind the unsigned limit as a SQLite integer and avoid allocating a result buffer based on the limit. The MCP limit policy stays unchanged.
- The integration wave follows the merged store-switch work so it can reuse the validated release baseline. Vector retrieval has no runtime dependency on that fix.
