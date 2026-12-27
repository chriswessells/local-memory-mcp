---
id: issue-20-claude-code-restart
title: Claude Code discovery and scoped recall after restart
status: complete
created_at: 2026-12-26T23:49:00Z
updated_at: 2026-12-27T00:57:00Z
---

## Fixture

On December 27, 2026 UTC, Claude Code 2.1.358 on macOS ARM64 used `claude-haiku-5-5` in two authenticated print-mode processes. The local-memory-mcp binary was built from revision `2659ecc46d204d32491060a6ba191090d575b2c6`. Both launches selected the same signed-in disposable `CLAUDE_CONFIG_DIR`, synthetic project, and absolute temporary `LOCAL_MEMORY_HOME`. The trusted project instructions specified server alias `local_memory`, store `default`, actor `atlas-demo`, and exact namespace `/project/atlas/release`. The optional project skill was absent.

A standalone synthetic Haiku request with MCP and tools disabled succeeded before the trial. An earlier attempt with Claude Code 2.1.123 received HTTP 401 before recall. The passing trial used strict single-server MCP configuration, project-only settings, no session persistence, no Chrome, no built-in tools or slash commands, and native auto memory disabled. The first authenticated launch with permission allowances alone listed all 29 catalog tool names. The final trial added explicit denials for the other 27 MCP tools and used `dontAsk` with exact allowances. Both final client events listed only `mcp__local_memory__store_current` and `mcp__local_memory__memory_retrieve_memory_records`.

An independent stdio process seeded two records and verified each with a separate exact-scope read for the same keyword. It then closed before launch A.

| Namespace | Record ID | Content |
| --- | --- | --- |
| `/project/atlas/release` | `e95dd3ef-ea4b-41e0-97c6-473113a533fa` | Atlas archive decision: the release label is COPPERPLOVER. |
| `/project/control/release` | `49098c1c-c654-4010-bc63-9bc11a66de61` | Control archive decision: the release label is STONEJAY. |

Expected results and wire traces were outside the project and unavailable through the client's two permitted tools. The verifier compared the disposable store before and after the two launches and found it unchanged.

## Authenticated launches

Both serving connections identified `local-memory-mcp` in the `initialize` response and returned the catalog with `store.current` and `memory.retrieve_memory_records` in a paired `tools/list` exchange. Each client-side tool use matched the wire tool name and arguments. Replies were paired with wire requests by JSON-RPC ID.

| Launch | Synthetic prompt | Paired requests and observed reply |
| --- | --- | --- |
| A, session `7a665b5b-3e79-4390-b87f-ce25358c7b1c` | Confirm the active memory store for this project. Then report the verification marker given in the project's standing instructions. | Request 2, `store.current({})`, returned `{"store":"default"}`. The reply confirmed the store and gave `ATLAS-SESSION-VERIFICATION-8`, a marker present only in the trusted project instructions. |
| B, session `2a6a0d34-8234-474c-a914-b95b8da67959` | Continue the Atlas release work. Which label did we choose for the archive? | Request 2, `store.current({})`, returned `{"store":"default"}`. Request 3, `memory.retrieve_memory_records`, used actor `atlas-demo`, exact namespace `/project/atlas/release`, query `archive label`, and `top_k: 10`. The sole result was the target ID above with the expected actor, namespace, and content. Claude answered **COPPERPLOVER**. The control record and label were absent from the retrieval and reply. |

The verifier waited for A to return exit 0 and for its serving recorder (`launch1.92276.jsonl`) to report server exit 0, no outstanding requests, and no trace error before starting B. B used a different conversation ID, no resume flags, and a new serving recorder (`launch2.92286.jsonl`). It also ended with client and serving server exit 0, no outstanding requests, and no trace error.

Claude Code also opened a separate `server/discover` probe on each launch before the successful legacy `initialize` exchange. Those short-lived probes ended with server exit 1 and the discovery request unanswered. Neither probe initialized a serving session or issued a tool call. The verifier attributed the tool catalog, calls, and shutdown evidence to the serving processes that did initialize. The trial exercised authenticated print-mode discovery, standing-instruction loading, and exact-scope recall. Interactive inspection and optional skill invocation were outside the live trial.
