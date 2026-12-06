"""Private disk-spooled, fully preflighted imports through the existing batch API."""

import csv
import hashlib
import json
import tempfile
from contextlib import contextmanager
from pathlib import Path
from urllib import request
from urllib.parse import urlparse

from defusedxml.ElementTree import iterparse

from ..core.domain import DomainError, observation, validate_timezone
from .ingest import apple_record


def records(stream, adapter):
    if adapter == "canonical-csv":
        yield from csv.DictReader(stream)
    else:
        # Remove completed children as well as their payloads: clear() alone retains
        # one empty element per record in the root and is not bounded-memory.
        stack = []
        for event, element in iterparse(stream, events=("start", "end")):
            if event == "start":
                stack.append(element)
            else:
                if element.tag == "Record":
                    yield dict(element.attrib)
                stack.pop()
                element.clear()
                if stack:
                    stack[-1].remove(element)


@contextmanager
def prepare_file(path, adapter, source_id, zone="UTC"):
    """No network writes before every row validates. Temporary files are private.

    The snapshot and normalized spool consume disk proportional to the input;
    memory holds one record. This is not an all-or-nothing server transaction.
    """
    validate_timezone(zone)
    if adapter not in {"canonical-csv", "apple-health-xml"}:
        raise ValueError("Streaming import supports canonical-csv and apple-health-xml")
    with tempfile.TemporaryDirectory(prefix="somafold-import-") as folder:
        snapshot, spool = Path(folder) / "input", Path(folder) / "rows.jsonl"
        checksum = hashlib.sha256()
        with open(path, "rb") as src, snapshot.open("wb") as dst:
            while chunk := src.read(1024 * 1024):
                checksum.update(chunk)
                dst.write(chunk)
        counts = {"input_records": 0, "supported_observations": 0, "skipped_types": {}}
        try:
            with snapshot.open(encoding="utf-8-sig", newline="") as src, spool.open("w") as dst:
                for raw in records(src, adapter):
                    counts["input_records"] += 1
                    if adapter == "canonical-csv":
                        if None in raw:
                            raise ValueError("Extra CSV columns")
                        row = {k: v if v != "" else None for k, v in raw.items()}
                        for key in ("value", "coverage_fraction"):
                            if row.get(key) is not None and not (
                                key == "value" and row.get("metric_key") == "diary.note"
                            ):
                                row[key] = float(row[key])
                        rows = [observation({**row, "source_id": source_id})]
                    else:
                        rows = apple_record(raw, source_id, zone)
                    if not rows:
                        key = str(raw.get("type", "unknown"))[:150]
                        if key not in counts["skipped_types"] and len(counts["skipped_types"]) >= 256:
                            key = "__additional_unsupported_types__"
                        counts["skipped_types"][key] = counts["skipped_types"].get(key, 0) + 1
                    for row in rows:
                        dst.write(json.dumps(row, allow_nan=False) + "\n")
                        counts["supported_observations"] += 1
        except Exception:
            # Never echo parser errors, which can contain private measurements.
            raise DomainError(
                "FILE_PREFLIGHT_FAILED",
                "File validation failed near input record "
                + str(counts["input_records"])
                + "; no batches were sent.",
            ) from None
        yield PreparedFile(spool, checksum.hexdigest(), adapter, source_id, zone, counts)


class PreparedFile:
    def __init__(self, spool, checksum, adapter, source_id, zone, counts):
        self.spool, self.checksum = spool, checksum
        self.adapter, self.source_id, self.zone, self.counts = adapter, source_id, zone, counts

    def batches(self, size):
        if not isinstance(size, int) or isinstance(size, bool) or not 1 <= size <= 1000:
            raise ValueError("Batch size must be between 1 and 1000")
        with self.spool.open() as stream:
            batch = []
            for line in stream:
                batch.append(json.loads(line))
                if len(batch) == size:
                    yield batch
                    batch = []
            if batch:
                yield batch

    def commit(self, post, batch_size=1000, progress=None):
        # Repeating the same command replays server receipts, including a commit
        # whose response was lost. Never skip a batch based on local counters.
        identity = json.dumps(
            ["stream-1", self.checksum, self.adapter, self.source_id, self.zone, batch_size],
            separators=(",", ":"),
        )
        prefix = hashlib.sha256(identity.encode()).hexdigest()
        count = 0
        for index, rows in enumerate(self.batches(batch_size)):
            key = f"file-{prefix}-{index}"
            staged = post("/v1/imports", {"source_id": self.source_id, "observations": rows}, key + "-stage")
            if staged.get("status") not in {"validated", "committed"}:
                raise DomainError(
                    "FILE_BATCH_REJECTED", "A batch was rejected; earlier batches may be committed."
                )
            post("/v1/imports/" + staged["id"] + "/commit", {}, key + "-commit")
            count += len(rows)
            if progress:
                progress({"confirmed_observations": count, "confirmed_batches": index + 1})
        return {**self.counts, "confirmed_observations": count, "input_sha256": self.checksum}


class HTTPImporter:
    def __init__(self, base, token):
        self.base = base.rstrip("/")
        parsed = urlparse(self.base)
        if (
            not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
            or not (
                parsed.scheme == "https"
                or (parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"})
            )
        ):
            raise ValueError("Use a plain HTTPS URL (HTTP is allowed only on loopback)")
        if not token:
            raise ValueError("SOMAFOLD_TOKEN is required to commit")
        self.token = token

        class NoRedirect(request.HTTPRedirectHandler):
            def redirect_request(self, *args, **kwargs):
                return None

        self.opener = request.build_opener(NoRedirect)

    def __call__(self, path, body, key):
        req = request.Request(
            self.base + path,
            data=json.dumps(body).encode(),
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + self.token,
                "Idempotency-Key": key,
            },
        )
        with self.opener.open(req, timeout=60) as response:
            return json.load(response)
