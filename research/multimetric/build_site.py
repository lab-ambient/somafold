"""Publish a bounded, attributed evaluation sample, without IDs or original calendar dates."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
report = json.loads((ROOT / "research/multimetric/results.json").read_text())
sleep = json.loads((ROOT / "research/sleep-edf/results.json").read_text())
labels = {
    "activity.steps": "Steps",
    "heart.resting_rate": "Resting heart rate",
    "heart.hrv_sdnn": "HRV · SDNN",
    "heart.hrv_rmssd": "HRV · RMSSD",
    "diary.energy": "Self-reported energy",
}
metrics = [
    {
        "key": "sleep.interval",
        "name": "Sleep duration",
        "unit": "seconds",
        "kind": "Public annotations",
        "datasets": ["Sleep-EDF Expanded"],
        "cases": sleep["recordings"],
        "participants": "78 participant IDs",
        "max_error": sleep["maximum_absolute_error_seconds"],
        "method": "Sum expert-labeled sleep intervals and compare the service total with a direct duration sum. Each recording is isolated.",
        "limit": "Expert stages are inputs, not model predictions. This does not measure sleep-stage classification accuracy.",
        "points": [
            {
                "label": r["recording"],
                "reference": r["reference_sleep_seconds"],
                "actual": r["service_sleep_seconds"],
                "dataset": "Sleep-EDF",
            }
            for r in sleep["results"][:40]
        ],
    }
]
for key, name in labels.items():
    results = [r for r in report["results"] if r["metric"] == key]
    public = key != "diary.energy"
    metrics.append(
        {
            "key": key,
            "name": name,
            "unit": results[0]["unit"],
            "kind": "Public data" if public else "Synthetic contract test",
            "datasets": list(dict.fromkeys(r["dataset"] for r in results)),
            "cases": len(results),
            "participants": (
                "40 Fantasia recordings"
                if key == "heart.hrv_sdnn"
                else "71 LifeSnaps participants; 40 Fantasia recordings"
                if key in {"heart.resting_rate", "heart.hrv_rmssd"}
                else "71 LifeSnaps participants"
                if key == "activity.steps"
                else "No human participants"
            ),
            "max_error": max(abs(r["actual"] - r["reference"]) for r in results),
            "method": (
                "Compare published daily step counts with service day totals. Missing records stay missing; duplicate delivery must not increase the total."
                if key == "activity.steps"
                else "Compare five-minute NN-interval sample standard deviations with NumPy (ddof=1), then check the service daily median."
                if key == "heart.hrv_sdnn"
                else "Compare published daily values with service aggregates. Fantasia uses verified NN intervals in complete five-minute windows; independently calculated reference values check both formulas and daily medians."
                if public
                else "Round-trip known 1–5 fixture values and check ordinal aggregation. No mapping from another questionnaire is invented."
            ),
            "limit": (
                "Published device values or verified beat annotations are inputs. Sensor measurement accuracy and predictive validity have not been benchmarked."
                if public
                else "Self-reported energy has no objective target in this test. An exact round-trip is not a psychological or clinical accuracy score."
            ),
            "points": [
                {
                    "label": r["case"],
                    "reference": r["reference"],
                    "actual": r["actual"],
                    "dataset": r["dataset"],
                }
                for r in results[:40]
            ],
        }
    )
metrics.append(
    {
        "key": "diary.note",
        "name": "Journal records",
        "unit": "text",
        "kind": "Synthetic contract test",
        "datasets": ["Synthetic contract fixture"],
        "cases": 7,
        "participants": "No human participants",
        "max_error": None,
        "method": "Exact text round-trip through import and storage, including Unicode and markup-like characters. Diary notes remain outside numeric health comparisons.",
        "limit": "No sentiment analysis, diagnosis, or interpretation model is evaluated.",
        "points": [],
    }
)
payload = {
    "version": "multimetric-1",
    "scope": "Pipeline agreement, not prediction accuracy",
    "metrics": metrics,
    "sources": [
        {"name": "Sleep-EDF Expanded 1.0.0", "url": sleep["source"], "license": sleep["license"]},
        {"name": "Fantasia 1.0.0", "url": report["fantasia"]["source"], "license": "ODC-By-1.0"},
        {"name": "LifeSnaps · Zenodo 7229547", "url": report["lifesnaps"]["source"], "license": "CC-BY-4.0"},
    ],
    "adapter_checks": len(report["adapter_checks"]),
    "report_url": "https://github.com/lab-ambient/somafold/tree/main/research/multimetric",
    "not_evaluated": [
        "Blood pressure",
        "Blood oxygen",
        "Glucose",
        "Nutrition",
        "Menstrual health",
        "Stress prediction",
        "Disease detection",
    ],
}
(ROOT / "src/somafold/site/validation-data.json").write_text(json.dumps(payload, indent=2) + "\n")
print("Published seven metric evidence summaries and bounded case samples.")
