---
id: design-issue-13-initialization-schema-guidance
spec: issue-13-initialization-schema-guidance
title: Align MCP initialization guidance with tool schemas
status: approved
created_at: 2026-12-26T02:02:20.328964+00:00
updated_at: 2026-12-26T02:03:54Z
depends_on: []
components: [mcp-guidance, stdio-regressions]
---

## Architecture

Keep the existing MCP initialization path. `MemoryServer::get_info` sends the static `SERVER_INSTRUCTIONS`, and the registered tool schemas supply the wire argument contract. Update the client-facing guidance in `src/tools.rs` and compare it with the emitted schema and existing handler behavior in `tests/e2e.rs`. Tool names, input and output shapes, annotations, error handling, and database behavior stay unchanged.

## Component Breakdown

### MCP guidance

- Keep the existing advice to use a stable `actor_id` for actor-scoped operations. State that `store.*` and the three named non-store exceptions do not require it. Describe `memory.create_namespace` and `memory.list_namespaces` as operating on the active store's shared registry. Listing returns explicit registrations, so a memory can have a namespace path without creating a registry entry. State that `memory.delete_expired_events` deletes expired events across actors in the active store.
- Explain that `memory.delete_namespace` deletes only the supplied actor's records in the exact named, registered namespace and removes the shared registration. Other actors' records at that path survive. Qualify the sibling reference in the `memory.create_namespace` description to reflect the same actor scope.
- Keep metadata described as a stored JSON object. Explain that `memory.list_memory_records` cannot filter on metadata and identify the published filters `namespace`, `namespace_prefix`, `strategy`, and `valid_only`, with `limit` and `offset` for pagination.

### Stdio regression tests

- Use `TempDir` and the existing `spawn_server`, `mcp_initialize`, `send_request`, `read_response`, `call_tool`, and `extract_tool_text` helpers. Compare the exact expected non-store exception set with the tools whose `inputSchema.required` omits `actor_id`, treating an absent `required` array as empty. Verify store tools omit the requirement and `memory.delete_namespace` still requires it. Assert targeted claims in the relevant paragraphs of the actual initialization instructions. Avoid snapshotting the full text.
- Register a shared path via `memory.create_namespace`. Add memories for two actors at that path, plus a memory for the deleting actor at an unregistered child path. List without an actor and check only the registered path is present. Delete the registered path as one actor and check the returned count, the now-absent shared registration, the deleting actor's missing exact-path record, the other actor's surviving record, and the deleting actor's surviving child-path record. Read each actor's records by actor and namespace to check the resulting state.
- Create one expired event for each of two actors with a fixed past UTC timestamp, plus an unexpired event with a fixed future UTC timestamp. Send the actorless cleanup call, assert two deletions, and verify the remaining event IDs with actor-scoped listing. This fixture uses existing MCP operations and needs no sleeps or direct database writes.

## Mapping to Acceptance Criteria

| AC | Component | Approach |
| --- | --- | --- |
| AC-1 | MCP guidance and stdio schema | Compare the named actor exceptions in the initialization text with the exact non-store exception set in `tools/list`. Check the store tools separately. |
| AC-2 | MCP guidance and namespace behavior | Check the shared active-store registry wording. Compare registered and memory-only paths in an actorless list call. |
| AC-3 | MCP guidance and event behavior | Check the active-store and cross-actor wording, deletion count, and surviving event IDs. |
| AC-4 | MCP guidance and namespace behavior | Check the two scopes in the initialization text and the required actor argument in the schema. Verify the delete result and post-delete actor records and registration. |
| AC-5 | MCP guidance and stdio schema | Check stored metadata and the filter guidance. Match the listing schema properties to the required actor field, four filters, and two pagination fields. |
| AC-6 | Stdio regression tests and repository validation | Run the focused MCP regressions and the formatting, locked Clippy, and locked test checks. |

## Implementation and Review Plan

One wave with no dependencies. First the coder updates only the guidance in `src/tools.rs`. Then quality owns `tests/e2e.rs` and records the focused stdio results, `cargo fmt --check`, `cargo clippy --locked --all-targets -- -D warnings`, and `cargo test --locked`. The independent implementation reviewer checks the same six criteria and whether the diff preserves handlers, schemas, data scope, and tooling compatibility. The wave exits after the checks pass and blocking findings are resolved.

## Risks and Mitigations

- Future schema or copy changes could make the guidance inaccurate again. Compare the targeted claims with the real wire schemas and use disposable-store results for claims that schemas cannot express.
- Namespace deregistration affects what every actor sees in the registry even though only one actor's memories are deleted. Keep both effects explicit and verify them in the same fixture.
- The guidance is sent verbatim to clients. Keep it static and avoid adding any runtime values or extending it into the proactive memory policy tracked separately.
