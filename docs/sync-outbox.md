# Durable source delivery

The POSIX Python client now provides a persistent SQLite outbox for the existing generic sync API. It handles ordered batches, restart/retry and acknowledgment; it does not collect HealthKit/Health Connect data or arrange mobile background execution. A host collector must supply canonical changes and its next source cursor. Use one writer/queue per source.

```sh
somafold sync-enqueue changes.json --outbox private/sync.db --source-id SOURCE --url https://your-service.example
# Supply a source-scoped connector credential through SOMAFOLD_CONNECTOR_TOKEN.
somafold sync-worker --outbox private/sync.db --source-id SOURCE --url https://your-service.example
somafold sync-status --outbox private/sync.db --source-id SOURCE --url https://your-service.example
```

`changes.json` contains `next_cursor`, optional `upserts` (each has `observation` and optional `expected_revision`) and `deletions` (external IDs). Use the [sync API](../src/somafold/api.py) schema. A batch accepts at most 1,000 upserts and 1,000 deletions, and 1.9 MB JSON. Enqueue only once per collected batch; repeatedly enqueueing the same file creates new batch IDs. A caller that crashes around enqueue must reconcile its collection checkpoint with the queue before collecting again. The legacy `enqueue` API is not an atomic transaction with an external collector's database. For new collectors, use [atomic collection mode](atomic-collection.md) with the queue checkpoint as authoritative state.

The queue binds permanently to one server/source, initializes the first cursor from that source's status, and persists the exact request and batch ID before POST. Subsequent batches follow locally acknowledged cursors. Network failures, 408, 429 and 5xx retry with exponential delay capped at five minutes. A process lock prevents two delivery workers from sending concurrently. Use `--once` for a single attempt; its JSON status distinguishes waiting/retry from acknowledgment. The continuous worker is foreground software: the host service manager must launch it after a reboot.

Other HTTP failures block the head and later batches. Inspect server/source state and repair the cause, then run `sync-resume` with the same arguments. This retries the pinned request; it never silently rebases a conflicting cursor. Credential replacement can resolve 401/403. A 409 may require operator reconciliation; no automatic conflict merge or discard is implemented.

Queue files are mode 0600, credentials are not stored, HTTP redirects are refused, and non-loopback HTTP is refused. After acknowledgment the queue removes the raw payload and retains a batch fingerprint/receipt state. This is not encryption or guaranteed physical erasure from backups/filesystem snapshots. Protect the directory and the original input file. Do not enqueue records that have already been erased at the source; server tombstones continue to apply.

[Public-data replay](../research/sync-outbox/results.json) compares direct sync with a disk-backed queue reopened after a lost response for every batch, using the same ten Sleep-EDF recordings as the import study. These are delivery checks on expert annotations, not independent health outcomes or physical-device background tests.

## Next external acceptance — not yet run

Run a consented host-app trial across permission revocation, reboot, offline periods, corrections and deletion propagation. Compare against direct sync with equivalent persistence/retry semantics; count missing/duplicate records and operator work, including collection checkpoint recovery. Physical iOS/Android scheduling, cross-device duplicate resolution and longitudinal usefulness remain unverified.
