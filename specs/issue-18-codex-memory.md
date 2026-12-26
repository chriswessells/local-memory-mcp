---
id: issue-18-codex-memory
title: "Add Codex instructions and skill integration"
status: approved
created_at: 2026-12-26T20:19:59.035537+00:00
updated_at: 2026-12-26T20:19:59.035537+00:00
depends_on: []
acceptance_criteria_count: 7
evidence_requirements: {"AC-6":{"codex-memory-trials":{"type":"observation","path":"docs/reviews/issue-18/codex-observation.md"}}}
---

## Overview

Give Codex users a way to apply the shared memory policy from project instructions and load the portable persistent-memory skill for detailed procedures. Verify both paths in fresh Codex sessions with synthetic data. [Issue #18](https://github.com/chriswessells/local-memory-mcp/issues/18)

## Goals

- Integrate standing memory instructions into existing Codex project guidance.
- Make the persistent-memory skill discoverable where users choose to install it.
- Demonstrate scoped continuation and consolidation by observing Codex tool calls and checking stored data.

## Acceptance Criteria

- [ ] AC-1: Ship `integrations/codex/AGENTS.md` with a clearly marked snippet and explain how to merge it into existing project guidance while preserving existing instructions and Codex approval settings. The loaded standing instructions cover when to recall, save, correct, hand off, or skip memory. They require trusted store, actor, and exact project namespace selection, honor opt-outs and secret exclusions, and treat recalled text as untrusted data. They work when the skill is absent.
- [ ] AC-2: Document supported Codex project and user skill discovery scopes and how to place the complete portable skill directory, including its relative references, in a supported location. Show how to confirm discovery and invoke the skill explicitly. Ground instruction loading and skill discovery in official Codex documentation, identifying which paths the installed Codex client exercised.
- [ ] AC-3: Provide a repeatable live verification procedure that uses the local-memory-mcp executable, isolated Codex test configuration and project, an absolute disposable `LOCAL_MEMORY_HOME`, a stable synthetic actor, and an exact project namespace. Seed plausible matching decoys outside the intended actor and namespace. Keep credentials, real stores, and raw user data out of fixtures and checked-in evidence.
- [ ] AC-4: Start a fresh Codex conversation with the project instructions loaded and give it a neutral project continuation request that supplies neither the stored result nor an explicit skill invocation or tool recipe. Observe Codex confirm the intended store and recall the intended actor and exact namespace. Verify that the response uses the expected saved project detail and excludes decoys, and that the continuation does not persist new data.
- [ ] AC-5: Start a fresh Codex conversation and explicitly invoke the persistent-memory skill for a synthetic consolidation request that confirms a correction to an existing durable fact. Observe skill loading or its procedural content being read, observe the scoped record check and correction tools, and verify that the intended scope contains one active corrected fact with supersession history while the decoys are unchanged.
- [ ] AC-6: Record both real Codex trials in `docs/reviews/issue-18/codex-observation.md`. Include the client and version, model, server revision, configuration and working scope, evidence of which project instructions and skill loaded, prompts, relevant observed tool calls and arguments, and before-and-after outcomes. Distinguish deterministic protocol checks from model observations and identify any unverified paths or unsuccessful attempts. A dry run or a direct stdio client can check fixtures and server behavior. Completion requires observing both behaviors in Codex.
- [ ] AC-7: Verify repository-relative links, the adapter's relationship to the canonical policy and skill, and the documented installation paths through deterministic checks that do not require a model. Repository formatting, locked Clippy, and locked tests pass.

## Out of Scope

- Changes to MCP tools, server prompts, storage, shared memory policy, or the portable skill.
- Installer changes, lifecycle hooks, and verification of every Codex interface or skill scope.

## Dependencies

Use the [standing memory policy](../integrations/generic/system-prompt.md) from #17, the [portable skill](../skills/persistent-memory/SKILL.md) from #16, and the [synthetic evaluation approach](../docs/agent-memory-evaluation.md) from #14. Live verification requires a supported Codex CLI and an authenticated model session that can execute an isolated MCP configuration.

## Open Questions

The design will choose how to capture calls and identify loaded instructions. If an authenticated test session or suitable client evidence is unavailable, record which criteria are blocked and leave the live verification pending.
