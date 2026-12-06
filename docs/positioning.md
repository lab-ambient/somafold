# Somafold positioning and public copy

## Positioning

**Your health records. Traceable and correctable.**

A self-hosted workspace for personal health records and comparisons.

## Who it serves

People comfortable self-hosting who want to inspect and correct their own health records, and developers building on a versioned observation API.

## Practical value

Keep the original record, its source, your correction and the resulting comparison connected. Source-aware summaries make missing data and device changes visible; export and deletion remain under the operator’s control.

## When to choose it

Use it when record provenance, corrections and self-hosting matter to your workflow. An existing device app may be simpler for automatic daily tracking; Somafold requires setup and supported imports or an integrated bridge.

## Current boundary

Experimental alpha. Statistical comparisons do not explain causes or establish improved health outcomes. An experimental Android Health Connect host is included; Apple integration still requires a host app. Platform consent and physical-device validation remain required. No production consumer mobile release is included.

## Evidence behind the claim

Sleep-EDF, LifeSnaps and Fantasia checks assess data preservation and calculation agreement. They do not validate sensor accuracy, diagnosis or a predictive health model. Energy and journal fixtures are synthetic.

[Adapter scope](adapters.md) · [Implementation status](implementation-status.md) · [Verification](verification.md)

## Reusable public copy

Repository description:

> Import health records, compare them with your own history, and correct observations while preserving their source. Self-hosted, with deterministic summaries.

Directory or launch introduction:

> Keep the original record, its source, your correction and the resulting comparison connected. Source-aware summaries make missing data and device changes visible; export and deletion remain under the operator’s control. Experimental alpha. Statistical comparisons do not explain causes or establish improved health outcomes. An experimental Android Health Connect host is included; Apple integration still requires a host app. Platform consent and physical-device validation remain required. No production consumer mobile release is included.

Feedback request:

> Try the documented workflow with your own supported inputs. Tell us what you were trying to do, where setup or integration failed, and whether the output was useful. Reproducible failures are useful feedback.

## Claims to avoid

AI health coach; clinically validated insight; universal device compatibility; automatic mobile sync out of the box; a proven improvement over wearable scores.

Describe implemented capabilities as implemented, repository measurements as scoped measurements, and hoped-for user benefits as hypotheses until externally tested. Keep the baseline, hardware, quality rule and failure count beside performance claims. Do not turn a synthetic fixture, local multi-node demo or compilation check into a real-world deployment claim.

## Next validation priority

Observe consented real-record use over several weeks: import friction, repeat visits, useful corrections and comparisons that users could not conveniently make before.

## New workflow experiment

36/36 controlled corrections invalidated the old summary, preserved the original observation and produced the independently expected daily values and recent median after the worker ran. All 36 stale-revision writes were rejected; all nine repeated imports inserted zero additional records.

Synthetic engineering cases. [Protocol and complete outcomes](positioning-experiment.md). External adoption and time-saving claims still need external validation.

## Implemented core improvement (December 6, 2026)

See [streaming-import](streaming-import.md) for the shipped feature, real-data comparison, measured costs and explicit limits. Preserve the earlier synthetic audits as separate engineering evidence.

## Current core capability update

See [atomic-collection](atomic-collection.md) for the new opt-in capability, its executable matched comparison, negative controls and adoption limits. Earlier experiment records above remain historical evidence; they do not imply superiority over equivalently configured tools.
