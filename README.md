<a href="https://lab-ambient.github.io/somafold/">
  <img src="assets/readme-banner.svg" alt="Somafold — your health, on your terms. Connected records, personal insights, independent by design." width="100%">
</a>

# Somafold

**Your health. A clearer picture. Your data, still yours.**

[![Checks](https://github.com/lab-ambient/somafold/actions/workflows/ci.yaml/badge.svg)](https://github.com/lab-ambient/somafold/actions/workflows/ci.yaml)
[![Website](https://github.com/lab-ambient/somafold/actions/workflows/pages.yaml/badge.svg)](https://github.com/lab-ambient/somafold/actions/workflows/pages.yaml)
[Apache-2.0](LICENSE) · [Experimental alpha](docs/implementation-status.md)

Somafold brings **health records, personal comparisons and user corrections** into one independent service.
Connect your sources, understand changes against your own history, and keep control of every record.
**Self-hosted. No vendor account or external AI provider required.**

[Explore the website](https://lab-ambient.github.io/somafold/) · [Try the demo](https://lab-ambient.github.io/somafold/demo.html) ·
[Documentation](docs/README.md) · [Compatibility](docs/adapters.md) · [FAQ](docs/faq.md)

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
> Native bridges require a host app and platform consent. [Current status and research gates](docs/implementation-status.md).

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
