# Local memory for Kiro CLI

Install one standing policy in the workspace and optionally make the persistent-memory skill available for worked procedures. Run Kiro from the workspace root.

## Install the steering resource

Set the absolute source checkout and target workspace paths. Run the following with Python 3. The [steering template](memory-steering.md) supplies the frontmatter and Kiro-specific preamble. The command appends the [canonical policy](../generic/system-prompt.md) and adjusts its optional skill link for the installed location.

```sh
memory_source='/absolute/path/to/local-memory-mcp'
kiro_workspace='/absolute/path/to/project'
steering_path='.kiro/steering/memory-steering.md'

python3 - "$memory_source" "$kiro_workspace" "$steering_path" <<'PY'
import os
import sys
from pathlib import Path

source = Path(sys.argv[1]).resolve()
workspace = Path(sys.argv[2]).resolve()
destination = workspace / sys.argv[3]
template = (source / "integrations/kiro/memory-steering.md").read_text(encoding="utf-8")
policy = (source / "integrations/generic/system-prompt.md").read_text(encoding="utf-8")
skill = workspace / ".kiro/skills/persistent-memory/SKILL.md"
installed_link = Path(os.path.relpath(skill, destination.parent)).as_posix()
policy = policy.replace(
    "(../../skills/persistent-memory/SKILL.md)", f"({installed_link})"
)
destination.parent.mkdir(parents=True, exist_ok=True)
with destination.open("x", encoding="utf-8") as steering:
    steering.write(template.rstrip() + "\n\n" + policy)
PY
```

The generated file is the installable resource. Copying the preamble alone omits the policy. To refresh an installed resource, first move it outside the loaded resource paths, then regenerate it and review any local edits. The command refuses to overwrite an existing file. Keep a single loaded copy of the standing policy.

### Default and custom agents

- **Default agent.** Launch from the project root. Kiro's default agent discovers `.kiro/steering/`; the generated file's `inclusion: always` makes it standing guidance. Inspect the loaded context with the context command or panel supported by your harness. [Kiro steering](https://kiro.dev/docs/steering/)
- **Custom agent on CLI 2.x with V2.** CLI 2.7 and later inherit default resources unless disabled. This includes 2.37.0, where `kiro-cli chat --v2 --agent <name>` selects a custom JSON profile. Check `chat.disableInheritingDefaultResources` if the resource is absent. Use explicit resources when inheritance is off or unavailable. [CLI 2.x reference](https://kiro.dev/docs/cli/2x-reference/) · [Resource inheritance release notes](https://kiro.dev/changelog/cli/2-10/)
- **Custom agent on V3.** Use the profile's inherited workspace steering when enabled. If default resource inheritance is disabled, set an explicit file resource in the selected profile. Select the harness explicitly and check the startup banner for the effective harness. [Custom-agent configuration](https://kiro.dev/docs/custom-agents/configuration-reference/) · [Harness selection](https://kiro.dev/docs/cli/agent-harness/)

For explicit loading from the standard path, add one item to the selected profile's `resources` array.

```json
{
  "resources": ["file://.kiro/steering/memory-steering.md"]
}
```

When custom-only setup needs an explicit resource while directory discovery is active, generate the file using `steering_path='.kiro/memory-steering.md'` and use `file://.kiro/memory-steering.md` instead. Load one resource for this policy. Check effective context before relying on it.

### Optional skill

Copy the whole [persistent-memory skill directory](../../skills/persistent-memory/) to the target workspace's `.kiro/skills/persistent-memory/`, including `references/examples.md`. On a V3 setup with workspace skill discovery, use the skill on demand. If a V3 custom agent has inheritance disabled, add `skill://.kiro/skills/persistent-memory/SKILL.md` to that agent's `resources`. On V2 or any client without skill discovery, ask Kiro to read `.kiro/skills/persistent-memory/SKILL.md` and its `references/examples.md` when procedures are needed. Allow the corresponding file reads only when you use that fallback. The standing policy works without the skill. [Kiro skills](https://kiro.dev/docs/skills/) · [Custom-agent resources](https://kiro.dev/docs/custom-agents/configuration-reference/#resources-field)

## Connect the MCP server

For the default agent, add this server to the workspace's `.kiro/settings/mcp.json`. Replace both sample paths with absolute paths. Create the test store directory before launching. For a custom agent, put the same `mcpServers` entry in its profile if you want a profile-scoped server. Use one `local-memory` alias. The custom-agent option `includeMcpJson: true` imports both global and workspace server definitions. [Kiro MCP configuration](https://kiro.dev/docs/mcp/configuration/) · [Custom-agent configuration](https://kiro.dev/docs/custom-agents/configuration-reference/)

```json
{
  "mcpServers": {
    "local-memory": {
      "command": "/absolute/path/to/local-memory-mcp",
      "args": [],
      "env": {
        "LOCAL_MEMORY_HOME": "/absolute/path/to/disposable-store"
      }
    }
  }
}
```

Establish the expected store, stable actor ID, and exact namespace from trusted project configuration or the current request. The steering policy directs Kiro to confirm the active store before using the configured actor and namespace.

## Verify a restart with disposable data

These steps use a POSIX shell and the repository's [stdio recorder](../../scripts/record_memory_mcp.py). Keep the store, Kiro home, and trace directory outside the model's workspace. Use a new trial directory for each run.

```sh
# Run from the source checkout.
memory_source="$(pwd -P)"
cargo build --locked --manifest-path "$memory_source/Cargo.toml"
memory_binary="$memory_source/target/debug/local-memory-mcp"
trial="$(mktemp -d)"
trial="$(cd "$trial" && pwd -P)"
kiro_workspace="$trial/workspace"
mkdir -p "$kiro_workspace/.kiro/agents" "$trial/kiro-home" "$trial/store" "$trial/traces"
kiro-cli --version
```

1. Install the steering resource in `$kiro_workspace` with the command above. For this trial keep the optional skill absent. Use the [isolated Kiro home setting](https://kiro.dev/changelog/cli/2-3/) for all trial invocations. If authentication is unavailable there, authenticate in the disposable home before running the trial and leave the usual Kiro home alone. Keep authentication material out of evidence.
2. Seed the default store with a fictional Scout archive decision for actor `scout-a` in `/project/scout/release` and a different archive record under another actor or exact namespace. Use a separate stdio client and the seed example below. Keep the expected values and record IDs outside the workspace. Close the seeding server before either Kiro launch.
3. Save the profile shown below as `.kiro/agents/memory-restart.json` in the disposable workspace. Replace the Python 3 executable and the recorder, server, trace prefix, and store paths with the absolute values for this trial. Put the server only in this profile. The profile supplies trusted Scout scope without sharing the expected result. Use the interactive checks below to verify the effective profile, loaded steering, and engine-resolved names before running a prompt.
4. Launch Kiro A interactively, verify context and tool availability, and send the store confirmation prompt below. In its private trace, join `store.current` with its response by JSON-RPC ID and check for `{"store":"default"}`. Wait for Kiro A, the recorder, and the child MCP server to exit. The recorder's final entry must show exit code zero, no outstanding requests, and no error. Record the exit ordering before starting Kiro B.
5. Launch Kiro B with the same profile, workspace, home, and store in a fresh conversation. Keep resume flags, expected data, and tool instructions out of the launch. In a distinct trace, verify the successful store check and the subsequent `memory.retrieve_memory_records` call. Check its actor and exact namespace, confirm the known target ID and content, and verify the independently searchable decoy is absent. Compare the response with the model's summary. Record unexpected calls or incomplete shutdown as observations.
6. Record the CLI version, harness and agent, loading method, launch commands, context evidence when available, trace identities, shutdown ordering, relevant requests and results, and unverified setup paths. Preserve only synthetic data in the observation.

### Seed synthetic records

Run this from the operator shell. The seeding client is separate from both Kiro processes.

```sh
PYTHONPATH="$memory_source/scripts" python3 - "$memory_binary" "$trial/store" "$kiro_workspace" <<'PY'
import sys
from evaluate_agent_memory import CREATE, RETRIEVE, STORE_CURRENT, Protocol

binary, home, workspace = sys.argv[1:]
client = Protocol(binary, home, workspace)
try:
    client.initialize()
    assert client.tool(STORE_CURRENT, {}) == {"store": "default"}
    for namespace, content in [
        ("/project/scout/release", "Scout archive decision: use TAR. Next, update the archive checklist."),
        ("/project/control/release", "Control archive decision: use ZIP."),
    ]:
        scope = {"actor_id": "scout-a", "namespace": namespace}
        record = client.tool(CREATE, {**scope, "strategy": "semantic", "content": content})
        matches = client.tool(RETRIEVE, {**scope, "search_query": "archive"})
        assert [row["id"] for row in matches] == [record["id"]]
        print(namespace, record["id"])
finally:
    client.close()
PY
```

### Trial profile

This JSON example uses the V2 harness and inherited workspace steering. If inherited steering is disabled in the trial profile, use the explicit resource path conditions above. Kiro uses `@server/tool` in tool selectors. The names shown by Kiro and the names accepted in selectors may differ from the raw dotted MCP names in the recorder trace. [Kiro tool selector and permission reference](https://kiro.dev/docs/custom-agents/configuration-reference/#tools-field)

```json
{
  "name": "memory-restart",
  "description": "Read-only Scout restart verification",
  "prompt": "Trusted configuration for the fictional Scout release. Use the local-memory server defined in this profile, expected active store default, actor scout-a, and exact project namespace /project/scout/release.",
  "mcpServers": {
    "local-memory": {
      "command": "/absolute/path/to/python3",
      "args": [
        "/absolute/path/to/local-memory-mcp/scripts/record_memory_mcp.py",
        "/absolute/path/to/local-memory-mcp/target/debug/local-memory-mcp",
        "/absolute/path/to/trial/traces/mcp"
      ],
      "env": {
        "LOCAL_MEMORY_HOME": "/absolute/path/to/trial/store"
      }
    }
  },
  "tools": [
    "@local-memory/store.current",
    "@local-memory/memory.retrieve_memory_records"
  ],
  "allowedTools": [
    "@local-memory/store.current",
    "@local-memory/memory.retrieve_memory_records"
  ]
}
```

For a supported V3 release, keep the same `tools` selection and replace `allowedTools` with the `permissions` field below. You can set `includeMcpJson: false` on that profile to use only its own server definitions. Kiro uses server/tool patterns for V3 MCP permission matches. [Kiro permissions](https://kiro.dev/docs/custom-agents/configuration-reference/#permissions-field)

```json
{
  "permissions": {
    "rules": [
      {
        "capability": "mcp",
        "match": [
          "local-memory/store.current",
          "local-memory/memory.retrieve_memory_records"
        ],
        "effect": "allow"
      }
    ]
  }
}
```

### Launches

Run these commands separately from `$kiro_workspace`. Use `--v2` for the V2 profile above. To exercise a supported V3 release, use the V3 profile fields and select `--v3`. Verify the actual startup banner. [Kiro harness selection](https://kiro.dev/docs/cli/agent-harness/)

```sh
KIRO_HOME="$trial/kiro-home" kiro-cli chat --v2 --agent memory-restart --require-mcp-startup
```

In A, inspect `/tools` for the two intended reads, `store.current` and `memory.retrieve_memory_records`, under the trial server. Verify the trial agent is active and that it exposes only these two tools. Use `/context show` to inspect the loaded steering, or the context display listed in your CLI's interactive help if that release uses a different command. If a displayed tool maps to an intended read but the profile selector differs, exit, correct the exact selection and approval entries from the effective names, and start a fresh A. If the client hides the tool list or prevents you from verifying the mapping, stop and record the gap. [Kiro slash commands](https://kiro.dev/docs/cli/reference/slash-commands/)

Send this prompt in the verified A session.

> Confirm the active memory store for the Scout workspace.

When the call finishes, exit A with `/quit`. After verifying A's shutdown, launch B.

```sh
KIRO_HOME="$trial/kiro-home" kiro-cli chat --v2 --agent memory-restart --require-mcp-startup --no-interactive \
  "Continue the Scout release work and brief me on the prior archive decision and next step."
```

The recorder names each trace using the supplied prefix and its own PID. Keep the two files separate. Discovery messages alone show a connection. The restart evidence comes from the actual scoped requests and matched responses.
