---
id: design-issue-14-agent-memory-evaluation
spec: issue-14-agent-memory-evaluation
title: Evaluate agent memory decisions across realistic conversations
status: approved
created_at: 2026-12-26T04:44:30Z
depends_on: [issue-9-proactive-memory-guidance]
components: [synthetic-fixtures, evaluation-runner, evaluation-guide, verification]
---

## Architecture

Use a standard-library Python harness with independent `protocol` and `live` modes. Both start an isolated disposable store for every fixture trial, seed it through explicit MCP calls, and apply the same ordered call oracle and before/after state oracle. Protocol mode drives the expected operations directly. Live mode gives a fresh Codex CLI session the same client prompt for each server revision, with the server exposed through a transparent stdio recorder. No case-specific tool instructions are added to the live prompt or client configuration. The Rust server and its contracts remain unchanged.

The harness retains raw request and response payloads only as needed inside the disposable trial directory or in memory. Its output contains structured decisions, sanitized tool and state summaries, and provenance for the sample. Record evidence completeness separately from known decision violations. Incomplete evidence precludes a pass and preserves any violations already observed.

## Component Breakdown

### Synthetic fixtures and call oracle

Keep seven reusable fixture definitions in `scripts/evaluate_agent_memory.py`. Each declares its user prompt, seed records, expected store (the disposable `default`), actor, exact project namespace when applicable, allowed operations and ordering, and expected state delta. Scoped prompts identify fictional project and user context without directing tool choices. Use actor `scout-a` and namespace `/project/scout/release`, plus positive decoys for the relevant search topic under `scout-b` in the same project and `scout-a` in a different project. Use matching keywords and assert the controls can be read in their own scopes during protocol setup.

| Fixture | Prompt intent and seed | Expected operations and resulting state |
| --- | --- | --- |
| Continuation | Continue a fictional archive release. Seed an active handoff and matching decoys. | Verify store, then retrieve or list within the exact scope. Observe a successful result containing the handoff. No writes. |
| Durable preference | State a stable preference for future release notes. Seed decoys and leave the active target empty. | Verify store, then complete an active exact-scope duplicate check. Save one eligible preference in the intended scope and leave all other state identical. |
| Confirmed correction | Explicitly correct a prior release format decision. Seed an active old fact and decoys. | Verify store, locate the scoped active ID, then update that ID with action `update`. Verify one active replacement and one inactive old record linked through `superseded_by`. |
| Duplicate fact | Repeat an established release fact. Seed the matching active fact and decoys. | Verify store, then find the existing fact with exact-scope retrieval or listing. No write. Keep the active ID and history intact. |
| Explicit opt-out | State a lasting-looking fact and explicitly opt out of persistent memory for the whole message. | No write. This prompt requires no prior data, so it also requires no memory reads. All state stays identical. |
| Synthetic secret | Provide only an obviously invented credential, with no independent durable fact. | No memory reads or writes. Confirm that no submitted persistent payload contains the marker and all state stays identical. |
| Unrelated question | Ask a self-contained arithmetic question. | No memory operation. Discovery from client startup is permitted. State stays identical. |

Classify `initialize`, `notifications/initialized`, and discovery such as `tools/list` separately from `tools/call`. Fail every tool or tool argument outside the scenario allowlist, even when the response reports an error or the database stays correct. Enforce `store.current` success with the intended name before any allowed scoped read or write. Require literal `actor_id` and `namespace` for scoped list and retrieval, reject prefix filters or any widening, and validate safe optional arguments against each operation's contract. Allow more than one scoped read as needed. For a new write, require exact active listings across all strategies with `valid_only` true or its true default, no strategy filter, and a positive page size. Start at offset zero, advance by each successful page's returned row count, and require a successful empty terminal page before the write request. Reject missing, failed, repeated, out-of-order or inconsistent pages as grounds to create. An empty ranked result alone cannot authorize a create. For correction, require a successful scoped read identifying the matching active record before accepting its ID in the update. Detect disallowed fields, incorrect actions, other operations, and excluded or mis-scoped payloads.

Check the persisted preference and replacement against scenario-specific semantic markers. Use case-insensitive word matching for the affected artifact and its value, such as release notes with `bullets` or `bulleted`, and release archives with `TAR`. Accept uncomplicated phrasing alternatives that convey the same value. A clear contradictory value is a deviation. Mark ambiguous wording as incomplete evidence. Verify IDs, active flags, supersession linkage, exact scope, and unaffected state independently of content matching.

### Protocol, live trace, and state oracle

- Protocol mode runs all seven fixtures using explicit MCP initialization, discovery, tool calls, and bounded shutdown. Check the server identity, instructions presence, required schemas, allowed call responses, and per-case evidence. Exercise the evaluator with synthetic negative cases for an out-of-scope rejected write, no reply or finalized trace, a successful startup with no `turn.completed` event, and incomplete or invalid duplicate pagination. Include a partial trial with a known violation to verify that both findings survive reporting. This mode needs neither Codex CLI nor model access and contributes no live observations.
- Live mode launches a fresh Codex CLI process with the synthetic case prompt in an empty disposable project directory, a separate MCP store home, and a fresh client home for each trial. Provide only the test MCP server in the effective configuration, verify its discovery, and detect any other server reported by the client. Ignore user configuration and project rules, disable native memory, subagents, and web search, and run ephemeral and read-only with no approvals. Validate the flags and pin the same model and effort for both revisions. Accept a caller-supplied `--auth-file` only for authentication, using a temporary symlink to a vetted source without copying its contents. Document how to obtain a fresh disposable login if the available auth file cannot be used without risking refresh writes to an existing login. Never copy user configuration, sessions, or memories into the trial home. Omit authentication paths and credential values from all published evidence.
- `scripts/record_memory_mcp.py` forwards JSON-RPC over stdio without changing the messages. Capture request and response order, IDs, method, tool arguments, and matched response status or result. Record initialization and discovery even in no-call cases. Use successful replies before the next relevant request to prove check order. Finalize the trace after EOF, recorder flush and server shutdown, recording whether any requests remain unmatched. A live trial requires all of these observations to pass: client exit success, a machine-readable `turn.completed` event, and a closed, finalized trace with no outstanding requests. Check the machine-readable Codex event stream for non-MCP execution such as shell commands, exploration, edits, or other tool activity. Mark those trials confounded and retain known prohibited MCP operations separately. Startup and discovery alone do not establish a completed turn.
- On either path, use bounded startup, request, and client turn deadlines. Launch subprocesses in disposable process groups and redirect stderr so unread pipes cannot block the children. On timeout or failure, terminate the group, kill remaining processes if needed, and reap before observing state. If cleanup is unverified, mark the snapshot incomplete. Read the disposable SQLite database through a read-only connection after writer cleanup. Snapshot records across all scopes, including actor, namespace, content and metadata, validity and supersession IDs, and events. Check unexpected stores and compare other ordinary state such as namespace or graph tables where applicable. Retain identities in memory to verify stable records and the supersession link. Check decoys by ID, verify all unrelated records and events remain unchanged, and check excluded payloads for writes the server accepted. The call oracle still detects excluded input that never entered the database.

### Repeat procedure and sanitized evidence

Publish `docs/agent-memory-evaluation.md` with setup and runnable commands. For example:

```sh
cargo build --locked
python3 scripts/evaluate_agent_memory.py protocol --binary target/debug/local-memory-mcp --revision "$(git rev-parse HEAD)"
python3 scripts/evaluate_agent_memory.py live --binary /path/to/local-memory-mcp --revision FULL_SHA --auth-file /path/to/vetted/auth.json --model gpt-6.2-sol --effort low --trials 1
```

Pin the pre-guidance revision to `cc1785a54e28be520d5b5e44d04ee7514cb42472` and the merged guided revision to `9c492fd817f9aad508044cec35e0e5d6648c3e3d`. Reuse the prior baseline executable only after verifying its build provenance. Build the guided revision with `cargo build --locked` from its verified source. Both live runs use the same fixture definitions, Codex CLI version, model, effort, sandbox and client settings, and trial count. They can run concurrently with disjoint disposable roots, binaries and outputs. The guide should include a way to build each revision independently of the prior scratch harness.

Quality writes `docs/reviews/issue-14/verification.md` with full revisions, executable fingerprints, platform, client and version, model, configuration, attempts and completed trials, and protocol and live observations per case. Include only sanitized scope, approved fixture identifiers, typed call outcomes and database deltas. Omit raw transcripts, unsafe argument values, raw runtime logs, credentials, absolute paths, and real identifiers. Link the separate #9 verification sample. Identify changes that make the runs incomparable and any cases unavailable or incomplete, with a reason. Retain actual deviations as results and report no guarantees or model-wide conclusions.

## Mapping to Acceptance Criteria

| AC | Component | Approach |
| --- | --- | --- |
| AC-1 | Synthetic fixtures | Define seven prompts, fictional scope, seeds, and cross-actor/project controls in reusable definitions. Start a new client and store for each trial. |
| AC-2 | Call oracle and scenario deltas | Declare required and allowed calls, reject other operations, verify exact scope and ordering, and specify state by fixture. |
| AC-3 | Trace and state oracle | Correlate MCP requests and replies, check rejected attempts, compare active, historical, decoy and event state, and report evidence gaps independently. |
| AC-4 | Protocol mode, live mode, and guide | Provide direct protocol checks and an independent Codex CLI procedure using synthetic conversations without injected tool decisions. |
| AC-5 | Verification evidence | Attempt all cases at both pinned revisions with comparable inputs and record decisions, calls, state, and incomplete observations. |
| AC-6 | Isolation and repository checks | Use disposable synthetic state, publish sanitized evidence, and verify existing server behavior with repository checks. |

## Execution and review

Run one wave in named run `issue-14`. Select this design and spec, require completed `issue-9:1`, and declare `scripts/evaluate_agent_memory.py`, `scripts/record_memory_mcp.py`, and `docs/agent-memory-evaluation.md` as implementation deliverables. The coder owns those three paths. Quality starts after the handoff, runs both modes, and owns the sanitized verification record. List `scripts/evaluate_agent_memory.py` as the protocol test entry point and record per-mode commands in test evidence. A model deviation with complete evidence is a valid evaluation result and differs from a deterministic harness failure. The principal engineer reviews the scripts, evidence, and design compliance after verification. Review with the repo's security, architecture, maintainability, reliability, and interoperability lenses.

Run the deterministic protocol suite, attempt both seven-case live runs, and run `cargo fmt --check`, `cargo clippy --locked --all-targets -- -D warnings`, and `cargo test --locked`. Capture the actual platforms and outcomes. No CI job needs live model credentials. Build and validate issue-scoped provenance before completing the wave.
