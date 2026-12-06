# Compatibility adapters

Adapters translate at the boundary; the domain accepts canonical observations only. No platform SDK is imported by the Python service. A source is a provenance and authorization boundary, not a vendor account.

## File import

Create a source in Connections, choose a format, preview, inspect errors and unsupported types, then confirm. The REST equivalent is `POST /v1/adapters/{adapter_id}/preview` with `source_id`, `content`, `timezone` and an `Idempotency-Key`. Commit a validated preview through `/v1/imports/{id}/commit`. Invalid previews never partially import. The authenticated catalog is `/v1/adapters`.

Each request is limited to 2 MiB; file content to 1.5 million characters; conversion to 10,000 input records and 1,000 supported observations. For large CSV or Apple XML exports, use [the preflighted, resumable CLI importer](streaming-import.md), which batches through the same API. Browser uploads still require small, well-formed files. The current browser importer is not a streaming archive processor and does not accept ZIP files.

Supported IDs: `canonical-json`, `canonical-csv`, `apple-health-xml`, `healthkit-json`, `health-connect-json`. Canonical records follow [the protocol](protocol.md). CSV uses the same field names and explicit numeric units. JSON accepts an array or an object with `records` or `observations`.

Apple envelopes use export-style fields: `type`, `uuid` (when available), `startDate`, `endDate`, `creationDate`, `value`, `unit`, `sourceName`, `sourceVersion`. Steps use count, resting rate count/min or bpm, SDNN ms or seconds (converted to ms). Sleep categories preserve in-bed versus asleep, awake, core/light, deep and REM. Missing UUIDs receive a deterministic identity based on source, type and timestamps. Export identities cannot distinguish genuinely separate samples with identical identifying fields; use the native bridge when sample UUID fidelity matters.

Health Connect envelopes use `recordType`, `metadata.id`, `metadata.lastModifiedTime`, `metadata.dataOrigin`, plus the fields emitted by the Kotlin reader. SDNN and RMSSD remain different metrics. Sleep stages have deterministic child identities; an unsegmented session stays `in_bed`, never invented sleep.

## Native packages

- [HealthKit](../native/healthkit/README.md): a host iOS app obtains read consent and calls the Swift bridge. One server source per sample type. It persists the exact pending batch and commits the next anchor only after the server acknowledges it. Deletions become tombstones.
- [Health Connect](../native/health-connect/README.md): paginated file export and durable incremental sync, including versioned edits, sleep-stage replacement, deletions and retry acknowledgement. The host owns consent, secure credentials and scheduling. Expired Changes tokens require an explicit fresh-source recovery; no physical-device test has been performed.
- Own devices: use source-scoped tokens and `/v1/sync/batches`; see `examples/push_observations.py`. Scoped tokens cannot access administrative imports or unrelated sources.

Platform authorization and actual hardware data quality must be verified in signed host apps. Compilation and synthetic fixtures do not demonstrate production hardware interoperability.

## Extension contract

Implement a mapper outside `core/`; preserve source identity, event time, recording time, time zone, units, provenance, algorithm version and missingness. Unknown types must be reported. Unknown sleep must not count as sleep. Never promote a self-report to a device measurement. Add fixtures for malformed input, repeat imports, units, deleted/changed records and permission loss before adding a catalog entry.

Primary references: [Apple anchored queries](https://developer.apple.com/documentation/healthkit/hkanchoredobjectquery), [Android read data](https://developer.android.com/health-and-fitness/health-connect/read-data), [Android synchronization](https://developer.android.com/health-and-fitness/health-connect/sync-data).
