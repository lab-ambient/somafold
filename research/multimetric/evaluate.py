"""Public-data pipeline agreement, not sensor accuracy. All services use disposable storage."""

import csv
import hashlib
import json
import math
import statistics
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.request import urlopen
from uuid import uuid4

import numpy as np
import wfdb
from fastapi.testclient import TestClient

from somafold.adapters.ingest import convert
from somafold.adapters.sqlite import SQLiteRepository
from somafold.api import create_app
from somafold.core.analysis import BaselineAnalyst, TemplateExplainer
from somafold.core.service import HealthService

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).parent
BASE = "https://physionet.org/files/fantasia/1.0.0/"
UNITS = {
    "activity.steps": "count",
    "heart.resting_rate": "bpm",
    "heart.hrv_sdnn": "ms",
    "heart.hrv_rmssd": "ms",
    "diary.energy": "ordinal_1_5",
    "diary.note": None,
}


class Clock:
    def __init__(self, now):
        self.value = now

    def now(self):
        return self.value


def evaluate_rows(rows, references):
    """Send staged imports through the public API, then compare daily values with an independent oracle."""
    now = max(datetime.fromisoformat(r["event_start"]) for r in rows) + timedelta(days=1)
    with tempfile.TemporaryDirectory(prefix="somafold-multimetric-") as tmp:
        service = HealthService(
            SQLiteRepository(Path(tmp) / "eval.db"), BaselineAnalyst(), TemplateExplainer(), Clock(now)
        )
        client = TestClient(
            create_app(service, {"evaluation-only-credential-not-for-deployment": "research"})
        )
        client.headers["Authorization"] = "Bearer evaluation-only-credential-not-for-deployment"

        def write(path, body=None):
            response = client.post(path, json=body, headers={"Idempotency-Key": uuid4().hex})
            assert response.is_success, (path, response.status_code, response.text)
            return response.json()

        sid = write("/v1/sources", {"name": "Isolated research record", "kind": "compatible"})["id"]
        for row in rows:
            row["source_id"] = sid
        for offset in range(0, len(rows), 1000):
            batch = rows[offset : offset + 1000]
            preview = write("/v1/imports", {"source_id": sid, "observations": batch})
            assert preview["status"] == "validated"
            assert write(f"/v1/imports/{preview['id']}/commit")["inserted"] == len(batch)
        for _ in range(100):
            if not service.work_once():
                break
        else:
            raise AssertionError("Worker did not settle")
        state = client.get("/v1/state").json()
        actual = {(m["metric_key"], d["date"]): d["value"] for m in state["metrics"] for d in m["daily"]}
        assert set(actual) == set(references), "Missing or extra computed days"
        for key, expected in references.items():
            assert abs(actual[key] - expected) < 1e-8, (key, actual[key], expected)
        # Delivery retry must not double-count a day.
        preview = write("/v1/imports", {"source_id": sid, "observations": rows[:1000]})
        assert write(f"/v1/imports/{preview['id']}/commit")["inserted"] == 0
        stored = service.read("research", "observations")
        assert len(stored) == len(rows)
        for original in rows:
            if original["metric_key"] == "diary.note":
                assert any(r["data"]["value"] == original["value"] for r in stored)
        write("/v1/deletion-requests", {"confirm": "DELETE"})
        assert client.get("/v1/observations").json()["total"] == 0
        assert service.read("research", "observations") == []
        return actual


def row(metric, day, value, index, device):
    start = day.isoformat()
    return {
        "source_id": "research",
        "external_id": str(index),
        "metric_key": metric,
        "event_start": start,
        "event_end": (day + timedelta(days=1)).isoformat() if metric == "activity.steps" else None,
        "recorded_at": start,
        "timezone": "UTC",
        "origin_kind": "self_report" if metric.startswith("diary.") else "device_derived",
        "quality": "unknown",
        "value": value,
        "unit": UNITS[metric],
        "device_model": device,
        "algorithm_version": "public-record-map-1",
    }


def fantasia():
    cache = ROOT / ".cache/fantasia"
    cache.mkdir(parents=True, exist_ok=True)
    manifest = urlopen(BASE + "SHA256SUMS.txt", timeout=30).read().decode()
    hashes = {line.split()[1].lstrip("*"): line.split()[0] for line in manifest.splitlines()}
    records = urlopen(BASE + "RECORDS", timeout=30).read().decode().split()

    def fetch(name):
        file = cache / name
        if not file.exists():
            file.write_bytes(urlopen(BASE + name, timeout=30).read())
        assert hashlib.sha256(file.read_bytes()).hexdigest() == hashes[name], name

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(fetch, [r + ext for r in records for ext in (".hea", ".ecg")]))
    results = []
    derivation_errors = []
    windows_count = 0
    intervals_count = 0
    omitted = 0
    for record in records:
        annotation = wfdb.rdann(str(cache / record), "ecg")
        header = wfdb.rdheader(str(cache / record))
        fs = header.fs
        samples = annotation.sample
        symbols = annotation.symbol
        buckets = defaultdict(list)
        for i in range(1, len(samples)):
            # Normal-to-normal intervals only. Do not bridge an abnormal beat or a 5-minute boundary.
            window = int(samples[i] // (300 * fs))
            if symbols[i] != "N" or symbols[i - 1] != "N" or int(samples[i - 1] // (300 * fs)) != window:
                omitted += 1
                continue
            buckets[window].append((i, (int(samples[i]) - int(samples[i - 1])) * 1000 / fs))
        observations = []
        ref = defaultdict(list)
        for window, entries in sorted(buckets.items()):
            if len(entries) < 3 or (window + 1) * 300 * fs > header.sig_len:
                continue
            rr = [v for _, v in entries]
            diff = [rr[j] - rr[j - 1] for j in range(1, len(rr)) if entries[j][0] == entries[j - 1][0] + 1]
            if not diff:
                continue
            py = {
                "heart.resting_rate": statistics.mean(60000 / v for v in rr),
                "heart.hrv_sdnn": statistics.stdev(rr),
                "heart.hrv_rmssd": math.sqrt(statistics.mean(d * d for d in diff)),
            }
            independent = {
                "heart.resting_rate": float(np.mean(60000 / np.array(rr))),
                "heart.hrv_sdnn": float(np.std(rr, ddof=1)),
                "heart.hrv_rmssd": float(np.sqrt(np.mean(np.square(diff)))),
            }
            for key, value in py.items():
                derivation_errors.append(abs(value - independent[key]))
                assert abs(value - independent[key]) < 1e-8
                day = datetime(2000, 1, 1, tzinfo=UTC) + timedelta(seconds=window * 300)
                observations.append(
                    row(key, day, value, f"{window}:{key}", "Fantasia verified ECG annotations")
                )
                ref[(key, "2000-01-01")].append(independent[key])
            windows_count += 1
            intervals_count += len(rr)
        references = {key: float(np.median(values)) for key, values in ref.items()}
        actual = evaluate_rows(observations, references)
        for (key, date), expected in references.items():
            results.append(
                {
                    "dataset": "Fantasia",
                    "case": record,
                    "metric": key,
                    "reference": expected,
                    "actual": actual[(key, date)],
                    "unit": UNITS[key],
                }
            )
    provenance = {
        "dataset": "Fantasia",
        "source": "https://physionet.org/content/fantasia/1.0.0/",
        "license": "ODC-By-1.0",
        "recordings": len(records),
        "five_minute_windows": windows_count,
        "nn_intervals": intervals_count,
        "omitted_pairs": omitted,
        "derivation_max_error": max(derivation_errors),
        "files": {
            name: hashes[name]
            for name in hashes
            if name in {r + e for r in records for e in (".hea", ".ecg")}
        },
    }
    return results, provenance


def lifesnaps():
    cache = ROOT / ".cache/lifesnaps"
    provenance = json.loads((cache / "provenance.json").read_text())
    payload = (cache / "daily.csv").read_bytes()
    assert hashlib.sha256(payload).hexdigest() == provenance["member_sha256"]
    subjects = defaultdict(list)
    seen = set()
    for item in csv.DictReader(payload.decode().splitlines()):
        assert (item["id"], item["date"]) not in seen
        seen.add((item["id"], item["date"]))
        subjects[item["id"]].append(item)
    results = []
    missing = defaultdict(int)
    counts = defaultdict(int)
    mapping = {"steps": "activity.steps", "resting_hr": "heart.resting_rate", "rmssd": "heart.hrv_rmssd"}
    for person, items in enumerate(subjects.values(), 1):
        observations = []
        references = {}
        for item in items:
            day = datetime.fromisoformat(item["date"]).replace(tzinfo=UTC)
            for column, metric in mapping.items():
                text = item[column]
                if not text or not math.isfinite(float(text)):
                    missing[metric] += 1
                    continue
                value = float(text)
                counts[metric] += 1
                observations.append(
                    row(metric, day, value, f"{day.date()}:{metric}", "LifeSnaps published Fitbit records")
                )
                references[(metric, str(day.date()))] = value
        if not observations:
            continue
        actual = evaluate_rows(observations, references)
        for (metric, day), expected in references.items():
            results.append(
                {
                    "dataset": "LifeSnaps",
                    "case": f"P{person:02d} / day {1 + (datetime.fromisoformat(day) - datetime.fromisoformat(items[0]['date'])).days}",
                    "metric": metric,
                    "reference": expected,
                    "actual": actual[(metric, day)],
                    "unit": UNITS[metric],
                }
            )
    return results, {
        **provenance,
        "participants": len(subjects),
        "input_days": len(seen),
        "nonmissing_records": dict(counts),
        "missing_excluded": dict(missing),
    }


def self_report():
    values = [1, 2, 3, 4, 5, 2, 4]
    rows = []
    refs = {}
    for index, value in enumerate(values):
        day = datetime(2000, 1, 1, tzinfo=UTC) + timedelta(days=index)
        rows.append(row("diary.energy", day, value, f"energy-{index}", "Synthetic contract fixture"))
        rows.append(
            row(
                "diary.note",
                day,
                f"Fixture note {index}: café & <not HTML>",
                f"note-{index}",
                "Synthetic contract fixture",
            )
        )
        for r in rows[-2:]:
            r["origin_kind"] = "synthetic"
        refs[("diary.energy", str(day.date()))] = value
    actual = evaluate_rows(rows, refs)
    return [
        {
            "dataset": "Synthetic contract fixture",
            "case": f"Case {i + 1}",
            "metric": "diary.energy",
            "reference": v,
            "actual": actual[("diary.energy", str(datetime(2000, 1, 1).date() + timedelta(days=i)))],
            "unit": "ordinal_1_5",
        }
        for i, v in enumerate(values)
    ], {
        "notes_exact_roundtrip": 7,
        "energy_cases": 7,
        "scope": "Storage and ordinal aggregation only; no objective ground truth for subjective energy.",
    }


def adapter_checks():
    checks = []
    for value in [0, 1, 35, 70, 125, 10000]:
        for metric, kind, hctype, unit, key in [
            ("activity.steps", "HKQuantityTypeIdentifierStepCount", "StepsRecord", "count", "count"),
            (
                "heart.resting_rate",
                "HKQuantityTypeIdentifierRestingHeartRate",
                "RestingHeartRateRecord",
                "count/min",
                "beatsPerMinute",
            ),
        ]:
            if metric == "heart.resting_rate" and not 1 <= value <= 300:
                continue
            date = "2000-01-01T00:00:00+00:00"
            end = "2000-01-01T01:00:00+00:00"
            apple = {
                "type": kind,
                "value": value,
                "unit": unit,
                "startDate": date,
                "endDate": end,
                "creationDate": end,
                "uuid": str(value),
            }
            android = {
                "recordType": hctype,
                "metadata": {"id": str(value), "lastModifiedTime": end},
                "startTime": date,
                "endTime": end,
                "time": date,
                key: value,
            }
            for adapter, record in [("healthkit-json", apple), ("health-connect-json", android)]:
                mapped = convert(adapter, json.dumps([record]), "fixture", "UTC")
                assert not mapped["errors"]
                assert mapped["observations"][0]["value"] == value
                checks.append({"adapter": adapter, "metric": metric, "value": value})
    apple = {
        "type": "HKQuantityTypeIdentifierHeartRateVariabilitySDNN",
        "value": 0.05,
        "unit": "s",
        "startDate": "2000-01-01T00:00:00Z",
        "endDate": "2000-01-01T00:01:00Z",
    }
    mapped = convert("healthkit-json", json.dumps([apple]), "fixture", "UTC")
    assert mapped["observations"][0]["value"] == 50
    checks.append(
        {"adapter": "healthkit-json", "metric": "heart.hrv_sdnn", "unit_conversion": "0.05 s -> 50 ms"}
    )
    return checks


def main():
    cardiac, cardiac_provenance = fantasia()
    daily, daily_provenance = lifesnaps()
    subjective, subjective_checks = self_report()
    adapters = adapter_checks()
    result = {
        "scope": "Data pipeline and calculation agreement, not sensor or predictive accuracy",
        "fantasia": cardiac_provenance,
        "lifesnaps": daily_provenance,
        "self_report": subjective_checks,
        "adapter_checks": adapters,
        "results": cardiac + daily + subjective,
        "all_passed": True,
    }
    (OUT / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    print(
        json.dumps(
            {
                "fantasia_recordings": cardiac_provenance["recordings"],
                "fantasia_windows": cardiac_provenance["five_minute_windows"],
                "lifesnaps_participants": daily_provenance["participants"],
                "lifesnaps_records": daily_provenance["nonmissing_records"],
                "result_comparisons": len(result["results"]),
                "adapter_checks": len(adapters),
                "all_passed": True,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
