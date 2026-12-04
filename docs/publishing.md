# Repository and website publishing

Create an empty GitHub repository named `somafold`. This folder is the public repository boundary; do not add the sibling `somafold-personal` project. Review the ignored files and staged diff before publishing. `.env`, local databases, native build output and Python environments are not source artifacts.

```sh
git remote add origin https://github.com/YOUR_ACCOUNT/somafold.git
git add .
git diff --cached --stat
git commit -m "Release Somafold 0.2"
git push -u origin main
```

Replace YOUR_ACCOUNT; no remote was invented or created. Set repository_url in `src/somafold/site/config.json` to the real repository URL. Suggested description: “Independent personal health evidence. Source-neutral records, traceable baselines, optional platform adapters.” Topics: health, self-hosted, healthkit, health-connect, python, quantified-self, privacy.

Enable private vulnerability reporting, require the Verify workflow for protected branches, and choose GitHub Actions as the Pages source. The manual Publish public website workflow exports only the public site, never the workspace or database. Supply your own deployed workspace URL or leave the documented localhost target. This does not deploy the API.

For another static host: `python3 scripts/export_site.py --app-url https://YOUR_SERVICE/workspace` and deploy `dist/site`. Relative links support repository-subpath Pages hosting. No domain has been registered; check brand/domain/trademark availability separately before commercial launch.

Before tagging a release, run the Python tests, lint, browser acceptance, Swift compile and Android build. Build distributions with `uv build`. Audit archive contents for secrets, data and private product code. The README distinguishes compiled native libraries from physical-device validation.
