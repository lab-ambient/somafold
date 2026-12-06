# Frequently asked questions

## Why use Somafold alongside a device app?

Use Somafold when you want to inspect record provenance, correct an observation and recalculate comparisons on infrastructure you control. An existing device app may be simpler for automatic daily tracking. Somafold does not yet have evidence of better health outcomes or sustained user adoption.

## What does a comparison tell me?

It describes differences in recorded values under explicit coverage and source rules. It does not establish why a value changed, diagnose a condition or recommend treatment. Missing days remain missing; changing devices can require separate baselines.

## Is the website a hosted health account?

No. The public website includes the product overview, interactive research demo, evaluation and setup guide. Run the service locally or on infrastructure you control to store your own health records. The public demo does not upload personal data.

## Do I need Apple Health or Health Connect?

No. Device synchronization and file imports work independently. Apple and Android bridges are optional; an experimental Android host is included, while Apple integration requires your own host app. Permission consent and physical-device validation remain required. See [adapter scope](adapters.md).

## Can I import records from any device?

Only supported formats work out of the box. Existing formats and bridges are listed in [Supported today](../README.md#supported-today). Other sources need an adapter to the canonical observation contract; unsupported fields are not silently reinterpreted.

## Does Somafold use an AI health model?

Current explanations are deterministic statistical summaries. No external AI provider is required. Public research checks data preservation and calculation agreement; it does not establish diagnostic, sensor or predictive accuracy.

## What belongs to the open-source core?

The service, worker, web workspace, adapters and deployment tooling are Apache-2.0. The optional Personal service is distributed separately and talks to the core through HTTP. See [architecture](architecture.md).

## How do I export or remove my records?

Use Settings in your own workspace. Corrections preserve original evidence; export and scoped deletion are explicit operations. See [operations](operations.md) for backups and deployment boundaries.
