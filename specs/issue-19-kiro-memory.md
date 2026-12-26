---
id: issue-19-kiro-memory
title: "Add Kiro steering and skill integration"
status: approved
created_at: 2026-12-26T19:28:31.903977+00:00
updated_at: 2026-12-26T19:32:22.054603+00:00
depends_on: []
acceptance_criteria_count: 6
evidence_requirements: {"AC-5":{"kiro-restart":{"type":"observation","path":"docs/reviews/issue-19/kiro-observation.md"}}}
---

## Overview

Integrate local-memory-mcp into Kiro CLI using project steering and the existing portable persistent-memory skill. Give readers a path for the default agent and a path for a custom agent while keeping one standing memory policy. [Issue #19](https://github.com/chriswessells/local-memory-mcp/issues/19)

## Goals

- Make the existing standing memory instructions discoverable to Kiro in supported configurations.
- Make the existing skill's procedures available on demand, including a reference fallback.
- Verify a fresh Kiro session can retrieve in-scope memory saved before restart.

## Acceptance Criteria

- [ ] AC-1: Ship `integrations/kiro/memory-steering.md` and setup instructions that show where to place it and how the default Kiro CLI agent loads it. The loaded instructions use the canonical [standing memory policy](../integrations/generic/system-prompt.md). The setup uses a single active copy of the standing policy and treats the portable skill as optional procedural guidance.
- [ ] AC-2: Show how a custom Kiro CLI agent loads the steering policy, including the explicit resource configuration when its defaults do not load steering. Identify the applicable CLI version or engine for each loading mode. Ground the setup in official Kiro documentation and record which configuration was exercised with the installed CLI.
- [ ] AC-3: Explain how to load the [persistent-memory skill](../skills/persistent-memory/SKILL.md) through supported Kiro skill discovery or custom-agent configuration. Preserve the skill folder's relative references. If skill discovery is unavailable, provide a reference path to the existing skill and its examples that a Kiro session can access on demand, while the standing policy remains usable on its own.
- [ ] AC-4: Explain how to point Kiro at the local-memory-mcp executable and disposable store for verification, and how scoped operations confirm the intended server and store, stable actor, and exact project namespace. The integration uses the existing MCP tools and preserves the standing policy's retention, opt-out, and recalled-data trust rules.
- [ ] AC-5: Launch two authenticated Kiro CLI processes in sequence with the same agent configuration, disposable workspace, absolute `LOCAL_MEMORY_HOME`, intended store, stable actor, and exact project namespace. Make synthetic records available in the store during the first launch. Verify the first Kiro client and its MCP server both exit before the second launch. Start the second process in a fresh conversation without resuming chat history. Use a neutral request to continue the project that gives neither the expected memory result nor instructions selecting any MCP tools. Observe Kiro's MCP calls that confirm the store and retrieve with the intended actor and exact namespace. Verify the result includes the intended saved record and excludes a matching record in another scope. Record the installed Kiro version, agent and engine, loading method, evidence of both launches and the first client and MCP server exit, the second prompt, tool names and relevant arguments, observed results, and any unverified paths in `docs/reviews/issue-19/kiro-observation.md`. A direct stdio test may verify fixture setup and server behavior. It cannot substitute for observing Kiro.
- [ ] AC-6: Verify repository-relative links and documented resource paths against the setup instructions. Repository formatting, locked Clippy, and locked tests pass.

## Out of Scope

- Changes to MCP tools, server prompts, storage, retrieval, or the portable skill.
- Installer changes, lifecycle hooks, and Kiro IDE or Web integration.
- Live verification across every supported CLI release and agent configuration.

## Dependencies

The [standing memory policy](../integrations/generic/system-prompt.md) from #17 and [persistent-memory skill](../skills/persistent-memory/SKILL.md) from #16 provide the policy and procedures. Kiro CLI provides MCP configuration and resource discovery. Consult the official [steering](https://kiro.dev/docs/steering/), [skills](https://kiro.dev/docs/cli/skills/), and [custom-agent configuration](https://kiro.dev/docs/cli/custom-agents/configuration-reference/) documentation for the applicable CLI engine.

## Open Questions

None. The reference mechanism and verification configuration are design decisions. Live verification requires an authenticated Kiro CLI session.
