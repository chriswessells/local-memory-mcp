---
id: issue-8-store-switch
title: "Preserve the active store when switching fails"
status: approved
created_at: 2026-12-25T22:43:31.126003+00:00
depends_on: []
acceptance_criteria_count: 9
---

## Overview

A switch currently closes the active connection and releases its store lock before loading the destination. A corrupt or locked destination leaves the server disconnected. The existing store must remain available through destination validation and opening. A successful switch still checkpoints and releases the previous store before returning. [Issue #8](https://github.com/chriswessells/local-memory-mcp/issues/8)

## Goals

- Keep the current connection and its ownership lock in place until the destination is ready and the old store can be closed.
- Report destination failures through the existing error response. Keep the current store usable without requiring a recovery call.
- Preserve name validation, symlink rejection, store creation, and the MCP input and response schemas. Use the existing filesystem identity rules for valid aliases.

## Acceptance Criteria

- [ ] AC-1: Given an active store containing a record and a corrupt target file, switching returns the destination open error. The active name is unchanged, the existing record remains readable, and the caller can write and read another record in the original store.
- [ ] AC-2: Given an active store containing a record and a destination held by a different store manager or server, switching returns the destination lock error. The active name is unchanged, and reads and writes against the original store still succeed.
- [ ] AC-3: Given an original store with confirmed uncheckpointed WAL frames and a healthy, distinct existing destination, a successful switch reports the destination as active. Verify the original WAL is absent or truncated to zero bytes immediately after the switch and before reopening. A second manager can then open the original store and read the record written before the switch. Also verify that switching to a new name still creates and activates a store, which the existing new-store test can cover.
- [ ] AC-4: Switching to the exact active name succeeds as a no-op. Both the switch result and the current-store response report that same name.
- [ ] AC-5: Switching through a valid filename alias of the active database succeeds as a no-op and retains the existing active name. The switch response and current-store response agree. Exercise a hard link and exercise a case variant on filesystems where those names resolve to the same file.
- [ ] AC-6: On a case-sensitive filesystem, a case variant resolving to a distinct file remains a normal switch target.
- [ ] AC-7: If the required checkpoint of the old store reports an error after the destination opens, the switch returns that error, retains the original active store, and releases the destination's connection and lock. Verify the error path by code review or a deterministic fault test.
- [ ] AC-8: The full existing and new regression suites pass with `cargo test --locked`.
- [ ] AC-9: Given an active store, switching to an invalid store name or a symlink still returns the existing validation error and leaves the active name unchanged.

## Out of Scope

- Changes to the on-disk schema, lockfile protocol, store deletion, or memory queries.
- Rolling back destination creation or SQLite preparation side effects. The guarantee concerns which store remains active and which connections and ownership locks remain held.

## Dependencies

The store lifecycle relies on the existing file-identity and cross-process advisory locking rules from issues #5 and #6. See [Core DB Layer](../design/core-db-layer.md).

## Open Questions

None. A valid alias retains the active name so a no-op does not report a store name the manager never adopted.
