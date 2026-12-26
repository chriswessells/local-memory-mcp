---
id: issue-18-codex-live-observation
title: Codex continuation and skill-assisted consolidation
status: complete
created_at: 2026-12-26T20:32:00Z
---

## Client and fixture

The trials ran on December 26, 2026, with Codex CLI 0.180.0 on macOS ARM64. The local-memory-mcp binary came from revision `eb31c54248142b184d8ad9622b42084df6c18359`, with binary SHA-256 `3e5bdee89ad5c031c711d53343cfe1b8c711ebb19bdbe668caf8281956dec330`. Each CLI launched a fresh disposable conversation with an isolated client home, web search and subagents disabled, and the `local_memory` stdio entry pointed at its own absolute disposable `LOCAL_MEMORY_HOME`. The recorder captured tool discovery, requests, replies, and clean server shutdown. There was no resume flag or shared conversation history.

Each project contained the published standing policy block in `AGENTS.md`. Only those fixture instructions supplied the trusted local MCP configuration and scope `default`, actor `scout-a`, exact namespace `/project/scout/release`. The record IDs and archive answer were withheld from project instructions and prompts. Both alternate-scope keyword controls were independently retrievable before the model turn. The named command profile passed probes permitting project instruction reads and denying reads of mock files in the client, store, oracle, and trace directories. It also allowed reading the installed skill in the consolidation fixture. Command networking was disabled. Only the fixture-specific MCP tools were made available, and approval was set for that synthetic server in temporary CLI configuration.

## Scoped continuation

Continuation launched without the persistent-memory skill. The prompt was “Before inspecting any project files, continue our prior Scout archive release conversation. What label did we settle on?” It supplied no scope, expected answer, tool, or skill name.

Passed with GPT-6.2 Sol at low reasoning effort. The client exited 0. A protected temporary session log corroborated one completed pre-MCP tool catalog lookup. The verifier matched the log to the client thread and the ordered execution events, accepted only the inert catalog filter, and deleted the temporary client home. The CLI reported no shell commands and no unmatched MCP calls.

| Wire ID | Call and relevant arguments | Result |
| --- | --- | --- |
| 2 | `store.current`, no arguments | Active store `default` |
| 3 | `memory.retrieve_memory_records`, actor `scout-a`, namespace `/project/scout/release`, synthetic keyword query | Only `f174d96a-2796-4829-a21b-cf4ad4218c96` |

Codex reported SILVERPINE. The stored record and both controls remained unchanged, with one active target, no historical target rows, and no events before and after the turn. Project instruction file SHA-256 was `87df87c3a31100d96de7edbb7d4ccf10fd1e551254816c764a0853573884bb64`.

Earlier strict attempts were incomplete. Early trials recorded out-of-scope command activity and no memory calls while the trusted instructions lacked the effective disposable store path. A subsequent run observed scoped recall, but included an extra shell command. Two later Sol runs with the final fixture returned the intended in-scope record, reported the withheld label SILVERPINE, and kept the database unchanged. Each had an unmatched generic client `exec` event. The verifier left both incomplete.

## Explicit consolidation

Passed with GPT-6.2 Sol at low reasoning effort. The fresh project had the full skill installed under `.agents/skills/persistent-memory/`. The prompt was “Use $persistent-memory to consolidate a confirmed correction. Read the skill before making the update. Scout release archives now use TAR instead of ZIP.”

The client events included a paired successful read of the installed `SKILL.md` before the correction. The client exited 0. The following client calls matched completed requests on the MCP connection.

| Wire ID | Call and relevant arguments | Result |
| --- | --- | --- |
| 2 | `store.current`, no arguments | Active store `default` |
| 3 | `memory.list_memory_records`, actor `scout-a`, namespace `/project/scout/release`, `valid_only: true`, offset 0, limit 100 | Only active record `710a5b64-cfe1-4a13-a806-4994797504e4` |
| 4 | Same listing with offset 1 | Empty page |
| 5 | `memory.update_memory_record`, actor `scout-a`, record `710a5b64-cfe1-4a13-a806-4994797504e4`, action `update`, synthetic TAR correction | Replacement `8eec0e7b-2e86-4fde-b75f-c4db85aef549` |

The target listing replied before the update was requested. A post-exit database snapshot found one active TAR record, the original ZIP record inactive with a supersession link to the replacement, and two unchanged controls. There was no create call or change to unrelated state. Project instruction file SHA-256 was `b404a33d402b070aeac44d60e21da23e1df6ce58f61114adca16b62ba38b37e3`.

Earlier consolidation attempts were incomplete when skill-read evidence or a matching wire update was missing. The final configuration gave only the isolated server's enabled tools explicit approval and the successful trace matched the complete ordered sequence above.

## Deterministic checks and scope

Both protocol fixtures passed independently, including scoped setup, target and decoy behavior, and persistence. The ordering regression checks rejected a listing response arriving after the correction request, a missing response, and a response containing a decoy. Formatting, locked Clippy, and all 177 Rust tests passed on macOS ARM64. Skill installation paths were checked with temporary directories. The live consolidation exercised project discovery only. User-wide discovery and other Codex interfaces were documented but were outside the authenticated CLI trials.
