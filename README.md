<p align="center"><img src="src/somafold/web/mark.svg" width="72" alt="Somafold"></p>

# Somafold

**Your health records. A clearer point of view.**

An independent, source-neutral service for personal health evidence. Bring records from your own devices, files, or optional Apple and Android adapters. Inspect the observations behind a summary, correct a record, and let the evidence update.

Somafold runs without HealthKit, Health Connect, a vendor account, or an external AI provider. Platform SDKs live in optional native packages. The public core is useful on its own.

[GitHub](https://github.com/lab-ambient/somafold) · [Issues](https://github.com/lab-ambient/somafold/issues) · [Research evaluation](research/sleep-edf/README.md)

![Somafold website](docs/screenshots/website-hero.png)

## Start locally

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/), or Docker Compose.

```sh
git clone https://github.com/lab-ambient/somafold.git
cd somafold
uv sync --extra dev
uv run python -m somafold.cli init
uv run python -m somafold.cli serve --with-worker
```

Open the [website](http://127.0.0.1:8765) or [workspace](http://127.0.0.1:8765/workspace). Use `SOMAFOLD_TOKEN` from your local `.env` to sign in. Initialization creates a random token and never overwrites an existing environment file. Never commit this file.

```sh
docker compose up --build -d
# Stop while keeping the data volume:
docker compose down
```

Compose runs API and worker independently, bound to localhost. Remote access requires HTTPS and an appropriate deployment boundary. See [operations](docs/operations.md).

## What works

- **Evidence you can inspect:** personal median baselines, explicit missingness, source and device segmentation, evidence links, stale-result invalidation.
- **Records you control:** staged imports, corrections with revision checks, export, scoped deletion, source preferences and scoped connector tokens.
- **A complete web workspace:** Overview, Connections, Records, Reflections & actions, Settings; desktop and mobile layouts; English interface and self-hosted fonts.
- **An independent service:** versioned HTTP contracts, transactional SQLite storage, durable jobs, separate worker, no external inference dependency.
- **A real compatibility boundary:** JSON, CSV, Apple Health XML, HealthKit envelopes, Health Connect envelopes; optional native packages, documented limits.

| Adapter | Included behavior |
| --- | --- |
| Own device / canonical JSON | Incremental sync, idempotent batches, revisions, cursor acknowledgments, deletions |
| CSV | Validated preview and explicit commit |
| Apple Health XML | Steps, resting heart rate, SDNN, sleep; unsupported records counted |
| HealthKit | Optional Swift package: read authorization, anchored reads, deletions, durable pending batches |
| Health Connect | Optional Kotlin library: permissions, paginated exports and durable incremental sync with edits, sleep-stage replacements and deletions |

Read [adapter contracts and limits](docs/adapters.md) before integrating. Native libraries require a host app and platform consent. They are not shipped consumer apps.

## Open core, separate product

The Apache-2.0 core includes the service, evidence engine, adapters, website and workspace. An optional, separately distributed Personal service adds guided priorities and quick check-ins over HTTP. It does not read the database or become a core installation dependency. See [architecture](docs/architecture.md).

Current summaries are deterministic statistical explanations, not a trained health model. Somafold does not diagnose conditions, establish causality, or claim validated superiority to any wearable. [Status and research gates](docs/implementation-status.md) distinguish implemented features from future product research.

## Development

```sh
uv run python -m pytest
uv run python -m ruff check .
uv run python tests/run_browser_smoke.py
python3 scripts/export_site.py
```

Browser acceptance requires Playwright and Chromium; set `PLAYWRIGHT_MODULE` and `CHROMIUM_PATH` when using an existing installation. Browser tests use disposable synthetic data; the separate research evaluations use public Sleep-EDF, Fantasia and LifeSnaps data. Native build instructions live in [HealthKit](native/healthkit/README.md) and [Health Connect](native/health-connect/README.md).

- [Architecture](docs/architecture.md) · [API and protocol](docs/protocol.md)
- [Verification](docs/verification.md) · [Operations](docs/operations.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)
- [Publishing your repository and website](docs/publishing.md)

## License

Apache-2.0. Bundled fonts have their own SIL Open Font Licenses. See [LICENSE](LICENSE) and [NOTICE](NOTICE). Somafold is a working project name; domain and trademark availability have not been established.

## Public research demo and evaluation

Open `/demo` without an account to inspect real public Sleep-EDF expert annotations, try reversible corrections and follow the calculation. The [evaluation report](research/sleep-edf/README.md) covers 153 recordings, 78 participant IDs and 22,133 observations. This checks pipeline fidelity, not predictive accuracy or superiority to another product.

For your own running service, `uv run python -m somafold.cli open` opens a single-use sign-in link. It expires in two minutes; the browser session lasts twelve hours and can be revoked by signing out. Keep the root token private. The first-run checklist guides source creation, preview and import.

### Multi-metric evidence

The dedicated `/validation` page includes selectable metrics, reference-versus-service plots and opt-in case replay. The [multi-metric report](research/multimetric/README.md) covers steps, resting heart rate, SDNN and RMSSD using LifeSnaps daily records and Fantasia ECG beat annotations, plus explicitly synthetic energy and journal fixtures. It records 11,801 numerical comparisons, seven exact note round-trips and 21 adapter mapping checks. These measure data preservation and calculation agreement, not sensor or prediction accuracy. Unsupported health domains are listed explicitly. Official Apple Health and Health Connect icons identify optional compatibility layers, not partnerships.

### Public pages

The overview (`/`) leads with compatible inputs and a concise evidence summary. `/validation` contains the full multi-metric evaluation and synthetic correction example; `/compatibility` contains platform support and the independent-service architecture. `/demo` is the public research walkthrough and `/guide` contains setup documentation. All five pages share navigation, current-page state and the same footer.

To edit shared navigation or the footer, change `src/somafold/site/partials/`, run `uv run python scripts/sync_site_chrome.py`, then format the HTML. The static exporter preserves all five pages and links under a repository subpath.
