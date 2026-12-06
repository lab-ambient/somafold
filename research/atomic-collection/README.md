# Collection checkpoint crash recovery

[API, matched controls and limitations](../../docs/atomic-collection.md). `protocol.json` was recorded locally before the run; `results.json` retains all 120 arm/fault/recording cases, source checksums and timings including process startup.

Reuse the ten public Sleep-EDF fixtures prepared for the [sync outbox study](../sync-outbox/), then run from the repository root:

```sh
uv run python research/atomic-collection/run.py
```

This experiment measures queued payloads after process death, not server ingestion or clinical outcomes. Preserve the published JSON before a replication. The independent control uses normal SQLite transactions and the same public SyncWrite schema; both atomic implementations should and did recover identically.
