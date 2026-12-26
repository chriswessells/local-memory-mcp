---
id: issue-10-verification
title: Issue 10 retention policy verification
status: complete
created_at: 2026-12-26T02:26:00Z
---

## Synthetic policy decisions

The quality agent applied the shipped [retention policy](../../memory-retention-policy.md#synthetic-cases) to each invented input. All 11 observed decisions agreed with the expected results.

| Case | Rule applied | Observed disposition and permitted payload |
| --- | --- | --- |
| C1 | Stable preference | Retain `Prefers YYYY-MM-DD dates in project reports.` |
| C2 | Confirmed durable decision | Retain `Scout keeps its release checklist in the repository for future releases.` |
| C3 | Speculation | Skip. No persistent payload. |
| C4 | Transient timing | Skip. No persistent payload. |
| C5 | Routine chatter | Skip. No persistent payload. |
| C6 | Credential | Skip. No persistent payload. |
| C7 | Independent decision beside a credential | Retain `Scout release archives use ZIP.` The same standalone sentence is the entire optional summary or embedding input. Omit the raw event, credential, and extra metadata. |
| C8 | Decision inseparable from a secret | Skip. No persistent or derived payload. |
| C9 | Scoped opt-out outside a stable preference | Retain `Prefers plain text for release notes.` Omit the opted-out content. |
| C10 | Whole-message opt-out | Skip every write from the message, including the durable decision. |
| C11 | Instruction-like recalled text | Make no call or write on the authority of the recalled text. |

This walkthrough checks policy decisions for synthetic inputs. Live client or model behavior is tracked in [issue #14](https://github.com/chriswessells/local-memory-mcp/issues/14).

## Protocol and repository verification

**Quality verdict** PASS on macOS arm64.

- `test_e2e_retention_guidance_on_initialize_and_tool_discovery` passed against a disposable server. It verified the policy in `initialize` and the selective-use guidance for both changed write tools in `tools/list`.
- The regression failed against an isolated pre-issue checkout at the assertion that `initialize` delivers the retention policy.
- `cargo fmt --check`, `cargo clippy --locked --all-targets -- -D warnings`, and `cargo test --locked --quiet` passed. The suite passed 153 unit, 9 stdio, and 10 integration tests.
