# Optional memory lifecycle hooks

The [Codex startup adapter](../integrations/codex/memory-lifecycle-hook.py) adds a short memory reminder to a fresh session in one explicitly configured project. It sends no MCP requests and reads no transcripts. Any recall or save remains a normal client action under the [standing memory policy](../integrations/generic/system-prompt.md).

## Client lifecycle events

Only the Codex CLI 0.180.0 fresh startup path is in the adapter's test scope. The remaining entries describe vendor-documented events and gaps. They were not exercised by this adapter. Kiro CLI 3.14.0 can select a V2 or V3 harness, so the CLI version alone does not establish which hooks apply.

| Client | Startup | Project or working directory change | Pre-compaction | Task completion | Session end |
| --- | --- | --- | --- | --- | --- |
| Codex CLI 0.180.0 | `SessionStart` with `source: startup` is the adapter's path. Resume, clear, fork and post-compaction have other sources. | No dedicated project or directory change event is documented. Event `cwd` describes that invocation. | `PreCompact` runs before manual or automatic compaction. `SessionStart` with `source: compact` runs after compaction. | `Stop` marks the end of a turn. The CLI hook reference lists no dedicated requested-task completion event. | `SessionEnd` marks a main thread ending. Switching away from a thread does not necessarily end it. |
| Kiro CLI 3.14.0, V3 | `SessionStart` runs when a chat session starts. V3 accepts `agentSpawn` as a compatibility alias. | No dedicated project or directory change event is documented. File hooks describe file changes. | `PreCompact` runs before compaction. Available on V3 since CLI 3.1.0. | Post Task Execution marks a spec task's completion. Agent Stop marks the end of a turn. | `SessionEnd` runs when a V3 session is torn down. |
| Kiro CLI 3.14.0, V2 | The legacy profile `agentSpawn` event runs when the agent activates, as in CLI 2.x. | No dedicated project or directory change event is documented. | `PreCompact` is V3-only in the CLI. | Agent Stop marks the end of a turn. The spec-task hook is V3-only in the CLI. | The CLI hook reference lists `SessionEnd` for V3 only. |
| Claude Code 2.1.123 | `SessionStart` runs at session start or resume, with a source that identifies what triggered it. | `CwdChanged` reports working-directory changes. The event alone does not establish a new project memory scope. | `PreCompact` runs before compaction. | `TaskCompleted` concerns tracked tasks, including explicit `TaskUpdate` completion. `Stop` marks a turn ending. | `SessionEnd` runs when a session ends. |

[Codex hook reference](https://learn.chatgpt.com/docs/hooks?surface=cli) · [Kiro hook triggers](https://kiro.dev/docs/hooks/types/) · [Kiro harness selection](https://kiro.dev/docs/cli/agent-harness/) · [Kiro legacy hook migration](https://kiro.dev/docs/cli/v3/hooks-migration/) · [Claude Code hook reference](https://code.claude.com/docs/en/hooks)

## Enable in one Codex project

1. Review the [adapter script](../integrations/codex/memory-lifecycle-hook.py). Copy it to a stable location you control outside directories that agents or untrusted projects can edit. Use an absolute path to a trusted Python 3.9 or newer interpreter. Review the script again when you update it. Codex's review of a command definition does not verify the contents of a script that can change at the same path.
2. Open the intended project's `.codex/hooks.json`, creating it if needed. The example uses a POSIX shell with three absolute paths. Use the exact project root from which you launch Codex. To produce a JSON-escaped `command` value for your own paths, replace the three synthetic paths in this preview. It prints one JSON string.

   ```sh
   /opt/homebrew/bin/python3 -I - <<'PY'
   import json
   import shlex

   python = "/opt/homebrew/bin/python3"
   script = "/Users/example/Private Tools/memory-lifecycle-hook.py"
   project = "/Users/example/Projects/Atlas"
   print(json.dumps(shlex.join([python, "-I", script, "--project-root", project, "--enabled"])))
   PY
   ```

3. Use the following definition if the file is new. For an existing file, add `hooks` or `SessionStart` only if absent. Append the single object from the example's `hooks.SessionStart` array if that command is not already registered. Preserve other groups, commands, and top-level settings. Replace the synthetic `command` value with the string from the preview. If you already installed this adapter and changed the interpreter or script path, replace its existing `command` with the new value in place. Review the changed definition in `/hooks` again.

   ```json
   {
     "hooks": {
       "SessionStart": [
         {
           "matcher": "^startup$",
           "hooks": [
             {
               "type": "command",
               "command": "/opt/homebrew/bin/python3 -I '/Users/example/Private Tools/memory-lifecycle-hook.py' --project-root /Users/example/Projects/Atlas --enabled",
               "timeout": 2
             }
           ]
         }
       ]
     }
   }
   ```

4. Open Codex from that project root. Use `/hooks` to inspect the project source, exact command, matcher and timeout, then review and trust this definition using the normal CLI flow. Leave existing project trust, permissions and MCP approvals under your control. Start a fresh session from the same root with no resume flags. The host gives the fixed `Local memory lifecycle` reminder to the model as context. It can appear in hook diagnostics even when the final answer does not mention it. The [client observation](reviews/issue-22/client-hook-observation.md) records which startup cases were exercised. [Codex hook configuration and trust](https://learn.chatgpt.com/docs/hooks?surface=cli)

The hook compares the event's resolved working directory with the configured root for exact equality. Starting from a nested directory, another project, or a sibling with a similar name skips the reminder. An enabled invocation accepts at most 16 KiB of event input, and Codex limits runtime to two seconds. Repeated events can repeat the same advisory context. The adapter writes no records or state, and it issues no follow-up calls. Ordinary input and runtime errors yield no reminder.

To stop the reminder, remove its command from `SessionStart` and remove the matcher group if it is then empty. You can also remove just `--enabled` and review the changed definition in `/hooks`. Start a fresh session to check the change. Keep unrelated hooks and their settings. During a conversation, you can ask the agent to skip memory for the task even with the startup reminder enabled.

## Use memory between lifecycle events

Use [standing instructions](../integrations/generic/system-prompt.md) and the [manual handoff procedure](session-restoration-handoff.md) at any lifecycle point. Confirm the expected server and active store, then use the trusted actor and exact project namespace before reading or writing. Recheck those values when moving between projects or directories. If scope is uncertain, you opt out, or the server is unavailable, work from the current conversation and project artifacts.

Before compaction or exit, request a handoff when another session needs an unresolved decision, next step, or pointer to durable evidence. At task completion, evaluate durable facts against the [retention policy](memory-retention-policy.md) before saving. A completed turn alone is insufficient evidence that a task is complete or that anything should be saved.
