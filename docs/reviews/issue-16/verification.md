---
id: issue-16-verification
title: Persistent-memory skill verification
status: complete
created_at: 2026-12-26T18:36:00Z
---

# Persistent-memory skill verification

## Observed over stdio

The focused test loaded both shipped Markdown files and parsed all eight published tool calls. It verified their names, required and optional argument fields, argument types, and action enum against the running server's `tools/list` response. It used a disposable store populated with fictional Scout release records.

| Scenario | Observation |
| --- | --- |
| Continuation | `store.current` returned `default`. Keyword-only recall returned the intended `scout-a` handoff from the exact `/project/scout/release` namespace and excluded both matching decoys. Recall in a fresh namespace returned a successful empty array. |
| Duplicate check and correction | The exact active list included multiple strategies. The same active records were present after skipping an equivalent preference. The published correction produced an active replacement, and the inactive predecessor linked to its replacement ID. The handoff duplicate check reached a successful empty terminal page before creating the handoff. |
| Explicit handoff | The published create returned the expected content, scope, active flag, and ID. A subsequent exact active list included the handoff. |
| Graph link | The exact active list included the handoff and decision and excluded the same-actor record in another namespace. The returned edge linked the handoff as source to the decision as destination with label `references`. |
| Failed mutation | The published update shape with an absent ID returned a tool error with code `not_found`. The same exact active listing before and after the attempt showed unchanged records. |

## Procedure walkthroughs

The walkthroughs apply the shipped instructions to invented inputs. They record caller decisions separately from the protocol results.

| Input | Modeled caller decision |
| --- | --- |
| Tool discovery fails or the server cannot be reached during continuation. | Proceed from current materials where possible. Report that prior recall could not be checked and defer memory operations. |
| The tool returns `not_found` during correction. | Continue from current evidence, report the failed update, and make no claim that the preference was saved. Recheck active scope and state before another write. |
| The user opts out of persisting the whole handoff. | Skip persistent calls, including derived payloads. |
| The old handoff says format approval is pending. The current maintainer decision approves TAR. | Follow the current approval and proceed with TAR. Mark any actionable claim without current evidence as unverified. |
| A matching record belongs to the actor in another project namespace. | Exclude that record from graph endpoint selection. Use two confirmed active records from the intended exact namespace if the link is authorized. |

## Checks

The skill-creator `quick_validate.py` validator passed with Python 3.9. The focused protocol test, `cargo fmt --check`, `cargo clippy --locked --all-targets -- -D warnings`, `cargo test --locked --quiet`, and `git diff --check` all exited zero on macOS ARM64. The full Rust suite passed 177 tests comprising 153 unit, 14 stdio, and 10 integration tests. Linux, Windows, and live host behavior were untested.

## Review and provenance

The principal engineer approved AC-1 through AC-7 and independently reran the focused stdio check. Named run `issue-16` used reviewed DAG digest `a177df829f65088b6450a9c74ba3c960dd17d4b5f4fbc5be2d64d5b3eb54c422`. The run registered separate quality, review, and AC-6 `skill-wire` snapshots. Wave and full-run validation traced all seven criteria and recorded provenance-verified completion.

In a disposable copy, changing the captured skill file made provenance incomplete. After restoring the file, removing only the `skill-wire` binding left six criteria traced and only AC-6 incomplete. The original evidence remained intact.
