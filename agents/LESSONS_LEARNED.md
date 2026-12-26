# Lessons Learned

Capture what went wrong, what surprised us, and what we'd do differently.

---

## From kiro-graph (predecessor project)

- **Evaluate licenses before writing code.** kiro-graph was built on SurrealDB (BSL 1.1) which restricts offering as a Database Service. Discovered this after implementation started. Lesson: read the license first.

- **Pick the storage engine that matches the access pattern.** Started with SQLite, pivoted to SurrealDB for graph edges, then pivoted back to SQLite when we realized agent memory doesn't need native graph traversal. The primary patterns are: store events, search by text/vector, retrieve by session. SQLite handles all of these.

- **Ask about deployment constraints before choosing a language.** Started with Node.js, pivoted to Rust for single-binary deployment. Ask early.

- **After resolving Critical/High review findings, always re-review.** Made substantial design changes after initial review, then tried to skip re-review. The workflow exists for a reason.

- **Check actual crate versions before writing code.** Design pinned surrealdb 2.4.0 but actual latest was 3.0.5 with breaking API changes. Always verify at implementation time.

- **Test against the real engine early.** RocksDB lock behavior (per-process, not per-handle) wasn't visible in API docs. Discovered during testing. Run integration tests early.

- **SurrealDB 3.x FTS is limited to one field per index.** Design assumed multi-field FTS indexes. Had to split into separate indexes. With SQLite FTS5, multi-column is native.

- **Don't over-engineer the data model.** kiro-graph had a single `entity` table with `node_type` field, generic `relates_to` edges. For agent memory, purpose-built tables (events, memories, checkpoints) are clearer and more efficient.

## From this project

- **`execute_batch` is NOT transactional.** Assumed it wrapped DDL in a single transaction — it doesn't. Each statement auto-commits independently. Always use explicit `conn.transaction()` for multi-statement migrations.

- **`rusqlite::Connection` is `!Send`.** This is a fundamental constraint for async MCP servers. Must design the concurrency model (spawn_blocking + std::sync::Mutex) before implementation, not after.

- **`PRAGMA locking_mode = EXCLUSIVE` doesn't acquire the lock immediately.** The lock is deferred until the first actual I/O. Must force acquisition with `BEGIN IMMEDIATE; COMMIT;` right after setting the pragma.

- **Schema changes in component designs must be reflected in DESIGN.md immediately.** The `memory_rowid` change in core-db-layer.md created a divergence that 3 of 5 reviewers flagged. Keep the canonical schema in one place.

- **Alpha crate versions can be yanked.** Document a git-rev fallback for pre-1.0 dependencies like sqlite-vec.

- **`std::mem::transmute` for FFI function pointers needs explicit safety documentation.** Pin both sides of the ABI (rusqlite + sqlite-vec versions) and document the coupling.

## From Component 1 coding

- **`#![allow(dead_code)]` is needed in both `lib.rs` and `main.rs` for a library-with-binary project.** The binary crate re-imports modules independently, so the allow in lib.rs doesn't suppress warnings in the binary. Both need it when the library has no consumers yet.

- **`conn.unchecked_transaction()` is needed for migrations.** `conn.transaction()` requires `&mut Connection`, but `migrate()` takes `&Connection` (since it's called from `open()` which already has ownership). Use `unchecked_transaction()` for this pattern.

- **`PRAGMA locking_mode = EXCLUSIVE` + `BEGIN IMMEDIATE; COMMIT;` is the correct pattern for forcing lock acquisition.** Setting the pragma alone doesn't acquire the lock — the first I/O does. The explicit transaction forces it immediately so `SQLITE_BUSY` is surfaced at open time, not at the first query.

- **`PRAGMA user_version` is NOT transactional in SQLite.** Setting it inside a transaction takes effect immediately regardless of commit/rollback. Must set it *after* a successful commit, not inside the transaction. Add a post-migration verification query to catch the case where commit fails but user_version was already updated.

- **SQLite EXCLUSIVE locking is per-process, not per-connection.** Two connections from the same process share the lock. Cross-process lock testing requires spawning a child process or using a raw connection with `BEGIN IMMEDIATE` held open.

- **Only test Critical and High code paths.** Medium/Low tests add maintenance burden without protecting against real failures. Rank every test by the severity of the code path it covers and cut the rest.

## From Component 3 (Memory tools)

- **Actor-scoping must be consistent across all operations.** The design initially had `get_memory(memory_id)` without actor_id, while `get_event(actor_id, event_id)` required it. The architecture reviewer caught this immediately. Lesson: when establishing a pattern (actor-scoped access), apply it uniformly from the start.

- **Make invalid states unrepresentable.** The initial `ConsolidateAction` enum was `Update` / `Invalidate` with separate `Option<&str>` params for content and embedding. The reviewer correctly pointed out that `Invalidate` with `new_content = Some(...)` was representable but invalid. Moving the data into the enum variants (`Update { content, embedding }`) eliminated the entire class of bugs at compile time.

- **LIKE queries need wildcard escaping.** `namespace_prefix` used `LIKE :prefix || '%'` which allowed `_` and `%` in user input to act as wildcards, bypassing namespace scoping. Always escape LIKE metacharacters with `ESCAPE '\'`.

- **Transaction ordering matters for ownership verification.** `delete_memory` initially deleted from `memory_vec` first, then from `memories` with actor_id check. If the actor check failed, the embedding was already gone. Reordering to verify ownership first (delete from `memories`) before touching `memory_vec` prevents this.

## From Component 4 (Search)

- **Constants that cross module boundaries must have a single source of truth.** The overfetch constants (`VECTOR_OVERFETCH_FACTOR`, `MAX_K_OVERFETCH`) were defined in `search.rs` and duplicated as local constants in `db.rs::search_vector` with different names. All 5 code reviewers flagged this. Define once as `pub(crate)` and import. Never duplicate constants across modules even if the values are the same today.

- **Use param structs for Db trait methods with 4+ parameters.** The initial design had `search_fts` and `search_vector` with 6 bare parameters each (actor_id, query, namespace, namespace_prefix, strategy, limit). Four reviewers flagged this as inconsistent with the existing `ListMemoriesParams`/`GetEventsParams` pattern and error-prone at call sites. Introducing `SearchFtsParams` and `SearchVectorParams` structs made the trait extensible and consistent. Apply this from the start for any method with optional filter parameters.

- **FTS5 injection prevention is the search module's responsibility, not the Db layer's.** The Db trait's `search_fts` accepts a pre-sanitized query string. The sanitization (strip operators, quote tokens, cap count) lives in `search.rs`. This keeps the Db layer simple but creates a trust boundary — any direct caller of `search_fts` must sanitize first. A `SanitizedFtsQuery` newtype would make this compile-time safe (logged to backlog).

- **sqlite-vec KNN applies post-filters, not pre-filters.** The `vec0` virtual table's `embedding MATCH ? AND k = ?` returns the top-K nearest neighbors globally, *before* any WHERE clauses on joined tables. Post-filters (actor_id, namespace, is_valid) reduce the result set below K. The mitigation is over-fetching with a capped multiplier, but this means multi-actor stores may return fewer results than requested. Document this limitation clearly.

- **Validate floating-point inputs for NaN/infinity.** Embedding vectors are `&[f32]` — they can contain NaN or infinity values that produce garbage results in distance calculations and break sort ordering. The security reviewer flagged this as "do now" priority. Always validate `is_finite()` on float inputs before passing to SQLite or sqlite-vec.

- **Hybrid search score semantics are inherently inconsistent.** FTS returns negated BM25 (unbounded), vector returns `1/(1+distance)` (0–1), and RRF returns rank-based scores (~0–0.033). There's no way to normalize these without losing information. Document the incomparability explicitly in the API and consider adding a `search_mode` field so callers know which scale they're looking at.

- **Wire new modules in `lib.rs` and `main.rs` immediately.** The binary crate (`main.rs`) has its own `mod` declarations separate from `lib.rs`. Forgetting to add `mod search;` to `main.rs` caused a compile error that wasn't caught by `cargo check` on the library crate alone. Always add to both files in the same step.

## From Component 9 (MCP Server)

- **JSON has no binary type — design blob encoding before implementation.** The design initially used `Vec<u8>` for `blob_data`, which schemars generates as an array of integers. Five reviewers flagged this as Critical/High. Base64-encoded strings are the standard for binary data over JSON-RPC. Define the encoding convention during design, not during code review.

- **Use typed enums for fixed-value string fields in MCP param structs.** String-typed fields like `event_type`, `role`, and `action` produce `{"type": "string"}` in JSON Schema with no enum constraint. LLM clients have no way to discover valid values. Rust enums with `#[derive(Deserialize, JsonSchema)]` and `#[serde(rename_all = "snake_case")]` produce proper `{"type": "string", "enum": [...]}` schemas. This eliminates runtime parsing helpers and moves validation left.

- **Never use `unwrap()` on serialization in production code.** `serde_json::to_string(&value).unwrap()` is a latent panic. Use `.map_err()` to flow serialization failures through the normal error path. Similarly, `unwrap_or_default()` silently swallows errors — propagate them instead.

- **`process::exit()` bypasses Drop.** Using `std::process::exit(1)` on startup errors skips `StoreManager::drop`, which means WAL checkpoint doesn't run. Return `Result` from `main` instead — normal Rust drop semantics handle cleanup.

- **Expand MCP tool descriptions for LLM consumption.** One-line descriptions are insufficient. LLMs need 2-4 sentences explaining: purpose, required vs optional parameters, valid enum values, and return shape. The tool description is the primary signal an LLM uses to decide when and how to call a tool.

- **Hand-formatted JSON strings are fragile.** Using `format!()` to construct JSON error responses risks malformed output if the interpolated values contain quotes or backslashes. Use `serde_json::json!()` or a typed struct with `Serialize` for all JSON construction.

## From Component 5 (Knowledge Graph)

- **Actor-scoping must extend to aggregate/stats queries.** The design initially marked `list_edge_labels` and `graph_stats` as "global, not actor-scoped" because they seemed like metadata queries. Both design review and code review flagged this as Critical — in a multi-actor store, even label names and connection counts leak information across actor boundaries. Apply actor scoping to every query that touches user data, including aggregates.

- **Static SQL variants beat dynamic SQL for complex queries.** The recursive CTE for graph traversal has 3 direction variants. The initial design said "build SQL dynamically based on direction." The maintainability reviewer flagged this as High risk — string concatenation for recursive CTEs is error-prone and hard to debug. Pre-defining 3 static SQL constants (one per direction) and selecting via `match` is more code but far more reliable and testable.

- **Use serde enums for fixed-value MCP parameters consistently.** The `Direction` enum initially used a raw string with a `parse_direction` helper, while `EventType` and `Role` in the same codebase used typed serde enums. The interoperability reviewer caught the inconsistency. Lesson: when a pattern exists (typed serde enums for MCP params), follow it everywhere. Don't introduce a second pattern for the same problem.

---

## From LLM Discoverability Tier 2

- **CI grep catches domain-layer error message strings too.** The validation helpers in `graph.rs` and `memories.rs` pass field names as string literals (`validate_non_empty(memory_id, "memory_id")`). After renaming the MCP wire field `memory_id` → `memory_record_id`, those error message strings also needed updating to match — otherwise the CI grep fails. The error message is the first hint a caller sees when a field is invalid, so it must match the field name they provided.

- **Shell double-quote expansion corrupts Python regex patterns with `\\b`.** When a Python script is passed via `python3 -c "..."` (double-quoted shell string), `\\b` becomes `\b` (Python backspace escape) in the Python source, not a regex word boundary. Use a heredoc (`python3 << 'PYEOF'`) or a file to avoid shell escape interference when embedding regex patterns.

- **Hard renames across 6 layers require a single pass with a CI gate.** The v0.2 rename touched: Rust method names, MCP `name = "..."` strings, param struct names, param struct field names, JSON params in integration tests, JSON tool names in e2e tests, and error message strings in domain modules. Doing it in a single comprehensive pass (one `Write` for tools.rs, one `Write` for integration.rs, targeted edits elsewhere) then verifying with a single CI grep command is more reliable than incremental edits.

---

## From LLM Discoverability Tier 2

- **CI grep catches domain-layer error message strings too.** The validation helpers in `graph.rs` and `memories.rs` pass field names as string literals (`validate_non_empty(memory_id, "memory_id")`). After renaming the MCP wire field `memory_id` → `memory_record_id`, those error message strings also needed updating to match — otherwise the CI grep fails. The error message is the first hint a caller sees when a field is invalid, so it must match the field name they provided.

- **Shell double-quote expansion corrupts Python regex patterns with `\\b`.** When a Python script is passed via `python3 -c "..."` (double-quoted shell string), `\\b` becomes `\b` (Python backspace escape) in the Python source, not a regex word boundary. Use a heredoc (`python3 << 'PYEOF'`) or a file to avoid shell escape interference when embedding regex patterns.

- **Hard renames across 6 layers require a single pass with a CI gate.** The v0.2 rename touched: Rust method names, MCP `name = "..."` strings, param struct names, param struct field names, JSON params in integration tests, JSON tool names in e2e tests, and error message strings in domain modules. Doing it in a single comprehensive pass (one `Write` for tools.rs, one `Write` for integration.rs, targeted edits elsewhere) then verifying with a single CI grep command is more reliable than incremental edits.

- **`cargo fmt` after large edits, not before.** After writing 1400-line generated tool file via sub-agent, `cargo fmt --check` blocked CI because `#[schemars(description = "...long string...")]` attributes needed wrapping. Always run `cargo fmt` as the last step after a large code generation pass, before code review.

- **Renamed MCP fields with silent defaults create migration hazard.** `query` → `search_query` and `limit` → `top_k` on `memory.retrieve_memory_records` are unknown-field silently-dropped by serde — callers using old field names get empty results or default limits with no error. Document in CHANGELOG with a scoped grep; consider adding a `#[serde(alias = "...")]` for one release cycle.

---

## Component 12: Integration & E2E Tests

- **rmcp `#[tool]` macro generates private methods by default.** The first implementation bypassed the tool layer entirely, calling domain functions directly. Code review (5 personas) caught this as Critical — the tests were duplicating unit test coverage instead of testing the integration boundary. Fix: add `pub` to tool methods and param structs, which rmcp supports.
- **`#[serde(flatten)]` changes JSON structure.** `SearchResult` flattens `Memory` fields to the top level. Tests that assumed `result["memory"]["content"]` failed — the correct path is `result["content"]`. This is exactly the kind of serde bug that integration tests through the tool layer catch.
- **`Option<BufWriter<ChildStdin>>` pattern for clean shutdown.** Can't move out of a struct that implements `Drop`. Using `Option` and `.take()` is the standard pattern for E2E test process management.
- **Review caught the `pub store()` accessor leak.** Adding a public accessor to expose internals for test convenience is a code smell. The right fix was making the actual tool methods callable instead.

---

## From LLM Discoverability Tier 1

- **`#[tool_router(server_handler)]` generates a full `impl ServerHandler` block — you cannot add a second one.** To override `get_info()`, change the flag to `#[tool_router]` (no `server_handler`) and write a separate `#[tool_handler] impl ServerHandler for MemoryServer { fn get_info() {...} }` block. The `#[tool_handler]` macro skips generating `get_info()` when you provide your own, per the rmcp-macros documentation.

- **The `#[tool]` macro supports `annotations(...)` directly.** No `list_tools()` override needed. Use `#[tool(name = "...", description = "...", annotations(title = "...", read_only_hint = true))]`. This is documented in `rmcp-macros-1.5.0/src/lib.rs` but easy to miss.

- **Test the wire path, not just the constant.** Adding a vocabulary test for the `SERVER_INSTRUCTIONS` constant is necessary but not sufficient — a future refactor dropping `.with_instructions(SERVER_INSTRUCTIONS)` would silently break discoverability. Always add a wire test that calls `get_info()` on a real server instance and asserts on the returned struct.

- **Doc comments (`///`) are NOT emitted in JSON Schema.** Only `#[schemars(description = "...")]` attributes appear in the `tools/list` response. Several param struct fields had doc comments describing valid values — those are invisible to the LLM. Audit every field: if the description matters for correct tool usage, it must be a schemars attribute.

---

## Component 10: CI/CD

- **macOS x86_64 cross-compile is fragile.** `macos-latest` is Apple Silicon. Cross-compiling C code (rusqlite bundled SQLite) to x86_64 from ARM requires explicit toolchain configuration. Dropped the target entirely — Intel Mac users can build from source or use Rosetta.
- **SHA-pin all Actions except `dtolnay/rust-toolchain`.** Mutable tags are the primary supply chain attack vector for GitHub Actions. `dtolnay/rust-toolchain` uses branch names as its intended interface, which is an accepted exception.
- **Use `gh` CLI instead of third-party release Actions.** `softprops/action-gh-release` is community-maintained with `contents: write` access. The `gh` CLI is pre-installed on all runners and eliminates a supply-chain dependency.
- **Draft-then-publish pattern for release atomicity.** Create as draft, upload all artifacts, verify count, then publish. Add idempotent cleanup (`gh release delete` before create) so the workflow is re-runnable without manual intervention.
- **Per-job permissions are more secure than workflow-level.** Build jobs only need `contents: read`; only the release job needs `contents: write`. This limits blast radius if a build step is compromised.

---

## Component 11: Installers

- **Tilde `~` doesn't expand in MCP config.** MCP clients use `execve`/`spawn`, not shell — `~/.local/bin/binary` fails with "file not found". Always print absolute paths in config output.
- **`main()` wrapper prevents truncated pipe execution.** When piping `curl | bash`, bash executes line-by-line. Wrapping in `main()` called at the end ensures the entire script is downloaded before any logic runs.
- **wget needs explicit TLS enforcement.** Unlike curl's `--proto '=https' --tlsv1.2`, wget has no HTTPS-only flag in older versions. `--secure-protocol=TLSv1_2` is the closest equivalent.
- **Restrict tar extraction to expected filenames.** `tar xzf archive.tar.gz binary-name` only extracts the named file, preventing path traversal from malicious archives.
- **Atomic install = temp-then-rename on target filesystem.** `cp` to `.tmp` in the install dir, then `mv` (atomic rename on same filesystem). Never `mv` across filesystems — it falls back to copy+delete which can leave truncated files.

## Issue #13 — Graph Engineering workflow

- **Scope plans and evidence by ticket and run.** The DAG generator selects every approved design, including completed tickets, and each generated plan starts at wave 1. Historical wave reviews can therefore collide with a new run. The issue #13 run used an isolated state directory with links to the active spec, design, source, tests, and review. A first-class run manifest and a design selector would make this reproducible.
- **Bind approval and test evidence to the reviewed change.** A scratch fixture with a `NEEDS_CHANGES` verdict and the word `APPROVED` in its review history was counted as approved by the provenance builder. Parse structured role verdicts, require the roles declared by the plan, and tie each criterion to named tests and the source revision.
- **Align role instructions and scaffolds.** Reviewers return findings while the orchestrator persists them. Shared templates should specify that ownership, resolve links to one review protocol, validate the role-specific verdicts, and generate the required frontmatter.

## Issue #12 — Documentation evidence

- The legacy provenance builder excluded the handoff guide and README. The named run declared both documentation deliverables, repeated verification and review, and completed with all six criteria traced. [Graph Engineering Agents issue #6](https://github.com/chriswessells/graph-engineering-agents/issues/6)

## Issue #9 — Named run reporting

- Named resume returned DAG status `approved` for active and completed runs. The initiation handoff also omitted the enforced cross-run prerequisite. The authoritative wave status and provenance verified completion. [Graph Engineering Agents issue #9](https://github.com/chriswessells/graph-engineering-agents/issues/9)

## Issue #14 — Criterion evidence

- A run can require both deterministic tests and a reviewed live observation report. Named provenance attaches wave-wide evidence to every criterion, so a disposable copy still validated after the live report and its reference were removed. Independently check those criterion-specific artifacts. [Graph Engineering Agents issue #12](https://github.com/chriswessells/graph-engineering-agents/issues/12)

## Issue #16 — Current evidence for historical prerequisites

- Content-bound quality, review, and criterion evidence worked on the new run. A changed skill file invalidated the shared evidence in a disposable copy. A missing criterion binding invalidated only AC-6. The prerequisite handoff showed the historical `issue-14:1` pin but omitted that newer validation could not verify its older reports. [Graph Engineering Agents issue #14](https://github.com/chriswessells/graph-engineering-agents/issues/14)

## Issue #18 — Phase approvals and review evidence

- Compare spec and design content with the reviewers' recorded digests before promoting approval status. The named DAG validator accepted an unreviewed change to an already approved design in a disposable run. [Graph Engineering Agents issue #21](https://github.com/chriswessells/graph-engineering-agents/issues/21)
- Stage named reports at checkout-relative paths outside `.state/`. Keep prose acceptance evidence with its own reviewed file hashes while recording the required PE or architect approval through the provenance tool. [Graph Engineering Agents issue #22](https://github.com/chriswessells/graph-engineering-agents/issues/22)
