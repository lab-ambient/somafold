from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from somafold.adapters.sqlite import SQLiteRepository
from somafold.api import create_app
from somafold.core.analysis import BaselineAnalyst, TemplateExplainer
from somafold.core.service import HealthService

TOKEN = "owner-test-token-" + "x" * 32
OTHER_TOKEN = "other-test-token-" + "y" * 32


class Clock:
    def __init__(self):
        self.value = datetime(2026, 12, 3, 12, tzinfo=UTC)

    def now(self):
        return self.value


@pytest.fixture
def env(tmp_path):
    clock = Clock()
    repo = SQLiteRepository(tmp_path / "health.db")
    service = HealthService(repo, BaselineAnalyst(), TemplateExplainer(), clock)
    client = TestClient(create_app(service, {TOKEN: "owner", OTHER_TOKEN: "other"}))
    client.headers["Authorization"] = f"Bearer {TOKEN}"
    return client, service, clock


def write(client, path, body=None, method="POST", key=None, **headers):
    return client.request(method, path, json=body, headers={"Idempotency-Key": key or uuid4().hex, **headers})


def source(client, name="Own device"):
    response = write(client, "/v1/sources", {"name": name})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def row(source_id, day=1, metric="sleep.interval", **extra):
    end = datetime(2026, 12, 3, 8, tzinfo=UTC) - timedelta(days=day)
    start = end - timedelta(hours=7)
    result = {
        "source_id": source_id,
        "external_id": f"{metric}-{day}",
        "source_version": "1",
        "metric_key": metric,
        "event_start": start.isoformat(),
        "event_end": end.isoformat(),
        "timezone": "UTC",
        "recorded_at": end.isoformat(),
        "origin_kind": "synthetic",
        "value": None,
        "unit": None,
        "category": "asleep",
        "quality": "valid",
    }
    if metric != "sleep.interval":
        result.update(category=None, value=50, unit="ms", event_end=None)
    result.update(extra)
    return result


def ingest(client, source_id, rows):
    staged = write(client, "/v1/imports", {"source_id": source_id, "observations": rows})
    assert staged.status_code == 201, staged.text
    assert staged.json()["status"] == "validated", staged.text
    committed = write(client, f"/v1/imports/{staged.json()['id']}/commit")
    assert committed.status_code == 202, committed.text
    return committed.json()


def drain(service):
    for _ in range(100):
        if not service.work_once():
            return
    raise AssertionError("Worker did not drain")
