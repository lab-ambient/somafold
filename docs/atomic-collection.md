# Atomic collection checkpoint and durable enqueue

`SyncOutbox.enqueue_collected` commits a collected page, its idempotency receipt and the collection checkpoint in **one SQLite transaction**. A stable page key makes retries return the existing batch, even after delivery removed the raw queued payload. Divergent retries and a stale previous checkpoint are rejected. Concurrent collectors cannot both advance the same checkpoint.

```python
# Use the queue's collection checkpoint as the authoritative collector state.
previous = queue.collection_cursor()  # None on the first page
# Read the source after `previous`; produce canonical changes and a stable page key.
queue.enqueue_collected(changes, key=page_key, previous_cursor=previous)
# On restart, read collection_cursor() again. Retry a lost response with the SAME
# page key, previous cursor and changes; do not allocate a new identity for it.
```

CLI: add `--collection-key PAGE_KEY --previous-cursor 'null'` to `somafold sync-enqueue ...` for the first page. Later previous cursors are JSON strings (for example `'"cursor-1"'`). `sync-status` reports the collection cursor separately from delivery state. Delivery uses the existing `sync-worker`, ordered batches and pinned retry requests.

The collection cursor means durably queued, not delivered. It must advance on each page. Each outbox now rejects switching between manual and atomic enqueue, including after restart or acknowledgment. Existing queues retain their recorded mode. Before switching, drain outstanding deliveries and reconcile the server cursor with the source checkpoint. Use one queue per source and this API consistently; do not mix independently committed collection checkpoints with atomic collection mode. Keys must be stable and unique within the source (1–200 characters). Receipts retain hashes and identifiers after acknowledgment, not original observation payloads. SQLite and the existing process lock remain POSIX-host components; this is not a mobile background service or a transaction with a separate source database. A changing source still needs stable paging/snapshot semantics.

## Real public data, actual process exits

Ten checksummed Sleep-EDF recordings, 27,597 annotated epochs in 30 pages. All arms use identical canonical data. Four injected commit-boundary failures per recording compare separate collection/checkpoint writes, this atomic API, and an independently implemented SQLite atomic outbox with equivalent input validation.

| Arm | Correct one-copy queued payload after restart |
|---|---:|
| Separate checkpoint and queue | 20/40 |
| Atomic collection API | 40/40 |
| Equivalent SQLite transaction | 40/40 |

The two separate-write crash windows respectively repeat or omit a queued page. These are **queue payload counts**, not duplicate persisted health records: the server already has record-level idempotency. The other two failure positions recover in every arm. Child processes terminate using `os._exit` before/after commit; this is not merely a mocked exception. The study does not emulate power loss or faulty storage hardware.

[Protocol, runner and every outcome](../research/atomic-collection/). This is an established transaction pattern packaged into the source adapter, not a novel storage algorithm or an advantage over a correct SQLite outbox. No speed, clinical benefit, physical-device scheduling or external integration-time advantage is claimed. Prior delivery and import studies remain separate evidence.
