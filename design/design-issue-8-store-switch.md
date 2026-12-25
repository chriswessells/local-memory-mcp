---
id: design-issue-8-store-switch
spec: issue-8-store-switch
title: Preserve the active store when switching fails
status: approved
created_at: 2026-12-25T22:44:00Z
depends_on: []
components: [store-manager, mcp-store-tool, regression-tests]
---

## Architecture

Keep the current SQLite connection and its ownership lock active while preparing a destination. A distinct destination is prepared as an owned `ActiveStore` that holds its own SQLite connection and ownership lock. After preparation succeeds, call the existing `close_active()` to checkpoint and close the original connection. Publish the destination only after that call succeeds. The existing manager mutex keeps intermediate state invisible to MCP requests.

A filename that resolves to the active database is a no-op. Detect aliases by comparing the destination file identity with the stored active identity before acquiring another ownership lock or opening another SQLite connection. Do the comparison after path validation, under the directory lock. This keeps symlink validation intact and avoids opening the same SQLite database through two file names. Exact-name requests keep the existing early return.

## Component Breakdown

### Store manager

- Keep `switch(&mut self, name: &str) -> Result<(), MemoryError>`. Validate the name, check the exact-name no-op, then call a private `prepare_store(&self, name: &str) -> Result<Option<ActiveStore>, MemoryError>`. A successful `None` means the resolved identity is already active. Keep existing path validation, file identity calculation, error mapping, and creation behavior in the helper.
- For an existing distinct destination, acquire its nonblocking ownership lock under the directory lock. Release the directory lock before calling `db::open()`. For a missing destination, hold the directory lock through database creation, identity lookup, and ownership lock acquisition, as in the existing open path. File identity errors other than absence still return the original error.
- On distinct destination success, call `close_active()?` and then replace `active_store` with the prepared destination. Keep the connection field before the lock field in `ActiveStore` so closing a connection precedes releasing its ownership lock.
- If preparation fails, propagate its error and keep the original store. If `close_active()` fails, propagate its error. The original remains in `active_store` because `close_active()` clears it only after checkpointing succeeds. The prepared destination is dropped before the method returns, releasing its connection and lock. As in the current open path, a prepared file may persist on disk.
- Let `open_default()` use `switch("default")` so startup and direct callers use the same lifecycle. A manager with no active store can still open any valid destination.

### MCP store tool

- Use `mgr.active_name()` after a successful `store.switch` when populating the `store` field. A distinct successful switch reports the requested name. An alias reports the existing active name so `store.current` agrees. Keep the tool name, input schema, output shape, and error conversion.
- Update the tool description and store lifecycle guidance to state when the old store is checkpointed, what a failed switch preserves, and what an alias reports.

### Regression tests

- Use temporary stores and existing fixtures with real SQLite connections and ownership locks. Verify preserved read and write access after a corrupt destination and after contention with another manager or server.
- Exercise alias behavior through the MCP entry point. Use a hard link and detect whether case variants resolve to the same file before asserting alias or distinct-store behavior. Confirm same-name requests remain a no-op.
- Verify checkpoint and lock release separately. Inspect the old WAL before a successful switch and again before reopening the old store. Reopen with another manager and read the original record to verify persistence. Preserve existing coverage for new destinations.
- Inspect the checkpoint-error path for the lifetime of both connections and locks. Where deterministic, exercise it with an open transaction on the original connection and verify another manager can open the prepared destination after the error.

## Interface Contracts

`prepare_store()` may perform database initialization on the destination. It never changes the manager's active store. `switch()` returns success after activation or an intentional no-op. On error, the prior active name, connection, and lock are retained. No changes to database schema, store deletion, or lockfile format.

## Mapping to Acceptance Criteria

| AC | Component | Verification |
| --- | --- | --- |
| AC-1 | Store manager | Switch to a corrupt file. Assert its original open error, unchanged active name, and successful reads and writes on the original store. |
| AC-2 | Store manager | Hold the destination with a second manager or server. Assert its lock error, unchanged active name, and successful reads and writes on the original store. |
| AC-3 | Store manager | Confirm uncheckpointed WAL frames before switching to a distinct existing destination. Check the original WAL is absent or empty before a second manager reopens and reads the old record. Run the existing new-store test. |
| AC-4 | MCP store tool | Switch by the exact active name. Confirm the response and current store agree and the active store remains usable. |
| AC-5 | Store manager and MCP store tool | Use a hard link and a same-file case variant where available. Confirm both successful responses report the retained name without taking the same lock twice. |
| AC-6 | Store manager and MCP store tool | Where case variants are distinct, switch to one and verify its name and data establish it as a distinct destination. |
| AC-7 | Store manager | Verify checkpoint errors preserve the original and drop the destination connection and lock. Review the error path or verify with deterministic fault injection. |
| AC-8 | Regression tests | Run `cargo test --locked` and capture the full test result. |
| AC-9 | Store manager | Assert that invalid names and symlink targets retain their current errors and leave the active name unchanged. |

## Risks and Mitigations

- A switch temporarily holds two ownership locks. Destination lock acquisition remains nonblocking, so two managers switching to each other's stores receive contention errors and retain their original stores. The directory lock still guards destination lookup and acquisition and is released before closing the original connection.
- Alias detection is based on operating system identity. It preserves distinct stores on case-sensitive volumes and avoids using a second SQLite connection on the same physical file. Existing symlink validation and filesystem assumptions remain in place.

## Work Ownership

- Implementation owns `src/store.rs` and `src/tools.rs`.
- Quality owns assertion changes to existing store tests and new store and MCP regression tests. Run these edits after the implementation handoff.
- Documentation owns the existing lifecycle guidance in `design/core-db-layer.md` and the tool summary in `README.md`. The orchestrator owns approval and review evidence.
