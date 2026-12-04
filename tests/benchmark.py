"""Synthetic local throughput measurement, not a service-level guarantee."""

import json
import platform
import statistics
import tempfile
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from somafold.adapters.sqlite import SQLiteRepository
from somafold.api import create_app
from somafold.core.analysis import BaselineAnalyst, TemplateExplainer
from somafold.core.domain import SystemClock
from somafold.core.service import HealthService


def main():
    with tempfile.TemporaryDirectory(prefix="somafold-benchmark-") as folder:
        service = HealthService(
            SQLiteRepository(Path(folder) / "health.db"),
            BaselineAnalyst(),
            TemplateExplainer(),
            SystemClock(),
        )
        token = "synthetic-benchmark-token-" + "x" * 32
        client = TestClient(create_app(service, {token: "test"}))
        client.headers["Authorization"] = f"Bearer {token}"
        source = service.create_source(
            "test", {"name": "Synthetic benchmark", "kind": "synthetic", "priority": 100}, "source"
        )["id"]
        now = datetime.now(UTC)
        started = time.perf_counter()
        for batch in range(10):
            rows = []
            for index in range(batch * 1000, (batch + 1) * 1000):
                timestamp = (now - timedelta(minutes=index + 1)).isoformat()
                rows.append(
                    {
                        "source_id": source,
                        "external_id": str(index),
                        "metric_key": "heart.hrv_rmssd",
                        "event_start": timestamp,
                        "recorded_at": timestamp,
                        "timezone": "UTC",
                        "origin_kind": "synthetic",
                        "value": 40 + index % 20,
                        "unit": "ms",
                        "quality": "valid",
                    }
                )
            staged = service.stage_import("test", source, rows, f"stage-{batch}")
            service.commit_import("test", staged["id"], f"commit-{batch}")
        imported = time.perf_counter() - started
        started = time.perf_counter()
        while service.work_once():
            pass
        recompute = time.perf_counter() - started
        samples = []
        for _ in range(30):
            started = time.perf_counter()
            assert client.get("/v1/state").status_code == 200
            samples.append(time.perf_counter() - started)
        result = {
            "synthetic": True,
            "observations": 10000,
            "platform": platform.system(),
            "architecture": platform.machine(),
            "python": platform.python_version(),
            "import_seconds": round(imported, 3),
            "recompute_seconds": round(recompute, 3),
            "state_in_process_p95_ms": round(statistics.quantiles(samples, n=20)[18] * 1000, 3),
            "note": "Single local synthetic run; not network latency, production SLA or health validation.",
        }
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
