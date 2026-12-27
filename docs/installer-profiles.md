# Installer profiles

Choose **Basic** to install the server by itself, **Standard** for standing memory instructions and the persistent-memory skill in a Codex project, or **Advanced** to add the Codex startup reminder. Standard is the recommended client profile. Running the installer without options gives you Basic and works unattended.

| Client or platform | Basic | Standard | Advanced |
| --- | --- | --- | --- |
| Codex CLI 0.180.0 on macOS arm64, Linux x86_64 or Linux aarch64 | Bash installer | Automated project instructions and full skill package. Register the server in Codex separately. | Standard plus the project-scoped startup hook. Review and trust it in Codex separately. Linked Git worktrees use manual hook setup. |
| Other Codex releases or custom instruction discovery | Bash installer on supported platforms | [Manual instructions and skill](../integrations/codex/README.md) | [Manual hook setup](memory-lifecycle-hooks.md) where the host supports it |
| Kiro CLI | Bash installer on supported platforms | [Manual steering and skill setup](../integrations/kiro/README.md) | [Lifecycle support and manual handoff](memory-lifecycle-hooks.md) |
| Claude Code | Bash installer on supported platforms | [Manual instructions and skill setup](../integrations/claude-code/README.md) | [Lifecycle support and manual handoff](memory-lifecycle-hooks.md) |
| Windows x86_64 or another platform without the Bash installer | [Release binary](https://github.com/chriswessells/local-memory-mcp/releases/latest) where available or [build from source](../README.md#build-from-source) | Follow the manual guide for your client | Follow the manual hook guide where the host supports it |

All 25 installer fixture tests passed on macOS 27.3.1 (Darwin arm64) with Bash 3.2.57, Python 3.15.3 and Apple Git 2.54. The tests used disposable projects and a synthetic Linux x86_64 release selected through platform and download stubs. They asserted Codex CLI 0.180.0 against a disposable executable and verified that it was never invoked. Linux and macOS CI jobs run the installer fixtures separately. The local fixture run did not execute on Linux arm64 or launch Codex or its hooks. For the earlier live startup-hook trial, see [the hook observation](reviews/issue-22/client-hook-observation.md).

## Install Basic

Run either command from a checkout or downloaded copy of the installer. The installer prints the server installation path and registration details. If you supply a relative `INSTALL_DIR`, resolve the printed path to an absolute path before registering the server. The [README](../README.md#install) also shows the streamed, server-only command.

```bash
bash install.sh
bash install.sh --profile basic
```

## Preview and apply Standard or Advanced

Use a reviewed local checkout of local-memory-mcp with its helper and bundled client assets. On the supported Unix platforms, install Bash, Git, Python 3.11 or newer and Codex. Run `codex --version` yourself and confirm it reports `0.180.0`. The installer locates the executable on your PATH and binds its identity and your asserted version to the preview.

Set `project` to the exact physical Git root of the project you want to configure. Use absolute, physically resolved paths for the project, existing binary directory, and existing state directory. The state directory must be owned by your account with mode `0700`. Place both directories outside the project, and keep the binary directory outside the state directory. Keep state in a stable location for reapply, removal and recovery. It may contain copies of affected files needed to restore their original contents. For Advanced, both the private adapter path and the Python executable need trusted ancestry. Every ancestor must be owned by root or your account and writable only by its owner. A shared temporary directory or writable ACL can make the location unsuitable. Some default Python installations also have group-writable ancestors. If the installer reports this, put a trusted Python on your PATH and preview again, or follow the [manual hook setup](memory-lifecycle-hooks.md#enable-in-one-codex-project) using a trusted interpreter.

From the installer checkout, adjust the paths and choose the profile before previewing. The example assumes that the directories have already been created with the required permissions.

```bash
project=/absolute/path/to/your/project
state=/absolute/path/to/private-installer-state
export INSTALL_DIR=/absolute/path/to/bin
profile=standard  # Use advanced to include the startup hook.

profile_action() {
  bash install.sh --profile "$profile" --client codex \
    --project-root "$project" --state-dir "$state" "$@"
}

codex --version
profile_action --codex-version 0.180.0
```

Review the displayed client, profile, project, operations and paths, including the binary and private state. For Advanced, inspect the exact startup command. If you want to cancel, stop after the preview. To apply, replace `TOKEN_FROM_PREVIEW` with the token from that exact preview. An outdated or mismatched token exits with an error. Review the newly printed plan and token before applying.

```bash
profile_action --codex-version 0.180.0 --approve TOKEN_FROM_PREVIEW
```

Pause other editors and installers while applying or recovering the profile. Standard appends the policy to the effective root instructions, preferring a nonempty `AGENTS.override.md`, and installs the skill at `.agents/skills/persistent-memory/`. If your project uses custom instruction discovery, custom length limits, or inherited or nested memory policies, use the manual instructions to choose the right file and avoid duplicate guidance. A conflict with an existing unowned skill or managed block requires manual resolution before you can apply a profile.

Managed file replacement preserves the existing owner, group, and permission mode where supported. If the installer cannot preserve these properties or finds an unsupported access control list (ACL), it reports the path before writing client files. Use the manual setup guide for your client and preserve its existing access rules.

For Advanced, the preview identifies the private adapter and the project hook registration in `.codex/hooks.json`. Inspect the installed script against the reviewed source, then use `/hooks` to inspect the command, startup matcher and timeout. Complete Codex's normal hook trust flow yourself. Review the script and the command again after any update. See the [hook setup guide](memory-lifecycle-hooks.md#enable-in-one-codex-project).

Register the server using the final absolute path printed by the installer. Follow the [Codex configuration guide](../integrations/codex/README.md#connect-the-local-server) for MCP registration and the [verification guide](client-memory-verification.md) to check tool discovery, persistence after restart and memory use in a fresh conversation. Inspecting installed files verifies the installation. The client session shows which resources actually load and whether the client uses the memory server.

## Reapply, remove or recover

Preview the same install to check an existing profile. Reapply with the fresh token to confirm an unchanged installation. If a new override shadows the owned `AGENTS.md`, the installer reports the override. Use removal to restore the owned file if its installed contents still match, then preview a new installation for the effective destination. Remove the current profile before switching between Standard and Advanced.

Use the same project, state directory and profile originally installed. Removal and recovery work after Codex changes version or is uninstalled. Omit `--codex-version` for both. Preview before supplying the token.

```bash
profile_action --remove
profile_action --remove --approve TOKEN_FROM_REMOVAL_PREVIEW
```

Removal restores the installer-owned changes and keeps the server binary and memory stores. If a managed file has changed, review the named path and preserve your edits before trying again. In an interrupted apply or removal, use the recovery preview.

```bash
profile_action --recover
profile_action --recover --approve TOKEN_FROM_RECOVERY_PREVIEW
```

Recovery completes the previously approved client plan from its private journal. If a destination has an unexpected change, the installer reports its path and stops. Preserve the change and follow the diagnostic before previewing again. If recovery reports an unrecognized temporary file, it leaves that file in place and can continue with a new temporary file after you approve the preview. Inspect any leftover separately before removing it. An interrupted Advanced install can finish with its previously approved adapter and interpreter if they still meet the trust checks. Check your current Codex version separately before relying on the integration. If client work stopped after the binary was installed, the binary remains available.
