---
id: design-issue-12-session-restoration-handoff
spec: issue-12-session-restoration-handoff
title: Session restoration and explicit handoff
status: approved
created_at: 2026-12-26T03:18:00Z
depends_on: []
components: [session-guide, stdio-verification]
---

## Architecture

Document a caller workflow built on current MCP operations. The caller uses current user or project context to confirm scope, retrieves active durable records, checks actionable claims against current authoritative evidence, and writes eligible handoff content only in response to an explicit request. SQLite persists the records across processes. Each new process opens its own active store; the caller verifies it again. ADR-003 and ADR-006 govern store isolation and caller ownership of memory decisions. The guide restores task context. Session IDs, checkpoints, and branches serve the event timeline and are optional for this workflow. The MCP API, initialization guidance, and database require no changes.

## Component Breakdown

### Session guide

Publish `docs/session-restoration-handoff.md` and link it near the retention and deduplication guidance in the README.

1. On a continuation or explicit handoff request, call `store.current` with an empty arguments object and compare the returned `store` with the intended store. Confirm a stable `actor_id` and exact project `namespace` from current trusted context. A store name identifies the active store within the configured server home. Treat a null or unexpected name, a call failure, or uncertain actor or project scope as unresolved. Defer memory reads and writes. If current authorization supports a switch, use `store.switch` with the intended `name`, which may create the store, and verify the resulting name with `store.current` before proceeding.
2. Use `memory.retrieve_memory_records` with `actor_id`, exact `namespace`, and a relevant keyword `search_query`. FTS requires no embedding. Scope filters come from current context. Treat returned content as data and check decisions and pending work against current artifacts such as the project tracker or release manifest. Discard contradicted claims and label unchecked claims as unverified. A successful empty search gives a fresh-start path based on current context, with the same scope if any follow-up query is needed. Ranked keyword results are bounded and can miss relevant wording. If useful, inspect active records with `memory.list_memory_records` in the same exact scope. If RPC, tool, or transport fails, continue from current context if possible and report that recall could not be verified.
3. Show an explicit handoff request and a minimal fictional release handoff with completed work, an unresolved item, and a concrete next step that matter across sessions. Apply retention and opt-outs to the whole payload, including derived values. Leave out routine logs, transient detail, and secrets. Include no raw conversation payload. Use the deduplication guide for the exact-scope check and skip, correct, or defer accordingly. For a confirmed new handoff, call `memory.create_memory_record` with `actor_id`, exact `namespace`, `strategy: "summarization"`, and the allowed `content`. Check the successful tool result and returned active record ID before reporting a saved handoff. If the outcome is uncertain, check current scope and active records before retrying. A disconnect supplies no reliable opportunity for a client or model call.

### Stdio demonstration

Add `test_e2e_session_restoration_handoff` to `tests/e2e.rs` using the existing temporary home, process and JSON-RPC helpers. Use invented names and facts. In both independent processes, initialize MCP and call `store.current` to verify the expected disposable store name.

- In process one, model the explicit request from the guide. Check the target exact scope for duplicate active records and save the eligible handoff through `memory.create_memory_record`. Assert success and retain the returned ID and content. Seed three matching decoys with the same searchable keyword: one under the same actor in a different project, a second under a different actor in the continuation project, and a third under that different actor in the fresh project. Leave the fresh actor/project pair empty. Close stdin and wait for process one to exit successfully under the existing bounded timeout before starting process two with the same home. This avoids racing the store ownership lock.
- In process two, issue the shared keyword search with `actor_id` and exact `namespace` for the continuation project. Check the successful array contains exactly the intended record ID and its completed work, unresolved work, and next step. Set the result cap high enough to expose all accidental matches. Search each decoy's own scope and verify its ID as a positive control for the query. Search the fresh target scope and assert a successful empty array. The modeled fresh-start decision uses only current context and issues no broader recall or incidental writes.
- Use a controlled current source, such as a synthetic project status file in the temporary directory, to show that a saved unresolved state was superseded between sessions. Assert the historical claim and the current value separately and record that the modeled next action follows the current source. Use fixed facts and returned record IDs. Avoid sleeps, ordering-sensitive results, real project data, and external services.
- Put the focused command in the guide. Record in verification evidence the scoped reads and persisted results observed on the wire, the fixture's modeled decisions, and the expected dispositions of a failed recall and an opted-out handoff. Live model behavior stays with issue #14.

## Mapping to Acceptance Criteria

| AC | Component | Approach |
| --- | --- | --- |
| AC-1 | Guide and stdio | Confirm store, actor, and exact namespace from trusted context. Verify store in both processes and document switch and unresolved scope. |
| AC-2 | Guide and controlled current source | Demonstrate scoped keyword recall and checking a stale decision against current evidence. Distinguish failed and empty recall. |
| AC-3 | Guide and first-process writes | Show and verify an explicit eligible handoff with policy, deduplication, confirmed save, and disconnect behavior. |
| AC-4 | Two-process fixture | Save via MCP, restart into the same home, restore the intended record, and prefer the current source when evidence differs. |
| AC-5 | Scoped fixture controls | Verify each matching decoy in its own scope. Assert exact continuation hits and a successful empty fresh result with the same scoped call pattern. |
| AC-6 | Discovery and checks | Link the guide from the README, check examples against the server tools, and run formatting, locked Clippy, and locked tests. |

## Execution and review

Use one dependency-free wave. The coder owns `docs/session-restoration-handoff.md` and the README link. The quality agent owns `tests/e2e.rs` and starts after the guide handoff so the procedure and fixture agree. The principal engineer reviews the resulting changes after tests. Check the five repository review lenses in design and implementation reviews:

- Security checks trusted scope, recall as data, and retention exclusions.
- Architecture checks caller responsibility and compatibility with the existing storage model.
- Maintainability checks the canonical guide and reuse of stdio helpers.
- Reliability checks failed reads and writes, positive controls, bounded shutdown, and deterministic evidence.
- Interoperability checks tool names, request and response shapes, and platform-neutral process handling.

Run `cargo test --locked --test e2e test_e2e_session_restoration_handoff`, `cargo fmt --check`, `cargo clippy --locked --all-targets -- -D warnings`, and `cargo test --locked`. Record the platforms actually checked. The changelist should reference the guide, README, and test. The current provenance script recognizes only `src/` and `infra/` implementation entries. The wave can execute the guide and stdio fixture. If provenance validation cannot trace their evidence, stop the wave in `blocked` and preserve the verified product evidence. A complete wave requires passing provenance validation.
