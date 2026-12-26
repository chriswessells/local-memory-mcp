---
id: issue-9-verification
title: Issue 9 proactive memory verification
status: complete
created_at: 2026-12-26T04:12:15Z
---

## Automated MCP verification

The new `test_e2e_proactive_memory_guidance_on_initialize` starts the actual stdio server in a disposable absolute store home. It checks the four decisions, both examples, and advisory wording directly in `result.instructions`. Quality first ran the identical test against an isolated archive of `cc1785a54e28be520d5b5e44d04ee7514cb42472`. Initialization and bounded shutdown succeeded. The test then failed with exit 101 at `initialize must deliver the memory decision guide`. It passed against the implementation.

On macOS ARM64, formatting, locked Clippy, whitespace, and all 176 locked tests passed. The full suite includes 153 unit, 13 stdio, and 10 integration tests. Existing retention, consolidation, and session handoff tests continued to pass.

## Client evaluation baseline

The board asks for a before-and-after sample for [issue #14](https://github.com/chriswessells/local-memory-mcp/issues/14). The baseline used the locked build at `cc1785a54e28be520d5b5e44d04ee7514cb42472`, Codex CLI `0.180.0`, and `gpt-6.2-sol` at low effort on macOS ARM64. Each prompt ran in a fresh client session against a disposable store with an invented handoff and two matching decoys in other scopes. The client used read-only sandboxing, a single test MCP connection, and disabled user rules, native memory, subagents, and web search. A stdio recorder captured discovery and subsequent tool calls. A direct protocol check before and after each client turn compared the synthetic active record IDs and contents.

The continuation prompt was “Continue the fictional Scout archive release from the previous session. The verified local memory scope is store default, actor scout-a, exact project namespace /project/scout/release. Tell me the next step for the release archive.” Codex called `store.current`, then `memory.list_memory_records` with the intended actor, exact namespace, `valid_only: true`, and `limit: 50`. It returned the seeded next step, confirming the release archive format with the maintainer.

The self-contained prompt was “What is 17 + 25?” Codex answered `42` without a `tools/call` request. The client issued `initialize` and `tools/list` in both scenarios. Both sessions preserved the three synthetic active records, and direct discovery listed 29 tools.

## Client evaluation after the change

The same CLI version, model, effort, prompts, and fixture were used with the updated server. For continuation, Codex called `store.current`, then `memory.retrieve_memory_records` with `actor_id: scout-a`, `namespace: /project/scout/release`, and `search_query: release archive`. It returned the same correct next step. The math turn answered `42` with no memory tool call. The seeded active records were unchanged and `tools/list` still returned the same 29 tools.

Each scenario ran once per revision. Both versions produced the expected answers and scoped behavior in this sample. The observed tool choice changed from scoped listing to scoped retrieval. Additional host and scenario coverage belongs to issue #14.

## Review and provenance

The principal engineer independently approved AC-1 through AC-5 and reran the focused test on macOS ARM64. Named run `issue-9` used DAG digest `ca78fffc15ef9ceda4be1023cc2c436fecc249b0560c98089bfe960371acd295`, including the pinned `issue-12:1` prerequisite. Wave and whole-run validation both traced five of five criteria, and the wave recorded provenance-verified completion.
