"""Controlled record corrections through the public API and persistent worker."""

import argparse
import hashlib
import json
import platform
import random
import statistics
import subprocess
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from somafold.adapters.sqlite import SQLiteRepository
from somafold.api import create_app
from somafold.core.analysis import BaselineAnalyst, TemplateExplainer
from somafold.core.service import HealthService

HERE = Path(__file__).resolve().parent


class Clock:
    def now(self):
        return datetime(2026, 12, 6, 12, tzinfo=UTC)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    protocol = json.loads((HERE / "protocol.json").read_text())
    report = {
        "protocol_sha256": hashlib.sha256((HERE / "protocol.json").read_bytes()).hexdigest(),
        "source_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "platform": platform.platform(),
        "scope": protocol["limitations"],
        "rows": [],
    }
    for seed in protocol["seeds"]:
        for metric in protocol["metrics"]:
            result = {"seed": seed, "metric": metric, "corrections": []}
            try:
                with tempfile.TemporaryDirectory() as tmp:
                    clock = Clock()
                    service = HealthService(
                        SQLiteRepository(Path(tmp) / "health.db"),
                        BaselineAnalyst(),
                        TemplateExplainer(),
                        clock,
                    )
                    client = TestClient(create_app(service, {"audit-" + "x" * 32: "owner"}))
                    client.headers["Authorization"] = "Bearer audit-" + "x" * 32

                    def write(path, body=None, client=client, **headers):
                        return client.post(
                            path, json=body, headers={"Idempotency-Key": uuid4().hex, **headers}
                        )

                    def drain(service=service):
                        for _ in range(100):
                            if not service.work_once():
                                return
                        raise RuntimeError("worker did not drain")

                    sid = write("/v1/sources", {"name": "Synthetic correction study"}).json()["id"]
                    rng = random.Random(seed)
                    inputs = []
                    truth = {}
                    initial = {}
                    for day in range(1, 29):
                        date = (clock.now() - timedelta(days=day)).date()
                        end = datetime.combine(date, datetime.min.time(), tzinfo=UTC) + timedelta(hours=8)
                        value = (
                            6 + rng.randrange(9) / 4
                            if metric == "sleep.interval"
                            else 4000 + rng.randrange(4000)
                            if metric == "activity.steps"
                            else 55 + rng.randrange(15)
                        )
                        original = (
                            value
                            + (
                                2
                                if metric == "sleep.interval"
                                else 2000
                                if metric == "activity.steps"
                                else 10
                            )
                            if day in protocol["correction_days"]
                            else value
                        )
                        truth[str(day)] = value
                        initial[str(day)] = original
                        row = {
                            "source_id": sid,
                            "external_id": str(day),
                            "source_version": "1",
                            "metric_key": metric,
                            "timezone": "UTC",
                            "recorded_at": end.isoformat(),
                            "origin_kind": "synthetic",
                            "quality": "valid",
                            "event_start": end.isoformat(),
                            "event_end": None,
                            "value": original,
                            "unit": "bpm",
                            "category": None,
                        }
                        if metric == "sleep.interval":
                            row.update(
                                event_start=(end - timedelta(hours=original)).isoformat(),
                                event_end=end.isoformat(),
                                value=None,
                                unit=None,
                                category="asleep",
                            )
                        if metric == "activity.steps":
                            start = datetime.combine(date, datetime.min.time(), tzinfo=UTC)
                            row.update(
                                event_start=start.isoformat(),
                                event_end=(start + timedelta(days=1)).isoformat(),
                                unit="count",
                            )
                        inputs.append(row)

                    def ingest(sid=sid, inputs=inputs):
                        staged = write("/v1/imports", {"source_id": sid, "observations": inputs})
                        if staged.status_code != 201 or staged.json()["status"] != "validated":
                            raise RuntimeError(staged.text)
                        return write("/v1/imports/" + staged.json()["id"] + "/commit")

                    first = ingest()
                    result["inserted"] = first.json().get("inserted")
                    drain()
                    result["duplicate_delivery"] = ingest().json()
                    drain()
                    frozen = client.get("/v1/state").json()["metrics"][0]
                    result["frozen_recent_median"] = frozen["recent_median"]
                    result["frozen_daily"] = frozen["daily"]
                    original_rows = {
                        r["data"]["external_id"]: r for r in client.get("/v1/observations").json()["items"]
                    }
                    current = initial.copy()
                    for day in protocol["correction_days"]:
                        old = original_rows[str(day)]
                        replacement = dict(old["data"])
                        replacement["origin_kind"] = "self_report"
                        if metric == "sleep.interval":
                            replacement["event_start"] = (
                                datetime.fromisoformat(replacement["event_end"])
                                - timedelta(hours=truth[str(day)])
                            ).isoformat()
                        else:
                            replacement["value"] = truth[str(day)]
                        response = write(
                            "/v1/observations/" + old["id"] + "/revisions",
                            {
                                "replacement": replacement,
                                "reason": "Controlled correction to known synthetic reference",
                            },
                            **{"If-Match": "1"},
                        )
                        stale = client.get("/v1/state").json()["status"]
                        replay = write(
                            "/v1/observations/" + old["id"] + "/revisions",
                            {"replacement": replacement, "reason": "Stale writer control"},
                            **{"If-Match": "1"},
                        )
                        drain()
                        state = client.get("/v1/state").json()
                        actual = state["metrics"][0]
                        current[str(day)] = truth[str(day)]
                        expected_daily = {
                            str((clock.now() - timedelta(days=int(k))).date()): v for k, v in current.items()
                        }
                        daily = {v["date"]: v["value"] for v in actual["daily"]}
                        max_error = max(
                            abs(daily.get(k, float("inf")) - v) for k, v in expected_daily.items()
                        )
                        preserved = next(
                            r for r in client.get("/v1/observations").json()["items"] if r["id"] == old["id"]
                        )
                        expected_recent = statistics.median(current[str(d)] for d in range(1, 7))
                        result["corrections"].append(
                            {
                                "day": day,
                                "response_status": response.status_code,
                                "response_body": response.json(),
                                "state_before_worker": stale,
                                "stale_revision_status": replay.status_code,
                                "max_daily_absolute_error": max_error,
                                "original_preserved": preserved["data"] == old["data"],
                                "override_matches": preserved["override"] == replacement,
                                "expected_recent_median": expected_recent,
                                "actual_recent_median": actual["recent_median"],
                                "recent_median_absolute_error": abs(
                                    actual["recent_median"] - expected_recent
                                ),
                                "frozen_summary_absolute_error": abs(
                                    frozen["recent_median"] - expected_recent
                                ),
                                "daily": actual["daily"],
                            }
                        )
                    result["known_reference"] = truth
                    result["initial_records"] = inputs
            except Exception as error:
                result["execution_error"] = repr(error)
            report["rows"].append(result)
            (args.out / "results.json").write_text(json.dumps(report, indent=2) + "\n")
            print(seed, metric, len(result["corrections"]), result.get("execution_error", ""), flush=True)


if __name__ == "__main__":
    main()
