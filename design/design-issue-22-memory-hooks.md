---
id: design-issue-22-memory-hooks
spec: issue-22-memory-hooks
status: approved
created_at: 2026-12-27T00:28:09.600042+00:00
updated_at: 2026-12-27T00:28:09.600042+00:00
depends_on: []
title: Optional memory lifecycle hooks
components: [codex-startup-hook, lifecycle-guide, verification]
---

## Architecture

Use one local Codex CLI 0.180.0 command hook for a fresh session. An explicitly reviewed project configuration invokes the self-contained Python adapter at `integrations/codex/memory-lifecycle-hook.py`. The adapter validates the startup event and exact project directory before supplying fixed advisory context through the host's documented JSON result. Subsequent memory decisions use the existing standing policy, trusted scope and ordinary MCP tools under the user's approval settings.

A disposable, standalone Git project and isolated Codex home verified the CLI can load a project `.codex/hooks.json` `SessionStart` handler with the `^startup$` matcher and send the expected event name, source and working directory. The probe pointed a synthetic provider configuration at loopback with no listener and opt-in hook trust limited to the fixture. This establishes local dispatch. Model delivery and ordinary work require the authenticated observation below. [Codex hooks reference](https://learn.chatgpt.com/docs/hooks?surface=cli)

## Component Breakdown

### Codex startup adapter

Use Python 3.9 or newer and the standard library. Run the script via a trusted absolute interpreter and script path. The hook command takes one absolute `--project-root` argument and explicit `--enabled` opt-in. Omit `--enabled` to suppress all output. The stored command defines the trusted root and opt-in. The script reads no project configuration, inherited environment values, database, or transcript. It uses no subprocess, network, MCP client, retry, persistence, or blocking decision.

Read at most 16,385 bytes of standard input and accept at most 16,384. Decode strict UTF-8 and parse a single JSON object. Reject duplicate keys, nonstandard constants, malformed and oversized values, and missing or incorrectly typed required fields. Require exact `hook_event_name: SessionStart`, `source: startup`, and an absolute string `cwd`. Ignore all other fields regardless of content. Resolve the configured root and event directory strictly, including symlinks, require directory targets, and compare them for exact equality. This supports equivalent physical paths with no prefix or nested project inheritance. Launch from the configured root and re-evaluate trusted scope before any later memory operation in a different working directory.

On success, print one JSON line with `hookSpecificOutput.hookEventName` set to `SessionStart` and an `additionalContext` string under 512 bytes. Start the fixed reminder with `Local memory lifecycle`. Follow the existing policy using independently verified server, store, actor, and exact namespace, skip memory when scope is uncertain or the user opts out, and continue ordinary work when memory is unavailable. The hook's configured opt-in controls context delivery. Conversational opt-outs govern downstream memory actions and can be respected without exposing a prompt or transcript to the adapter. Any rejected input, invalid invocation, or ordinary runtime error exits successfully with no advisory context, no diagnostic payload, and no retry. Register a two-second host timeout to cover a stalled pipe or filesystem. A repeated matching event emits the same fixed context and cannot create records or recursive turns.

### Versioned lifecycle and setup guide

Place the host matrix and manual setup in `docs/memory-lifecycle-hooks.md` and link it from `README.md` and `integrations/codex/README.md`. Cover Codex CLI 0.180.0, Kiro CLI 3.14.0 and relevant Kiro V2 differences, and Claude Code 2.1.123. Cite official host documentation and label documentation-only or unverified combinations. Identify startup, project or directory change, pre-compaction, task completion and session end individually. A session start after compaction, a turn stop, and a directory change have distinct meanings. Only the Codex fresh startup path is in the adapter's verification scope. Provide the existing manual restoration/handoff fallback for all other points. [Kiro hook triggers](https://kiro.dev/docs/hooks/types/) · [Claude Code hooks reference](https://code.claude.com/docs/en/hooks)

Show how to copy the reviewed script to a stable trusted path, resolve and shell-quote literal absolute paths for the tested POSIX setup, and add a single startup matcher group to existing project `.codex/hooks.json` without replacing other hooks. Use `timeout: 2` and the normal CLI `/hooks` review and trust flow. Keep real global config, project trust and tool approvals under the user's control. Explain disabling or removing just the matching entry or removing its `--enabled` flag and reviewing the resulting changed definition. Existing standing instructions continue to apply. Include the requirement to separately review script contents and keep the installed script in a user-controlled location, because trusting a hook command does not establish the content of a mutable script. Keep all examples synthetic.

### Quality and live observation

Put deterministic entry-point tests in `tests/test_codex_memory_lifecycle_hook.py` with only standard-library dependencies. Cover the exact enabled output, missing config or enable flag, malformed and oversized input, wrong event and source, unavailable or nonexistent paths, exact/similar/nested/sibling scope, symlink resolution, and repeated delivery. Use event sentinels and verify they never enter output or project files. Compare disposable fixture contents before and after repeated calls and verify attempts to invoke external processes or network operations are absent, using code checks and a restricted-path subprocess fixture as appropriate. Use an isolated invocation with no server and ensure neither the absent server path nor a mock transcript path is opened or created. Test the guide's merge example against pre-existing unrelated hooks and verify links. Run formatting, locked Clippy, locked tests and `git diff --check`.

The orchestrator runs the authenticated host trial separately. Use a standalone Git project and private temporary Codex home, with process-local approved authentication access from the existing Codex verification approach. Preflight with an ordinary synthetic model response in a fixture without hooks. Keep real user config and credentials outside the project, minimize exposed tools, disable model command networking, and retain the existing fixture permission approach where applicable. Confirm the fixture loads no unrelated hooks, tools, or project data. Prefer normal hook review with trust confined to the disposable state. For unattended use, the documented one-invocation hook-trust bypass is acceptable only after verifying the exact isolated fixture hook definitions and confirming no unrelated hooks are loaded. Do not relax approvals or model command sandboxing. Disclose the actual trust mechanism in the observation.

Use three fresh sessions with independent identifiers and the same ordinary synthetic task. For enabled startup, record dispatch and returned context using host evidence when available or a reviewed temporary observer around the unmodified adapter that records only the expected event/source, adapter exit and presence of the fixed advisory. Keep observer file, presence data and raw client output outside model access. Verify the task succeeds and the fixed marker is present in host context or confirm actual host-dispatched output against the task's session. For opted out startup, use the same setup with `--enabled` absent and prove there was no advisory and the task still completes. For failure, register an optional MCP server with a fixture command that exits predictably before initialization and a trusted synthetic hook failure that reports no advisory. Confirm attributable startup failure evidence for both components, a completed task and no memory activity. Do not send model credentials to the fixture server. Track outcomes without retaining event input or credentials. Record actual CLI version, platform, settings, prompts, observed events, outputs, normal task results and unverified paths in `docs/reviews/issue-22/client-hook-observation.md`. An unauthenticated run or ordinary task alone leaves AC-6 incomplete.

## Mapping to Acceptance Criteria

| AC | Component | Approach |
| --- | --- | --- |
| AC-1 | Lifecycle guide | Publish documented versioned event semantics and support or verification gaps for all five lifecycle points. |
| AC-2 | Adapter and guide | Add a reversible explicitly enabled project startup hook using regular host trust and output handling. |
| AC-3 | Adapter | Require an exact validated absolute working directory and refer to trusted downstream memory scope. |
| AC-4 | Adapter | Bound input, output and runtime. Ignore user data, return advisory output only and perform no persistence or callbacks. |
| AC-5 | Quality | Test invocation, opt-out, invalid data and scope, repeat safety, passive failure, merge behavior and repository gates. |
| AC-6 | Observation | Independently review actual enabled, opted-out and failed authenticated startup cases with completed normal work. |

## Execution and Review

Use one mixed wave in named run `issue-22`. Declare `integrations/codex/memory-lifecycle-hook.py`, `docs/memory-lifecycle-hooks.md`, `README.md`, `integrations/codex/README.md`, and `tests/test_codex_memory_lifecycle_hook.py` as wave deliverables. The coder owns the adapter. The writer owns the three Markdown guides and README changes. The quality agent owns the test file and staged test report. Have quality finish writing the test file and report its path before the primary captures the wave and tests, then run checks and stage actual results on that capture. Capture the test file in the normal quality and review evidence. The orchestrator owns the observation and keeps it outside base deliverables, implementation and tests. Capture it separately as `issue-22-memory-hooks/AC-6` item `client-hook-trial` and register it after independent PE or architecture review. Register base prose and PE reviews before provenance validation and completion.
