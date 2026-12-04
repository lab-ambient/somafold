"""Publication must faithfully describe the complete, reproducible evaluation."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_published_evidence_matches_full_report():
    report = json.loads((ROOT / "research/multimetric/results.json").read_text())
    site = json.loads((ROOT / "src/somafold/site/validation-data.json").read_text())
    assert len(report["results"]) == 11801
    assert report["all_passed"] is True
    metrics = {m["key"]: m for m in site["metrics"]}
    assert set(metrics) == {
        "sleep.interval",
        "activity.steps",
        "heart.resting_rate",
        "heart.hrv_sdnn",
        "heart.hrv_rmssd",
        "diary.energy",
        "diary.note",
    }
    for key, metric in metrics.items():
        if key in {"sleep.interval", "diary.note"}:
            continue
        cases = [r for r in report["results"] if r["metric"] == key]
        assert metric["cases"] == len(cases)
        assert metric["max_error"] == max(abs(r["reference"] - r["actual"]) for r in cases)
        assert len(metric["points"]) == min(40, len(cases))
    assert metrics["diary.note"]["max_error"] is None
    assert metrics["diary.note"]["points"] == []
    assert "Synthetic" in metrics["diary.energy"]["kind"]
    assert "Synthetic" in metrics["diary.note"]["kind"]
    assert len(site["sources"]) == 3
