---
id: issue-11-verification
title: Issue 11 deduplication and supersession verification
status: complete
created_at: 2026-12-26T02:47:51Z
---

## Synthetic decisions

Quality independently applied the shipped [guide](../../memory-deduplication.md#synthetic-cases) to the six invented cases. Each decision matched the expected result.

| Case | Observed decision and proposed write |
| --- | --- |
| C1 | Skip after the exact actor and namespace listing finds the equivalent on page two. Its different strategy and the earlier ranked miss do not change the decision. |
| C2 | Update the confirmed active ZIP record for `scout-a`, with `new_content` set to `Scout release archives use TAR.` |
| C3 | Invalidate the returned TAR record for `scout-a` without replacement fields. Keep both records in history. |
| C4 | Create `Scout release archives use ZIP.` only for `scout-a` in `default` with strategy `semantic`, after a complete, stable read of that scope. Leave `scout-b` untouched. |
| C5 | Use the same scoped create as C4. Leave the matching record in `default/child` untouched. |
| C6 | Defer without writing when the second page fails. |

The walkthrough verifies the guide's decisions on invented inputs. The stdio checks verify guidance delivery and existing tool behavior. [Issue #14](https://github.com/chriswessells/local-memory-mcp/issues/14) tracks live client and model behavior.

## Protocol and repository verification

**Quality verdict** PASS on macOS arm64.

- `test_e2e_consolidation_guidance_on_initialize_and_tool_discovery` passed and failed as expected against the pre-issue source with the missing-initialization assertion.
- `test_e2e_scoped_memory_repeat_correction_and_withdrawal` passed. The ranked miss led to a paginated exact-scope match. Correction and withdrawal preserved history and left other scopes untouched.
- `cargo fmt --check`, `cargo clippy --locked --all-targets -- -D warnings`, and `cargo test --locked` passed. The suite passed 153 unit, 11 stdio, and 10 integration tests.
