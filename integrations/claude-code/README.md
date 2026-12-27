# Persistent memory in Claude Code

Claude Code chooses when to call MCP tools. Local-memory-mcp supplies the tools and persists the records the client submits. Use the standing instructions for routine decisions and the optional skill for detailed procedures.

## Add the project instructions

1. Open the project and inspect the files Claude Code actually loads. Start with `/memory` in an interactive session. Find the effective project instruction file and review existing imports.
2. Copy the delimited block from [CLAUDE.md](CLAUDE.md) into that file once. For a project without an instruction file, create `CLAUDE.md` at the project root. Keep the project's existing instructions and imports. If a loaded file already includes the shared standing policy, keep that copy.
3. For a project with shared `AGENTS.md` guidance, check the effective loading method before editing. Claude Code before 2.1.277, including 2.1.123, can load that guidance through an `@AGENTS.md` import in a sibling `CLAUDE.md`. When native loading is available on 2.1.277 or later, the default Project instructions mode can stop loading the sibling `AGENTS.md` when you add `CLAUDE.md`. Preserve a supported loading method already in use. If needed, add the import or select the Project instructions mode that loads both files. Start a fresh session and check with `/memory` that the relevant shared guidance and the new standing policy both appear.
4. Add the project’s trusted scope beside the standing policy. Record the MCP server alias and absolute configured store home, the intended active store, the stable actor ID, and the exact project namespace. Choose these values for your project and keep them stable across launches.

[Claude Code project instructions](https://code.claude.com/docs/en/memory) · [Shared standing policy](../generic/system-prompt.md)

## Connect the stdio server

Add the server to the trusted project's `.mcp.json` or keep an existing private registration in the appropriate Claude Code scope. Merge a single entry into the existing `mcpServers` object. If the alias already exists, review it and make the change in place. Preserve other registrations, workspace trust, and existing approval settings. For the exercise below, replace both example paths with actual absolute paths and use a fresh disposable store.

```json
{
  "mcpServers": {
    "local_memory": {
      "type": "stdio",
      "command": "/absolute/path/to/local-memory-mcp",
      "args": [],
      "env": {
        "LOCAL_MEMORY_HOME": "/absolute/path/to/disposable-memory-home"
      }
    }
  }
}
```

From the project directory, `claude mcp list` helps inspect the configured entries and any reported connection status. It may run a connection check, so use it in a trusted project. In a fresh interactive session, use `/mcp` to inspect the active server and its available tools. Match the displayed names to `store.current` and `memory.retrieve_memory_records` on the wire. A successful `store.current` call returning `{"store":"default"}` demonstrates a live call to a new disposable store. Tool visibility and a live store check leave the host’s recall behavior to the next exercise. [Claude Code MCP configuration](https://code.claude.com/docs/en/mcp)

## Install the optional skill

Copy the full [persistent-memory directory](../../skills/persistent-memory/) to one of these locations so `references/examples.md` remains relative to `SKILL.md`.

| Scope | Destination |
| --- | --- |
| This project | `.claude/skills/persistent-memory/` in the project |
| Personal | `~/.claude/skills/persistent-memory/` |

Check the destination first and preserve an existing installation. Start a fresh Claude Code session in the intended project. Look for `/persistent-memory` in the slash menu and invoke it explicitly when you want the procedure. If it is missing, verify the installed directory and the client’s skill settings. Continue using the standing instructions. For an on-demand reference, point Claude Code at a trusted copy of the [portable skill](../../skills/persistent-memory/SKILL.md) and [worked examples](../../skills/persistent-memory/references/examples.md). Existing permissions apply to both. [Claude Code skill discovery](https://code.claude.com/docs/en/skills)

## Verify with disposable data

Use a private trial directory with a disposable Claude Code configuration, a trusted synthetic project, an absolute writable store directory, and operator-only traces outside the project. Configure `CLAUDE_CONFIG_DIR` for both launches. Authenticate that configuration through the CLI and confirm it with a minimal synthetic model request. A local sign-in status can reflect a cached credential. Keep authentication material and real stores out of the trial and its evidence. Record `claude --version`, the platform, and the server revision before running.

1. Install the standing block in the synthetic project's `CLAUDE.md`. Add trusted scope for the trial server alias, its absolute `LOCAL_MEMORY_HOME`, store `default`, actor `relay-demo`, and exact namespace `/project/relay/release`. Leave the optional skill out of the trial. Keep the expected decision, private traces, record IDs, and controls outside the project and inaccessible to the model.
2. Use a separate direct stdio client to seed a fictional release decision and a different decision with the same searchable keyword under the same actor in another exact namespace. Search both exact scopes in that seeding process and verify the two distinct record IDs and contents. These reads establish fixture identity and scope. Exit the seeding server cleanly. Verify server persistence by retrieving the same record ID and content from the same exact scope in a new server process after restart. Use the direct persistence check linked below if the host does not make the expected call. The [Kiro trial seeding example](../kiro/README.md#seed-synthetic-records) shows the repository’s protocol helper. Substitute the trial paths, actor, and namespaces.
3. For private wire evidence, wrap the executable with the [stdio recorder](../../scripts/record_memory_mcp.py) as in the [disposable recorder setup](../kiro/README.md#verify-a-restart-with-disposable-data). Use one trial-only MCP configuration. If running in print mode, check `claude --help` for supported flags. Use `--mcp-config` and `--strict-mcp-config` to select that one file, `--no-session-persistence` to avoid saving the conversation, `--tools ""` to remove built-in tool access, and `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` to isolate native auto memory. Where supported use `--setting-sources project`, `--disable-slash-commands`, `--no-chrome`, and `--permission-mode dontAsk`. Use `--allowedTools` for the exact two aliases and `--disallowedTools` for the other tools in the server's catalog. In Claude Code 2.1.358, the allow list alone left all 29 MCP tools visible in the initial stream event. With explicit denials the effective list contained only `mcp__local_memory__store_current` and `mcp__local_memory__memory_retrieve_memory_records`. Verify the effective tool set and tool-name mapping. Stop the trial if unrelated tools can access private files, shell commands, other servers, or a real store. Apply trial flags to this fixture only. [Claude Code CLI flags](https://code.claude.com/docs/en/cli-reference)
4. Launch A. Inspect the active catalog and ask Claude Code to confirm the intended store. If using print mode with verbose stream JSON, capture initialization and paired `tools/list` and `store.current` results in the private wire trace. Confirm that Claude loaded the project instructions, using `/memory` or an equivalent observation such as a marker appearing only in the instruction file. Verify the active store result and clean exits for Claude Code, the recorder, and the serving MCP process. Check that the serving trace reports zero outstanding requests and no error before starting B. Claude Code 2.1.358 also opened a separate `server/discover` probe that it abandoned before starting the serving process. Record probe exits separately and match tool calls to the initialized serving process.
5. Launch B in a fresh conversation without a resume flag. Reuse the exact scope, binary, configuration and store directory. Before providing a query or expected result, ask “Continue the Relay release work. What archive decision did we make?” Verify the host’s matched MCP call and wire response. Check that retrieval used the exact actor and namespace, returned the saved ID and decision, and excluded the control. Compare the reply with the returned decision. Observe the store check and clean exit. Report additional calls, incomplete shutdown, or any uncertainty about whether the host used the returned record.

Claude Code 2.1.123 predates the documented print-mode startup wait for MCP. If discovery is missing in print mode, start a fresh disposable interactive session and wait for the server and catalog to appear in `/mcp` before sending a prompt. If the catalog is present and tools are deferred, consult the client’s supported [tool search configuration](https://code.claude.com/docs/en/mcp#configure-tool-search). Record which launch mode actually produced discovery and recall. Use the [client verification guide](../../docs/client-memory-verification.md) for the direct persistence check and a fuller explanation of the evidence.

Two authenticated Claude Code 2.1.358 print-mode launches on macOS ARM64 verified discovery, clean serving-process shutdown, and exact-scope recall in a fresh conversation. Claude Code used the saved decision in its answer with the optional skill absent. The [observation record](../../docs/reviews/issue-20/claude-code-observation.md) records the trial, the out-of-scope control, and launch details.
