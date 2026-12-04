# Contributing

Start with a focused issue describing the behavior and a synthetic reproduction. Do not include personal health records, credentials, screenshots of real data or device identifiers.

Use Python 3.12+, run `uv sync --extra dev`, then `uv run python -m pytest` and `uv run python -m ruff check .`. Browser changes also require `uv run python tests/run_browser_smoke.py`. Native package changes need the platform build and relevant host-device acceptance.

Keep domain code independent of frameworks and providers. Preserve metric definitions, provenance, missingness, transactional semantics and revision checks. Add meaningful regression tests for changed behavior. Do not add clinical claims without appropriate evidence. UI and documentation are English.

Describe the problem, resulting behavior, validation and remaining limitations in each pull request. Contributions are licensed under Apache-2.0; bundled third-party code must include compatible notices. No contributor agreement is required.
