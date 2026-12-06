"""Same Sleep-EDF epochs via direct sync versus durable restart/retry delivery."""

import hashlib
import importlib.util
import json
import platform
import tempfile
import time
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from somafold.adapters.sqlite import SQLiteRepository
from somafold.adapters.sync_outbox import SyncOutbox
from somafold.api import create_app
from somafold.core.analysis import BaselineAnalyst, TemplateExplainer
from somafold.core.service import HealthService

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
spec = importlib.util.spec_from_file_location("streaming", HERE.parent / "streaming-import/run.py")
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
cache = ROOT / ".cache/sleep-edf"
checks = {
    Path(line.split(maxsplit=1)[1]).name: line.split()[0]
    for line in (cache / "SHA256SUMS.txt").read_text().splitlines()
}
result = {
    "platform": platform.platform(),
    "scope": "Delivery equivalence, not health benefit or physical mobile background validation",
    "runs": [],
}
for path in sorted(cache.glob("*Hypnogram.edf"))[:10]:
    rows, _ = study.read_recording(path, checks[path.name])
    entry = {"recording": path.name, "sha256": checks[path.name], "epochs": len(rows), "arms": {}}
    for arm in ("direct_sync", "durable_restart_after_lost_response"):
        with tempfile.TemporaryDirectory() as tmp:
            service = HealthService(
                SQLiteRepository(Path(tmp) / "health.db"),
                BaselineAnalyst(),
                TemplateExplainer(),
                study.Clock(),
            )
            client = TestClient(create_app(service, {"research-" + "x" * 40: "research"}))
            client.headers["Authorization"] = "Bearer research-" + "x" * 40
            sid = client.post(
                "/v1/sources", json={"name": "Public recording"}, headers={"Idempotency-Key": uuid4().hex}
            ).json()["id"]

            def send(method, route, body=None, client=client):
                response = client.request(
                    method, route, json=body, headers={"Idempotency-Key": body["batch_id"]} if body else {}
                )
                assert response.is_success, response.status_code
                return response.status_code, response.json()

            started = time.perf_counter()
            queue = SyncOutbox(Path(tmp) / "queue.db", "http://localhost", sid)
            cursor = None
            batches = 0
            for offset in range(0, len(rows), 1000):
                changes = {
                    "next_cursor": str(offset + 1000),
                    "upserts": [
                        {"observation": {**row, "source_id": sid}} for row in rows[offset : offset + 1000]
                    ],
                }
                if arm == "direct_sync":
                    send(
                        "POST",
                        "/v1/sync/batches",
                        {**changes, "source_id": sid, "batch_id": uuid4().hex, "previous_cursor": cursor},
                    )
                    cursor = changes["next_cursor"]
                else:
                    queue.enqueue(changes)
                batches += 1
            if arm != "direct_sync":

                def lose(method, route, body=None, send=send):
                    response = send(method, route, body)
                    if method == "POST":
                        raise OSError("simulated response loss after server commit")
                    return response

                for i in range(batches):
                    assert queue.step(lose, now=i * 100)["status"] == "retry"
                    queue = SyncOutbox(Path(tmp) / "queue.db", "http://localhost", sid)
                    assert queue.step(send, now=i * 100 + 90)["status"] == "acknowledged"
            seconds = time.perf_counter() - started
            with service.repository.transaction("research") as tx:
                saved = [r["data"] for r in tx.list("observations")]
            for row in saved:
                row.pop("source_id")
            signature = hashlib.sha256(
                json.dumps(sorted(saved, key=lambda r: r["external_id"]), sort_keys=True).encode()
            ).hexdigest()
            entry["arms"][arm] = {
                "records": len(saved),
                "batches": batches,
                "seconds": seconds,
                "content_sha256": signature,
            }
    entry["identical"] = len({a["content_sha256"] for a in entry["arms"].values()}) == 1
    assert entry["identical"]
    result["runs"].append(entry)
    print(path.name, entry["identical"], flush=True)
(HERE / "results.json").write_text(json.dumps(result, indent=2) + "\n")
