---
id: issue-19-kiro-restart-observation
title: Kiro restart and scoped recall
status: draft
created_at: 2026-12-26T19:34:00Z
---

## Live result

Pending authentication. Kiro CLI 2.37.0 with the V2 engine was launched from a disposable workspace using the documented `memory-restart` profile and isolated `KIRO_HOME`, with `--no-interactive --require-mcp-startup --output-format stream-json`. It exited at the authentication stage, before producing a session or MCP call. The CLI reported that it was logged out. Neither of the two required authenticated launches has occurred.

## Disposable fixture and protocol control

The fixture uses a disposable absolute `LOCAL_MEMORY_HOME`. A direct stdio client seeded one synthetic project decision plus a matching nested-namespace record and a matching other-actor record. A new MCP server process opened the same store. Direct exact-namespace keyword recall returned the intended record and excluded both decoys. This checked fixture storage and retrieval independently of Kiro. A separate trial exercised the guide’s exact steering installation, seed script, and generated custom agent profile. The Kiro launch for that trial reached the same authentication blocker.

## Resume criteria

Confirm the verifier can authenticate in the isolated Kiro environment. Observe one Kiro process confirm the store, then verify it and its recorder and MCP child exited. Start a distinct fresh process against the same store with a neutral continuation prompt. Verify and record the wire requests and results for the expected store, actor, exact namespace, target record, and decoy exclusion. AC-5 remains open until this observation can be independently reviewed and registered.

## Documentation checks

On macOS ARM64, both installation paths produced one canonical policy with a resolving optional skill link, and refused overwrite. Eleven local links and four JSON examples passed inspection. All 177 Rust tests passed, including 14 stdio tests. Formatting, locked Clippy, and whitespace checks passed. The final guide passed independent prose and principal engineer reviews. Named-run provenance traces five criteria and keeps AC-5 open.
