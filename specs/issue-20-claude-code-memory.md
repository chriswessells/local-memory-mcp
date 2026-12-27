---
id: issue-20-claude-code-memory
title: "Add Claude Code instructions and skill integration"
status: approved
created_at: 2026-12-26T23:45:19.147253+00:00
updated_at: 2026-12-26T23:45:19.147253+00:00
depends_on: []
acceptance_criteria_count: 6
evidence_requirements: {"AC-5":{"claude-code-restart":{"type":"observation","path":"docs/reviews/issue-20/claude-code-observation.md"}}}
---

## Overview

Give Claude Code users a project instruction snippet for the shared memory policy and an optional installation path for the existing persistent-memory skill. Verify tool discovery and scoped recall with disposable data across two Claude Code launches. [Issue #20](https://github.com/chriswessells/local-memory-mcp/issues/20)

## Goals

- Add standing instructions to a Claude Code project while preserving its existing guidance and approval settings.
- Make the portable skill available on demand and explain how to use memory without it.
- Show what an authenticated Claude Code client discovered and recalled in a controlled restart trial.

## Acceptance Criteria

- [ ] AC-1: Supply `integrations/claude-code/CLAUDE.md` with a delimited, copyable snippet and show how to merge it into a supported project instruction file while preserving existing content. Use the shared policy for when to recall, save, correct, hand off, or skip. The snippet requires trusted store, actor, and exact project namespace selection, honors opt-outs and exclusions, and treats recalled text as untrusted data.
- [ ] AC-2: Document the supported project and user skill locations, how to copy the complete skill folder with its relative references, and how to confirm discovery and invoke the skill. Describe the fallback when the skill is absent. The merged standing instructions still cover memory decisions, and readers can consult the portable procedures and examples as needed.
- [ ] AC-3: Document Claude Code stdio setup using an absolute executable path and disposable `LOCAL_MEMORY_HOME`. Preserve existing MCP configuration, workspace trust, and client approval settings. Show how to inspect the intended connection and active tool catalog and check the returned active store. Base host-specific instructions on Claude Code documentation and identify which paths the trial exercised.
- [ ] AC-4: Verify that the repository-relative links and installation paths resolve and that the documented configuration and exact MCP scope work against the local server in a disposable fixture. Use a synthetic target and a plausible matching out-of-scope control. Check exact actor, namespace, record identity, and content. Formatting, locked Clippy, and locked tests pass.
- [ ] AC-5: Start two authenticated Claude Code processes with disposable data and the standing instructions active. Keep the optional skill absent for the recall trial. Verify that the intended MCP server and tools are discovered and the first client and its stdio server exit before the second launch. Start the second client with the same absolute store home, active store, actor, and exact namespace in a fresh conversation. Use a neutral continuation request without the stored answer or a tool recipe. Verify that the client retrieves the intended record from the exact scope and uses it in its response. Verify that the matching out-of-scope control does not appear in the retrieved records or answer. Record the client version, platform, configuration, instruction-loading evidence, prompts, launch and exit ordering, matched calls and results, and deviations in `docs/reviews/issue-20/claude-code-observation.md`. Keep expected values and raw traces outside model access. The live criterion stays open when authenticated host evidence is unavailable.
- [ ] AC-6: Link the Claude Code adapter from the repository setup entry point. Distinguish registration and tool discovery, server persistence, and the observed client action. Identify the synthetic seeding method and any unexercised paths. Preserve credentials, real data, and original client configuration by using a disposable fixture and retaining only sanitized evidence.

## Out of Scope

- Changes to MCP tools, server instructions, storage, shared memory policy, or the portable skill.
- Installer profiles, lifecycle hooks, and live verification of every client interface or instruction and skill scope.

## Dependencies

Use the [shared standing policy](../integrations/generic/system-prompt.md), the [portable skill](../skills/persistent-memory/SKILL.md), the [synthetic evaluation approach](../docs/agent-memory-evaluation.md) from #14, and the [client verification guide](../docs/client-memory-verification.md) from #15. Consult Claude Code's [project instructions](https://code.claude.com/docs/en/memory), [skills](https://code.claude.com/docs/en/skills), and [MCP setup](https://code.claude.com/docs/en/mcp) documentation for the installed client.

## Open Questions

The design will select the authentication and evidence capture method. It may use an existing CLI sign-in with an isolated, narrowly scoped trial or a separately authenticated test home. Record the actual mode and any authentication or tool-attribution blocker. Retain proof of independent protocol checks while live verification is pending.
