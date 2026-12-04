# Frequently asked questions

## Is the website a hosted health account?

No. The public website includes the product overview, interactive research demo, evaluation and setup guide. Run the service locally or on infrastructure you control to store your own health records. The public demo does not upload personal data.

## Do I need Apple Health or Health Connect?

No. Device synchronization and file imports work independently. Apple and Android bridges are optional; native integration requires your own host app, permission consent and on-device validation. See [adapter scope](adapters.md).

## Does “Any source” mean every device already has an integration?

It describes an extensible input boundary. Existing formats and bridges are listed in [Supported today](../README.md#supported-today). Other sources need an adapter to the canonical observation contract; unsupported fields are not silently reinterpreted.

## Does Somafold use an AI health model?

Current explanations are deterministic statistical summaries. No external AI provider is required. Public research checks data preservation and calculation agreement; it does not establish diagnostic, sensor or predictive accuracy.

## What belongs to the open-source core?

The service, worker, web workspace, adapters and deployment tooling are Apache-2.0. The optional Personal service is distributed separately and talks to the core through HTTP. See [architecture](architecture.md).

## How do I export or remove my records?

Use Settings in your own workspace. Corrections preserve original evidence; export and scoped deletion are explicit operations. See [operations](operations.md) for backups and deployment boundaries.
