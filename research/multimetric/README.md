# Multi-metric public-data evaluation

This benchmark checks **data preservation and calculation agreement** for every currently supported Somafold metric. It does not evaluate a sensor, a trained model, medical diagnosis, causal inference, or superiority to a wearable. In particular, a zero pipeline error is not “100% health accuracy.”

## What was run

| Metric | Input / independent reference | Scope |
| --- | --- | --- |
| Sleep duration | Sleep-EDF expert hypnograms; 153 recordings, 78 participant IDs | Existing isolated interval-import and duration-aggregation evaluation in `../sleep-edf/` |
| Steps | LifeSnaps published daily Fitbit values, 4,777 nonmissing records | Day-level preservation, aggregation, repeat delivery and deletion; not step-detection accuracy |
| Resting heart rate | 4,422 LifeSnaps daily values and 40 Fantasia resting recordings | Published-value agreement and ECG-annotation-derived numerical checks |
| HRV / SDNN | 40 Fantasia recordings | Normal-to-normal intervals; sample standard deviation, `ddof=1` |
| HRV / RMSSD | 2,475 LifeSnaps daily values and 40 Fantasia recordings | Consecutive normal-to-normal interval differences; no bridging of excluded beats |
| Self-reported energy | Seven synthetic 1–5 fixtures | Ordinal value preservation and aggregation, not objective energy estimation |
| Journal records | Seven synthetic strings with Unicode and markup-like characters | Exact text preservation; notes excluded from numerical comparisons |

`results.json` contains 11,801 numerical comparisons, 21 adapter mapping checks and seven exact note round-trips. All passed in the recorded run. The complete report has per-case reference and service values, hashes, missingness counts and derivation error. The website samples the **first 40 comparisons in report order**, while its counts and maximum errors use the complete report. Samples are not one person's longitudinal series.

## Sources and licenses

- **Fantasia 1.0.0:** https://physionet.org/content/fantasia/1.0.0/ ; DOI https://doi.org/10.13026/C2RG61 ; Open Data Commons Attribution License 1.0. Forty healthy participants rested supine while ECG was recorded; beat annotations were visually verified. Credit Iyengar et al., *Age-related alterations in the fractal scaling of cardiac interbeat interval dynamics*, 1996, and the PhysioNet contributors. Contains information from Fantasia, made available under ODC-By.
- **LifeSnaps, Zenodo record 7229547:** https://doi.org/10.5281/zenodo.7229547 ; CC BY 4.0. Credit the dataset authors Yfantidou, Sofia, Karagianni, Christina, Efstathiou, Stefanos, Vakali, Athena, Palotti, Joao, Giakatos, Dimitrios Panteleimon, Marchioro, Thomas, Kazlouski, Andrei, Ferrari, Elena, Girdzijauskas, Šarūnas and the original publication, *LifeSnaps, a 4-month multi-modal dataset capturing unobtrusive snapshots of our lives in the wild*, https://doi.org/10.1038/s41597-022-01764-x. The source contains 71 participants and 7,410 subject-days. Only steps, resting_hr and rmssd are used; missing values are omitted. These are **vendor-derived observations**, not laboratory ground truth for the sensor.
- Sleep-EDF attribution and licenses remain in `../sleep-edf/README.md` and the repository NOTICE.

Derived public report samples retain these source licenses separately from the code's Apache-2.0 license. Reports replace LifeSnaps source IDs with positional participant labels and calendar dates with relative day numbers. Demographics, questionnaire answers and private user data are not published.

## Method

Each participant/recording gets a fresh SQLite service and worker. Imports go through the public staged-import API in batches of at most 1,000 records. Expected day-level values are calculated separately. Retry deliveries must insert zero additional records. The test deletes the entire subject and verifies that observations disappear. No live workspace is opened.

Fantasia: only consecutive `N` beat pairs within **complete** five-minute windows are used; incomplete windows and windows with fewer than three intervals are excluded. There are 937 accepted windows in the recorded run. For each window, mean instantaneous rate is `mean(60000 / NN_ms)`, SDNN is sample standard deviation and RMSSD is the root mean square of consecutive differences. An excluded annotation breaks the RMSSD difference chain. Python `statistics` calculations are compared with independent NumPy calculations, then the service's daily median is compared with NumPy's median. Windows are not independent participants and are not presented as such. Calendar time is a fixed test anchor because only elapsed timing is used. No physiological range filtering, waveform detection or artifact-correction algorithm is claimed.

LifeSnaps: daily values are mapped into their existing definitions. A daily step total occupies exactly one UTC day. Missing values do not become zeros. The source contains no duplicate participant/date rows; the run asserts this. Vendor HRV is not equated with a new ECG ground-truth experiment. SDNN and RMSSD remain different metrics.

The energy and note fixtures are synthetic because no defensible ground truth maps another survey onto this product's self-reported 1–5 scale. No inferred psychological accuracy score is manufactured.

## Reproduce

From the repository root, using Python 3.12:

```sh
uv run python research/multimetric/fetch_lifesnaps.py
uv run --extra dev --with wfdb==4.3.1 --with numpy==2.4.2 python research/multimetric/evaluate.py
uv run python research/multimetric/build_site.py
```

The LifeSnaps fetcher uses bounded HTTP range requests to extract one CSV from the public archive, checks its ZIP CRC32, verifies its SHA-256 against the committed `lifesnaps-source.json` pin and stores the download provenance. The Fantasia downloader checks official SHA-256 values for all 40 annotation/header pairs; raw ECG waveforms are not downloaded. Raw files stay in ignored `.cache/`. Run the separate Sleep-EDF evaluation first if regenerating all evidence from scratch. Public JSON is a build artifact, not a live accuracy-monitoring endpoint.

## What remains untested

No raw-signal prediction algorithm is currently implemented in Somafold. A future step detector requires paired accelerometry and video/count ground truth, participant-disjoint training/test splits, MAE, bias, MAPE with zero-step handling and uncertainty intervals. [OxWalk](https://ora.ox.ac.uk/objects/uuid:19d3cb34-e2b3-4177-91b6-1bad0e0163e7) is a candidate; its archive was inaccessible (HTTP 403) in this run, so no OxWalk result is claimed. A future sleep classifier requires held-out PSG stages and class-wise agreement, not reusing labels as predictions.

Blood pressure, blood oxygen, glucose, nutrition, menstrual health, stress prediction and disease detection are outside the current canonical metric contract. Their presence in an external dataset does not mean the product supports or validates them. Native consent, real-device sync, background scheduling and sensor accuracy need separate device trials. CI contract tests and compilation are not substitutes.
