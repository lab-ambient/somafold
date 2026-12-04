# Public Sleep-EDF evaluation

This reproducible evaluation uses public expert sleep-stage annotations from [PhysioNet Sleep-EDF Expanded 1.0.0](https://physionet.org/content/sleep-edfx/1.0.0/), under [ODC Attribution 1.0](https://opendatacommons.org/licenses/by/1-0/). Contains information from Sleep-EDF Expanded, made available under ODC-By. Credit: Bob Kemp and the Sleep-EDF contributors; see the original dataset for its requested citations.

## Observed results

All 153 sleep-cassette hypnograms (78 participant identifiers) passed, importing 22,133 observations. Maximum absolute difference between the service's summed sleep duration and direct sums of expert annotations: **0 seconds**. The per-file URLs, official SHA-256 checksums, counts and checks are in `results.json`.

Each recording gets an isolated disposable database. Checks cover import, aggregation, insufficient personal history, duplicate import, a correction and restoration, export, deletion and invalidation of previously generated exports. Subjects are never pooled to manufacture a personal baseline. Wake, movement and unscored annotations do not become sleep.

This is a data-pipeline evaluation, **not sleep-classification accuracy**. Expert labels are the input, not predictions. No waveforms were classified, model trained, clinical outcomes evaluated, Oura comparison performed, or device consent/background behavior tested. EDF does not specify timezone; UTC is assigned consistently for these aggregation checks. The study does not establish longitudinal baseline or causal-effect validity.

## Reproduce

From the public repository root:

```sh
uv run --extra dev --with pyedflib==0.1.42 python research/sleep-edf/evaluate.py --recordings 153
uv run --with pyedflib==0.1.42 python research/sleep-edf/build_demo.py
```

The evaluator downloads the official checksum manifest and annotation files, verifies their hashes, and stores raw files under ignored `.cache/sleep-edf/`. No ages, sex or other demographic headers are extracted. Network failures or mismatched checksums fail the run rather than manufacture a pass.

The public `/demo` contains only two annotation excerpts, with elapsed times replacing calendar dates. Its source hashes and attribution are embedded in `demo-data.json`. Corrections are an in-memory UI exercise; they do not modify the published dataset or any workspace. This data excerpt retains its ODC-By license separately from Apache-2.0 code.
