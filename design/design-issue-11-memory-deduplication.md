---
id: design-issue-11-memory-deduplication
spec: issue-11-memory-deduplication
title: Guide agents to deduplicate and supersede memories
status: approved
created_at: 2026-12-26T02:42:33.803977+00:00
updated_at: 2026-12-26T02:44:30.046682+00:00
depends_on: []
components: [agent-guide, mcp-guidance, verification]
---

## Architecture

Keep equivalence and write decisions with the agent, consistent with ADR-006. Apply the retention policy first. Publish a canonical guide and deliver its main decisions through the existing static `MemoryServer::get_info` instructions. The MCP tools continue to provide scoped reads and explicit writes. Schemas, handlers, database behavior, ranking, and error behavior stay unchanged.

## Component Breakdown

### Canonical agent guide

- Publish `docs/memory-deduplication.md` and link it from the README. Establish the intended active store, stable `actor_id`, and exact `namespace`. A create with no namespace uses the literal `default`. A list call with no namespace filters only by actor and any other supplied fields. Pass `namespace: "default"` explicitly when checking a default-namespace create. Use `memory.list_memory_records` with the exact namespace and active-only results. Omit namespace prefix and strategy filters so descendants stay outside the check and matching facts across strategies stay visible.
- Use ranked recall to find candidates. Issue #7 fixed the filtered vector candidate cutoff. Text matching, ranking limits, and embedding availability can still produce a miss. Before creating after a miss, inspect exact-scope active records for equivalents. For stable results, use a supported positive page size such as 100, begin at offset zero, advance by the returned row count, and stop on an empty page. Defer if the check fails, is bounded before exhaustion, is unstable, or leaves the match ambiguous. A check followed by a create uses separate calls and can race a concurrent write.
- Skip a repeat when the active fact in scope is equivalent. For a confirmed change to the same fact, call `memory.update_memory_record` with `actor_id`, the matching active `memory_record_id`, `action: "update"`, and `new_content`. The full valid replacement has a new ID. The old record retains its content, becomes invalid, and points to that ID through `superseded_by`. Explain that the replacement inherits actor, namespace, and strategy. Its metadata and source session are unset, and vector search for the replacement requires supplying `new_embedding` computed from eligible replacement text. For a confirmed factual withdrawal, call the same tool with `action: "invalidate"` and omit replacement fields. The same record remains readable as invalid with no successor. Use `valid_only: false` to inspect history. Defer or recheck scope after a stale or failed write before deciding what to do. Refer erasure requests to the existing hard-deletion workflow. Invalidation retains the original payload and the retention policy governs excluded material.

### MCP guidance

- Add a concise consolidation paragraph to `SERVER_INSTRUCTIONS` in `src/tools.rs`. Cover the active actor and exact namespace check before saving, the literal default, ranked recall's limited role, exact active listing through exhaustion, and the skip, update with `new_content`, and invalidate choices. Keep the distinction between factual withdrawal and erasure, and defer uncertain or incomplete checks. Remove the existing "in insertion order" phrase from the list discovery description because it conflicts with its documented `created_at DESC` ordering. Preserve the actual ordering and input contract.
- Add an assertion against the actual disposable stdio `initialize` result for the scoped check, ranked miss fallback, and three decisions. Check the changed list description in `tools/list` with focused assertions. Existing tools and initialization fields stay available.

### Verification

- In the guide, give synthetic repeat, correction, and withdrawal cases with expected decisions and concrete call arguments or no write. Include an FTS miss resolved through exact-scope listing, an out-of-scope counterpart, and an incomplete or ambiguous check. Quality independently applies the written rules and records the expected and observed decision per case. This evaluates the guide. Issue #14 covers live client behavior.
- Use existing stdio helpers in `tests/e2e.rs` with a disposable store. Seed a target fact in the exact namespace, a distinct newer fact in the same scope, and matching facts under another actor and a descendant namespace. Seed the target without a create namespace, explicitly list namespace `default`, use distinct strategies for the two in-scope records, and use `default/child` as the descendant control. Give the two in-scope fixtures distinct fixed timestamps during setup so the target lands on the second one-row page without sleeps or timestamp ties. If setup uses the database directly, close the fixture connection before starting the server. Keep all search, paging, correction, withdrawal, and state assertions on the MCP interface. Compare scope and history by returned ID rather than depending on history ordering.
- Search using a nonmatching keyword form of the target fact and verify the ranked result omits it. Enumerate with `limit: 1` and verify both in-scope records across pages and an empty final page. Model the repeat by issuing no extra write and verify the active scoped count and original ID. Update the target with `new_content`, verify the returned valid replacement and its new ID, and compare active and historical listings to confirm the original content and successor linkage. Invalidate the replacement and verify the same ID, invalid status, and a null successor, plus unchanged history and untouched unrelated records. Explicitly compare the other actor and descendant records with their starting values.

## Mapping to Acceptance Criteria

| AC | Component | Approach |
| --- | --- | --- |
| AC-1 | Agent guide and MCP scope check | Specify exact actor and namespace, literal default, active-only scope, and paging. Confirm known same-scope rows and excluded scope controls over stdio. |
| AC-2 | Agent guide and stdio retrieval | Explain issue #7 and limits of ranked results. Demonstrate a ranked miss with a record found through a later exact-list page. |
| AC-3 | Agent guide and existing mutation tools | Show exact skip, update, and invalidate decisions and where an erasure request belongs. Check the mutation results, active set, and preserved record history. |
| AC-4 | Independent synthetic exercise | Record dispositions and write arguments for repeat, correction, withdrawal, a ranked miss, and scope controls. |
| AC-5 | Stdio initialization | Read the real `initialize` result and assert the scope, fallback, and mutation guidance. |
| AC-6 | Stdio lifecycle | Model the repeat, correct and withdraw through existing calls, and verify preserved history and unchanged records in other scopes. |
| AC-7 | Compatibility and repository checks | Restrict production edits to instructions and discovery prose. Run repository checks and review the diff for contract preservation. |

## Implementation and Review Plan

Run one wave with no unresolved dependencies. The coder owns `src/tools.rs`. The writer owns `docs/memory-deduplication.md` and the README link. These paths are disjoint. Quality starts after both handoffs, owns `tests/e2e.rs`, and reports synthetic decisions and protocol results for the parent to persist. The principal engineer independently checks AC-1 through AC-7, especially scope, historical effects, and unchanged contracts. Exit checks include the focused stdio tests, `cargo fmt --check`, `cargo clippy --locked --all-targets -- -D warnings`, and `cargo test --locked`.

## Risks and Mitigations

- Ranked misses and partial or changing lists can cause duplicates. Enumerate exact-scope active records where possible and defer when the check is incomplete or unstable.
- Updating by a stale record ID can fail. Recheck the intended actor, namespace, and active record before another decision.
- Withdrawal can be mistaken for erasure. Explain that the original stays in history and identify erasure as a separate hard-deletion workflow.
- Synthetic decisions and tool results answer different questions. Label that evidence separately and keep live client evaluation in issue #14.
