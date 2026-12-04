# Health journey

[Open the public timeline](https://lab-ambient.github.io/somafold/demo.html#health-journey) · [Documentation](README.md)

## Surfaces and data boundary

The home page offers a compact, three-metric preview with linked day inspection and week overlay. The Demo and Workspace Overview offer the full timeline, date navigation, metric focus, day inspection and two-week comparison. Content is English; the native date control may use the browser’s locale formatting.

The public preview and Demo use a deterministic **28-day synthetic fixture**, June 1–28, 2026, with sleep, activity, resting heart rate, RMSSD and self-reported energy. Deliberate activity and RMSSD gaps demonstrate incomplete coverage. The label identifies illustrative patterns, not research results or personal records. This fixture is separate from the Demo page’s **Sleep-EDF research walkthrough** and its original/corrected sleep-stage annotations. It is not written into an account.

Workspace consumes the existing authenticated `/v1/state` response; it does not substitute the public fixture. Imported synthetic examples retain a visible synthetic notice. The component reads `status`, `warnings`, and `metrics[]`, where each supported metric supplies `metric_key` and `daily: [{date: "YYYY-MM-DD", value: number}]`. The supported lanes are sleep hours, steps, resting heart rate in bpm, HRV RMSSD and SDNN in ms, and energy on a 1–5 scale. RMSSD and SDNN remain separate; journal text is not a numeric lane. Non-finite or absent daily values are missing, while numeric zero remains a measured value.

The service owns daily aggregation in the workspace timezone. It applies active corrections, excludes invalid/questionable and future observations, selects a source by priority and the latest device/algorithm segment, and excludes synthetic records from a metric when real records exist. Sleep unions overlapping asleep intervals, subtracts awake overlap, groups sessions separated by at most three hours without counting the gaps, and assigns sleep hours to the session’s end date. Steps sum accepted non-overlapping intervals; cross-day intervals need source splitting, and overlapping steps exclude that day. Heart metrics and energy use daily sample medians. The journey consumes these results; it does not reinterpret raw timestamps or combine sources itself.

## Calendar, comparisons and controls

The default window is **14 calendar days ending at the latest available aggregate date**, not necessarily today. Earlier/later buttons move the end date by seven days; the date input is bounded by available history. Missing dates retain calendar positions and break the line. Every lane has an independently labeled zero-based scale, so line heights across different units are not comparable magnitudes.

Selecting a day links every lane to that date. The inspector shows each value and its value seven days earlier. Click the plot or use the native day slider; keyboard arrows move by day and Home/End move to the slider bounds. Metric buttons focus a lane and select its comparison. Pressed state, visible focus, a date-valued slider announcement and a polite inspector region support keyboard inspection. Reduced motion disables the line emphasis transition.

“Compare weeks” aligns the latest seven days with the preceding seven by weekday: solid is latest, dashed is previous. In this mode the full component’s “Hold for previous week” temporarily shows the earlier week and shifts the inspected date back seven days. Press and hold with a pointer, Space or Enter; release, cancel, blur or hide the document to return. The home preview omits the hold and date-navigation controls and the detailed comparison summary.

Each week’s summary is the **median of its recorded daily aggregates**, with its date range and recorded-day count. Partial-week medians remain visible, but a delta appears only with **7/7 recorded days in both weeks**. It is latest median minus previous median, not a percentage, health score or the service’s separate personal-baseline comparison. Incomplete coverage explicitly withholds the change estimate.

## Empty, changed and removed records

With no supported dated values, the component clears its plot, inspector and comparison and shows an import prompt. A historical window can contain gaps without inventing values. `stale`, `recomputing` and `queued` state displays that aggregates await recalculation; retained values are not represented as freshly recomputed. Workspace refreshes the journey from service state after imports and corrections. Deletion followed by refreshed empty state clears the prior display; no synthetic fallback fills it.

## Visual fidelity and evidence

This is an ordinary extension of the incumbent system. `DESIGN.md` and `.impeccable/design.json` are preserved. The journey uses Manrope, porcelain, graphite and slate, pale evidence fields, fine rules, flat surfaces, small controls and warm keyboard focus. It introduces no replacement identity, decorative elevation or generated imagery. The folded-S signature and existing page structure remain the surrounding authority.

Implementation: `src/somafold/web/journey-model.js`, `journey.js`, `journey.css`, Workspace integration in `app.js`/`index.html`, and public integration in `site/index.html`, `site/site.js`, `site/demo.html` and `site/demo.js`. The static exporter includes the shared assets.

Verification reported by the implementing agent: 50 core and 9 Personal Python tests, lint, journey model tests, public and Personal browser checks (imports, corrections, deletion and keyboard controls), responsive checks at 320, 390 and 1440 pixels, and exported static-site browser checks, including the home preview link to the anchored Demo and the existing Sleep-EDF correction interaction. `tests/journey_model.mjs` covers calendar boundaries, zero versus gaps, full and partial coverage and deterministic fixtures; `tests/journey_smoke.mjs` covers keyboard day inspection, overlay, hold/release, metric focus and page overflow. These checks are bounded implementation evidence, not a complete accessibility audit, native device acceptance or clinical validation. Publication is tracked separately; this record does not assert deployment.

The following are complete component captures, not full-page screenshots or design comps. They were rendered from the implementation using synthetic examples; the Workspace images also illustrate fixture data, not real user health records.

| Surface/state | Desktop (1440 viewport) | Mobile (390 viewport) |
| --- | --- | --- |
| Home preview | [Capture](screenshots/journey-home-1440.png) | [Capture](screenshots/journey-home-390.png) |
| Full Demo | [Capture](screenshots/journey-demo-1440.png) | [Capture](screenshots/journey-demo-390.png) |
| Workspace | [Capture](screenshots/journey-workspace-1440.png) | [Capture](screenshots/journey-workspace-390.png) |
| Week comparison | [Capture](screenshots/journey-comparison-1440.png) | [Capture](screenshots/journey-comparison-390.png) |

Additional states: [held previous week](screenshots/journey-held.png) and [incomplete coverage](screenshots/journey-coverage.png). Documentation inspection of the mobile Demo and desktop comparison confirms readable independent scale labels, gaps, wrapped controls, linked readouts and visible coverage within the incumbent visual system.

The finish reviewer returned **disposition: ship** across all five required sections: persistence passed; fidelity matched the incumbent direction; ceiling reached; material_fixes none; keep the explicit data boundary, coverage and restrained evidence presentation.

## Limits

Daily alignment does not establish within-day timing, correlation, causation or a health recommendation. No interpolation, prediction, clinical outcome or sensor accuracy is established. Sparse records can produce partial summaries; the full-coverage gate deliberately prevents a delta from suggesting a complete comparison. The synthetic fixture demonstrates interaction only. Source and correction provenance remain in the existing record and research surfaces rather than being inferred from a line chart.
