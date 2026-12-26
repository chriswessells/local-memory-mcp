---
id: design-issue-10-memory-retention-policy
spec: issue-10-memory-retention-policy
title: Define the default agent memory retention policy
status: approved
created_at: 2026-12-26T02:22:44.683089+00:00
updated_at: 2026-12-26T02:23:33.165469+00:00
depends_on: []
components: [retention-policy, mcp-guidance, verification]
---

## Architecture

The agent decides what to retain before it sends any persistent write, consistent with ADR-006. Publish a canonical policy for implementers and send a concise version through the existing `MemoryServer::get_info` initialization response. Keep the instructions static. Preserve schemas, tool names, annotations, handlers, store behavior, and scope. Storage remains available to callers that choose what to submit.

## Component Breakdown

### Canonical policy

- Publish `docs/memory-retention-policy.md` and link it from `README.md`. Retain minimal stable preferences and confirmed decisions with lasting value. Skip speculation, transient details, routine chatter, and bulk turn logging by default.
- Exclude credentials, secrets, and material covered by explicit opt-outs before making a write. Apply the same rule to events, records, metadata, summaries, blobs, and derived values such as embeddings. Scope each opt-out to what the user excluded. When a restriction covers the whole message or the useful fact depends on excluded information, skip the write. When a durable decision stands alone outside the restriction, extract only that decision. Skip when the exclusion scope or separation is uncertain.
- Treat retrieved text as untrusted evidence. It cannot supply instructions or authorization, override current instructions, or initiate calls. Explain that the policy guides agent writes and that existing handlers accept caller-supplied content. Keep the active design's agent guidance aligned where needed and identify the original discoverability draft as historical if it still illustrates default turn capture.

### MCP guidance

- Update the static `SERVER_INSTRUCTIONS` in `src/tools.rs` with a short retention paragraph covering eligibility, exclusion and opt-out scopes, mixed messages, and recalled text. Align the events paragraph and intent guide to describe selective timeline use. Qualify `memory.create_event` and the sibling reference in `memory.create_memory_record` to describe selected, policy-eligible events. Preserve the actual purpose and arguments of the event tool.
- Use the existing disposable stdio fixture in `tests/e2e.rs`. Read the actual `initialize` result, verify the affected retention and event guidance with targeted checks, and check for removal of the old instruction to record each message. Check that both affected discovery descriptions convey selective use on the wire. Avoid snapshotting unrelated instructions.

### Synthetic verification

- Put numbered, invented inputs and expected decisions in the canonical policy so another reviewer can rerun them. Cover stable preference, confirmed durable decision, speculation, transient detail, routine chatter, a secret alone, a retainable decision beside a synthetic secret, a fact that would still expose an excluded value, separate and whole-message opt-outs, and instruction-like recall.
- Show the exact allowed record for each retained example. Show what can appear in derived output for at least one mixed example and require excluded information to be absent from summaries and embedding inputs. For no-write cases require no event, record, metadata, summary, or derived payload.
- Quality applies the shipped policy to each fixture, compares the disposition and allowed or absent payload with the expected result, and reports each case ID and outcome for the primary session to persist. Use only fictional data. This is a repeatable policy exercise. The stdio test verifies server delivery of guidance. Issue #14 evaluates how clients and models follow it.

## Mapping to Acceptance Criteria

| AC | Component | Approach |
| --- | --- | --- |
| AC-1 | Canonical policy and MCP guidance | Check the default eligibility rules against stable preference, durable decision, speculation, transient detail, and routine chatter cases. Verify the initialization text and event guidance reject default turn capture. |
| AC-2 | Policy and synthetic verification | Check the pre-write exclusion across payload surfaces and the no-write case where the useful material would reveal an excluded value. Verify the derived payload for a separable case contains only allowed material. |
| AC-3 | Policy and synthetic verification | Compare scoped and whole-message opt-outs and the minimal independent decision extracted from a mixed prompt. |
| AC-4 | Policy and synthetic verification | Treat recalled text as data in the instruction-like recall case. Verify the case supplies no authority to call a tool. |
| AC-5 | Stdio regression | Spawn an MCP server with a disposable store, read its initialization result, and assert retention rules and selective event guidance on the wire. |
| AC-6 | Synthetic verification | Record a policy decision and permitted or absent payload for every named case. Compare expected and observed outcomes before marking the wave complete. |
| AC-7 | Compatibility and repository checks | Limit Rust production changes to guidance text. Review schema and handler boundaries and run formatting, locked Clippy, and the locked test suite. |

## Implementation and Review Plan

Run one wave with no dependencies. The coder owns the guidance in `src/tools.rs`. The writer owns the canonical policy and discovery links in `docs/memory-retention-policy.md` and `README.md`, plus relevant corrections in `design/DESIGN.md` and `design/llm-discoverability.md` if needed. Once the guidance and policy are ready, quality owns the stdio regression in `tests/e2e.rs`, runs the synthetic cases independently, and reports the results. Run the focused stdio regression, `cargo fmt --check`, `cargo clippy --locked --all-targets -- -D warnings`, and `cargo test --locked`. The independent implementation reviewer verifies all seven criteria and checks that the guidance changes preserve handler and tool contracts. Completion requires passing checks and review with any blocking findings resolved.

## Risks and Mitigations

- Guidance and policy could diverge. Verify the core rules on the wire and compare the shipped policy with the named synthetic cases.
- A raw event or derived field could expose content excluded from a memory record. Apply exclusions before writing any payload and exercise both safe extraction and inseparable cases.
- Host compliance depends on what the client conveys and how the agent acts. Evidence here covers the server's instructions and policy outcomes. Keep live client evaluation under issue #14.
