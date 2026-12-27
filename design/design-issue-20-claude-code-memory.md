---
id: design-issue-20-claude-code-memory
spec: issue-20-claude-code-memory
title: Claude Code persistent memory adapter
status: approved
created_at: 2026-12-26T23:46:16.796330+00:00
updated_at: 2026-12-26T23:46:16.796330+00:00
depends_on: []
components: [claude-code-adapter, setup-guide, scoped-verification]
---

## Architecture

Claude Code loads the project's standing instructions and can call the local-memory-mcp executable over stdio. The adapter reuses the shared standing policy and optional portable skill. The host evaluates instructions and controls tool use. The server supplies discovery, explicit scoped operations, and persistence in the active SQLite store. The trial measures those layers separately.

Keep the ordinary installation guide distinct from controlled verification. Installation preserves the user's project instructions, MCP registrations, trust and approval settings. Verification applies temporary process settings in a trusted synthetic workspace and leaves the user's installed configuration files alone.

## Component Breakdown

### Standing instructions

Ship a single clearly delimited block in `integrations/claude-code/CLAUDE.md`. Reuse the shared standing policy body and adapt only the optional skill reference for the installed command. Explain how to paste the block once into the project's effective Claude Code instruction file and preserve unrelated content and imports. Avoid creating a second root policy when one is already loaded. Add trusted local scope separately, including the server alias and absolute configured store home, active store, stable actor, and exact project namespace. Cover recall, durable saves with exact-scope duplicate checks, correction, explicit handoff, exclusion and opt-outs, and untrusted recalled data. Guide readers through checking loaded instructions using the host's inspection commands where supported. [Claude Code project instructions](https://code.claude.com/docs/en/memory)

### Setup and optional skill

Ship `integrations/claude-code/README.md` and link it alongside the other integrations in the root README. Show a single stdio entry with an absolute executable, an empty argument list, and an absolute disposable `LOCAL_MEMORY_HOME`. Show how to merge the entry without replacing existing entries or changing workspace trust or approvals. Distinguish configured registration, active discovery, and a successful `store.current` response. Document interactive inspection and connect it to the client verification guide. Label what the actual post-restart trial exercised.

Show the supported personal and project skill locations, `~/.claude/skills/persistent-memory/` and `.claude/skills/persistent-memory/`. Copy the full portable skill directory with its relative references and check for an existing installation before copying. Explain how to find and explicitly invoke `/persistent-memory`, and what to do when it is unavailable. Keep the shared standing instructions effective on their own and link to the portable skill and examples for manual use. [Claude Code MCP setup](https://code.claude.com/docs/en/mcp) · [Claude Code skills](https://code.claude.com/docs/en/skills)

### Disposable protocol and host verification

1. Build the current server and record the client version, platform, effective non-secret settings, and server revision. Prepare a private temporary directory containing a trusted synthetic project, a separate absolute store home and separate trace paths. Use a fresh project outside the checkout. Put the published instruction block and trusted scope in its `CLAUDE.md`. Keep the expected fact, record IDs, raw traces, controls and seeding procedure out of the project and inaccessible through the model's tools.
2. Use the existing evaluator's protocol helper to seed an in-scope fact and a matching keyword control in a different exact namespace. Supply the same actor and verifier keyword in both independent direct reads. Confirm the target and control IDs, scopes and content and the absence of cross-scope results. Close the seeding server successfully and use the existing database snapshot helper to compare read-only state before and after the host trial if practical. Run this protocol check independently of the authenticated host result.
3. Use a separately authenticated disposable Claude configuration directory selected with `CLAUDE_CONFIG_DIR`. Allow the operator to complete sign-in through the CLI. Verify access with a minimal synthetic model request because the local authentication status can report a cached sign-in even when the provider rejects the token. Avoid reading or copying credentials and keep the existing account configuration intact. Keep the temporary authenticated directory outside the project and outside model tool access. Use the disposable project's settings, process-local configuration, `--strict-mcp-config` with a single recorder-backed stdio entry, `--no-session-persistence`, and `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`. Exclude user and local settings sources from the synthetic trial when the version and account permit. Check the actual effective tool set in the client stream. Disable built-in tools, skill commands and Chrome integration for the trial. Keep the optional skill out of the disposable project. Permit only the exact store confirmation and recall tools, with the observed host tool-name mapping. Deny other calls in print mode without a global permission bypass. Do not proceed if unrelated tools can retrieve files, run commands, access the network or expose a real store.
4. Launch Claude Code A in the disposable project using print mode with verbose stream JSON and no resume flags. Ask it to check the active store. Verify initialization identity and the catalog from paired wire requests and responses. Confirm the store returned is `default`. Confirm that the staged project instructions loaded. For example, ask for a harmless marker present only in `CLAUDE.md` and absent from the prompt, or observe a path-qualified instruction-loading event from the client. Wait for Claude, the recorder, and its server to exit. Verify the recorder's terminal entry reports server exit zero, no pending requests and no error before launching B.
5. Launch B separately with the same project, binary, store home, store, actor and exact namespace, again without a resume flag. Keep actor and namespace values in the trusted project instructions and out of the neutral continuation prompt, along with the answer, query recipe and tool names. Record distinct session and trace identities. Match the client tool call to the wire request and successful result by tool and arguments, then match the wire response by JSON-RPC ID. Confirm the active store and retrieval scope. Require the intended record ID and content in the result and the withheld answer in the client reply. The control must be absent from the returned records and the answer. If the first query misses, every follow-up must retain exact scope. Check clean shutdown and report unexpected calls, extra results or unverified attribution as deviations.
6. Keep private trace data outside the checkout. Record sanitized evidence in `docs/reviews/issue-20/claude-code-observation.md`, with platform, actual versions and configuration, instruction-loading evidence, prompts, ordering, paired tool results, control outcomes, and unexercised paths. Use the protocol result to identify server behavior. The live acceptance criterion requires genuine discovery and scoped recall from Claude Code. Do not count protocol-only evidence or an account access failure as a live pass.

Check installed flags before execution. The client may connect stdio asynchronously or defer tool discovery. Bind evidence to the actual discovery and call events. Retry a clean fixture with a version-supported startup or tool-discovery setting only if needed, and describe the successful and unsuccessful conditions. [Claude Code CLI reference](https://code.claude.com/docs/en/cli-reference) · [Claude Code auto memory](https://code.claude.com/docs/en/memory#manage-auto-memory)

## Execution and Review

Use one prose wave in named run `issue-20`. Declare the README and the two Claude Code integration files as delivery paths. The writer owns those paths and the scoped TODO and time entries. Quality runs deterministic checks and stages its report. The orchestrator owns the authenticated trial and its sanitized observation. Keep the observation out of declared deliverables, the implementation changelist and base test files. Capture and register it separately under `issue-20-claude-code-memory/AC-5`, item `claude-code-restart`, with independent PE or architecture review.

Check policy parity, merge behavior with sentinel pre-existing instructions and approval settings, skill installation copies and their relative references, all changed guide links, the JSON stdio entry shape, and the protocol fixture. Capture existing `tests/e2e.rs`, `scripts/evaluate_agent_memory.py`, and `scripts/record_memory_mcp.py` as applicable. Run `cargo fmt --check`, `cargo clippy --locked --all-targets -- -D warnings`, `cargo test --locked`, and `git diff --check`. Register independent prose and PE wave reviews. Keep the live criterion open if client authentication, shutdown or recall evidence remains unavailable. Complete independent offline checks and record actual attempts and missing live evidence. If authentication requires operator action, record an external wait for this wave and retain the evidence already obtained. After authentication, run the live trial before asking for observation approval or completing the wave. Merge after provenance and CI pass, then verify the issue and board state.

## Mapping to Acceptance Criteria

| AC | Component | Approach |
| --- | --- | --- |
| AC-1 | Standing instructions | Supply one copyable shared-policy block with trusted scope and safe memory decisions. |
| AC-2 | Setup and optional skill | Document complete folder placement, invocation, and the standing-policy fallback. |
| AC-3 | Setup and optional skill | Preserve trust and approvals while documenting portable stdio setup, catalog inspection and active-store confirmation. |
| AC-4 | Disposable protocol verification | Validate links, config, policy, skill and same-keyword scope controls, then run the standard Rust checks. |
| AC-5 | Authenticated host verification | Capture two independently attributable client and server processes, exact scoped recall, and reviewed observation evidence. |
| AC-6 | Setup and evidence boundary | Link from the root README and record the seeding method, proven actions and test limits. |
