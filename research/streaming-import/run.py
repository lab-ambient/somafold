"""Matched importer comparison against unchanged expert annotation intervals."""

import csv
import hashlib
import io
import json
import platform
import tempfile
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pyedflib
from fastapi.testclient import TestClient

from somafold.adapters.file_import import prepare_file
from somafold.adapters.ingest import convert
from somafold.adapters.sqlite import SQLiteRepository
from somafold.api import create_app
from somafold.core.analysis import BaselineAnalyst, TemplateExplainer
from somafold.core.domain import DomainError
from somafold.core.service import HealthService

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MAPPING = {
    "Sleep stage W": "awake",
    "Sleep stage 1": "light",
    "Sleep stage 2": "light",
    "Sleep stage 3": "deep",
    "Sleep stage 4": "deep",
    "Sleep stage R": "rem",
}


class Clock:
    def now(self):
        return datetime(2026, 12, 6, tzinfo=UTC)


def text(rows):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_recording(path, checksum):
    assert sha(path) == checksum
    rows = []
    expert_sleep = 0
    with pyedflib.EdfReader(str(path)) as reader:
        start = reader.getStartdatetime().replace(tzinfo=UTC)
        onsets, durations, labels = reader.readAnnotations()
    for i, (onset, duration, label) in enumerate(zip(onsets, durations, labels, strict=True)):
        if label not in MAPPING or duration <= 0:
            continue
        if MAPPING[label] != "awake":
            expert_sleep += float(duration)
        elapsed = 0
        while elapsed < float(duration):
            span = min(30, float(duration) - elapsed)
            a = start + timedelta(seconds=float(onset) + elapsed)
            b = a + timedelta(seconds=span)
            rows.append(
                dict(
                    source_id="",
                    external_id=f"{path.stem}:{i}:{elapsed}",
                    source_version=checksum,
                    metric_key="sleep.interval",
                    event_start=a.isoformat(),
                    event_end=b.isoformat(),
                    recorded_at=b.isoformat(),
                    timezone="UTC",
                    origin_kind="device_derived",
                    quality="valid",
                    category=MAPPING[label],
                    value=None,
                    unit=None,
                    device_model="Sleep-EDF expert annotations",
                    algorithm_version="interval-epoch-map-1",
                )
            )
            elapsed += span
    return rows, expert_sleep


def run(path, checksum):
    rows, expert_sleep = read_recording(path, checksum)
    record = {
        "source": path.name,
        "sha256": checksum,
        "epochs": len(rows),
        "expert_sleep_seconds": expert_sleep,
        "arms": {},
    }
    signatures = []
    for arm in ["manual_chunks", "streaming", "streaming_lost_response"]:
        with tempfile.TemporaryDirectory() as tmp:
            service = HealthService(
                SQLiteRepository(Path(tmp) / "db"), BaselineAnalyst(), TemplateExplainer(), Clock()
            )
            client = TestClient(create_app(service, {"research-token-" + "x" * 32: "research"}))
            client.headers["Authorization"] = "Bearer research-token-" + "x" * 32

            def post(route, body, key=None, client=client):
                response = client.post(route, json=body, headers={"Idempotency-Key": key or uuid4().hex})
                assert response.is_success, (route, response.status_code)
                return response.json()

            sid = post("/v1/sources", {"name": "One public recording"})["id"]
            file = Path(tmp) / "recording.csv"
            file.write_text(text(rows))
            if arm == "manual_chunks":
                try:
                    convert("canonical-csv", file.read_text(), sid, "UTC")
                except DomainError as exc:
                    record["whole_file_refused"] = exc.code == "ADAPTER_LIMIT"
                else:
                    record["whole_file_refused"] = False
            started = time.perf_counter()
            if arm == "manual_chunks":
                # Correct baseline: parse CSV, split at record boundaries, use the
                # same existing converter and API, with no crippled validation.
                parsed = list(csv.DictReader(file.open()))
                for index in range(0, len(parsed), 1000):
                    preview = convert("canonical-csv", text(parsed[index : index + 1000]), sid, "UTC")
                    assert not preview["errors"]
                    staged = post("/v1/imports", {"source_id": sid, "observations": preview["observations"]})
                    post("/v1/imports/" + staged["id"] + "/commit", {})
            else:
                if arm == "streaming_lost_response":

                    def dropped(route, body, key):
                        value = post(route, body, key)
                        if route.endswith("/commit"):
                            raise ConnectionError("injected lost response")
                        return value

                    try:
                        with prepare_file(file, "canonical-csv", sid) as prepared:
                            prepared.commit(dropped)
                    except ConnectionError:
                        pass
                    else:
                        raise AssertionError("fault did not trigger")
                with prepare_file(file, "canonical-csv", sid) as prepared:
                    prepared.commit(post)
            seconds = time.perf_counter() - started
            with service.repository.transaction("research") as tx:
                saved = [r["data"] for r in tx.list("observations")]
                imports = len(tx.list("imports"))
            actual = sum(
                (
                    datetime.fromisoformat(r["event_end"]) - datetime.fromisoformat(r["event_start"])
                ).total_seconds()
                for r in saved
                if r["category"] != "awake"
            )
            for r in saved:
                r.pop("source_id")
            signature = hashlib.sha256(
                json.dumps(sorted(saved, key=lambda r: r["external_id"]), sort_keys=True).encode()
            ).hexdigest()
            signatures.append(signature)
            record["arms"][arm] = {
                "seconds": seconds,
                "stored_records": len(saved),
                "imports": imports,
                "sleep_seconds": actual,
                "content_sha256_excluding_source_id": signature,
            }
            assert len(saved) == len(rows) and abs(actual - expert_sleep) < 1e-6
    record["content_identical"] = len(set(signatures)) == 1
    assert record["content_identical"]
    return record


def main():
    cache = ROOT / ".cache/sleep-edf"
    checks = {
        Path(line.split(maxsplit=1)[1]).name: line.split()[0]
        for line in (cache / "SHA256SUMS.txt").read_text().splitlines()
    }
    result = {
        "protocol_sha256": sha(HERE / "protocol.json"),
        "platform": platform.platform(),
        "pyedflib": pyedflib.__version__,
        "runs": [],
    }
    assert not (HERE / "results.json").exists()
    for path in sorted(cache.glob("*Hypnogram.edf"))[:10]:
        entry = run(path, checks[path.name])
        result["runs"].append(entry)
        print(path.name, entry["epochs"], flush=True)
    (HERE / "results.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
