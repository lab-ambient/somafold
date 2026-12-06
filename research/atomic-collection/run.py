"""Real public payloads, process exits at commit boundaries, matched SQLite control."""

import hashlib
import importlib.util
import json
import platform
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from somafold.adapters.sync_outbox import SyncOutbox
from somafold.api import SyncWrite

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def baseline(path, changes=None, key=None, previous=None, crash=None):
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS pages (key TEXT PRIMARY KEY, payload TEXT, fingerprint TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS checkpoint (id INTEGER PRIMARY KEY, cursor TEXT)")
    if changes is None:
        with sqlite3.connect(path) as db:
            row = db.execute("SELECT cursor FROM checkpoint WHERE id=1").fetchone()
            return json.loads(row[0]) if row else None
    body = SyncWrite(batch_id=key, source_id="research-source", **changes).model_dump(mode="json")
    payload = json.dumps(body, sort_keys=True)
    fingerprint = hashlib.sha256(json.dumps([previous, body], sort_keys=True).encode()).hexdigest()
    with sqlite3.connect(path) as db:
        db.execute("BEGIN IMMEDIATE")
        old = db.execute("SELECT fingerprint FROM pages WHERE key=?", (key,)).fetchone()
        if old:
            if old[0] != fingerprint:
                raise ValueError("divergent replay")
            return
        row = db.execute("SELECT cursor FROM checkpoint WHERE id=1").fetchone()
        if (json.loads(row[0]) if row else None) != previous:
            raise ValueError("cursor conflict")
        db.execute("INSERT INTO pages VALUES (?,?,?)", (key, payload, fingerprint))
        db.execute("INSERT OR REPLACE INTO checkpoint VALUES (1,?)", (json.dumps(changes["next_cursor"]),))
        if crash == "before_commit":
            import os

            os._exit(73)
    if crash == "after_commit":
        import os

        os._exit(73)


def child():
    import os
    from contextlib import contextmanager

    args = json.loads(sys.stdin.read())
    changes = args["changes"]
    path = Path(args["path"])
    arm = args["arm"]
    phase = args["phase"]
    if arm == "sqlite_atomic":
        baseline(
            path,
            changes,
            "page-0",
            None,
            "before_commit" if phase in {"before_commit", "checkpoint_first_crash"} else "after_commit",
        )
    q = SyncOutbox(path, "http://localhost", "research-source")
    if arm == "legacy_separate":
        checkpoint = path.with_suffix(".checkpoint")
        if phase == "checkpoint_first_crash":
            checkpoint.write_text(json.dumps(changes["next_cursor"]))
            os._exit(73)
        if phase == "before_commit":
            os._exit(73)
        q.enqueue(changes)
        if phase == "queue_first_crash":
            os._exit(73)
        checkpoint.write_text(json.dumps(changes["next_cursor"]))
        os._exit(73)
    if phase in {"before_commit", "checkpoint_first_crash"}:
        original = q.db

        @contextmanager
        def interrupted():
            with original() as db:
                yield db
                os._exit(73)

        q.db = interrupted
    q.enqueue_collected(changes, key="page-0", previous_cursor=None)
    os._exit(73)


def main():
    spec = importlib.util.spec_from_file_location("stream", HERE.parent / "streaming-import/run.py")
    study = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(study)
    cache = ROOT / ".cache/sleep-edf"
    checks = {
        Path(line.split(maxsplit=1)[1]).name: line.split()[0]
        for line in (cache / "SHA256SUMS.txt").read_text().splitlines()
    }
    result = {
        "protocol_sha256": hashlib.sha256((HERE / "protocol.json").read_bytes()).hexdigest(),
        "platform": platform.platform(),
        "runs": [],
    }
    for path in sorted(cache.glob("*Hypnogram.edf"))[:10]:
        rows, _ = study.read_recording(path, checks[path.name])
        pages = [
            {
                "next_cursor": str(i + 1),
                "upserts": [
                    {"observation": {**r, "source_id": "research-source"}}
                    for r in rows[offset : offset + 1000]
                ],
            }
            for i, offset in enumerate(range(0, len(rows), 1000))
        ]
        entry = {
            "recording": path.name,
            "sha256": checks[path.name],
            "epochs": len(rows),
            "expected_pages": len(pages),
            "cases": [],
        }
        for arm in ("legacy_separate", "atomic_collection", "sqlite_atomic"):
            for phase in ("before_commit", "after_commit", "queue_first_crash", "checkpoint_first_crash"):
                with tempfile.TemporaryDirectory() as tmp:
                    dbpath = Path(tmp) / "queue.db"
                    started = time.perf_counter()
                    proc = subprocess.run(
                        [sys.executable, str(Path(__file__).resolve()), "--child"],
                        input=json.dumps(
                            {"path": str(dbpath), "arm": arm, "phase": phase, "changes": pages[0]}
                        ),
                        text=True,
                        capture_output=True,
                    )
                    assert proc.returncode == 73, proc.stderr
                    if arm == "sqlite_atomic":
                        cursor = baseline(dbpath)
                    elif arm == "atomic_collection":
                        cursor = SyncOutbox(dbpath, "http://localhost", "research-source").collection_cursor()
                    else:
                        cursor = (
                            json.loads(dbpath.with_suffix(".checkpoint").read_text())
                            if dbpath.with_suffix(".checkpoint").exists()
                            else None
                        )
                    resumed = cursor
                    q = (
                        None
                        if arm == "sqlite_atomic"
                        else SyncOutbox(dbpath, "http://localhost", "research-source")
                    )
                    for i in range(int(cursor or 0), len(pages)):
                        if arm == "sqlite_atomic":
                            baseline(dbpath, pages[i], f"page-{i}", cursor)
                        elif arm == "atomic_collection":
                            q.enqueue_collected(pages[i], key=f"page-{i}", previous_cursor=cursor)
                        else:
                            q.enqueue(pages[i])
                            dbpath.with_suffix(".checkpoint").write_text(json.dumps(pages[i]["next_cursor"]))
                        cursor = pages[i]["next_cursor"]
                    with sqlite3.connect(dbpath) as db:
                        saved = [
                            json.loads(r[0])
                            for r in db.execute(
                                "SELECT payload FROM " + ("pages" if arm == "sqlite_atomic" else "batches")
                            )
                        ]
                    count = sum(len(b["upserts"]) for b in saved)
                    entry["cases"].append(
                        {
                            "arm": arm,
                            "fault": phase,
                            "resume_cursor": resumed,
                            "queued_pages": len(saved),
                            "queued_observations": count,
                            "exactly_one_copy": len(saved) == len(pages) and count == len(rows),
                            "seconds_including_subprocess": time.perf_counter() - started,
                        }
                    )
                    if arm != "legacy_separate":
                        assert entry["cases"][-1]["exactly_one_copy"]
        result["runs"].append(entry)
        print(
            path.name,
            {
                arm: sum(c["exactly_one_copy"] for c in entry["cases"] if c["arm"] == arm)
                for arm in ("legacy_separate", "atomic_collection", "sqlite_atomic")
            },
            flush=True,
        )
    (HERE / "results.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    if "--child" in sys.argv:
        child()
    else:
        main()
