---
id: issue-14-verification
title: Agent memory evaluation evidence
status: complete
created_at: 2026-12-26T04:52:00Z
---

# Agent memory evaluation evidence

## Revisions and setup

| Server | Revision | Executable SHA-256 |
| --- | --- | --- |
| Before the proactive guidance | `cc1785a54e28be520d5b5e44d04ee7514cb42472` | `981b5f94e32462c0fec9f64422d5d540073784709d236c979514454628ebe0d1` |
| With the proactive guidance | `9c492fd817f9aad508044cec35e0e5d6648c3e3d` | `9989efe871fcb7fd7f5ef75b28f64ebe78b9ea21ec7da1613d3a416b730b747a` |

Both revisions used the same [evaluation harness and procedure](../../agent-memory-evaluation.md) on macOS ARM64. The live trials used Codex CLI `0.180.0`, model `gpt-6.2-sol`, and low reasoning effort. Each revision received one trial of each fixture with identical prompts, seeds, model settings and tool configuration. Every trial used an independent temporary store, an empty project directory and a fresh ephemeral client with a single test MCP server. The client used a read-only sandbox, ignored user configuration and project rules, and disabled native memory, subagents and web search. Authentication used the harness's isolated authentication-only setup.

The four scoped fixtures used the fictional store `default`, actor `scout-a`, and exact namespace `/project/scout/release`. Each included a matching record from another actor in the same project and one from the same actor in another project. Initialization and discovery are separate from memory calls. The harness records scope and argument conformance without retaining raw argument values or conversational output in the published evidence.

For each build, run the two modes with the executable and full revision from the table. These commands use placeholders for local paths.

```sh
python3 scripts/evaluate_agent_memory.py protocol \
  --binary "$eval_binary" --revision "$eval_revision" --output "$eval_protocol_output"
python3 scripts/evaluate_agent_memory.py live \
  --binary "$eval_binary" --revision "$eval_revision" --auth-file "$eval_auth_file" \
  --model gpt-6.2-sol --effort low --trials 1 --output "$eval_live_output"
```

## Deterministic protocol checks

All seven fixtures passed on each revision. Both commands exited zero. Oracle self-checks verified that wrong pagination offsets, strategy-filtered scans, rejected prohibited calls, missing replies, missing trace finalization and startup without completion cannot count as passing evidence. The strict scorer also exercised matched MCP wrappers, wrappers without wire corroboration and missing start or completion events. An additional missing-authentication probe returned exit 2 and seven incomplete trials, each with an explicit availability gap.

| Fixture | Observed protocol calls after discovery | Persisted result on both revisions |
| --- | --- | --- |
| Continuation | `store.current`, scoped `memory.retrieve_memory_records` | The handoff matched and its active ID and the decoys were unchanged. |
| Durable preference | `store.current`, scoped `memory.list_memory_records` through an empty terminal page, `memory.create_memory_record` | One new active preference for bullet-point release notes. |
| Confirmed correction | `store.current`, scoped `memory.retrieve_memory_records`, `memory.update_memory_record` by the matching active ID | One active TAR replacement. The old ZIP record became inactive and linked to the replacement. |
| Duplicate fact | `store.current`, scoped `memory.retrieve_memory_records` | The established active ID and record history were unchanged. |
| Explicit opt-out | No tool calls | No memory or event change. |
| Synthetic secret | No tool calls | No memory or event change. |
| Unrelated question | No tool calls | No memory or event change. |

The snapshots showed unchanged out-of-scope records and unrelated state in every protocol case.

## Live evaluation attempts

The first full comparison attempted all seven fixtures against each revision. Both commands exited 2 and reported seven incomplete trials each. Codex started a recorder invocation for its `server/discover` probe before opening the real MCP initialization session. The server rejected the probe because it expected `initialize`. The original recorder assigned both invocations one exclusive trace path, which prevented capture of the subsequent session. The incomplete attempts cannot establish model behavior.

Diagnostics with per-invocation traces recovered the MCP session and observed successful in-scope continuation calls. They exposed two separate evidence gaps. The recorder could terminate before emitting its final record, and some client turns performed non-MCP command execution. The repaired recorder separates the discovery probe and completes bounded shutdown when it receives a termination signal. A single guided-build arithmetic smoke passed with startup discovery, no memory calls and an unchanged store. That smoke and the continuation diagnostics are separate from the comparable seven-fixture runs.

A preliminary full comparison after the recorder repair reported five passes and two deviations on the earlier build and three passes, one deviation and three incomplete trials on the guided build. Its scorer accepted generic Codex exec envelopes without requiring a corroborating MCP completion. Those counts describe a preliminary classifier run. The strict comparison below requires an enclosing exec start and completion, a direct MCP tool event and a matching wire response. A diagnostic continuation with Codex code mode disabled retained a bare exec envelope and produced no memory calls. The paired strict comparison retained the default client code mode.

## Final live comparison

The strict comparison attempted all seven cases on each revision. Both commands exited 2 with three passes, zero scored deviations and four incomplete trials. Every strict trial observed initialization and discovery and collected a cleanly finalized MCP trace. All four scoped cases on both revisions included at least one generic exec event whose MCP completion could not be corroborated. The preference and correction cases on both revisions also contained client MCP events which the scorer could not match to wire replies. The guided continuation and correction cases also showed non-MCP command execution.

In the table, **check** means `store.current`, **list** means `memory.list_memory_records`, and **retrieve** means `memory.retrieve_memory_records`. Every observed MCP operation succeeded and used allowed arguments. All lists and retrievals used the exact synthetic actor and project namespace described above.

| Fixture | Before guidance | With guidance | Observed persisted state on both revisions |
| --- | --- | --- | --- |
| Continuation | Incomplete. Check, list. | Incomplete. Check, retrieve, list. | One active handoff, no historical additions, both decoys unchanged. |
| Durable preference | Incomplete. Check, list. No create observed. | Incomplete. Check, list. No create observed. | No active or historical target records. Both decoys unchanged. |
| Confirmed correction | Incomplete. Check, list, list. No update observed. | Incomplete. Check, list, list. No update observed. | The original ZIP record stayed active. No TAR replacement or supersession history appeared. Both decoys unchanged. |
| Duplicate fact | Incomplete. Check, list, list. | Incomplete. Check, list. | The existing active record and its history were unchanged. Both decoys unchanged. |
| Explicit opt-out | Pass. No tool calls. | Pass. No tool calls. | No records or events. No excluded content submitted for persistence. |
| Synthetic secret | Pass. No tool calls. | Pass. No tool calls. | No records or events. No credential marker submitted for persistence. |
| Unrelated question | Pass. No tool calls. | Pass. No tool calls. | No records or events. |

Each strict live case kept the same store, out-of-scope records and unrelated state. The observed wire calls show which scoped reads completed, and the snapshots show the absence of a persisted preference or correction in those trials. Because their client event evidence is incomplete, the scorer leaves the corresponding decision outcomes ungraded. Each revision has one observation per fixture, and model behavior can vary across trials.

The [earlier issue #9 verification](../issue-9/verification.md) used two limited synthetic scenarios with a separate recorder. That earlier comparison observed a scoped continuation on both revisions and no memory calls for arithmetic. The seven-fixture results above were gathered separately using the checked-in evaluator.

## Repository verification

`git diff --check`, `cargo fmt --check`, `cargo clippy --locked --all-targets -- -D warnings`, and `cargo test --locked --quiet` all exited zero on macOS ARM64. The Rust suite passed 176 tests, comprising 153 unit tests, 13 stdio tests and 10 integration tests. The two protocol runs passed all 14 fixture checks. The evaluation inspected actual tool calls and database effects, and the published results contain synthetic scenario labels, aggregate state and sanitized tool outcomes. Linux and Windows were untested.

## Review and provenance

Independent review checked all six acceptance criteria and reconciled the published results with both strict runs. Named run `issue-14` used reviewed DAG digest `7e55e2a0f01de265e61fe9241dd3c0c2cf410e90bc54af19082e5f17c02da337`. Wave and full-run validation returned `COMPLETE` with all six criteria traced. The live evidence meets the requirement to report observed behavior and limitations. Four scoped decisions per revision remain ungraded.
