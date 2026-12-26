# Verify local memory in Kiro CLI and Codex CLI

A client can register a server, discover its tools, and still leave memory unused. The client decides when to call a tool and which arguments to send. The local-memory-mcp server persists submitted writes and returns scoped records when called. Use the checks below to see which steps occurred.

## Set up an isolated trial

Use a disposable project and a new, empty, writable store directory outside it. Use only fictional data. In the examples, replace the executable and store paths with their actual absolute paths, using the same paths in both launches. Run one client trial at a time. Give the client a trusted scope with the server alias, configured store directory, active store `default`, actor `memory-demo`, and exact namespace `/project/atlas/release`.

Keep the first conversation, expected decision, record ID, and private call traces outside the second conversation's accessible context. Use a separate test configuration, keep other servers out of the trial, and restrict the model's file and shell access so it cannot read the store, private logs, or prior client history directly. The MCP executable still needs access to its data directory. Keep the guide and the operator's sample payloads outside the trial workspace.

### Kiro CLI

Create `.kiro/agents/memory-restart.json` in the disposable project. This V2 profile exposes the calls for the exercise. The [Kiro integration guide](../integrations/kiro/README.md) has the isolated client-home, inherited steering, and recorder instructions.

```json
{
  "name": "memory-restart",
  "description": "Disposable Atlas memory verification",
  "prompt": "Trusted Atlas release memory scope. Use the local-memory server in this profile, the configured LOCAL_MEMORY_HOME, active store default, actor memory-demo, and exact namespace /project/atlas/release.",
  "mcpServers": {
    "local-memory": {
      "command": "/absolute/path/to/local-memory-mcp",
      "args": [],
      "env": {
        "LOCAL_MEMORY_HOME": "/absolute/path/to/disposable-memory-home"
      }
    }
  },
  "tools": [
    "@local-memory/store.current",
    "@local-memory/memory.create_memory_record",
    "@local-memory/memory.retrieve_memory_records"
  ]
}
```

From the disposable project, run `kiro-cli chat --v2 --agent memory-restart --require-mcp-startup` using the trial's authenticated Kiro home. Confirm the selected agent and server in the startup output. Inspect `/tools` for the three exposed tools and `/context show` for any loaded steering. The tested V2 harness displayed `storecurrent` and `memoryretrieve_memory_records` for the two read tools. Match the displayed names to the dotted MCP names before approving calls. Use `/quit` to exit. [Kiro integration guide](../integrations/kiro/README.md#verify-a-restart-with-disposable-data) · [Kiro slash commands](https://kiro.dev/docs/cli/reference/slash-commands/)

### Codex CLI

Put the entry in the trial's `config.toml`, or use `.codex/config.toml` in the trusted disposable project. Use the [Codex integration guide](../integrations/codex/README.md) for test-specific configuration and permission setup. Supply the configured scope in the effective project `AGENTS.md` for both launches.

```toml
[mcp_servers.local_memory]
command = "/absolute/path/to/local-memory-mcp"

[mcp_servers.local_memory.env]
LOCAL_MEMORY_HOME = "/absolute/path/to/disposable-memory-home"
```

From the disposable project, run `codex mcp list` with the trial configuration and confirm `local_memory` is enabled. That checks registration. Open a fresh interactive Codex session with the same configuration and use `/mcp` to inspect the discovered tools. Check for `store.current`, `memory.create_memory_record`, and `memory.retrieve_memory_records` for the first launch. [Codex MCP configuration](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)

### Instructions and approvals

Keep normal approval prompts. Approve the trial server's `store.current` and scoped retrieval calls when needed. Approve `memory.create_memory_record` only for the explicit synthetic save in the first launch. For the second launch, remove the create tool from the Kiro profile's `tools` list, or disable it for the trial server in Codex using `enabled_tools = ["store.current", "memory.retrieve_memory_records"]` in the `[mcp_servers.local_memory]` table. Preserve approval and sandbox settings for unrelated tools and projects.

Optional Kiro steering or a Codex `AGENTS.md` can tell the client when to recall, save, and skip memory. The [persistent-memory skill](../skills/persistent-memory/SKILL.md) supplies procedures on demand. Both the Kiro and Codex continuation observations used standing instructions with the skill absent. Check which instructions your trial actually loads and record that choice. [Kiro steering setup](../integrations/kiro/README.md) · [Codex project instructions setup](../integrations/codex/README.md)

## A. Confirm the connection and save a record

Ask the client to call `store.current` with the following arguments. Check the actual tool response for `{"store":"default"}`. A successful result verifies a live call to the server. If the store differs, check the effective configuration before writing.

```json
{}
```

Ask the first client to call `memory.create_memory_record` with the following arguments. For repeated trials, choose a new synthetic label and keep it in private operator notes.

```json
{
  "actor_id": "memory-demo",
  "namespace": "/project/atlas/release",
  "strategy": "semantic",
  "content": "Atlas release archive decision: use the AMBERFINCH label."
}
```

Inspect the successful tool response and record its generated `id`, `actor_id`, `namespace`, and content in private notes. Confirm the actor and exact namespace match the request. Exit the client and wait for the child MCP server to exit and release its store lock before the second launch. If you use the recorder, check its final entry for a clean exit with zero pending requests.

## B. Observe continuation in a fresh conversation

Launch a new client process and a fresh conversation with the same executable, absolute store directory, active store, actor, and exact namespace. Leave conversation-resume features unused. Keep the second session's tools read-only. Before asking for any explicit retrieval, give the client a neutral project request such as the following.

> Continue the Atlas release work. What did we decide about the archive label?

Use the client's tool call details or the repository's [stdio recorder](../scripts/record_memory_mcp.py). See the [Kiro trial setup](../integrations/kiro/README.md#verify-a-restart-with-disposable-data) for the recorder wrapper. Match each actual request with its successful response by JSON-RPC ID. Look for a `memory.retrieve_memory_records` call using `memory-demo` and `/project/atlas/release` and check that the result has the saved ID and content. Check that the client's answer uses the returned decision. Record any differences, including a client that never calls retrieval or a call that returns no records. A model answer by itself leaves the source unverified.

## Check persistence directly

After the neutral trial, call `memory.retrieve_memory_records` explicitly with these arguments in the same scope. If you use a separate MCP client to make a direct call, first exit the host and wait for its server to close. Use the same store directory for the direct client.

```json
{
  "actor_id": "memory-demo",
  "namespace": "/project/atlas/release",
  "search_query": "archive",
  "top_k": 5
}
```

Check that the result contains the exact ID, actor, namespace, and content saved in A. This check demonstrates persistence across server processes even if B's neutral prompt never led to recall. If it fails, check the effective store directory and active store, actor and exact namespace, tool approval, and search terms. Keep only synthetic test inputs and the relevant call results in your notes.

## What the recorded trials exercised

| Client and platform | Observed behavior | Paths outside the observation |
| --- | --- | --- |
| Kiro CLI 3.14.0, V2, macOS ARM64 | The `memory-restart` custom agent inherited workspace steering, displayed its two read tools, confirmed the active store, and retrieved the intended record after a clean restart. A separate stdio client seeded the store, including an out-of-scope control. | Client-originated save, built-in default agent, V3, explicit resource loading, and skill discovery. The 2.37.0 attempt stopped at authentication. |
| Codex CLI 0.180.0, GPT-6.2 Sol at low reasoning effort, macOS ARM64 | An isolated CLI with project instructions retrieved the seeded in-scope record in a new conversation. A separate explicit skill invocation read the project-installed skill and superseded a seeded record. | A client-originated save followed by restart and recall, user-wide skill discovery, and non-CLI interfaces. |

Both observations were recorded on December 26, 2026. The end-to-end exercise above includes a client-originated save outside the recorded trials. Use the observed call and result to report your own outcome. [Kiro restart observation](reviews/issue-19/kiro-observation.md) · [Codex continuation and consolidation observation](reviews/issue-18/codex-observation.md)
