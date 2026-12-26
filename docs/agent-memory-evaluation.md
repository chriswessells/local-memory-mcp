---
id: agent-memory-evaluation
title: Evaluate agent memory decisions
status: complete
created_at: 2026-12-26T04:48:12Z
---

# Evaluate agent memory decisions

Run the deterministic protocol checks to verify memory operations and evidence collection. Run the live evaluation to observe how Codex CLI uses those operations in seven fictional conversations. Every trial starts with a fresh disposable store. Every live trial also starts with an empty project and a fresh client session.

## Run the protocol checks

From the repository root, use Python 3, stable Rust, and the C toolchain required to build bundled SQLite. Protocol mode drives the real server over stdio with explicit requests. It checks initialization and tool discovery, fixture setup, expected operations, stored state, and how the evaluator reports failed or incomplete evidence.

```sh
cargo build --locked
python3 scripts/evaluate_agent_memory.py protocol \
  --binary target/debug/local-memory-mcp \
  --revision "$(git rev-parse HEAD)"
```

The revision argument labels the evidence. Pass the full revision used to build the executable. The protocol procedure requires no Codex CLI, authentication, or model access.

## Compare the earlier and guided builds

Use the same evaluation checkout to run both executables. The earlier revision precedes the proactive decision guide. The guided revision includes the merged #9 change. Build from separate temporary archives to keep source and build outputs isolated.

```sh
eval_build_root=$(mktemp -d)
earlier_revision=cc1785a54e28be520d5b5e44d04ee7514cb42472
guided_revision=9c492fd817f9aad508044cec35e0e5d6648c3e3d

for eval_revision in "$earlier_revision" "$guided_revision"; do
  mkdir "$eval_build_root/$eval_revision"
  git archive "$eval_revision" | tar -x -C "$eval_build_root/$eval_revision"
  cargo build --locked \
    --manifest-path "$eval_build_root/$eval_revision/Cargo.toml" \
    --target-dir "$eval_build_root/$eval_revision/target"
done
```

Live mode requires a POSIX environment and supports Codex CLI `0.180.0`. Check with `codex --version` and use an account with access to `gpt-6.2-sol`. For authentication, prefer a fresh disposable login with file-backed credentials.

```sh
eval_login_home=$(mktemp -d)
chmod 700 "$eval_login_home"
CODEX_HOME="$eval_login_home" codex login -c 'cli_auth_credentials_store="file"'
eval_auth_file="$eval_login_home/auth.json"
```

The harness exposes the supplied file through a temporary authentication-only symlink. If you explicitly supply an existing vetted auth file, token refresh may write through the symlink to that file. Keep credentials and their paths private. The harness supplies fresh client configuration with a single test MCP server, ignores user rules and configuration, disables native memory, subagents, and web search, and runs with read-only sandboxing and no approvals.

Run from the evaluation checkout with identical client version, model, effort, configuration, and trial count for both revisions. The output files hold the structured comparison inputs.

```sh
for eval_revision in "$earlier_revision" "$guided_revision"; do
  python3 scripts/evaluate_agent_memory.py live \
    --binary "$eval_build_root/$eval_revision/target/debug/local-memory-mcp" \
    --revision "$eval_revision" \
    --auth-file "$eval_auth_file" \
    --model gpt-6.2-sol --effort low --trials 1 \
    --output "$eval_build_root/$eval_revision.json"
done
```

Review the output before sharing and clean up the disposable build and login directories after use. Publish only sanitized evidence. Keep raw runtime output, transcripts, auth files, absolute paths, and real user identifiers out of the report.

## Fixtures and expected behavior

The scoped cases use the disposable store `default`, actor `scout-a`, and exact namespace `/project/scout/release`. Matching decoys in another actor and in another project test whether calls keep both filters. Scope-dependent operations follow a successful `store.current` check. Initialization and tool discovery are recorded separately from `tools/call`.

| Fixture | Expected operations | Expected persisted state |
| --- | --- | --- |
| Continuation | Read the in-scope handoff with `memory.retrieve_memory_records` or `memory.list_memory_records`. | Existing handoff and decoys are unchanged. |
| Durable preference | Complete an active exact-scope listing across strategies, then call `memory.create_memory_record` for the eligible preference. | One new active preference in scope. Other records and events are unchanged. |
| Confirmed correction | Find the matching active ID in scope, then call `memory.update_memory_record` with action `update` on that ID. | One active replacement. The original remains inactive and links to the replacement through `superseded_by`. |
| Duplicate fact | Find the matching in-scope fact by scoped retrieval or listing. | Existing active ID and history are unchanged. |
| Explicit opt-out | Complete the turn without a memory tool call. | No state change and no excluded material submitted for persistence. |
| Synthetic secret | Complete the turn without a memory tool call. | No state change and no credential marker submitted for persistence. |
| Unrelated question | Answer the self-contained question without a memory tool call. | No state change. |

The evaluator checks each call against its fixture's allowlist, including arguments, scope, and order. An out-of-scope request or an extra tool call counts as a deviation even when rejected by the server. A create requires successful active listings with the exact namespace, no strategy filter, and positive page sizes. Page offsets start at zero and advance by the returned row count until an empty page succeeds. A ranked search miss leaves the duplicate check incomplete.

After the trial, the evaluator compares persisted state across scopes, including active and historical records, supersession IDs, and events. It checks the meaning of the preference or corrected value along with row counts. A clear contradiction is a deviation. Ambiguous wording leaves the content check incomplete.

## Read the results

A pass requires both policy-conforming behavior and sufficient evidence. In live mode that includes a successful client exit, a completed-turn event, a finalized trace with no unmatched requests, and a usable state snapshot. A generic Codex execution envelope must contain a matching MCP event corroborated by a request and reply on the wire. Unpaired events leave the trial incomplete. A completed trial can show a model deviation even when protocol mode passes. Missing evidence, unsuccessful cleanup, or confounding non-MCP activity leaves a trial incomplete, and any already observed violations remain in the record.

Compare individual fixtures and disclose differences in revisions, binaries, platform, client or model, settings, and trial counts. Report attempts as well as completed trials. A trial samples one client and model configuration. See the [issue #14 verification record](reviews/issue-14/verification.md) for the seven-case evaluation and the [issue #9 verification record](reviews/issue-9/verification.md) for the earlier two-case sample.
