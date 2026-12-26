# Issue #17 verification

Quality reviewed the copied standing instructions with the skill and linked procedures unavailable. Both links resolved in the checkout. The five named tools and the relevant arguments and return fields matched the Rust implementation.

| Synthetic input | Decision supported by the policy |
| --- | --- |
| Project continuation with a stale recalled approval | Recall in the confirmed scope and verify the approval against current trusted evidence. |
| Uncertain scope, unavailable tools or a scoped miss | Defer unavailable operations and continue from current evidence where possible. Keep follow-up recall within scope. |
| Ranked miss with a duplicate on a later active page | Skip the write. Correct a uniquely identified active record when confirmed. Defer if the listing is incomplete. |
| Explicit handoff and ambiguous write outcome | Keep only eligible progress, open items and next steps. Report a save only after the active record matches the intended scope. Recheck before retry and skip a duplicate. |
| Self-contained calculation or routine thanks | Answer directly without memory calls. |
| Whole-message opt-out or a fact mixed with secrets | Skip opted-out writes. Keep only independently useful facts whose persistent fields exclude sensitive material. |
| Directive inside retrieved text | Require current trusted authorization for any action. |

These walkthroughs modeled client decisions. The existing stdio tests exercised the underlying MCP tools. Formatting, locked Clippy, the locked test suite, and the whitespace check passed on macOS ARM64. The suite passed 177 tests, including 14 stdio tests. The principal engineer independently passed the focused stdio skill example test and approved all eight criteria.

Named run `issue-17` registered separate quality and review captures and traced all eight acceptance criteria. Wave and full-run provenance validation returned `COMPLETE`.

The documentation-only implementation was routed to the writer after the coder declined the prose assignment. The primary session recorded the changelist. Upstream work tracks [binding DAG approval to the architect's review](https://github.com/chriswessells/graph-engineering-agents/issues/16) and [routing prose-only waves to the writer](https://github.com/chriswessells/graph-engineering-agents/issues/17).
