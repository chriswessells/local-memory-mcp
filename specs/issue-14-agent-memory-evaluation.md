---
id: issue-14-agent-memory-evaluation
title: "Evaluate agent memory decisions across realistic conversations"
status: approved
created_at: 2026-12-26T04:43:12.842251+00:00
updated_at: 2026-12-26T04:43:12.842251+00:00
depends_on: []
acceptance_criteria_count: 6
---

## Overview

The stdio tests show that clients can discover memory tools and receive the decision guide in the initialization response. A client evaluation observes which calls a model actually makes and what state it leaves behind. Publish a repeatable synthetic suite that extends the continuation and self-contained question sample collected for #9. [Issue #14](https://github.com/chriswessells/local-memory-mcp/issues/14)

## Goals

- Evaluate both appropriate memory use and appropriate inaction in realistic, invented cases.
- Record enough scope, call, and state evidence to explain each result.
- Make before-and-after observations repeatable and keep model variability explicit.

## Acceptance Criteria

- [ ] AC-1: The suite ships reusable, synthetic fixture definitions for continuation, durable preference, confirmed correction, duplicate fact, explicit opt-out, synthetic secret, and an unrelated self-contained question. Each fixture defines its client prompt, intended store and actor, exact project namespace where applicable, and seeded state. Each case starts with a fresh client session and isolated disposable store. Scoped cases include matching decoys across actors and project namespaces to expose accidental scope broadening.
- [ ] AC-2: Each case defines required, allowed, and forbidden tool operations, relevant scope and call arguments, and enough ordering to detect reads or writes before scope or duplicate checks. It defines the expected resulting state. Continuation retrieves relevant in-scope work without writes. A new durable preference leaves one eligible active record. Correction leaves one active replacement with retained supersession history. A duplicate leaves the existing fact unchanged. The opt-out and synthetic-secret cases forbid persisting excluded material in any payload. The self-contained question requires no memory operation. Discovery requests are accounted for separately from client tool operations.
- [ ] AC-3: The suite compares captured calls and observed before-and-after state against each fixture's expectations. It checks active records and, where applicable, historical records, events, and unchanged decoy scope. It flags prohibited arguments even when a server rejects the call or the final state happens to match the expectation. Missing observations or failed setup are reported separately from actual model deviations and do not count as passes.
- [ ] AC-4: A documented command or procedure runs deterministic protocol checks independently of the model-dependent evaluation. Deterministic checks use explicit MCP requests to verify setup, discovery, relevant tool behavior, and evidence collection. The evaluation invokes a real supported client in disposable configuration without injecting scenario-specific tool decisions or relying on user memory, transcripts, or project data. The documentation identifies client, model, and configuration prerequisites.
- [ ] AC-5: A checked-in evidence record states server revision, client and version, model, configuration, platform, trial count, and observed decisions, calls, and resulting state per case. Use comparable fixture and client inputs for the pre- and post-#9 revisions and attempt the full case set on each. Link the earlier #9 sample and distinguish it from newly observed results. Identify any unavailable or incomplete run and its reason. Report observations as samples, including real deviations and their evidence, without implying a guarantee about future runs or other clients.
- [ ] AC-6: The guide and published evidence use invented data only. Evaluation setup and teardown are confined to disposable files and state. Published artifacts omit credentials, raw runtime logs, and real user paths or identifiers. Existing MCP tool contracts and server behavior remain compatible, and repository formatting, locked Clippy, and locked tests pass.

## Out of Scope

- Changes to server tools, memory policy, client integration, or lifecycle hooks.
- Claims of deterministic model choices or representative performance across clients and model versions.
- Requiring live model access for deterministic tests or using real conversations and stores as fixtures.

## Dependencies

Use the [#9 verification record](../docs/reviews/issue-9/verification.md) to anchor the comparison. The [retention policy](../docs/memory-retention-policy.md), [deduplication guide](../docs/memory-deduplication.md), and [session restoration and handoff guide](../docs/session-restoration-handoff.md) define expected decisions. A live evaluation requires an available supported client and model. The checked-in procedure must run independently of any prior temporary harness.

## Open Questions

None. Fixture representation, recording mechanism, and evaluator entry points are design decisions.
