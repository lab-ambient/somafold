# Repository and website publishing

The public repository is [lab-ambient/somafold](https://github.com/lab-ambient/somafold).
The public website is [lab-ambient.github.io/somafold](https://lab-ambient.github.io/somafold/).

## Automatic website deployment

GitHub Pages uses **GitHub Actions** as its source. `.github/workflows/pages.yaml` exports and deploys the public website when site files, shared web assets, the exporter or the workflow change on `main`. The workflow can also be triggered manually.

The static site contains Overview, Validation, Compatibility, Demo and Documentation. It does not deploy the Python API, worker, database or private Personal service. By default, workspace calls to action say **Get started** and lead to the setup guide; public visitors are not sent to localhost. The demo and published evaluation work without a backend or account.

If you host your own workspace, set the repository variable `SOMAFOLD_PUBLIC_APP_URL` to its HTTPS URL. A manual run's `app_url` input can override it. Do not point this at a private health workspace unless public discoverability is intended.

## Export for another host

```sh
python3 scripts/export_site.py
# Optional separately hosted workspace:
python3 scripts/export_site.py --app-url https://YOUR_SERVICE/workspace
```

Publish `dist/site`. Relative asset and page links support repository-subpath hosting.

To change the shared public navigation or footer, edit `src/somafold/site/partials/`, run `uv run python scripts/sync_site_chrome.py`, and format the HTML. The repository URL is configured in `src/somafold/site/config.json`.

## Repository boundary

Only this directory is public. Do not add the sibling `somafold-personal` project, `.env`, local databases, raw dataset caches or build environments. Before a release, run Python tests, lint, browser acceptance, Swift compilation and Android builds. Native compilation is not physical-device validation.

No custom domain is configured. Dataset, artwork and font licenses remain separate from the code license; see [NOTICE](../NOTICE).
