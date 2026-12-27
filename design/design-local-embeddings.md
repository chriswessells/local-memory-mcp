---
id: design-local-embeddings
spec: feature-request
status: draft
---

# Local embeddings for memory records

## Scope

Let the MCP server accept plain text and compute searchable embeddings on CPU. Persist the complete original text and cover long records with multiple searchable passages. This draft maps acceptance criteria from the feature request and proposes an opt-in extension to [ADR-005](../agents/ADR.md#adr-005-embeddings-provided-by-caller). It covers long-term memory records. Embedding event logs, distributing model weights with the binary, and moving existing caller vectors into the new index are outside this release.

## Architecture

A text-only create or replacement saves the full record, updates FTS5, and enqueues an embedding job in one SQLite transaction. The MCP call returns after commit. A local worker processes the job in small batches. Semantic recall embeds the query with the same model, finds the closest eligible passages, and returns each matching full record once.

```mermaid
flowchart LR
    A["Save memory text"] --> B["Commit full text, FTS5 and embedding job"]
    B --> C["Keyword search available"]
    B --> D["Split text into overlapping passages"]
    D --> E["Embed every passage on CPU"]
    E --> F["Publish all vectors for the record"]
    G["Search by meaning"] --> H["Embed query on CPU"]
    H --> F
    F --> I["Rank records by their closest passage"]
    I --> J["Return complete memory records"]
```

### Preserve the original and cover the full input

The existing `memories.content` column stays authoritative. Save and return the original UTF-8 bytes, preserving whitespace and punctuation. Offsets are half-open byte ranges into that exact column. Passages do not have their own memory IDs or copies of the text.

1. Use quantized `all-MiniLM-L6-v2` and its matching tokenizer. Set a hard 256-token sequence limit including special tokens and target up to 224 content tokens per passage. Start with up to 32 tokens of overlap. If the remaining text fits, include it in the last passage.
2. Choose paragraph, sentence, then word boundaries near the target, in that order. Prefer a natural boundary only if it uses at least three quarters of the window. Fall back to UTF-8 scalar boundaries for very long lines, code, URLs, and scripts without spaces. Determine boundaries using offsets from the actual tokenizer where available. Whitespace and other bytes dropped by tokenizer normalization still belong to a source span.
3. Use a bounded source window of at most 4 KiB per passage, with endpoints at UTF-8 boundaries. Validate the exact slice with the model tokenizer and the same special-token settings used at inference. Disable tokenizer truncation. Shrink an oversize slice at safe boundaries and check again until it fits. Split oversized runs that collapse into an unknown token when smaller slices can be encoded. Compute overlap from a trailing token boundary when possible and shrink it if needed to guarantee forward progress. A pathological span that cannot be encoded within the limit fails the job explicitly.
4. Validate that spans start at byte zero, end at the original length, have no gaps, and make forward progress. Validate the count and finite 384-component output for every batch. Token and byte budgets apply to each input passed to the model. They do not cap how much of an accepted record is indexed. The existing 1 MiB record limit applies. If a record cannot be fully indexed, keep its original text and expose the failure.

For example, if a memory ends with a deployment exception after several pages of setup instructions, the last passage contains that exception. A question about the exception can match that passage and return the whole memory. Embeddings are similarity signals. Exact wording remains available in the original and searchable through the existing FTS5 behavior.

## Component Breakdown

### Model runtime and configuration

Use Rust `fastembed` with the quantized MiniLM ONNX build and CPU execution. Enable through an opt-in Cargo feature and an explicit startup model directory, proposed as `LOCAL_MEMORY_EMBEDDING_MODEL_DIR`. Load the pinned model and tokenizer assets from disk using the local model constructor. Pin their revision and checksums in a release manifest. Run with network access disabled in the offline acceptance test. A missing or incompatible model prevents semantic jobs from running and yields an explicit semantic error, while saves and FTS5 remain available.

Persist a pipeline ID that identifies the exact model, tokenizer, inference settings, normalization, and chunking version. The first release searches only the currently configured pipeline. A mismatched pipeline is reported as stale and needs an explicit rebuild. Keep the model loaded once per process. Validate the implementation on supported macOS, Linux, and Windows targets before distributing an embedding-enabled build. Record model load time, peak memory, and indexing and query latency on representative CPUs.

### MCP contract

| Tool or input | Proposed behavior |
| --- | --- |
| `memory.create_memory_record` and replacement via `memory.update_memory_record` | When configured, text-only requests store the record and enqueue indexing. Explicit `embedding` or `new_embedding` takes the existing caller-vector path. Response shapes stay compatible. |
| `memory.retrieve_memory_records` with new `semantic_query` | Embed query text on CPU and search the server-managed passage index. Use optional `search_query` for hybrid search. Reject `semantic_query` combined with a caller `embedding` as `invalid_input`. Existing search argument combinations keep their current behavior. |
| New `memory.get_embedding_status` | Scope by `actor_id` and `memory_record_id`. Return `not_indexed`, `pending`, `ready`, `failed`, or `stale`, plus the pipeline ID where present and a stable failure code when failed. Report model availability separately from stored index state. An inactive or inaccessible memory returns `not_found`. |
| New `memory.reindex_memory_record` | Scope by actor and record. Queue an existing valid record for the configured pipeline, including older records and failed or stale jobs. Return the existing state for a pending or ready job using that pipeline. Retrying a failed job or replacing a stale job resets staging in one transaction. The caller vector remains independently searchable through existing tools. |

Semantic queries use the same verified chunker, with the current 4 KiB search input limit and an additional eight-passage cap to bound query cost. Return `invalid_input` with the exceeded limit before search. Reject blank or wholly unencodable queries. If local inference is unavailable or the query lane is full, the semantic request returns a stable error, proposed as `embedding_unavailable` or `embedding_busy`. A caller may explicitly retry with keyword search. An empty semantic result means no eligible indexed record matched the search scope. Pending or failed records may still be found with keywords. Update tool descriptions and initialization guidance to explain these states.

### SQLite and job lifecycle

Apply an additive migration through the common database open path and advance `PRAGMA user_version` from 1 to 2 in the same transaction. Both build configurations can open schema 2. The model and worker stay opt-in. Earlier binaries reject schema 2 under the existing version check. Document the upgrade boundary and backup procedure before release.

```sql
CREATE TABLE memory_embedding_jobs (
    memory_id TEXT PRIMARY KEY NOT NULL REFERENCES memories(id) ON DELETE CASCADE,
    job_id TEXT UNIQUE NOT NULL,
    pipeline_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending', 'ready', 'failed')),
    next_ordinal INTEGER NOT NULL DEFAULT 0 CHECK (next_ordinal >= 0),
    chunk_count INTEGER CHECK (chunk_count > 0),
    attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
    retry_after_ms INTEGER NOT NULL DEFAULT 0,
    failure_code TEXT
);

CREATE INDEX memory_embedding_jobs_pending
    ON memory_embedding_jobs(pipeline_id, status, retry_after_ms, memory_id);

CREATE TABLE memory_embedding_chunks (
    chunk_id INTEGER PRIMARY KEY,
    job_id TEXT NOT NULL REFERENCES memory_embedding_jobs(job_id) ON DELETE CASCADE,
    ordinal INTEGER NOT NULL CHECK (ordinal >= 0),
    start_byte INTEGER NOT NULL CHECK (start_byte >= 0),
    end_byte INTEGER NOT NULL CHECK (end_byte > start_byte),
    UNIQUE(job_id, ordinal)
);

CREATE VIRTUAL TABLE memory_chunk_vec USING vec0(embedding float[384]);

CREATE TRIGGER memory_embedding_chunk_delete
AFTER DELETE ON memory_embedding_chunks BEGIN
    DELETE FROM memory_chunk_vec WHERE rowid = OLD.chunk_id;
END;
```

Keep the existing `memory_vec` table. Caller vectors lack model provenance, and equal vector dimensions do not make different embedding spaces comparable. Existing records remain eligible for FTS or caller-vector search. Reindexing reads the original text and produces fresh passages in the managed index.

1. Create or replace through the existing memory transaction. A replacement atomically removes the superseded record's job and managed chunks and enqueues the new record when eligible. Invalidation removes the job and managed chunks while preserving the existing record history. Hard deletion removes all managed data through the same actor-scoped transaction used to delete the record. Verify SQLite cascade, vec0 trigger and rollback behavior with the pinned extension.
2. A single worker snapshots a pending job and its source text through the active store, then tokenizes and runs inference outside the StoreManager mutex. Bound each inference batch to 16 passages. Use one bounded, query-priority inference lane so a long save does not queue every batch ahead of an interactive query. Worker jobs live in SQLite and consume no unbounded in-memory queue. Retry per batch with bounded backoff, then expose a stable failed state. Missing assets pause new work without exhausting retries. Keep the worker restartable and report failures without logging memory text.
3. Before each write, recheck the active store's generation, record ID, actor, validity, job ID, pipeline, pending status, and expected ordinal. Increment the generation only on an actual active-store change. On switch, discard in-flight results and leave the source job resumable. On replacement, invalidation, deletion, or explicit rebuild, discard stale work. Shutdown finishes or abandons the current bounded batch before closing the active store. A batch commits chunk rows, vec0 rows, and the next ordinal atomically. Resume from that ordinal on restart using the same deterministic chunk plan. Only publish by flipping to `ready` in the final batch transaction after coverage and row-count checks.
4. For an explicit permanent failure, remove staged chunks and set `failed` atomically. The text and FTS entry survive. If the database itself cannot accept writes, retain the last committed state and let the worker resume after recovery. A job using a different pipeline stays out of search until rebuilt.

Extend the `Db` trait with actor-scoped job status and enqueue operations, internal pending-job snapshot and batch commit/fail operations, and a semantic passage search operation. Keep SQL and transactions within the connection implementation. Check the active generation under the StoreManager mutex before calling the database. The database then checks the actor, validity, and job state within the write transaction. Avoid retaining a second open store connection during inference.

### Retrieval and ranking

Search only valid memories with ready jobs from the configured pipeline. Apply the actor, exact namespace or namespace prefix, and strategy filters before scoring. For each query passage, use exact L2 distance on eligible chunk vectors and group by memory, taking its minimum distance. Apply the limit after grouping. Merge query-passage results by taking the best distance per memory, with stable memory ID as the tie breaker in both passes. Fetch full records after ranking to avoid materializing the same text for each passage. For hybrid search, feed the deduplicated semantic ranking and existing FTS ranking into existing reciprocal rank fusion. Preserve the current score conversion for vector-only mode.

Start with exact filtered ranking to establish correctness. Benchmark large stores and records with many chunks before adding a candidate cap. Any later capped path must account for distinct eligible memories and retain exact fallback. Capture the store generation before query inference and check it while reading results. Return a retryable store-change error on mismatch.

## Mapping to Acceptance Criteria

| Criterion | Acceptance check |
| --- | --- |
| AC-1 | With local embeddings configured, create via stdio using only text, restart, and verify the worker reaches ready and semantic recall returns the record using query text alone. Run offline with pinned local assets. |
| AC-2 | Verify byte-for-byte round trips and complete UTF-8 span coverage for long multibyte text, code, long unbroken lines, and a record at the 1 MiB limit. Check actual tokenizer lengths with truncation disabled. |
| AC-3 | Verify a real-model query about a fact near the end of a long record ranks that record above distractors. Use a deterministic test embedder to exercise a boundary-spanning match, cutoff behavior, and many chunks matching the same memory. |
| AC-4 | Prove pending and failed jobs never contribute partial vector results. Test restart between batches, rollback during final publication, model unavailability and recovery, and resuming an inactive store after switching back. Confirm FTS and full text throughout. |
| AC-5 | Verify actor, namespace, prefix, strategy and validity filters. Test replacement, invalidation, hard deletion, and store switching during worker and query inference. Check job and vec0 cleanup at the DB level. |
| AC-6 | Upgrade a populated pre-feature store. Confirm existing caller-vector and FTS requests keep their results and shapes. Verify explicit reindex, status and retry behavior, and isolation across pipeline IDs. |

## Implementation plan and dependencies

```mermaid
flowchart TD
    A["Runtime and chunker"] --> C["Worker and MCP integration"]
    B["Schema, job transactions and ranking"] --> C
    C --> D["Offline and cross-platform verification"]
```

| Work package | Ownership and handoff |
| --- | --- |
| Runtime and chunker | Own `src/embeddings.rs` and optional dependencies in `Cargo.toml`. Expose a testable interface that accepts prepared source slices and returns finite 384-component vectors. Include tokenizer budget and coverage tests. |
| Storage and ranking | Own `src/db.rs`, DB integration tests and migration fixtures. Implement job-guarded commits, actor-scoped operations, cleanup and exact ranking by record. Provide the job and result types for integration. |
| Worker and MCP | Own `src/main.rs`, `src/tools.rs`, `src/store.rs`, and the memory and search glue. Wire the model lane, generation guards and existing tools. Add protocol tests for plain-text save, search, status, retry, and compatibility. |
| Verification | Run `cargo fmt --check`, `cargo clippy --locked --all-targets -- -D warnings`, and `cargo test --locked` with default and embedding-enabled configurations. Run the real-model smoke test offline and record CPU, runtime versions, model digest, and measured costs. |

## References

- [MiniLM model card and input limit](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)
- [Rust FastEmbed model options and local model loading](https://docs.rs/crate/fastembed/latest)
- [Existing vector and full-text search](search.md)
