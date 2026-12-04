# Independent service architecture

Somafold uses a modular core and an independent durable worker. The Personal product is a separate HTTP service. Platform compatibility is optional; there is no platform account in the domain model.

| Module | Responsibility | Excluded dependencies |
| --- | --- | --- |
| `core/domain.py` | Units, timestamps, metric and provenance validation | Web, database, platform SDKs |
| `core/analysis.py` | Deterministic aggregation, personal baselines, evidence | Network, credentials, vendor models |
| `core/service.py` | Atomic use cases, versions, jobs, deletion | SQLite, FastAPI, private product |
| `core/ports.py` | Repository, Transaction, Analyst, Explainer, Clock | Concrete implementations |
| `adapters/sqlite.py` | Transactions, persistence, schema and backups | Product UI |
| `adapters/ingest.py` | Optional source record conversion | Provider accounts, network |
| `api.py`, `cli.py` | Contracts, authentication, composition and runtime | Private product |
| `native/` | Optional platform reads and host integration | Core installation |
| Personal service | Guided priorities, quick check-ins, HTTP gateway | Shared database, core Python imports |

```mermaid
flowchart LR
  Device[Own device] --> API[Canonical HTTP API]
  Files[Files] --> Mapping[Compatibility mappers]
  Apple[Optional HealthKit host] --> API
  Android[Optional Health Connect export] --> Mapping
  Mapping --> API
  API --> Core[Domain and use cases]
  Core --> Ports[Storage and analysis ports]
  Ports --> SQLite[SQLite adapter]
  Worker[Independent worker] --> Core
  UI[Public workspace] --> API
  Personal[Separate Personal product] --> API
```

## Storage and publication contract

Repository transactions provide atomic subject-scoped get/list/put/delete/clear; exceptions roll back. The current adapter uses SQLite WAL and `BEGIN IMMEDIATE`, schema version 1, with JSON objects in collections. Unknown schema versions fail startup. Reads also serialize for correctness. This is a single-node personal service, not a high-concurrency public SaaS database. PostgreSQL would require a real adapter and migration work.

A write validates provenance and revisions, persists atomically, increments the subject generation, invalidates old derived results and enqueues a durable job. Workers acquire a five-minute lease, calculate outside the transaction, then compare generation and lease token before publication. Corrections and deletions prevent stale calculations from publishing. A crashed worker's lease can be reclaimed; computation errors are explicit failures.

The current analyst fully recomputes the subject. Any future incremental analyst must demonstrate equivalence. Time-zone changes also invalidate the analysis; changed evidence makes confirmed actions require reconfirmation. User corrections are overlays, not rewritten device measurements. The service does not retain an accessible archive of every previous device revision.

## Replaceable analysis

Inject `Analyst`, `Explainer`, repository and clock implementations at `HealthService` construction. The built-in explainer produces deterministic English summaries from structured evidence. An external model requires explicit authorization, numerical verification, timeout and fallback behavior, and evaluation; checking reference IDs alone does not prove generated prose correct.

## Product boundary

The public service independently supports import, analysis, corrections, summaries, actions, export and deletion. The separately licensed Personal layer calls `/v1`, stores no credentials and reads no core database. Its outage does not stop the core. Core unavailability returns 503. The Personal UI currently extends the explicit `product-slot` in the 0.2 workspace, so frontend versions must be acceptance-tested together even though business data crosses only HTTP.
