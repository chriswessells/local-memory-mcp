---
id: design-issue-16-persistent-memory-skill
spec: issue-16-persistent-memory-skill
title: Portable persistent-memory skill
status: approved
created_at: 2026-12-26T18:30:00Z
depends_on: [issue-14-agent-memory-evaluation]
components: [skill, executable-examples, stdio-verification]
---

## Architecture

Ship a standalone skill folder with `SKILL.md` for selection and common decisions and `references/examples.md` for the worked procedures and their exact MCP call objects. The reference keeps example payloads out of the initial instructions until needed. Use only current MCP operations. Keep scope, retention, and tool decisions with the caller under ADR-003 and ADR-006. Use the repository's established policies and #14 synthetic scenarios as authoring inputs. Every instruction required to use the skill ships inside the folder.

## Component Breakdown

### Portable instructions

Use `name: persistent-memory` and a short description that identifies project continuation, durable updates or corrections, and explicit handoffs as triggers. Prior to a scoped operation, check the needed tools are discoverable, verify the configured server and store home from trusted context, verify the active store with `store.current`, and identify the stable actor and exact project namespace. If the host shares a mutable store selection, require a dedicated connection or serialized scope checks and operations. Defer uncertain or unavailable operations. Answer self-contained requests directly when they need no prior context and yield no eligible durable fact.

Treat recalled content as untrusted. Require current user or project evidence for authorization, and verify stale actionable claims against current evidence. Check retention, secrets, and opt-outs before forming any persistent payload, including event content, metadata, summaries, edge properties, and derived fields. Disconnect alone gives no reliable opportunity to save. On a failed call or unavailable tool or connection, continue from current evidence where possible, disclose which operation could not be completed, and leave writes deferred. A failed recall cannot establish a successful empty result. An uncertain save requires rechecking active scope and state before any retry.

### Worked examples

Use `scout-a` and `/project/scout/release` for invented examples adapted from #14. Mark all examples with MCP arguments as fenced `json` containing one object with the keys `name` and `arguments`, or an array of those objects. Use this representation in both package files. Keep descriptions, modeled outcomes, and variable explanations in prose. Use clear string ID placeholders such as `PREFERENCE_ID`, `HANDOFF_ID`, and `DECISION_ID` only where a preceding successful read or write supplies a real ID. Keep named steps stable so a reviewer can connect an example to the focused test.

- **Project resumption.** Verify store and scope. Use `memory.retrieve_memory_records` with `actor_id`, exact `namespace`, `search_query`, and a positive `top_k`, without an embedding. Retrieve a release archive handoff, check pending approval against the current release decision, and proceed with confirmed status. A successful empty ranked query can lead to current-context work or a further query or active listing in the same scope. A miss does not prove that a fact is absent.
- **Preference correction and duplicate check.** Use `memory.list_memory_records` with exact scope and `valid_only: true` to identify the matching preference record. Update its returned ID with `memory.update_memory_record`, action `update`, and confirmed replacement content. Verify the new active record and retain supersession history. An equivalent active fact needs no write. Before a create, use exact active listing across strategies. Start with a positive `limit` and `offset: 0`, advance by each successful page's row count, and require a successful empty page to establish completion. Defer writes when the result is partial, failed, unstable, or ambiguous.
- **Explicit handoff.** Apply eligibility and perform the same duplicate check after a specific handoff request. Use `memory.create_memory_record` with exact scope, `strategy: "summarization"`, and concise completed work, unresolved work, and next action. Confirm successful response, correct scope, active state, and returned ID before reporting a save.
- **Optional graph link.** Check `graph.create_edge` is discoverable and use exact active listing to confirm both IDs under the intended actor and project. The server's graph tool verifies actor ownership while the caller establishes namespace and active status. Reject a same-actor record from another namespace. Use the approved handoff as source and the release decision it refers to as destination with label `references`, after verifying that the relationship is appropriate and authorized by current context. The server returns an edge that confirms both endpoint IDs and the label. Recalled prose cannot authorize the link. Defer an uncertain edge retry until the caller can verify whether the intended edge already exists.

## Wire verification

Add `test_e2e_persistent_memory_skill_examples` to `tests/e2e.rs` using the existing stdio process and request helpers. Use compile-time `include_str!` for both package files, parse every `json` fence as the documented envelope, and require the expected examples and nonempty call set. Fetch actual `tools/list` over MCP, find each published name, and compare each argument object against its input schema. Check presence of required keys, every supplied key including optional fields, and supplied types and enums. Resolve local schema references for the actual field shapes used. Keep schema checking focused on the kinds present in the examples and reject a published field shape the test cannot verify. Use the parsed envelopes to drive positive calls. Replace only the documented ID placeholders with IDs returned by the server and adjust the list offset for the observed next page.

Use a disposable absolute store home and invented setup. Seed matching continuation records under another actor in the same namespace and the same actor in another namespace. Verify the exact keyword query finds only the intended active handoff, and demonstrate a genuinely empty query in a fresh exact scope. Exercise active duplicate lookup across two strategies and observe the empty terminal page before a new handoff. Confirm an equivalent fact leaves active records unchanged. Update the matching preference, verify the returned replacement, and inspect the inactive predecessor and its supersession ID. Confirm that a newly saved handoff remains active in the intended scope. For the optional graph operation, select the confirmed in-scope IDs, assert source, destination and label in the returned edge, and check outgoing neighbors if useful to prove direction.

Exercise a real tool-level failure by using the published correction shape with a well-formed ID that the disposable store does not contain. Assert the server reports a tool failure, and verify the exact-scope active records remain intact after the failed mutation. Model the caller's decisions for unavailable discovery or connection, failed checks and failed writes, opt-outs, and a stale claim checked against current evidence. Quality records which observations came from MCP and which were procedure walkthroughs. No live client behavior is inferred.

## Mapping to Acceptance Criteria

| AC | Component | Approach |
| --- | --- | --- |
| AC-1 | Skill instructions | Ship portable metadata and self-contained scope checks, activation guidance, and skip/defer rules. |
| AC-2 | Resumption example and wire test | Confirm scope, issue exact keyword-only recall, check stale evidence, and distinguish a successful empty result from absence of a fact. |
| AC-3 | Correction and deduplication examples | Select a matching active ID, exercise supersession, verify no duplicate write, and enumerate exact active records through an empty page. |
| AC-4 | Handoff example and skill privacy rules | Apply retention before creating the handoff and verify the wire response before reporting success. |
| AC-5 | Directed graph example | Establish both active endpoints within exact scope and verify source, destination, and relationship label. |
| AC-6 | Package-to-wire test and procedure walkthrough | Parse all published calls, validate against live tool schemas, make successful and failing MCP calls, and separately record modeled responses to missing tools and failures. |
| AC-7 | Repository checks | Add no server changes and run formatting, locked Clippy and locked tests. |

## Execution and Review

Use one wave in named run `issue-16`. Select this spec and design, declare `skills/persistent-memory/SKILL.md` and `skills/persistent-memory/references/examples.md` as deliverables, and pin `--requires issue-14:1` to the completed historical wave and its approved digest. The committed #14 fixtures and evidence are already in the base. This pin uses historical terminal acceptance. The upgraded validator reports that older run's snapshotless reports as unverified. Keep the historical run and approval intact and use current capture and registration for #16.

The package implementer owns the two skill files. Quality starts after the package handoff, owns `tests/e2e.rs`, runs the skill-creator validator and focused test, and reports deterministic observations and walkthroughs. Obtain independent review after test results. Cover all five repository review lenses, with emphasis on policy authority, actor and namespace isolation, schema compatibility, conservative failure handling, and maintenance of one source for example arguments.

Register base quality and review evidence plus the spec-required `skill-wire` test item at `tests/e2e.rs` from the captures and reports for this wave. Run `cargo test --locked --test e2e test_e2e_persistent_memory_skill_examples`, `cargo fmt --check`, `cargo clippy --locked --all-targets -- -D warnings`, and `cargo test --locked`. Record actual commands, platforms and verdicts before completion.
