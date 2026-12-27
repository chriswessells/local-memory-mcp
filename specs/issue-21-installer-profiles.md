---
id: issue-21-installer-profiles
title: "Opt-in client integration profiles in the installer"
status: approved
created_at: 2026-12-27T01:37:00.721514+00:00
updated_at: 2026-12-27T01:38:13+00:00
depends_on: []
acceptance_criteria_count: 9
---

## Overview

Let users choose how much client integration to install alongside the local-memory-mcp server. Recommend Standard for a supported client while preserving the existing server-only path for unattended installs. [Issue #21](https://github.com/chriswessells/local-memory-mcp/issues/21)

## Goals

- Offer Basic, Standard, and Advanced with an explicit client and project scope for client-side changes.
- Show the affected paths before any client-side change and let users decline, repeat, remove, or recover an integration safely.
- Explain setup and verification for client and platform combinations that require manual steps.

## Acceptance Criteria

- [ ] AC-1: Running the documented `install.sh` command with no profile or with Basic installs only the server, works without a terminal or input prompt, and still prints the server registration information. Verify that the existing `INSTALL_DIR` override and binary verification work and that the installation creates or changes no client configuration, instruction, skill, or hook files.
- [ ] AC-2: Installer help and documentation describe Basic as server-only, Standard as server plus standing instructions and the complete persistent-memory skill, and Advanced as Standard plus a supported lifecycle hook. Recommend Standard without selecting it automatically. Demonstrate an automated Codex CLI Standard install in a disposable Git project. Verify the expected block in the effective root instruction file and the full skill package, including `SKILL.md` and `references/examples.md`, at the documented repository discovery path `.agents/skills/persistent-memory/`. Surface remaining manual server registration steps with the installed binary's absolute path.
- [ ] AC-3: On the supported Codex CLI configuration, explicitly selecting Advanced installs the Standard components and prepares the project-scoped startup hook from #22. A test verifies its startup matcher, bounded timeout, exact project scope, and approved executable source location. The installer leaves host hook trust and MCP approvals to the user, and the guide explains how to review the installed command and verify it using the host's own interface.
- [ ] AC-4: Before applying an integration install or removal, preview the selected client, profile, project, and affected paths, including any persistent installer state and external hook assets. Preview mode changes no files. Applying client edits requires explicit authorization for the previewed scope. Declining, cancelling, or invoking an integration action without the required authorization changes no client files. Authorization covers only the selected scope, and a changed plan requires a fresh preview and authorization.
- [ ] AC-5: With existing client instructions, skills, MCP settings, and hooks, a successful apply retains unrelated content and settings. Resolve the effective Codex root instruction destination before editing, or report a precedence conflict and leave the client files untouched. A disposable Git project with both `AGENTS.md` and `AGENTS.override.md` verifies that the preview and apply target the effective override while preserving the lower-priority file, or that the installer reports the conflict before any client writes. If an affected configuration is malformed, if an existing artifact conflicts with the integration, or if a target resolves outside its permitted scope, report the conflict and make no partial client edits. Test fixtures cover populated configuration and conflicting or redirected targets and verify preservation of client trust, approval settings, and stored memory data.
- [ ] AC-6: Applying the same profile twice leaves one owned integration and produces no duplicate instructions, skill content, or hook registrations. Removal is scoped to installation-owned changes, preserves unrelated and pre-existing content, and can be repeated safely. If a user edited a managed artifact after installation, removal preserves it and reports the conflict. To switch between Standard and Advanced, the user must remove the current profile first. An attempted switch reports this step and leaves the active profile intact. Test repeat application, repeat removal, preservation of an edit made after installation, and an Advanced-to-Standard attempt that leaves the hook and all other managed files intact.
- [ ] AC-7: An interrupted client integration can be recovered without guessing which changes landed. With deterministic interruption after the first of several client writes, demonstrate that the documented recovery restores the previous state or completes the approved integration. A successful result leaves a complete configuration and consistent ownership records. If a later user edit prevents safe recovery, preserve the edit and report the exact affected path and recovery action. Cover interrupted apply and removal or exercise their shared recovery path with both operations.
- [ ] AC-8: Publish a support matrix for Codex CLI, Kiro CLI, and Claude Code, including where automation and hooks are available. Attempting an unsupported client, platform, hook, or missing prerequisite reports the specific limitation before any client edits and provides the matching manual setup instructions. Test unsupported selection without silently substituting a different profile. Document release-binary or source setup for hosts without the Bash installer path.
- [ ] AC-9: Link the profile guide from the README and link the #15 verification steps for server discovery, persistence after restart, and observing client memory use. The guide distinguishes installer verification from client behavior. Run deterministic disposable installer tests covering the scenarios above and report the platforms and clients actually exercised.

## Out of Scope

- New lifecycle hook adapters or changes to the behavior of the adapter from #22.
- Automatic global client configuration, project trust, authentication, MCP approval, or permission changes.
- Client configuration automation for every supported manual client or a new Windows PowerShell installer. The current checkout provides `install.sh` and separate Windows release binaries.
- Changes to the server protocol, memory policy, or storage schema. Removing a client profile does not remove the installed server or any store.

## Dependencies

- Reuse [client memory verification](../docs/client-memory-verification.md) from #15 and the [Codex](../integrations/codex/README.md), [Kiro](../integrations/kiro/README.md), and [Claude Code](../integrations/claude-code/README.md) adapters.
- Reuse the [portable persistent-memory skill](../skills/persistent-memory/SKILL.md) and [Codex lifecycle hook](../docs/memory-lifecycle-hooks.md) from #22. The hook uses project-scoped configuration and explicit host approval.
- Preserve the current [installer architecture](../design/installers.md) where it still describes the server-only behavior. Use the Bash entry point in the checkout to determine the shipped installer behavior.

## Open Questions

The design will select the installer command and preview interface, the source and verification mechanism for client assets, and the recovery record format. It will confirm the supported host versions and platform combinations with fixtures and document the manual fallbacks.
