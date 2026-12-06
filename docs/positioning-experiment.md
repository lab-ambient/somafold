# Corrections, provenance and recalculation

## Question and scope

Do record corrections invalidate summaries, preserve originals and produce the independently expected daily values?

**Engineering experiment with synthetic inputs.** Synthetic histories with deliberately injected record errors; no human behavior, sensor accuracy, clinical outcome or long-term retention evidence.

## Recorded result

36/36 controlled corrections invalidated the old summary, preserved the original observation and produced the independently expected daily values and recent median after the worker ran. All 36 stale-revision writes were rejected; all nine repeated imports inserted zero additional records.

Three metrics (sleep duration, steps and resting heart rate) × three seeded 28-day histories × four corrections. These are nine synthetic histories, not nine participants. A frozen pre-correction summary differed from the updated median after 35/36 corrections; one median was unchanged despite a changed record. This is a deliberately non-invalidating cache control, not another health product. A zero numerical error means calculation agreement, not health accuracy.

| Seed | Metric | Corrections | Maximum daily error | Originals preserved |
|---|---|---|---|---|
| 7 | sleep.interval | 4 | 0.0 | True |
| 7 | activity.steps | 4 | 0 | True |
| 7 | heart.resting_rate | 4 | 0 | True |
| 19 | sleep.interval | 4 | 0.0 | True |
| 19 | activity.steps | 4 | 0 | True |
| 19 | heart.resting_rate | 4 | 0 | True |
| 43 | sleep.interval | 4 | 0.0 | True |
| 43 | activity.steps | 4 | 0 | True |
| 43 | heart.resting_rate | 4 | 0 | True |

## Protocol and provenance

The protocol was committed locally before the first execution. This is an internally frozen protocol, not an external preregistration or independent replication. Results were recorded on macOS-27.2.1-arm64-arm-64bit. The final run used source commit `479ddc619c757bd4e60edfe6003ef18dac2edc96` and protocol SHA-256 `cefcb279e06025368a070a48c1755188ff3d6a425fb0dd1393c5452c8ad47414`.

The committed report includes every declared case and failure. The first completed run is retained as `prior-results.json`; the final run follows runner formatting and recording hardening. Neither run is selected for better metrics. Where a preflight setup failed, `PILOT.md` and `pilot-results.json` retain the failure and explain the correction. Production implementation and acceptance thresholds were not changed to obtain these results.

- [Frozen protocol](../research/correction-audit/protocol.json)
- [Complete final records](../research/correction-audit/results.json)
- [First completed records](../research/correction-audit/prior-results.json)
- [Executable experiment](../research/correction-audit/run.py)

## Reproduce

Run from the repository root. Use a fresh output directory; the script refuses to overwrite an earlier run. Dependencies and native prerequisites are documented in the project README. No private data or paid service is required.

```sh
uv sync --locked --extra dev --python 3.12
uv run python research/correction-audit/run.py --out .state/correction-audit-new
```

## Interpretation

These observations support the implemented workflow within the stated cases. They do not measure external user adoption, integration time saved, production reliability or overall superiority. Existing public-data studies and their negative outcomes remain separate evidence; this experiment does not replace or relabel them.
