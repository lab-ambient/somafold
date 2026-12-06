# Release verification

## Current Android host follow-up — 2026-12-06

The experimental host builds with compile SDK 36, AGP 8.10.1 and Gradle 8.11.1. An isolated API 35 emulator exercised step-read consent, synthetic encrypted connection storage/restart, refusal without background permission, and removal of saved credentials on disconnect. No health upload was invoked. Physical-device collection and long-running background reliability remain unverified. [Exact observations and APK hash](../native/health-connect/host/validation.json).

The sections below retain earlier release checks, including their historical SDK versions and test counts; they are not the current mobile verification status.

## Earlier 0.2.0 baseline

Verification uses synthetic browser fixtures and isolated public Sleep-EDF expert annotations. Commands were run locally for the 0.2.0 source; GitHub-hosted verification runs are available in the public repository Actions tab.

| Check | Result |
| --- | --- |
| Core Python suite | 47 passed |
| Separate Personal HTTP suite | 9 passed |
| Ruff lint and Python formatting | Passed |
| Public browser journey | Passed: website example states, guide, login, sources, preview/commit, summary, correction, weekly report, action confirmation/completion, export, deletion |
| Personal browser journey | Passed with the same flow plus self-reported check-in |
| Responsive browser checks | Desktop and 390px mobile; no page-width overflow; separate evidence captures |
| Static export | Passed under a repository subpath: assets, fonts, example interaction, guide and link anchors |
| Swift HealthKit library | Compiled for arm64 iOS Simulator, minimum iOS 16 |
| Kotlin Health Connect library | Android debug AAR built with SDK 35 |
| Local Docker services | Core, worker and Personal started; readiness and public assets checked |

Python tests emit a Starlette/httpx deprecation warning from the installed test client. It does not fail the suite; a future dependency update should migrate the harness when supported.

Compilation does not verify actual platform permissions, signed-app entitlement configuration, background execution, token expiry on devices, or sensor accuracy. No private user health data was imported for acceptance. The Android library implements durable incremental sync; physical-device execution and explicit token-expiry recovery still need host-app testing.

Workspace screenshots contain synthetic fixtures; public-demo screenshots show attributed public Sleep-EDF annotation excerpts. Mobile screenshots use real viewport captures because the local Chromium build produced duplicated tiles with full-page capture.

## Kerneloom-family redesign

The website and workspace now use Manrope, porcelain/graphite/slate colors and an original folded-S mark. Public and Personal browser journeys and static-site link checks passed again. Website layouts were checked at 320, 390, 768 and 1440 pixels. The source-alignment controls were exercised with reduced motion enabled. No backend or health-analysis behavior changed in this visual update.

## Public-data and workflow extension

- Final Sleep-EDF run: all 153 sleep-cassette recordings, 78 participant IDs, 22,133 imported observations; maximum duration aggregation error 0 seconds. Per-record checks and official hashes are in `research/sleep-edf/results.json`. This does not measure sleep prediction accuracy.
- Public demo: two actual annotation excerpts, correction/restore, recording selection, filtering, pagination, attribution and static-subpath loading checked.
- Browser access: single-use 2-minute links, 12-hour hashed sessions, revocation, expiry and scope separation tested. Restore clears links and sessions.
- Browser journeys: added single-use login and empty-state onboarding; Personal adds study-plan creation and explicit confirmation state. Desktop and 390px mobile captures include onboarding and the study form.
- Android: final debug AAR compiled after incremental-sync and INTERNET permission changes. Server tests cover replay, stale versions, quantity updates, sleep replacement, scoped credentials, deletion and invalid-batch atomicity. No emulator or hardware execution claimed.
- Public and Personal Docker images rebuilt; readiness, demo, workspace and bundled public-data routes return 200 on ports 8765 and 8766. Public wheel/source distribution built.
- Independent design review scored its three requested fixes resolved. Static design detector ran with incomplete color resolution for root-relative stylesheet URLs; this is not a full accessibility audit.

The service still uses deterministic evidence-backed explanations. No model training, clinical validation, longitudinal personal trial, production mobile release or physical-device host validation, or predictive superiority benchmark has been completed. The public source is published at https://github.com/lab-ambient/somafold. Repository publication does not deploy the health API or establish real-device acceptance.

## Brand and visualization refinement

Public home, guide and demo footers now share the same brand signature; browser checks compare their computed wordmark size, weight, color and mark width. The workspace uses the same signature in its desktop sidebar and mobile footer. The single SVG mark has two rounded paths.

Public and Personal browser journeys passed with the shared chart module. Added checks exercise keyboard record selection, a missing-night readout, the public hypnogram, and public-page overflow at 320 and 768 pixels. Existing 390px and desktop captures were refreshed. Static export passed under a repository subpath with the shared chart asset. Both live Docker services serve the new module and mark successfully.

The visual changes add baseline lines, selected-record values, explicit missing calendar days, source grouping and an elapsed-time sleep-stage chart. They do not change statistical calculations or establish new clinical claims. The design detector's root-relative stylesheet resolution remains incomplete; rendered checks and bounded independent visual review supplement it.
