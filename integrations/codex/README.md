# Persistent memory in Codex CLI

Use the [Codex instructions snippet](AGENTS.md) to make local memory available during ordinary project work. Install the [persistent-memory skill](../../skills/persistent-memory/SKILL.md) if you also want worked procedures for scoped recall, corrections, and handoffs.

For an opt-in project startup reminder, see [optional memory lifecycle hooks](../../docs/memory-lifecycle-hooks.md).

## Merge the project instructions

1. Open the effective instruction file in the project where you want to use memory. For repository-wide guidance, this is usually the root `AGENTS.md`. Create that file if the project has no instruction file. If that directory already has an `AGENTS.override.md`, edit the override. For a subproject, use its effective instruction file and launch Codex from that subproject. Codex loads global instructions and then walks from the project root down to its working directory, choosing one instruction file per directory. [Codex project instructions](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
2. Paste the marked local-memory block into that file. Keep the existing project guidance and any approval settings. Check the rest of the loaded chain for an earlier copy of the memory policy and keep one copy in the intended scope. The block contains the standing policy and works without the optional skill.
3. Add the intended memory scope in trusted project instructions or supply it in the current request. Specify the configured MCP server alias and its verified store home, the expected active store, a stable `actor_id`, and the exact project `namespace`. For a synthetic Scout project, these could be server `local_memory`, store `default`, actor `scout-a`, and namespace `/project/scout/release`. Include no credentials in project instructions. If the scope is uncertain, defer memory calls until it is confirmed.
4. Start a fresh Codex session from the intended directory and confirm it sees the project instructions. The policy guides when to call memory tools, including when to skip memory for a self-contained request.

## Connect the local server

Merge a single server entry into the user `config.toml` (usually `~/.codex/config.toml`) or the trusted project's `.codex/config.toml`. Replace both example paths with absolute local paths. Use an empty disposable directory for `LOCAL_MEMORY_HOME` during setup verification. If the alias is already configured, review that entry and edit it in place. Keep your existing approval settings for the server and review any project trust prompt before enabling project configuration. [Codex MCP configuration](https://learn.chatgpt.com/docs/extend/mcp?surface=cli), [Codex config basics](https://learn.chatgpt.com/docs/config-file/config-basic)

```toml
[mcp_servers.local_memory]
command = "/absolute/path/to/local-memory-mcp"

[mcp_servers.local_memory.env]
LOCAL_MEMORY_HOME = "/absolute/path/to/disposable-memory-home"
```

From the intended workspace, run `codex mcp list` and check that `local_memory` is enabled. In a fresh interactive session, inspect `/mcp` for the server's tools and ask Codex to confirm the current store with `store.current`. Check the reported store against the configured scope. Registration, tool discovery, and an observed memory call are separate checks. [Codex MCP configuration](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)

## Install and discover the optional skill

Copy the entire [persistent-memory directory](../../skills/persistent-memory/) so that `references/examples.md` stays beside `SKILL.md` under the same package root. Choose one discovery scope. [Codex skill discovery](https://learn.chatgpt.com/docs/build-skills)

| Scope | Installation directory | When Codex discovers it |
| --- | --- | --- |
| Repository | `<repo>/.agents/skills/persistent-memory/` | Codex scans `.agents/skills` from the working directory up to the Git root. A directory nearer the working directory can scope the skill to a subproject. |
| User | `$HOME/.agents/skills/persistent-memory/` | Codex discovers it across projects for that user. |

For example, in a POSIX shell, set the source to an absolute path to your local-memory-mcp checkout and choose the repository or user destination. The copy leaves an existing skill installation in place.

```sh
source_repo=/absolute/path/to/local-memory-mcp
skill_parent=/absolute/path/to/your/project/.agents/skills
# For user scope, use: skill_parent="$HOME/.agents/skills"
destination="$skill_parent/persistent-memory"
if [ ! -e "$destination" ] && [ ! -L "$destination" ]; then
    mkdir -p "$skill_parent" &&
        cp -R "$source_repo/skills/persistent-memory" "$destination"
fi
```

In Codex CLI, type `/skills` or `$` and look for `persistent-memory`. Use `$persistent-memory` in the prompt to invoke it explicitly. For example, request “Use $persistent-memory to consolidate my confirmed correction to the release format decision.” Start a new session or restart Codex if a recent installation does not appear. The standing instructions can handle ordinary continuation while the optional skill is unavailable. [Codex skill activation](https://learn.chatgpt.com/docs/build-skills)

## Verify with disposable data

From this checkout, build the server and run the deterministic protocol checks. The revision argument identifies the source revision used for the build.

```sh
cargo build --locked
revision="$(git rev-parse HEAD)"
python3 scripts/verify_codex_memory.py \
    --binary target/debug/local-memory-mcp --revision "$revision" \
    --trial both --protocol-only
```

For an authenticated Codex trial, run the live command with a model available to your authorized CLI sign-in. If the file-backed Codex login is in another location, pass `--auth-file` with its path. The verifier stages fresh project instructions and test-specific Codex configuration for each launch, using a separate absolute store directory and synthetic data. The command permission profile keeps private test directories and credentials outside model commands' read scope and disables command networking. The CLI host handles model authentication separately. The verifier checks the profile with harmless files before running either trial and stops if it cannot establish isolation. Continuation can corroborate a tool catalog lookup with a session log kept inside the protected temporary client home. The verifier deletes that home at the end of the trial. [Codex permission profiles](https://learn.chatgpt.com/docs/permissions)

```sh
python3 scripts/verify_codex_memory.py \
    --binary target/debug/local-memory-mcp --revision "$revision" \
    --model gpt-6.2-sol --trial both
```

Run `--trial continuation` or `--trial consolidation` to repeat a single case. The continuation trial starts a fresh conversation with the standing policy and no installed persistent-memory skill. A neutral project request should lead to exact-scope recall and leave stored data unchanged. In a second fresh conversation, the consolidation trial installs the skill in the temporary project and explicitly invokes it. It checks that a confirmed correction supersedes the intended active record, preserves its history, and leaves the matching out-of-scope controls intact.

A pass means the trial met its observed tool and state checks. A deviation means the observed behavior differed from the expected behavior. An incomplete trial lacks required evidence, for example because authentication, sandbox probes, or trace capture failed. Protocol results verify the synthetic setup and server behavior. Live results show what one client and model did in that setup. See the [Codex observation record](../../docs/reviews/issue-18/codex-observation.md) for the tested client, loaded instructions, and observed calls. The user-wide skill directory and other Codex interfaces are documented paths outside these CLI trials.
