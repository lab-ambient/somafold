"""Source-neutral connector example. No HealthKit, platform SDK or runtime dependency.

SOMAFOLD_CONNECTOR_TOKEN=<source token> python3 examples/push_observations.py \
  --source <source_id> --file observations.json --batch <stable_batch_id> --cursor <next_cursor>

Persist batch ID, payload and previous cursor on the producer until acknowledged.
This script reads a durable local outbox file, retaining it after success for your retention policy.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8765")
    parser.add_argument("--source", required=True)
    parser.add_argument("--file", required=True)
    parser.add_argument("--batch", required=True)
    parser.add_argument("--cursor", required=True)
    args = parser.parse_args()
    parsed = urlparse(args.base_url)
    if parsed.scheme != "https" and parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
        parser.error("Non-local connectors require HTTPS")
    token = os.environ.get("SOMAFOLD_CONNECTOR_TOKEN")
    if not token:
        parser.error("Set SOMAFOLD_CONNECTOR_TOKEN; never pass credentials as command-line arguments")
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    source_file = Path(args.file)
    batch_hash = hashlib.sha256(args.batch.encode()).hexdigest()[:24]
    outbox = source_file.with_name(source_file.name + f".{batch_hash}.outbox.json")
    if not outbox.exists():
        with urlopen(
            Request(
                args.base_url + "/v1/sync/status?" + urlencode({"source_id": args.source}), headers=headers
            ),
            timeout=20,
        ) as response:
            status = json.load(response)
        rows = json.loads(source_file.read_text())
        if not isinstance(rows, list):
            parser.error("Input must be a canonical observation array")
        payload = {
            "source_id": args.source,
            "batch_id": args.batch,
            "previous_cursor": status["cursor"],
            "next_cursor": args.cursor,
            "upserts": [{"observation": {**r, "source_id": args.source}} for r in rows],
            "deletions": [],
        }
        fd = os.open(outbox, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w") as stream:
            json.dump(payload, stream)
    payload = outbox.read_bytes()
    try:
        with urlopen(
            Request(
                args.base_url + "/v1/sync/batches",
                data=payload,
                headers={**headers, "Idempotency-Key": f"{args.source}:{args.batch}"},
                method="POST",
            ),
            timeout=30,
        ) as response:
            receipt = json.load(response)
    except HTTPError as exc:
        print(
            f"Sync rejected ({exc.code}); preserve outbox and resolve cursor/version conflict before retrying."
        )
        raise SystemExit(1) from None
    print(
        json.dumps(
            {
                "acknowledged": True,
                "cursor": receipt["cursor"],
                "inserted_or_updated": receipt["inserted_or_updated"],
            }
        )
    )


if __name__ == "__main__":
    main()
