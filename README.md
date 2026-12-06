<a href="https://lab-ambient.github.io/somafold/">
  <img src="assets/readme-banner.svg" alt="Somafold — self-hosted personal health records and traceable corrections." width="100%">
</a>

# Somafold

**Your health records. Traceable and correctable.**

[![Checks](https://github.com/lab-ambient/somafold/actions/workflows/ci.yaml/badge.svg)](https://github.com/lab-ambient/somafold/actions/workflows/ci.yaml)
[![Website](https://github.com/lab-ambient/somafold/actions/workflows/pages.yaml/badge.svg)](https://github.com/lab-ambient/somafold/actions/workflows/pages.yaml)
[Apache-2.0](LICENSE) · [Experimental alpha](docs/implementation-status.md)

Somafold is a **self-hosted workspace for personal health records**. Import supported
records, compare them with your own history, and correct observations while preserving
the original source. Related summaries are recalculated when records change.

Its focus is inspectable records and deterministic comparisons. The core runs without
a Somafold account or an external AI provider; source platforms may require their own accounts and permissions.

[Explore the website](https://lab-ambient.github.io/somafold/) · [Try the demo](https://lab-ambient.github.io/somafold/demo.html) ·
[Documentation](docs/README.md) · [Compatibility](docs/adapters.md) · [FAQ](docs/faq.md)

## Atomic collection checkpoint

The source adapter can now commit its collection checkpoint and queue page together, with stable-key retries after restart. Across ten real public recordings and four crash positions, recovery was correct in 40/40 cases, tied with an equivalent SQLite transaction; separate writes recovered correctly in 20/40. These count queued payloads, not clinical outcomes.

[Use the feature, inspect the controls and all outcomes](docs/atomic-collection.md).

## Core improvement with real data

New: **whole-file preflight, automatic batches and retry-safe imports** for CSV/Apple XML. All 27,597 epochs from ten public sleep recordings matched correct manual chunking, including after lost commit responses. This local run was 5.1% slower than manual batching; the benefit is the implemented import/recovery workflow, not raw speed.

[Implementation, fair controls, full results and reproduction](docs/streaming-import.md).

## Earlier workflow experiment

36/36 controlled corrections invalidated the old summary, preserved the original observation and produced the independently expected daily values and recent median after the worker ran. All 36 stale-revision writes were rejected; all nine repeated imports inserted zero additional records.

Synthetic engineering cases; no user-adoption or general superiority claim. [Protocol, all outcomes and reproduction](docs/positioning-experiment.md).

## Who this is for

People comfortable self-hosting who want to inspect and correct their own health records, and developers building on a versioned observation API.

Use it when record provenance, corrections and self-hosting matter to your workflow. An existing device app may be simpler for automatic daily tracking; Somafold requires setup and supported imports or an integrated bridge.

**Current scope:** Experimental alpha. Statistical comparisons do not explain causes or establish improved health outcomes. An experimental Android Health Connect host is included; Apple integration still requires a host app. Platform consent and physical-device validation remain required. No production consumer mobile release is included.

[Positioning and reusable public copy](docs/positioning.md)

## Quick start

With Git and [uv](https://docs.astral.sh/uv/) installed:

```sh
git clone https://github.com/lab-ambient/somafold.git
cd somafold
uv sync --locked --extra dev --python 3.12
uv run somafold init
uv run somafold serve --with-worker
```

Open **[localhost:8765/workspace](http://127.0.0.1:8765/workspace)**. Sign in with `SOMAFOLD_TOKEN` from your local `.env`,
or run `uv run somafold open` in another terminal for a single-use sign-in link. Initialization never overwrites an existing environment file.

Start with a synthetic example in **Connections**, or choose a file, preview its records and confirm the import.
You can also [try the public research demo](https://lab-ambient.github.io/somafold/demo.html) without installing anything.

**Input:** device observations, imported records and optional platform adapters.

**Output:** personal baselines, traceable comparisons, correctable records and exports.

> Experimental alpha. Summaries are deterministic statistical explanations, not a trained health model.
> The experimental Android host supplies consent and scheduling UI; Apple integration requires a host app. [Current status and research gates](docs/implementation-status.md).

## Why Somafold?

- **One connected picture.** Bring sleep, activity, heart metrics and self-reported records into a shared observation model.
- **Explore your days together.** Inspect linked daily metrics and compare two seven-day windows with explicit coverage. [Try the health journey](https://lab-ambient.github.io/somafold/demo.html#health-journey) · [How it works](docs/health-journey.md).
- **Built around you.** Compare changes with your own recorded history; missing data stays missing.
- **A record you can correct.** Preserve the original observation, apply your correction and recalculate related results.
- **Always in your control.** Run the service yourself, export your records or delete them when you choose.
- **Independent by design.** Replace storage, analysis or clients through explicit boundaries. Apple and Android platforms remain optional inputs.

[![Somafold overview with compatible inputs and product benefits](docs/screenshots/website-hero.png)](https://lab-ambient.github.io/somafold/)

## Where it fits

```text
Your devices · Imported records · Optional platform bridges
                            │
                     Somafold service
              observations → comparisons → corrections
                            │
                  Versioned HTTP API
                            │
               Web workspace · Your application
```

The Apache-2.0 core includes the service, worker, web workspace, adapters and deployment files.
The separately distributed Personal service adds guided priorities and quick check-ins through the same public API.
The core is useful on its own. [Architecture](docs/architecture.md) · [API contract](docs/protocol.md).

## Supported today

| Input | Included behavior |
| :--- | :--- |
| Your own devices | Versioned JSON sync, idempotent batches, revisions, acknowledgments and deletions |
| File imports | JSON and CSV validation, preview and explicit commit |
| Apple Health export | Steps, resting heart rate, SDNN and sleep from XML; unsupported records counted |
| HealthKit | Optional Swift bridge with authorization, anchored reads, deletions and durable pending batches |
| Health Connect | Optional Kotlin library with permissions, paginated reads and durable incremental sync |

The workspace includes **Overview, Connections, Records, Reflections & actions, and Settings**.
The current record contract covers sleep, steps, resting heart rate, SDNN, RMSSD, self-reported energy and journal entries.
SDNN and RMSSD remain separate measures. [Adapter scope and setup](docs/adapters.md).

## Public research

Explore selectable metrics and case replay on the [Validation page](https://lab-ambient.github.io/somafold/validation.html).
Reproducible studies use Sleep-EDF expert annotations, LifeSnaps daily observations and Fantasia ECG beat annotations.
Energy and journal checks use explicitly labeled synthetic fixtures.

These checks measure **data preservation and calculation agreement**, not sensor accuracy, predictive validity or clinical outcomes.
Somafold does not diagnose conditions or claim validated superiority to a wearable.

[Sleep-EDF methods and results](research/sleep-edf/README.md) · [Multi-metric methods and results](research/multimetric/README.md)

## Run and develop

For separate API and worker containers, initialize the project first, then run:

```sh
docker compose up --build -d
# Stop while preserving the data volume:
docker compose down
```

Compose binds to localhost. Keep `.env` private; use HTTPS and an appropriate access boundary for remote deployments.
See [operations](docs/operations.md).

```sh
uv run python -m pytest
uv run python -m ruff check .
uv run python tests/run_browser_smoke.py
python3 scripts/export_site.py
```

Browser checks require Playwright and Chromium. Set `PLAYWRIGHT_MODULE` and `CHROMIUM_PATH` for an existing installation.
Native build instructions: [HealthKit](native/healthkit/README.md) · [Health Connect](native/health-connect/README.md).
The public website deploys automatically through GitHub Pages; it includes the demo and documentation, not a hosted personal-data backend.
[Website deployment](docs/publishing.md) · [Verification](docs/verification.md).

## Build with us

Try your own records, [report a reproducible issue](https://github.com/lab-ambient/somafold/issues/new/choose),
or contribute an adapter through the public observation contract.

[Contributing](CONTRIBUTING.md) · [Project status](docs/implementation-status.md) · [Support](SUPPORT.md) · [Security](SECURITY.md)

Built by **[Lab Ambient](https://github.com/lab-ambient)**. Code is [Apache-2.0](LICENSE).
Third-party datasets, platform artwork and bundled fonts retain their own licenses; see [NOTICE](NOTICE).

## Integration improvements

[Persistent source delivery with restart/retry](docs/sync-outbox.md). Includes reproducible checks, current limitations and an external comparison protocol that has not yet been run.
