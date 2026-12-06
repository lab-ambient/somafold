# Implementation status — 0.2.0

Implemented: independent API and persistent worker; source-bound durable Python sync outbox with retry, explicit conflict blocking, and atomic collection checkpoint/page enqueue with stable-key retries; provenance-aware observation store; atomic preview/commit; versioned sync, tombstones and cursor acknowledgment; revision-safe corrections; source/device-aware baselines; evidence summaries; actions/reflections; export and deletion; English website and responsive workspace; optional HTTP-only Personal product; five file mappers; native HealthKit sync and Health Connect paginated export packages.

Verification uses synthetic fixtures, HTTP acceptance, browser journeys and native compilation. Native authorization, background delivery and real device fidelity still require physical-device testing of signed host apps. Android incremental sync is implemented and compiled; expiry requires explicit reconnect. The experimental Android host supplies consent, encrypted credentials, manual sync and optional WorkManager scheduling; build and launch were checked on an emulator, not physical hardware. Public Sleep-EDF pipeline evaluation is recorded in research/sleep-edf/results.json. No private health data or pretrained model weights are bundled.

## Research and product differentiation

The implemented differentiation is traceable, correctable evidence and an independent source-neutral service, not a better proprietary readiness score. The core makes missingness, provenance and invalidation explicit. Its usefulness can be evaluated without owning a specific wearable.

Potential future differentiation: within-person experiments with preregistered outcomes, calibrated uncertainty, multi-sensor personalization and a verified explanation model. These are research tasks, not current features. To claim improvement over Oura or other products, define a comparison outcome, obtain consented longitudinal data, use held-out participants, report missingness and uncertainty, and validate prospectively. The current deterministic baseline is a reference implementation for those evaluations.

## Open and private editions

The Apache-2.0 edition owns the complete data lifecycle, protocols, evidence engine, local UI, adapters and self-hosting. Keep these independently useful. The private Personal product currently adds guided priorities and quick self-reported check-ins through HTTP. Future paid value can include managed operation, richer longitudinal workflows and independently validated models, without restricting access to a user's own records or making private packages core dependencies.

Not implemented: production consumer mobile apps, billing, public multi-user hosting, clinical diagnosis, medical device validation, trained AI inference, a signed consumer Android app with verified background scheduling, OS notifications, or sensor firmware. The project does not claim commercial launch readiness or validated superiority.
