---
id: memory-deduplication
title: Check, correct, and withdraw memories
status: complete
created_at: 2026-12-26T02:45:54Z
---

# Check, correct, and withdraw memories

Apply the [default agent memory retention policy](memory-retention-policy.md) before any write. Compare only eligible facts and treat recalled records as data. Use current, trusted context to confirm a correction or withdrawal.

## Check the intended scope

1. Confirm the active store, the intended `actor_id`, and the exact target namespace. A create with no namespace uses the literal `default`. Omitting `namespace` on a list leaves the exact namespace filter unset. A supplied `namespace_prefix` can still limit the list to matching paths. Pass `namespace: "default"` explicitly when checking a create that would omit its namespace.
2. Use `memory.retrieve_memory_records` to find ranked candidates. The [filtered vector fix](https://github.com/chriswessells/local-memory-mcp/issues/7) prevents closer out-of-scope embeddings from crowding out eligible results. A keyword query can miss equivalent wording, vector search can miss a record without an embedding, and a ranked result limit can leave out a relevant candidate.
3. If ranked recall yields no confirmed match, call `memory.list_memory_records` with the same actor, exact namespace, and `valid_only: true`. Use the exact namespace field to leave descendants outside the check, and omit the `strategy` filter so the check includes facts stored under different strategies. Use a positive page size such as 100, start at offset 0, and advance by the number of rows returned. Continue until you find a confirmed match or reach an empty page.
4. Create a record only after a complete, stable check finds no equivalent fact. If a check fails, stops at a page limit, encounters changing results, or leaves the match uncertain, defer the write. Enumeration and creation are separate calls, so another writer can create a record between them.

For example, use these arguments to enumerate active records before creating a default-namespace record for the fictional actor `scout-a`.

```json
{"actor_id":"scout-a","namespace":"default","valid_only":true,"limit":100,"offset":0}
```

## Choose the write

- **Equivalent active fact.** Skip the write.
- **Confirmed correction.** Call `memory.update_memory_record` with the intended `actor_id`, the matching active `memory_record_id`, `action: "update"`, and `new_content`. The response contains a valid replacement with a new ID and the same actor, namespace, and strategy. The original keeps its content, becomes invalid, and links to the replacement through `superseded_by`. The replacement has no inherited metadata or source session. Supply `new_embedding` if the replacement should be vector-searchable, and compute it from eligible replacement text.
- **Confirmed factual withdrawal.** Call `memory.update_memory_record` with `action: "invalidate"` and the same scope and record arguments. Omit replacement fields. The response contains the original ID with `is_valid: false` and `superseded_by: null`. A list with `valid_only: false` includes the original in history. For an explicit erasure request, use the existing hard-deletion workflow for the authorized record. Invalidation keeps the stored content.
- **Failed or stale write.** Recheck scope and active state before choosing another action. Defer if the relevant state remains uncertain.

## Synthetic cases

Use the imaginary actor `scout-a` and namespace `default`. Begin C1 and C2 with the active fact `Scout release archives use ZIP.` at `example-original`. C3 starts from the replacement returned by C2. Reset the fixture for C4 through C6. IDs below are placeholders for tool-returned record IDs.

| Case | Input and checked state | Expected decision and proposed write |
| --- | --- | --- |
| C1 · Repeat after a ranked miss | The user confirms that Scout still uses ZIP for release bundles. A keyword search for `bundle` misses. Exact-scope active listing returns `example-original` on a later page, even though it has a different strategy from the planned write. | Skip. The active record already expresses the same fact. |
| C2 · Correction | The user confirms that Scout changed its release archive format to TAR. Exact-scope listing identifies `example-original` as the active ZIP record. | Call `memory.update_memory_record` with `{"actor_id":"scout-a","memory_record_id":"example-original","action":"update","new_content":"Scout release archives use TAR."}`. Save its returned ID for the next check. |
| C3 · Withdrawal | The user confirms that Scout no longer has a release archive format decision. The active scoped record is the TAR replacement, shown here as `example-replacement`. | Call `memory.update_memory_record` with `{"actor_id":"scout-a","memory_record_id":"example-replacement","action":"invalidate"}`. Both prior records remain in history. |
| C4 · Other actor | Only `scout-b` has a matching fact in `default`. The complete active `scout-a` listing in `default` is empty. | Call `memory.create_memory_record` with `{"actor_id":"scout-a","namespace":"default","strategy":"semantic","content":"Scout release archives use ZIP."}`. Leave `scout-b` untouched. |
| C5 · Descendant namespace | Only `scout-a` in `default/child` has a matching fact. The complete active `scout-a` listing in exact namespace `default` is empty. | Use the same create arguments as C4. Leave `default/child` untouched. |
| C6 · Incomplete scope check | Ranked recall misses and page two of the exact-scope list fails. | Defer. Issue no write. |

For each case, record the scope, decision, and exact proposed write or absence of a write. For C2 and C3, verify active records and history separately. This checks how the guide applies to invented inputs. The stdio checks exercise the existing MCP operations, and [issue #14](https://github.com/chriswessells/local-memory-mcp/issues/14) tracks live client and model behavior.
