---
id: design-issue-21-installer-profiles
title: Opt-in client integration profiles in the installer
spec: issue-21-installer-profiles
status: approved
created_at: 2026-12-27T01:40:18.111231+00:00
updated_at: 2026-12-27T01:40:18.111231+00:00
depends_on: []
components: [installer-entry-point, codex-project-plan, profile-transaction, documentation, verification]
---

## Architecture

Keep the current Bash download, checksum verification, binary installation, and registration output for Basic. Standard and Advanced use the same server installation path and a checkout-local Python helper for managed client changes. The user first runs a read-only preview and supplies its approval token in a separate command. All automated client files are limited to one Codex Git root. Private installer state and the Advanced adapter live in an explicitly chosen directory outside that root. The helper never edits MCP registration, client trust, permissions, or memory stores.

A successful Standard setup installs the existing Codex instruction block and the entire persistent-memory skill. Advanced adds the existing Codex startup adapter and its standalone project hook registration. The adapter remains inert until the user completes Codex's normal trust flow. Windows and other shell platforms use the existing binary/source setup instructions. Kiro and Claude Code remain manual for client integration in this release.

## Component Breakdown

### Bash entry point

Keep the current behavior for no arguments and add the equivalent explicit `--profile basic` form. Neither form needs Python, Git, a checkout, stdin, nor a terminal. Dispatch help and profile arguments before installing signal traps or touching the filesystem. Unknown or conflicting flags get a usage error instead of falling through to Basic. Keep the cleanup scoped to temporary files created by the invoked binary install. The profile paths require the Bash install script and assets from a reviewed local checkout. A streamed invocation with profile flags prints the local-checkout requirement. It does not download additional code.

For a managed invocation, choose trusted installed Bash, Python 3.11 or later, and Git. Resolve the Python path before using isolated mode to invoke `scripts/install-client-profile.py`. The helper owns parsing managed flags, reading the plan, and applying transactions. A new profile install requires an existing physical `INSTALL_DIR` outside the project and installer state. Show its canonical binary leaf in the preview and bind the parent identity and the leaf's absent or regular single-link before-state to approval. Reject a symlink, directory, or other nonregular binary leaf before downloading.

After approval and preflight, run the reviewed source script in Basic mode with `INSTALL_DIR` set to an exclusive private staging directory created within the approved install parent. This reuses release download and verification without asking Bash to move anything onto the approved final leaf. Intercept the staging registration output. On success, recheck the unchanged parent identity and final leaf through the original directory descriptor, then replace that exact name with the verified staged regular binary using descriptor-relative `os.replace`. A destination directory is an error, never an instruction to move inside it. Remove only staging entries owned by this invocation. Print the final absolute binary path and manual registration details, then start client writes. Do not run Basic for preview, removal, recovery, or an already-installed no-op. A staged-install failure leaves client files untouched. If client apply fails after binary installation, report that the server remains installed and point to the state-based recovery command. The server, server staging, and memory stores are outside the client transaction.

### Managed CLI

All examples run from the reviewed source checkout. The selected client project may be a separate checkout. Accept profile names case-insensitively and show `Standard` as the recommended profile in help, without selecting it automatically.

```sh
bash install.sh
bash install.sh --profile basic
bash install.sh --help
bash install.sh --profile standard --client codex --project-root /absolute/project \
  --state-dir /absolute/private-state --codex-version 0.180.0
bash install.sh --profile standard --client codex --project-root /absolute/project \
  --state-dir /absolute/private-state --codex-version 0.180.0 --approve PLAN_FROM_PREVIEW
bash install.sh --profile advanced --client codex --project-root /absolute/project \
  --state-dir /absolute/private-state --codex-version 0.180.0
bash install.sh --remove --profile standard --client codex --project-root /absolute/project \
  --state-dir /absolute/private-state
bash install.sh --recover --profile standard --client codex --project-root /absolute/project \
  --state-dir /absolute/private-state
```

Use `--approve` with the matching token to apply the printed install, removal, or recovery plan. With no token, every managed action is a preview and may be declined by making no further invocation. Managed mode accepts the named options in any order, with one value per value-taking option, no repeat options, and no positional arguments. Require `--profile standard|advanced`, `--client`, `--project-root`, and `--state-dir` for every managed action. `--remove` and `--recover` are mutually exclusive. Require the exact absolute Git root, a physically resolved path, and an existing real state directory owned by the invoking account, mode `0700`, and outside the project. Refuse linked Git worktrees when installing Advanced and identify the manual alternative.

New installs and reapply also require `--codex-version 0.180.0` as a user assertion of the exercised release. Before calling the installer, users run `codex --version` separately and confirm the reported version. During install and preview, the helper only discovers the executable on PATH and reads its canonical path and file identity. Never invoke it, including for `--version`, because the host can attempt filesystem updates during a version command. Show the discovered path and the user-asserted version and bind both, plus the observed file identity, to the approval. Reject a missing or unsupported assertion or an unavailable executable before edits and give the relevant manual path. Reject `--codex-version` on removal or recovery, which do not require or probe the client, even after upgrade or uninstall. Support the Linux x86_64/aarch64 and macOS arm64 targets of Basic.

### Project plan and conflict checks

The planner produces ordered actions with confined relative path, path kind, before and after bytes or absence, and permission mode. Include planned directory creation/removal where applicable. Place state files under the chosen private directory using a stable hex digest of the project root as the per-project key. Every preview shows human-readable absolute paths, including the server destination when applicable, persistent state, and the adapter. Identify transient same-directory files by their reserved name pattern and show the user the exact Advanced command and whether a profile file is created, appended, replaced, restored, or removed. Do not print existing config contents, their embedded values, or journal payloads.

Bind approval to a versioned deterministic digest of action type, client, profile, canonical root and state directory, resolved runtimes, relevant source asset bytes, observed preconditions, and the ordered target byte digests and modes. Use SHA-256 over canonical JSON. Include the effective-file selection, managed binary destination preconditions where applicable, and state revision. Recompute under the writer locks for each apply. If the approval is absent or a plan changed, report the current preview and require its token before any mutations. Handle changed source files by using only approved bytes retained in memory or the durable journal. Never interpret a journal field or marker as an executable or a free-form filesystem destination.

| Destination | Install and ownership rule |
| --- | --- |
| Effective root instructions | Prefer a nonempty `AGENTS.override.md`, then `AGENTS.md`, following documented default Codex discovery. If both are absent or empty, use `AGENTS.md`. Include both paths' observed presence/content in approval. Insert exact bytes from `integrations/codex/AGENTS.md` with only the required newline separator, preserving existing bytes and mode. Refuse pre-existing managed policy markers without this profile's state, non-UTF-8 text, and a final file beyond the documented 32 KiB default. Document custom discovery, instruction limits, and inherited or nested policies as manual cases. Do not write the lower-priority file. |
| `.agents/skills/persistent-memory/` | Copy the versioned regular files from `skills/persistent-memory/`, including `SKILL.md` and `references/examples.md`. Plan all paths deterministically. A pre-existing unowned destination, including an empty or byte-identical directory, is a conflict. Preserve unrelated siblings. |
| `.codex/hooks.json` | Advanced only. Accept a missing file or a strict UTF-8 JSON object. Reject duplicate keys, non-finite numbers, and malformed `hooks` or `SessionStart` structures. Append one matcher group containing one command. Preserve all existing JSON members and groups. Reject a known pre-existing unowned memory adapter registration, or inline hook configuration in project `.codex/config.toml`, before writing. Preserve the original hooks file bytes and mode for removal. Do not rewrite unrelated TOML. |
| Private Advanced adapter | Copy the reviewed `integrations/codex/memory-lifecycle-hook.py` bytes to the project-keyed private state directory. The project hook command uses `shlex.join` for the resolved absolute Python path, `-I`, the private script path, `--project-root`, the exact physical project root, and `--enabled`. Use `SessionStart`, matcher `^startup$`, and a two-second timeout. Do not run the adapter during install or manage hook trust. |
| Private profile record | One versioned record per root with profile, operation ID, presence and content digests, original bytes and modes needed for restoration, and the set of directories explicitly created by the plan. Keep state under owner-only permissions. Validate the record's allowed path roles and version before reading referenced targets. |

For Advanced, both absolute command paths must have stable trusted ancestry independently of their leaf mode. Walk the canonical paths from the filesystem root with no-follow checks. Every ancestor directory and the Python executable must be root-owned or owned by the invoking account, with no group or other write access. A group-writable or sticky shared ancestor fails closed, including a path under shared `/tmp`. Use a private, stably located directory with trusted ancestry for fixtures and document the same requirement for users. On macOS reject extended access ACLs on the checked paths if they could grant additional write access, using a trusted system ACL check. Refuse a path whose required properties cannot be verified. Verify ownership, path identity, permissions, and the adapter bytes before publishing the hook JSON. During recovery of a pending Advanced install, verify the original approved Python path and private adapter ancestry again before completing any remaining writes. Normal hook trust remains a deliberate Codex action. Root or the same account can still update a trusted runtime or script, so the guide requires reviewing installed bytes again after any update.

Refuse symlink components and nonregular file targets, including hardlinked targets, config directories redirected outside their expected scope, and any collisions with directories where files are expected. Check project and state root identities and use directory-descriptor-relative, no-follow opens for managed descendants and replacements. Directory creation uses real project-relative ancestors and reopens each component without following symlinks. Validate membership and contents again before writing or removing any target. For hook rewrite, compare the parsed values of unrelated members before and after and reject values that cannot round-trip faithfully. The scope verifier must never follow a stored absolute target. Build the allowed root-relative names from the command scope and known resources.

Repeat install of the same valid profile returns an approved no-op after verifying expected owned files, hook content, and current effective instruction selection. If a new nonempty `AGENTS.override.md` shadows owned `AGENTS.md`, report the exact shadowing path and stop. Removal may still restore the unchanged owned `AGENTS.md` without editing the override. The installer does not adopt unowned lookalikes and does not upgrade edited or changed files in place. State for a different profile produces an error directing the user to remove it first. Removal restores only changed files whose current bytes and relevant permissions still match the owned installed version. Preserve changed files and report the conflicting path before any client mutation. Delete only manifest-owned files and remove created directories only if they are empty. This permits unrelated siblings or newly added files to remain. No state and no pending recovery means repeat removal is a no-op.

### Profile transaction and recovery

Serialize helper writers with exclusive, nonblocking advisory locks on the existing project root and state directory descriptors, in that order. Preview uses no writable lock file. Hold the locks across approved planning, server install, and client apply. Recheck that the prospective plan is current before recording client work. Read-only planning and conflict reporting perform no writes. The design supports process interruption and checks for intervening edits. Projects should pause external editors during approved apply or recovery because POSIX advisory locks coordinate participating installers and do not prevent another process with the same user permissions from editing project files.

1. Validate the full transaction before any client mutation. Write a private versioned pending journal first, with committed ownership state as it existed before the operation, authorized ordered actions, expected pre- and post-values, and the desired committed state. Activate it using a same-directory temp file and atomic rename. Flush file data and meaningful parent-directory updates on the supported local filesystem. No managed project path changes before this point.
2. Apply ordered operations with parents before files on install and files before owned empty-parent cleanup on removal. Verify each destination's current bytes, mode, and confinement immediately before mutation. For an atomic replacement, record a unique scratch basename as an intent, then open it in the target parent with exclusive creation, no-follow, and mode `0600`. Before writing payload, persist the opened file's device and inode and the parent directory's device and inode in the private journal. Write through that descriptor, flush, set the approved mode, and recheck the scratch identity and expected destination immediately before rename. For crash recovery, an identity-matching owner-created single-link regular scratch file may be partial. Preview its cleanup or retry based on the recorded identity and approved destination, independently of the scratch's contents. A scratch entry with missing or changed identity is preserved and reported. An interruption between exclusive open and recording identity can leave an unclaimed empty scratch file. Never delete it automatically. Resume with a new exclusive basename after the recovery preview discloses the leftover and its manual cleanup. Use unique state-file staging under the private directory, with earlier canonical state authoritative if a staging write is interrupted. Never promote or clean up an unidentified state staging file from a prior invocation. Keep the journal on exceptions and test ordinary local filesystems on macOS and Linux.
3. Commit the new ownership state atomically when all desired values are present. Replace the pending record with the committed one in the same state file, or remove the record atomically for completed removal. An interruption leaves either the previous committed state before the first project write, a pending record after persistence, or the final owned state.
4. Recovery is forward-only for the existing approved plan. Treat each destination as either known before or known after, including directory actions, and determine which work remains. Preview that set and require its own approval token. Never infer ownership from an untracked file alone. Preserve unexpected destinations and unknown scratch identities, and report the exact paths and manual actions. Legitimate completed files need no duplicate action. User edits to unrelated contents of a saved directory do not authorize deleting the directory or those contents. An interrupted removal resumes from its own journal with no host probe. An interrupted install can finish only the already-approved bytes, after fresh recovery approval and without probing Codex. The preview identifies the original supported version and says current host compatibility was not rechecked. It cannot substitute a new adapter or interpreter. Normal installs and removals detect pending state and direct the user to `--recover`.

Keep the journal confined to the private state directory and redact its contents from diagnostics. This design favors preserving unexpected edits over unattended cleanup. Tests should simulate a process exiting abruptly after its first client-side change, never manipulate actual user configuration, and check both operation recovery directions.

### Documentation and deterministic checks

Add `docs/installer-profiles.md` and link it from README's installation section. Include the profile and client/platform matrix, prerequisites and tested release, setup and cancellation commands, private state location, exact conflict and recovery instructions, and the existing Codex, Kiro, and Claude Code manual paths. Document the separate user-run `codex --version` check, mandatory version assertion for install and reapply, and client-independent removal and recovery. Explain that Codex MCP registration still uses the absolute installed binary path and link the [client verification guide](../docs/client-memory-verification.md) and the [hook guide](../docs/memory-lifecycle-hooks.md). Advanced setup includes inspecting the installed script and exact command, then using normal `/hooks` review and trust. Installer tests never execute the hook from a real client. Tests can inspect the installed file and config without credentials or a live model.

Use disposable projects and private state roots. Allocate positive Advanced fixtures under an ancestry that meets the same ownership and mode checks as a real install. A fixture with a privately owned leaf below a group-writable ancestor must fail before any writes. Stub the documented download endpoints through a controlled fixture PATH. Put a fake executable named `codex` on that PATH that writes a sentinel if invoked. Assert its sentinel remains absent across preview and apply, including when the version assertion is missing or unsupported. Exercise value-taking options, missing values, conflicting or repeated flags, and rejected positionals. Build a synthetic release tar file and checksum locally. Exercise shell entry, resulting files and exit codes with full filesystem assertions. Drive abrupt interruptions through a test-owned harness at the operation boundary and during a registered scratch write before rename. Confirm a partial scratch file at its original inode can be cleaned up and retried. Confirm a substituted or unregistered file is preserved. Keep test-only controls outside production CLI.

Cover unattended Basic, invalid checksum, Standard and Advanced, nonempty override and default path, complete skill, conflict and symlink rejection, unchanged MCP and store sentinels, invalid and stale approval, no duplicate writes, and manual fallback. Include a managed binary destination with a directory or symlink at the expected leaf, a reapply after a new override shadows owned instructions, uninstall after changing the Codex version or removing the executable, an interrupted removal with Codex missing, and recovery with user edits. Assert the installer does not probe the host during removal or recovery. An eligible CI step runs the profile tests on Linux and macOS. Run the repository's locked Rust and formatting checks in addition to the targeted installer checks.

## Mapping to Acceptance Criteria

| AC | Component | Verification |
| --- | --- | --- |
| AC-1 | Bash Basic | Run both modes with no interactive stdin and controlled release fixtures. Check server path, printed registration, checksum failure, and absence of client edits. |
| AC-2 | Help and Standard plan | Inspect recommended option, effective instruction file, two skill files, and absolute binary path from a disposable Codex project. |
| AC-3 | Advanced plan | Verify an existing hook config gains the exact scoped startup command and normal trust settings are untouched. Confirm adapter bytes match the reviewed source and reject untrusted command ancestry. |
| AC-4 | Bound preview | Compare before/after snapshots for read-only preview, cancelled apply, wrong token, changed input, changed binary destination, and removal preview. |
| AC-5 | Preflight and preservation | Use populated configs, both root instruction files, malformed JSON, existing artifacts, and redirected path fixtures. Assert unrelated bytes/settings and store/trust sentinels survive. |
| AC-6 | Ownership | Reapply and remove twice. Reject cross-profile, shadowed instructions, and edited owned files. Uninstall after client changes and preserve unrelated files and the binary. |
| AC-7 | Journal recovery | Interrupt apply and removal after one mutation, and interrupt an identity-bound scratch write before rename. Recover with no Codex executable. Preserve user edits and substituted scratch entries. |
| AC-8 | Platform and client gates | Exercise unsupported target, version, dependency, and client cases and check the corresponding manual documentation. |
| AC-9 | Adoption and verification | Verify links and exercised platform reporting. Run shell syntax, installer integration tests, Rust gates, and whitespace checks. |

## Implementation and Review

Use one mixed wave in named run `issue-21`. The dependency order is approved specification, exact design reviews, approved DAG, implementation and fixture writing, captured tests and reviews, and provenance. Source, documentation, and fixtures have disjoint owners. Give the quality and documentation roles the command and layout contracts before implementation. Capture after all declared files, including changelog, are current.

| Owner | Checkout-relative paths |
| --- | --- |
| Coder | `install.sh`, `scripts/install-client-profile.py`, `.github/workflows/ci.yml` |
| Writer | `README.md`, `docs/installer-profiles.md`, `CHANGELOG.md`, `agents/TODO.md`, `agents/TIME_LOG.md` |
| Quality | `tests/test_installer_profiles.py` |

Declare all nine table paths as wave deliverables. The writer is the only changelog editor and adds one Unreleased entry linking issue #21. If publishing adds a review reference after capture, refresh the affected evidence before verifying completion. Keep the named run's independent quality, technical, architecture, and prose evidence on the approved deliverable set. Treat ACs as local deterministic claims. Report the actual platform and host version tested, and identify manual or unverified host combinations.

## References

- [Codex instruction discovery and limits](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
- [Codex hook configuration and trust](https://learn.chatgpt.com/docs/hooks)
- [Codex skills discovery](https://learn.chatgpt.com/docs/build-skills)
- [Server-only installer design](installers.md)
