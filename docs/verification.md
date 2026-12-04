# Release verification

Verification used synthetic data only. Commands were run locally for the 0.2.0 source; GitHub-hosted workflows cannot run until the owner publishes a remote.

| Check | Result |
| --- | --- |
| Core Python suite | 42 passed |
| Separate Personal HTTP suite | 6 passed |
| Ruff lint and Python formatting | Passed |
| Public browser journey | Passed: website example states, guide, login, sources, preview/commit, summary, correction, weekly report, action confirmation/completion, export, deletion |
| Personal browser journey | Passed with the same flow plus self-reported check-in |
| Responsive browser checks | Desktop and 390px mobile; no page-width overflow; separate evidence captures |
| Static export | Passed under a repository subpath: assets, fonts, example interaction, guide and link anchors |
| Swift HealthKit library | Compiled for arm64 iOS Simulator, minimum iOS 16 |
| Kotlin Health Connect library | Android debug AAR built with SDK 35 |
| Local Docker services | Core, worker and Personal started; readiness and public assets checked |

Python tests emit a Starlette/httpx deprecation warning from the installed test client. It does not fail the suite; a future dependency update should migrate the harness when supported.

Compilation does not verify actual platform permissions, signed-app entitlement configuration, background execution, token expiry on devices, or sensor accuracy. No real health data was imported for acceptance. The Android library currently exports pages and does not implement continuous change synchronization.

Screenshots in this directory's `screenshots/` folder contain only synthetic fixtures. Mobile screenshots use real viewport captures because the local Chromium build produced duplicated tiles with full-page capture.
