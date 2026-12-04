"""Reproducible public-data acceptance. Never opens the live service database."""

import argparse
import hashlib
import json
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.request import urlopen
from uuid import uuid4

import pyedflib
from fastapi.testclient import TestClient

from somafold.adapters.sqlite import SQLiteRepository
from somafold.api import create_app
from somafold.core.analysis import BaselineAnalyst, TemplateExplainer
from somafold.core.service import HealthService

ROOT = Path(__file__).resolve().parents[2]
BASE = "https://physionet.org/files/sleep-edfx/1.0.0/"
CACHE = ROOT / ".cache/sleep-edf"
MAPPING = {
    "Sleep stage W": "awake",
    "Sleep stage 1": "light",
    "Sleep stage 2": "light",
    "Sleep stage 3": "deep",
    "Sleep stage 4": "deep",
    "Sleep stage R": "rem",
}


def fetch(entry):
    expected, relative = entry
    target = CACHE / Path(relative).name
    if not target.exists():
        with urlopen(BASE + relative, timeout=60) as response:
            target.write_bytes(response.read())
    actual = hashlib.sha256(target.read_bytes()).hexdigest()
    if actual != expected:
        raise ValueError(f"Checksum mismatch for {target.name}")
    return target, actual, relative


class Clock:
    def __init__(self, now):
        self.value = now

    def now(self):
        return self.value


def run_file(entry):
    path, checksum, relative = entry
    with pyedflib.EdfReader(str(path)) as reader:
        start = reader.getStartdatetime().replace(tzinfo=UTC)
        onsets, durations, labels = reader.readAnnotations()
    rows, skipped = [], Counter()
    expected_seconds = 0
    for i, (onset, duration, label) in enumerate(zip(onsets, durations, labels, strict=True)):
        if label not in MAPPING or duration <= 0:
            skipped[label] += 1
            continue
        category = MAPPING[label]
        if category != "awake":
            expected_seconds += float(duration)
        rows.append(
            {
                "source_id": "",
                "external_id": f"{path.stem}:{i}",
                "source_version": checksum,
                "metric_key": "sleep.interval",
                "event_start": (start + timedelta(seconds=float(onset))).isoformat(),
                "event_end": (start + timedelta(seconds=float(onset + duration))).isoformat(),
                "recorded_at": (start + timedelta(seconds=float(onset + duration))).isoformat(),
                "timezone": "UTC",
                "origin_kind": "device_derived",
                "quality": "valid",
                "category": category,
                "value": None,
                "unit": None,
                "device_model": "Sleep-EDF expert annotations",
                "algorithm_version": "R&K-annotation-map-1",
            }
        )
    now = max(datetime.fromisoformat(r["event_end"]) for r in rows) + timedelta(hours=1)
    with tempfile.TemporaryDirectory(prefix="somafold-public-eval-") as tmp:
        service = HealthService(
            SQLiteRepository(Path(tmp) / "evaluation.db"), BaselineAnalyst(), TemplateExplainer(), Clock(now)
        )
        client = TestClient(create_app(service, {"public-evaluation-token-not-for-deployment": "research"}))
        client.headers["Authorization"] = "Bearer public-evaluation-token-not-for-deployment"

        def write(endpoint, body=None, key=None, **headers):
            result = client.post(
                endpoint, json=body, headers={"Idempotency-Key": key or uuid4().hex, **headers}
            )
            assert result.is_success, (endpoint, result.status_code, result.text)
            return result.json()

        def drain():
            for _ in range(100):
                if not service.work_once():
                    return
            raise AssertionError("Worker did not settle")

        sid = write("/v1/sources", {"name": "Public research recording", "kind": "compatible"})["id"]
        for row in rows:
            row["source_id"] = sid
        assert len(rows) <= 1000
        preview = write("/v1/imports", {"source_id": sid, "observations": rows})
        assert preview["status"] == "validated"
        receipt = write(f"/v1/imports/{preview['id']}/commit")
        assert receipt["inserted"] == len(rows)
        drain()
        state = client.get("/v1/state").json()
        metric = state["metrics"][0]
        actual_seconds = sum(day["value"] * 3600 for day in metric["daily"])
        assert abs(actual_seconds - expected_seconds) < 0.01, (path.name, actual_seconds, expected_seconds)
        assert metric["status"] == "insufficient_data"
        duplicate = write("/v1/imports", {"source_id": sid, "observations": rows})
        assert write(f"/v1/imports/{duplicate['id']}/commit")["inserted"] == 0
        # Correct one genuinely asleep annotation to awake; original must survive the overlay.
        records = service.read("research", "observations")
        selected = next(r for r in records if r["data"]["category"] in {"light", "deep", "rem"})
        duration = (
            datetime.fromisoformat(selected["data"]["event_end"])
            - datetime.fromisoformat(selected["data"]["event_start"])
        ).total_seconds()
        correction = {**selected["data"], "category": "awake", "origin_kind": "self_report"}
        write(
            f"/v1/observations/{selected['id']}/revisions",
            {"replacement": correction, "reason": "Public-data correction acceptance"},
            **{"If-Match": str(selected["revision"])},
        )
        drain()
        corrected = client.get("/v1/state").json()["metrics"][0]
        corrected_seconds = sum(d["value"] * 3600 for d in corrected["daily"])
        assert abs(corrected_seconds - (expected_seconds - duration)) < 0.01
        write(
            f"/v1/observations/{selected['id']}/revisions",
            {"replacement": None, "reason": "Restore original annotation"},
            **{"If-Match": "2"},
        )
        drain()
        export = write("/v1/exports")
        drain()
        exported = client.get(f"/v1/exports/{export['resource_id']}/download").json()
        assert len(exported["observations"]) == len(rows)
        write("/v1/deletion-requests", {"confirm": "DELETE"})
        assert client.get("/v1/observations").json()["total"] == 0
        assert client.get(f"/v1/exports/{export['resource_id']}/download").status_code != 200
    return {
        "recording": path.stem,
        "subject": path.stem[:5],
        "url": BASE + relative,
        "sha256": checksum,
        "annotation_count": len(labels),
        "imported_observations": len(rows),
        "skipped_annotations": dict(skipped),
        "reference_sleep_seconds": expected_seconds,
        "service_sleep_seconds": round(actual_seconds, 6),
        "absolute_error_seconds": round(abs(actual_seconds - expected_seconds), 6),
        "checks": [
            "import",
            "aggregation",
            "insufficient_history",
            "duplicate",
            "correction",
            "restore",
            "export",
            "deletion",
        ],
        "passed": True,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--recordings", type=int, default=20)
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    manifest = CACHE / "SHA256SUMS.txt"
    if not manifest.exists():
        with urlopen(BASE + "SHA256SUMS.txt", timeout=60) as response:
            manifest.write_bytes(response.read())
    candidates = []
    for line in manifest.read_text().splitlines():
        checksum, path = line.split(maxsplit=1)
        if path.startswith("sleep-cassette/") and path.endswith("-Hypnogram.edf"):
            candidates.append((checksum, path))
    selected = sorted(candidates, key=lambda x: x[1])[: args.recordings]
    with ThreadPoolExecutor(max_workers=4) as pool:
        files = list(pool.map(fetch, selected))
    results = []
    for i, entry in enumerate(files, 1):
        results.append(run_file(entry))
        print(f"{i}/{len(files)} {entry[0].name}: passed", flush=True)
    report = {
        "dataset": "Sleep-EDF Expanded",
        "version": "1.0.0",
        "license": "ODC-By-1.0",
        "source": "https://physionet.org/content/sleep-edfx/1.0.0/",
        "selection": "First N sleep-cassette hypnograms in lexicographic filename order; no outcome-based selection",
        "parser": f"pyedflib {pyedflib.__version__}",
        "timezone_assumption": "EDF has no timezone; UTC assigned consistently for aggregation tests",
        "recordings": len(results),
        "subjects": len({r["subject"] for r in results}),
        "observations": sum(r["imported_observations"] for r in results),
        "maximum_absolute_error_seconds": max(r["absolute_error_seconds"] for r in results),
        "all_passed": all(r["passed"] for r in results),
        "results": results,
        "limitations": [
            "Expert annotations are inputs, not predictions. No sleep-classifier accuracy is measured.",
            "Subjects stay separate; no longitudinal-baseline superiority is established.",
            "Sensor firmware, native permission flows and background delivery are not tested.",
        ],
    }
    output = ROOT / "research/sleep-edf/results.json"
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k not in {"results", "limitations"}}, indent=2))


if __name__ == "__main__":
    main()
