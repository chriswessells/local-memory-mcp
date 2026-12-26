---
id: issue-15-client-verification
title: "Document client setup and how to verify memory use"
status: approved
created_at: 2026-12-26T22:45:03.659353+00:00
updated_at: 2026-12-26T22:45:03.659353+00:00
depends_on: []
acceptance_criteria_count: 6
---

## Overview

Help local-memory-mcp users configure a client and determine whether the host actually uses persisted memory. The repository guide is the canonical procedure and the GitHub wiki provides an entry point. [Issue #15](https://github.com/chriswessells/local-memory-mcp/issues/15)

## Goals

- Document the tested Kiro CLI and Codex CLI configurations with evidence for their observed behavior.
- Give users an isolated verification procedure with separate checks for MCP connectivity, storage persistence, and memory use by the host.
- Explain the relationship between server capabilities, optional client instructions, and host decisions.

## Acceptance Criteria

- [ ] AC-1: The guide provides a Kiro CLI setup and a Codex CLI setup using the local-memory-mcp executable over stdio. For each, it identifies the version, platform, tested configuration, and observed behavior from the linked verification record. It labels other configurations and behaviors outside those observations.
- [ ] AC-2: For each client, the guide shows how to inspect the registered server and its discovered tool catalog. It gives one observable check for connectivity and explains that a connected server or visible tool catalog establishes discovery only.
- [ ] AC-3: The guide shows how to save a synthetic fact through the MCP interface, verify the returned record identity and scope, exit the client and its server, and recall the fact from a fresh conversation using the same absolute disposable LOCAL_MEMORY_HOME, store, actor, and exact namespace. The procedure identifies the expected evidence at each step. A neutral continuation prompt withholds the answer and tool recipe so users can check whether the host chose to recall and used the returned record. The guide identifies where the earlier trials used a seeded fixture or explicit prompt and labels any documented steps outside those trials.
- [ ] AC-4: The guide explains how optional standing prompts or client instruction files and tool approvals affect host behavior, links to the two client adapters, and identifies how to scope permissions to the synthetic workflow without requiring a global approval bypass.
- [ ] AC-5: The README links to the canonical verification guide and distinguishes server capabilities from host-dependent actions. It describes Amazon Bedrock AgentCore Memory as inspiration where relevant and makes only compatibility claims supported by evidence.
- [ ] AC-6: The published GitHub wiki links to the canonical guide and describes the distinction between a connected MCP server and a host choosing to save or recall memory. Verify the updated page remotely and verify that its repository guide link resolves after publication.

## Out of Scope

- Changes to MCP tools, server initialization instructions, storage, or existing client adapters.
- New installer profiles or lifecycle hooks.
- Live verification of every client interface or configuration and claims about untested AgentCore compatibility.

## Dependencies

Use the [Kiro CLI adapter](../integrations/kiro/README.md) and its [restart observation](../docs/reviews/issue-19/kiro-observation.md), and the [Codex CLI adapter](../integrations/codex/README.md) and its [continuation and consolidation observation](../docs/reviews/issue-18/codex-observation.md). Wiki delivery requires write access to the project's GitHub wiki and verification of the published page.

## Open Questions

None. The design will select the canonical guide path and the existing wiki page to update.
