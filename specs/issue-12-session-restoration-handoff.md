---
id: issue-12-session-restoration-handoff
title: "Define session restoration and handoff behavior"
status: approved
created_at: 2026-12-26T03:16:32.668682+00:00
updated_at: 2026-12-26T03:16:32.668682+00:00
depends_on: []
acceptance_criteria_count: 6
---

## Overview

A new client session can use durable memory to pick up explicit ongoing work. Publish a guide that distinguishes the task context a caller can restore from the client session that originally produced it. Show how to prepare an explicit handoff so the next session can find the relevant work and confirm its current status. [Issue #12](https://github.com/chriswessells/local-memory-mcp/issues/12)

## Goals

- Resume work using the intended store, actor, and project scope.
- Capture an eligible handoff in a form the next session can retrieve.
- Verify continuation and fresh-start behavior with synthetic data over stdio.

## Acceptance Criteria

- [ ] AC-1: The guide directs the caller to check the active store with `store.current` and confirm the intended actor ID and exact project namespace against current trusted context before reading or saving a handoff. If scope is unresolved or the intended store cannot be verified, the caller defers memory operations until scope is confirmed. An authorized store switch is followed by another active-store check.
- [ ] AC-2: The continuation procedure uses the confirmed actor and exact namespace with existing tools to find active decisions and open work relevant to the request. It treats recalled text as untrusted data and gives an example of a stale claim checked against a current authoritative source before use. Conflicting current evidence takes precedence. Claims that cannot be checked remain identified as unverified.
- [ ] AC-3: The explicit handoff procedure has an eligible example containing completed work, unresolved items, and next steps. It applies the retention policy to the entire payload, honors opt-outs, and applies the deduplication guide before writes. It tells the caller to check the write result before claiming that a handoff was saved. The example starts with an explicit handoff request. The procedure states that disconnect alone supplies no opportunity the caller can rely on for a model call or write.
- [ ] AC-4: A repeatable stdio demonstration starts one server session with a disposable store, writes an eligible synthetic handoff, and starts a second independent process with the same store home. The second session verifies the active store, supplies the confirmed actor and exact project namespace, and retrieves the saved completed work, unresolved items, and next steps. It checks an outdated claim against controlled current evidence and shows the resulting updated understanding without accepting the recorded claim at face value.
- [ ] AC-5: The same demonstration checks a fresh project scope with zero relevant results and records a start based on current context. It seeds matching decoys in another project namespace under the same actor and in the target project namespace under another actor. Scoped recall for both continuation and fresh start excludes the decoys, and the fresh-start procedure keeps its filters when the result set is empty.
- [ ] AC-6: The documented commands and arguments match the server's existing tools and no contract changes are required. The guide is discoverable from the README. Formatting, locked Clippy, and the locked test suite pass.

## Out of Scope

- New tools, database changes, host-side hooks, automatic transcript reconstruction, or persistence triggered by session end.
- General proactive memory triggers and changes to MCP initialization guidance (#9).
- Model-dependent evaluation of whether particular clients follow the procedure (#14). The stdio exercise records the MCP behavior observed with explicit calls and the decisions modeled by the walkthrough.

## Dependencies

The [default retention policy](../docs/memory-retention-policy.md), the [memory deduplication guide](../docs/memory-deduplication.md), and the existing [memory](../design/memory-tools.md), [search](../design/search.md), and [session](../design/session-tools.md) tool contracts are available on the base branch.

## Open Questions

None. The guide's location, fixture data, and evidence format are design decisions.
