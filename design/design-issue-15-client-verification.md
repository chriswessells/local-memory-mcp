---
id: design-issue-15-client-verification
spec: issue-15-client-verification
title: Verify local memory from Kiro CLI and Codex CLI
status: approved
created_at: 2026-12-26T22:46:14.557224+00:00
updated_at: 2026-12-26T22:46:14.557224+00:00
depends_on: []
components: [verification-guide, readme, published-wiki]
---

## Architecture

The client launches the local executable over stdio and decides whether to act on server instructions, project guidance, and user requests. The server exposes MCP tools and persists explicit writes to the active SQLite store. The test runs in a new workspace against an absolute disposable `LOCAL_MEMORY_HOME` outside that workspace. Its expected result and private traces stay outside context available to the second conversation. The guide explains what evidence establishes registration, discovery, a successful tool call, persistence, and host-initiated recall.

The workflow changes documentation only. It uses the current MCP tool schemas and existing recorded client observations.

## Component Breakdown

### Verification guide

Publish the canonical procedure in `docs/client-memory-verification.md`.

- Show one workspace or trial-specific stdio configuration for Kiro V2 and one for Codex CLI, with absolute binary and store paths and a stable alias per host. Cross-link the detailed integration adapters for steering, instructions, alternative configurations, and isolation. For Kiro match the observed custom agent and show how to inspect `/context show` and `/tools`. For Codex distinguish `codex mcp list` registration from interactive `/mcp` tool discovery. Use a successful `store.current` returning `default` as the connectivity check for a new store.
- Cite both dated observation records and distinguish the versions, platform, resolved settings, and observed paths. Kiro CLI 3.14.0 with V2 on macOS ARM64 recalled data seeded by a separate protocol client. Codex CLI 0.180.0 on macOS ARM64 recalled a seeded record with standing instructions, and explicitly invoked the skill for an update in a separate trial. The documented full save and restart exercise includes steps outside those trials. Label other harnesses, interfaces, and untaken paths accordingly.
- Provide current-schema examples for `store.current`, `memory.create_memory_record`, and `memory.retrieve_memory_records` with consistent synthetic actor and exact namespace. Save a unique synthetic decision through MCP in A, checking the successful create response for its record ID, actor, and namespace. Exit A and let its MCP server release the store before launching B. Reuse the exact configured store home, active store, actor, and namespace. Use a fresh conversation without transcript or resume flags.
- For host choice, supply trusted scope and ask a neutral project continuation question in B before the direct retrieval check. Keep the answer, record ID, query arguments, and tool recipe out of B's prompt and accessible workspace. Inspect the actual matched request and response and compare the returned scope, ID, and decision to A's save before evaluating the model's answer. If the host does not call the expected tool, record that result. A separate direct scoped retrieval with a known keyword checks server persistence without conflating it with host choice. A failed direct check prompts inspection of store path, store name, actor, namespace, tool approval, and query.
- Explain how optional steering, `AGENTS.md`, and the skill can shape host decisions. Keep default approval prompts or allow only the specific synthetic server tools. Reserve create approval for A when a host performs the save and use reads in B. Do not require global trust or approval bypass. Link to the existing stdio recorder for inspection when a host provides insufficient call detail. Retain only synthetic evidence, including any deviations.

### README entry point

Add the guide link beside the existing client setup links in `README.md`. Explain that hosts select and invoke tools and that the server persists and retrieves submitted records. Keep historical Kiro experience clearly identified as one setup and retain the introductory AgentCore inspiration wording.

### Wiki entry points

Update the existing `Configuration` and `First-Session` pages in the separate GitHub wiki repository. Add a guide link and explain what discovery, persistence, and host behavior each establish. Keep unrelated page contents. Make the first-session example clear about explicit MCP calls, using the current tool argument shape for any example touched.

The wiki links to the canonical guide at a full commit SHA. Before posting this permalink, publish the reviewed guide commit to the project branch, open a PR without an automatic issue-closing keyword, and verify the exact repository path resolves on GitHub. Use a merge that keeps the linked commit reachable from `main`. The permalink avoids a broken intermediate link if wiki publishing occurs while the PR is open.

## Execution and verification

Use one prose wave in `issue-15`, with `README.md` and `docs/client-memory-verification.md` as checkout deliverables. The writer implements both and prepares wiki text for the separately authorized publish step. The orchestrator publishes the wiki after reviewers clear the content and the pinned guide is reachable. Keep wiki clone edits out of the checkout changelist. After publication and before completing the wave, capture and register a quality report and independent prose and PE review for the reviewed deliverables, including the remote checks. Reviewers may verify local copy and intended wiki wording before publication. The final reports verify the published versions.

- Check all changed relative Markdown links, parse changed configuration examples, and exercise the guide's exact synthetic tool payloads with the built stdio server in a temporary store. Check discovery, saved scope and identity, clean server exit, and matching scope, ID, and content on retrieval in a second server process. Keep the smoke check's inputs and actual outcomes in the quality report. Use the existing stdio and protocol verifiers as applicable. Run `cargo fmt --check`, `cargo clippy --locked --all-targets -- -D warnings`, `cargo test --locked`, and `git diff --check`.
- Read the published wiki from its remote, verify the exact updated page content and permalink, and fetch the exact guide path independently from the project remote. Record both page URLs, the wiki commit and guide commit, the guide path, and check outcomes in the staged quality report and the independent review. A missing publication or broken guide link leaves AC-6 open. Capture the concrete observations in the retained named reports before completing the wave.
- Verify CI and merge with the guide commit reachable from `main`. Confirm the wiki permalink still resolves, then close the issue and mark the project item Done. If external publication or verification is blocked, keep the issue open and record the blocked step and current evidence.

## Mapping to Acceptance Criteria

| AC | Component | Approach |
| --- | --- | --- |
| AC-1 | Verification guide | Provide both stdio configurations and cite the dated, release-specific Kiro and Codex observations. |
| AC-2 | Verification guide | Show host registry and discovery checks and a successful store query. |
| AC-3 | Verification guide and protocol smoke check | Save a scoped synthetic record, verify its identity after a clean restart, and observe a fresh host conversation without revealing the expected result. |
| AC-4 | Verification guide | Link the optional instruction adapters, retain normal approval prompts, and restrict any explicit grants to the required trial tools. |
| AC-5 | README | Add the canonical guide link and verify the descriptions of the host, local storage, and AgentCore inspiration. |
| AC-6 | Published wiki and registered reports | Verify both published wiki pages and the immutable guide link against the GitHub remotes. |
