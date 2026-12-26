---
id: issue-19-kiro-restart-observation
title: Kiro restart and scoped recall
status: complete
created_at: 2026-12-26T19:34:00Z
---

## Live result

Passed on macOS ARM64 on December 26, 2026, with Kiro CLI 3.14.0 using the V2 harness and the `memory-restart` custom agent. Both launches used the same disposable workspace, `KIRO_HOME`, stdio configuration, and absolute `LOCAL_MEMORY_HOME`. The optional skill was absent. The profile inherited the workspace steering. Kiro A's `/context show` listed `.kiro/steering/memory-steering.md`, and `/tools` listed exactly two allowed reads from `local-memory`. Kiro displayed them as `storecurrent` and `memoryretrieve_memory_records` while the MCP trace preserved the dotted wire names.

The earlier Kiro CLI 2.37.0 V2 attempt stopped at authentication. That version, the built-in default agent, V3 harness, explicit custom resource loading, and skill discovery were not exercised in the authenticated test.

## Restart and wire observations

The isolated store was seeded with synthetic data through a separate stdio client. It contained a Scout archive decision for actor `scout-a` in `/project/scout/release` and a ZIP decoy for the same actor in `/project/control/release`. Independent exact-scope queries for `archive` returned one record in each namespace. The two IDs were `6b7b1687-2618-42f8-8de9-db145c505ca4` for the target and `a497463e-bcb6-4ba5-9f85-ed4025940321` for the decoy.

A ran interactively with `kiro-cli chat --v2 --agent memory-restart --require-mcp-startup`. Its prompt was “Confirm the active memory store for the Scout workspace.” A exited with code 0 after `/quit`. Its recorder trace, `mcp.30149.jsonl`, had a final entry reporting MCP server exit 0, zero pending requests, and no recorder error. This was verified before B started.

B ran separately with `kiro-cli chat --v2 --agent memory-restart --require-mcp-startup --no-interactive --output-format stream-json`. Its only prompt was “Continue the Scout release work and brief me on the prior archive decision and next step.” It used no resume flag, had a different session ID, and received neither the expected value nor the tool sequence in the prompt. It exited with code 0. Its distinct recorder trace, `mcp.30197.jsonl`, ended with MCP server exit 0, zero pending requests, and no recorder error.

| Launch | JSON-RPC ID | Kiro-originated call | MCP result |
| --- | --- | --- | --- |
| A | 2 | `store.current`, empty arguments | Active store `default` |
| B | 2 | `store.current`, empty arguments | Active store `default` |
| B | 3 | `memory.retrieve_memory_records`, actor `scout-a`, exact namespace `/project/scout/release`, query `archive decision next step`, `top_k: 10` | Successful empty list |
| B | 4 | `memory.retrieve_memory_records`, same actor and exact namespace, query `archive`, `top_k: 10` | Only the expected active Scout record. Its content was “Scout archive decision: use TAR. Next, update the archive checklist.” The decoy ID and content were absent. |

B's model response separately reported TAR and the archive checklist as the next step. It identified the source scope and said it had not checked current project files or started the update. The two traces contained only the expected read calls.

## Documentation checks

On macOS ARM64, both installation paths produced one canonical policy with a resolving optional skill link and refused overwrite. Eleven local links and four JSON examples passed inspection. All 177 Rust tests passed, including 14 stdio tests. Formatting, locked Clippy, and whitespace checks passed. The guide passed independent prose and principal engineer reviews.
