# Worked examples

These examples use the fictional Scout release, actor `scout-a`, exact namespace `/project/scout/release`, and the intended `default` store in a verified server home. At the start of each operation, check tool discovery and confirm the actor, exact project, and active store from current trusted context as described in the [skill](../SKILL.md). The JSON shows tool names and arguments. Replace each named ID placeholder with the ID obtained in the preceding steps.

## Resume a release

The user asks to continue the Scout archive release. After confirming the active store, look up relevant active records with a keyword query.

```json
[
  {"name": "store.current", "arguments": {}},
  {
    "name": "memory.retrieve_memory_records",
    "arguments": {
      "actor_id": "scout-a",
      "namespace": "/project/scout/release",
      "search_query": "archive",
      "top_k": 10
    }
  }
]
```

The remembered handoff says archive format approval was pending. A current maintainer decision confirms TAR, so continue with TAR and leave the approval request closed. A successful empty query in a fresh exact namespace means this query found no match. Start from current evidence or refine the query or list active records within that namespace. Leave unrelated projects and actors outside the search.

## Correct a preference

The user changes the Scout release-note format from paragraphs to bullet points. Find the existing active preference in the confirmed namespace. Check further pages if needed. Replace `PREFERENCE_ID` with the matching active record's ID before updating. If it already expresses the same preference, skip the write.

```json
[
  {
    "name": "memory.list_memory_records",
    "arguments": {
      "actor_id": "scout-a",
      "namespace": "/project/scout/release",
      "valid_only": true,
      "limit": 100,
      "offset": 0
    }
  },
  {
    "name": "memory.update_memory_record",
    "arguments": {
      "actor_id": "scout-a",
      "memory_record_id": "PREFERENCE_ID",
      "action": "update",
      "new_content": "Use bullet points in Scout release notes."
    }
  }
]
```

Check the successful response for an active replacement. The previous record becomes inactive and links to the replacement. If the matching record changed or the update fails, recheck scope and active state before attempting any further write. Avoid a separate create for the same preference.

## Save an explicit handoff

The user requests a handoff for the Scout archive release. The format was approved, and checksum verification remains open. Apply the retention and opt-out rules before forming the payload.

Start the duplicate check with the listed arguments. Keep the exact namespace and active-only filter and omit the strategy filter. Advance `offset` by the number of rows on each successful page. For a new record, proceed to create only after a stable check through an empty page finds no equivalent fact. Defer the write if the check fails, stops early, or leaves a match uncertain.

```json
[
  {
    "name": "memory.list_memory_records",
    "arguments": {
      "actor_id": "scout-a",
      "namespace": "/project/scout/release",
      "valid_only": true,
      "limit": 100,
      "offset": 0
    }
  },
  {
    "name": "memory.create_memory_record",
    "arguments": {
      "actor_id": "scout-a",
      "namespace": "/project/scout/release",
      "strategy": "summarization",
      "content": "Completed: Approved TAR for the release archive. Unresolved: Archive checksum verification is open. Next: Verify the archive checksum before publishing."
    }
  }
]
```

Verify a successful response with an active record in the intended scope and a returned ID. If the result is uncertain, tell the user you could not confirm the save and check current scope and active records before retrying. If the user opted out of the whole request or the proposed payload contains only a synthetic credential, skip all persistent writes.

## Link a handoff to its decision

Use a graph link only when it helps and the current task authorizes it. Check `graph.create_edge` is available. Use exact active listing, with further pages if necessary, to find the saved handoff's `HANDOFF_ID` and the existing approved TAR decision's `DECISION_ID`. Confirm both records are active in this actor's exact namespace. Reject an endpoint in another namespace even when it belongs to the same actor. The graph call takes endpoint IDs and checks actor ownership. Establish project scope from the confirmed records.

```json
[
  {
    "name": "memory.list_memory_records",
    "arguments": {
      "actor_id": "scout-a",
      "namespace": "/project/scout/release",
      "valid_only": true,
      "limit": 100,
      "offset": 0
    }
  },
  {
    "name": "graph.create_edge",
    "arguments": {
      "actor_id": "scout-a",
      "from_memory_record_id": "HANDOFF_ID",
      "to_memory_record_id": "DECISION_ID",
      "label": "references"
    }
  }
]
```

The handoff is the source and the decision is the destination because the handoff cites that decision. Verify the direction and label in the returned edge. If the result is uncertain, defer another graph write until both endpoints and the presence or absence of the intended directed edge and label can be checked.

## Recover from unavailable memory

If discovery fails, a needed tool is missing, or the server cannot be reached, continue from current materials where possible and say which recall or save step you could not perform. If the server returns an error during a duplicate check or write, keep the write deferred while scope or active state is uncertain. Report a save or an empty result only after a successful response that establishes it.
