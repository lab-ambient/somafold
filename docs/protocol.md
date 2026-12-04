# Data and synchronization protocol

The runtime `/openapi.json` is the machine contract. API namespace `/v1`; service release 0.2.0; canonical schema 0.1. Requests are limited to 2 MiB and batches to 1,000 observations.

## Identity and authorization

Use `Authorization: Bearer …`. The administrator token comes from the environment, not the database. Create a source, then call `POST /v1/sources/{id}/token` for a source-scoped sync token. Only its hash is stored. Rotation invalidates the previous token. This credential can read its own sync status and write its own batches, not browse personal records or change settings.

Writes require `Idempotency-Key`: identical key/content replays the receipt; conflicting content returns 409. Token rotation deliberately does not cache secrets. If its response is lost, rotate again. Idempotency records expire after 30 days; observation identity and sync-batch deduplication are separate.

## Canonical observations

`POST /v1/sources` takes `name`, optional `kind` (device/manual/compatible/synthetic), and priority (default 100; lower wins). The service creates the source ID.

```json
{
  "source_id": "created-source-id",
  "external_id": "energy-001",
  "source_version": "1",
  "metric_key": "diary.energy",
  "event_start": "2026-12-03T12:00:00-06:00",
  "event_end": null,
  "timezone": "America/Chicago",
  "recorded_at": "2026-12-03T12:00:00-06:00",
  "origin_kind": "self_report",
  "value": 4,
  "unit": "ordinal_1_5",
  "quality": "valid"
}
```

Timestamps require offsets, time zones require IANA identifiers, extra fields are rejected. Future records do not enter current analysis. Sleep intervals need start/end and asleep/light/deep/rem/awake/in_bed categories, null value/unit. Steps use nonnegative integer count; resting heart rate uses bpm; SDNN and RMSSD are separate metrics in ms. Energy is self-reported 1–5; notes are at most 2,000 characters. Missing numeric values require `missing_reason`, not fabricated zero.

## Import

Stage `POST /v1/imports` with `{source_id, observations}`; inspect `GET /v1/imports/{id}`; commit `/v1/imports/{id}/commit`. Any invalid row blocks the whole import. Commit persists atomically and returns a recomputation job. Staged rows are cleared after commit. `/v1/imports/csv` accepts canonical UTF-8 CSV. Additional JSON/XML adapters use the [compatibility preview API](adapters.md); no ZIP or multipart API is included.

## Incremental synchronization

Read `/v1/sync/status?source_id=…`. Persist an exact pending body and stable batch ID before sending `/v1/sync/batches`:

```json
{"batch_id":"stable-batch-001","source_id":"created-source-id","previous_cursor":null,"next_cursor":"opaque-cursor-001","upserts":[],"deletions":[]}
```

Each upsert is `{observation: canonical_record, expected_revision: null_or_integer}`. Replacing an existing record with a changed source version requires its current local revision. Source versions are opaque, not ordered. Same version with changed content is rejected. Deletions contain external IDs; unknown deletions retain hash tombstones so delayed records cannot resurrect them.

HTTP 200 acknowledges durable storage and the cursor. Only then advance local state. Network errors replay the exact batch. Conflicting batches or predecessor cursors return 409; never skip them silently. [The runnable connector](../examples/push_observations.py) demonstrates durable outbox delivery for new observations. Version changes and deletions require appropriately constructed batches, not a vendor driver.

## Corrections and lifecycle

`POST /v1/observations/{id}/revisions` requires `If-Match` with the current revision and `{replacement, reason}`. A replacement must be self_report and retain source/external/metric identity; null removes the overlay. Both increment revision.

Jobs are asynchronous: poll `/v1/jobs/{job_id}`. Old answers and exports become stale; stale exports cannot be downloaded. Evidence exposes its stale status. A ready state means statistics are available, not clinical validity.

`POST /v1/deletion-requests` with `{confirm:"DELETE", source_id:null_or_id}` deletes active records and potentially derived personal content, clears staged imports and revokes relevant connectors. Scoped deletion retains independent actions/reflections but requires evidence reconfirmation. Full deletion removes those too. Backups and previously downloaded files remain operator-managed.

## Analysis rules

Recent seven local days need three recorded days; a 28-day history needs fourteen to compare medians. Windows may overlap and are not significance tests. Invalid/questionable values are excluded, unknown quality is retained with a warning. Unknown coverage stays unknown. Real records suppress synthetic records for the same metric regardless of priority.

Sleep uses interval unions, subtracts explicit awake overlap and groups same-source intervals separated by up to three hours into sessions assigned to the end date. Gaps and in-bed time do not become sleep. Fully contradictory sessions are excluded. This is an engineering aggregation rule, not clinical staging. Overlapping step counts are conservatively excluded; cross-day counts need accurate source-side splitting. Device/algorithm segments and measurement definitions are not pooled into one baseline.
