---
id: issue-22-memory-hooks
title: "Optional memory lifecycle hooks"
status: approved
created_at: 2026-12-27T00:26:24.454046+00:00
updated_at: 2026-12-27T00:26:24.454046+00:00
depends_on: []
acceptance_criteria_count: 6
evidence_requirements: {"AC-6":{"client-hook-trial":{"type":"observation","path":"docs/reviews/issue-22/client-hook-observation.md"}}}
---

## Overview

Ship a project-scoped, opt-in memory lifecycle adapter for one verified CLI host. Use lifecycle events to supply bounded advisory context for recall and handoff decisions under the existing memory policy. The host's normal tools and approval controls govern any subsequent calls. [Issue #22](https://github.com/chriswessells/local-memory-mcp/issues/22)

## Goals

- Explain where each supported client offers actionable lifecycle events and where users must rely on standing instructions or manual handoff.
- Keep an optional hook safe to repeat and independent of the availability of the memory server.

## Acceptance Criteria

- [ ] AC-1: Publish a versioned matrix for Codex CLI, Kiro CLI (distinguishing V2 and V3 where relevant), and Claude Code covering startup, project or working-directory change, pre-compaction, task completion, and session end. For each cell identify the documented event and its actual semantics or mark the use case unsupported or unverified. Distinguish an agent turn ending from a requested task completing, and a directory or settings change from changing project memory scope. Cite official references and mark which host, release, and configured events the delivery actually verifies.
- [ ] AC-2: Deliver a runnable adapter and reversible manual configuration for one verified CLI release. A documented, explicitly enabled lifecycle event supplies a short policy-aligned memory reminder through the host's normal hook output. Unregistered configuration or an explicit opt-out produces no adapter context. Document how to preserve existing hooks and approvals, verify that the host loaded the intended hook, and disable only this adapter. Document manual guidance for lifecycle points the adapter does not automate.
- [ ] AC-3: Validate the event's project scope against trusted local configuration before emitting context. A missing, malformed, out-of-scope, or ambiguous event yields no memory context. A second project or sibling with a similar path cannot inherit the first project's context. Any reminder directs the agent to use the configured store, actor, and exact namespace only after they are verified through ordinary client policy, and to skip memory when the user opts out or no trusted scope is established.
- [ ] AC-4: Declare a finite hook timeout and keep the adapter's own input and output bounded. For malformed or oversized input and ordinary runtime errors, the adapter supplies no blocking decision and no retry. It issues no MCP requests, initiates no model turns, reads no transcript paths, and writes no memory or hook state. Repeated delivery cannot create duplicate records or recursively invoke the hook. The only content passed to the host is the fixed policy advice or validated trusted configuration it requires. Do not echo arbitrary event fields, prompts, transcript content, credentials, or tool arguments into output or persistent logs.
- [ ] AC-5: Run deterministic tests for enabled and disabled configuration, opt-out, malformed and oversized input, repeat delivery, scope changes and similar project paths, and behavior with an unavailable memory server. Use synthetic fixtures and verify absence of persistence and subprocess calls by the adapter. Run the repository's formatting, locked Clippy, and locked tests. Show that when a runtime failure yields no adapter context, normal host behavior remains available in the live trial.
- [ ] AC-6: Record an independently reviewed disposable client trial in `docs/reviews/issue-22/client-hook-observation.md` with the actual client version, platform, effective opt-in and test configuration, dispatched event, observed hook output or host delivery, and a completed ordinary task. Also observe a separate disabled or explicitly opted-out launch and a launch with the memory server predictably unavailable and a hook failure, confirming ordinary work can continue. Keep the cases independently attributable and record deviations, including any hook behavior the host leaves unverified. Registration, direct script invocation, and an unauthenticated trial cannot by themselves satisfy this criterion.

## Out of Scope

- Automatically saving, retrieving, consolidating, or summarizing conversation content in the hook.
- Installer profile changes, production permission or trust changes, new MCP methods, changes to the storage schema, and adapters for every client.
- A system-wide hook, a promise of reliable execution during forced shutdown, and automatic handoff when the host provides no useful lifecycle event.

## Dependencies

- Apply [memory retention and exclusions](../docs/memory-retention-policy.md) from #10 and [session restoration and handoff](../docs/session-restoration-handoff.md) from #12. Reuse the [client integration verification guidance](../docs/client-memory-verification.md) from #15.
- Consult the official [Codex hooks reference](https://learn.chatgpt.com/docs/hooks?surface=cli), [Kiro hook triggers](https://kiro.dev/docs/hooks/types/), and [Claude Code hooks reference](https://code.claude.com/docs/en/hooks). Verify the adapter's actual client behavior in a disposable setup. Local candidates at specification time are Codex CLI 0.180.0, Kiro CLI 3.14.0, and Claude Code 2.1.123.

## Open Questions

The design will select the host, event and hook output form based on a working local capability probe. Codex CLI is the initial candidate because the repository already has an authenticated verification workflow for it.
