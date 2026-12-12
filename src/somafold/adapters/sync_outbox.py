"""Single-source durable delivery. Collection and mobile scheduling stay host-owned."""

import fcntl
import hashlib
import json
import os
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from urllib import error, parse, request
from uuid import uuid4

from .file_import import HTTPImporter


class SyncHTTP(HTTPImporter):
    def __call__(self, method, path, body=None):
        req = request.Request(
            self.base + path,
            method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={
                "Authorization": "Bearer " + self.token,
                "Content-Type": "application/json",
                **({"Idempotency-Key": body["batch_id"]} if body is not None else {}),
            },
        )
        try:
            with self.opener.open(req, timeout=30) as response:
                return response.status, json.load(response)
        except error.HTTPError as exc:
            return exc.code, {}  # never persist server responses containing health data


class SyncOutbox:
    def __init__(self, path, base, source_id):
        # Reuse HTTPS/no-redirect URL validation without persisting credentials.
        self.base = HTTPImporter(base, "validation-only").base
        if not isinstance(source_id, str) or not 1 <= len(source_id) <= 200:
            raise ValueError("source_id must contain 1..200 characters")
        self.source_id = source_id
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        os.fchmod(fd, 0o600)
        os.close(fd)
        with self.db() as db:
            db.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            db.execute(
                "CREATE TABLE IF NOT EXISTS batches (seq INTEGER PRIMARY KEY, id TEXT UNIQUE, payload TEXT, fingerprint TEXT, state TEXT, attempts INTEGER DEFAULT 0, due REAL DEFAULT 0, error TEXT)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS collected (key TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, batch_id TEXT NOT NULL)"
            )
            for key, value in (("url", self.base), ("source_id", source_id)):
                saved = db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
                if saved and saved[0] != value:
                    raise ValueError("outbox is bound to a different server/source")
                db.execute("INSERT OR IGNORE INTO meta VALUES (?,?)", (key, value))

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA secure_delete=ON")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def _payload(self, changes, batch_id):
        from ..api import SyncWrite

        if (
            not isinstance(changes, dict)
            or set(changes) - {"next_cursor", "upserts", "deletions"}
            or "next_cursor" not in changes
        ):
            raise ValueError("changes require next_cursor and optional upserts/deletions")
        body = SyncWrite(batch_id=batch_id, source_id=self.source_id, **changes).model_dump(mode="json")
        if any(u["observation"]["source_id"] != self.source_id for u in body["upserts"]):
            raise ValueError("upserts must belong to the bound source")
        body.pop("previous_cursor")  # pinned and persisted before first delivery
        payload = json.dumps(body, sort_keys=True, allow_nan=False)
        if len(payload.encode()) > 1900000:
            raise ValueError("batch exceeds private outbox payload limit")
        return body, payload, hashlib.sha256(payload.encode()).hexdigest()

    @staticmethod
    def _require_collection_mode(db, atomic):
        # Infer the mode inside the same write transaction, including for legacy queues.
        checkpoint = db.execute("SELECT 1 FROM meta WHERE key='collection_cursor'").fetchone()
        if checkpoint and not atomic:
            raise ValueError("atomic collection active; use enqueue_collected with the saved cursor")
        if atomic and not checkpoint and db.execute("SELECT 1 FROM batches LIMIT 1").fetchone():
            raise ValueError(
                "manual outbox already used; reconcile delivery before starting a separate queue"
            )

    def enqueue(self, changes):
        body, payload, fingerprint = self._payload(changes, uuid4().hex)
        with self.db() as db:
            self._require_collection_mode(db, False)
            db.execute(
                "INSERT INTO batches (id,payload,fingerprint,state) VALUES (?,?,?,'pending')",
                (body["batch_id"], payload, fingerprint),
            )
        return {"batch_id": body["batch_id"], "status": "queued"}

    def collection_cursor(self):
        """Resume collection from the last atomically enqueued page, not delivery progress."""
        with self.db() as db:
            row = db.execute("SELECT value FROM meta WHERE key='collection_cursor'").fetchone()
        return json.loads(row[0]) if row else None

    def enqueue_collected(self, changes, *, key, previous_cursor):
        """CAS the collector checkpoint and enqueue in one durable transaction.

        A lost return can be retried with the same key/body even after delivery.
        The collector must use this database as its authoritative checkpoint.
        """
        if not isinstance(key, str) or not 1 <= len(key) <= 200:
            raise ValueError("collection key must contain 1..200 characters")
        if previous_cursor is not None and (
            not isinstance(previous_cursor, str) or len(previous_cursor) > 1000
        ):
            raise ValueError("invalid previous collection cursor")
        batch_id = hashlib.sha256((self.source_id + "\0" + key).encode()).hexdigest()
        body, payload, _ = self._payload(changes, batch_id)
        fingerprint = hashlib.sha256(json.dumps([previous_cursor, body], sort_keys=True).encode()).hexdigest()
        if body["next_cursor"] == previous_cursor:
            raise ValueError("collection page must advance the cursor")
        with self.db() as db:
            self._require_collection_mode(db, True)
            old = db.execute("SELECT * FROM collected WHERE key=?", (key,)).fetchone()
            if old:
                if old["fingerprint"] != fingerprint:
                    raise ValueError("collection key reused for different content")
                return {"batch_id": old["batch_id"], "status": "already_queued"}
            row = db.execute("SELECT value FROM meta WHERE key='collection_cursor'").fetchone()
            current = json.loads(row[0]) if row else None
            if current != previous_cursor:
                raise ValueError("collection cursor conflict; reload checkpoint before collecting")
            db.execute(
                "INSERT INTO batches (id,payload,fingerprint,state) VALUES (?,?,?,'pending')",
                (batch_id, payload, fingerprint),
            )
            db.execute("INSERT INTO collected VALUES (?,?,?)", (key, fingerprint, batch_id))
            db.execute(
                "INSERT OR REPLACE INTO meta VALUES ('collection_cursor',?)",
                (json.dumps(body["next_cursor"]),),
            )
        return {"batch_id": batch_id, "status": "queued"}

    def status(self):
        with self.db() as db:
            counts = {
                r["state"]: r["n"] for r in db.execute("SELECT state,COUNT(*) n FROM batches GROUP BY state")
            }
            first = db.execute(
                "SELECT id,state,attempts,due,error FROM batches WHERE state!='acknowledged' ORDER BY seq LIMIT 1"
            ).fetchone()
        return {"counts": counts, "head": dict(first) if first else None}

    def step(self, send, now=None):
        now = time.time() if now is None else now
        fd = os.open(str(self.path) + ".lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return {"status": "busy"}
            return self._deliver(send, now)

    def _deliver(self, send, now):
        with self.db() as db:
            row = db.execute(
                "SELECT * FROM batches WHERE state!='acknowledged' ORDER BY seq LIMIT 1"
            ).fetchone()
            cursor = db.execute("SELECT value FROM meta WHERE key='cursor'").fetchone()
        if row is None:
            return {"status": "idle"}
        if row["state"] == "blocked":
            return {"status": "blocked", "reason": row["error"]}
        if row["due"] > now:
            return {"status": "waiting", "retry_at": row["due"]}
        body = json.loads(row["payload"])
        try:
            if "previous_cursor" not in body:
                if cursor is None:
                    code, status = send(
                        "GET", "/v1/sync/status?" + parse.urlencode({"source_id": self.source_id})
                    )
                    if code != 200:
                        return self._failure(row, code, now)
                    if "cursor" not in status:
                        return self._failure(row, 502, now)
                    previous = status["cursor"]
                else:
                    previous = json.loads(cursor[0])
                body["previous_cursor"] = previous
                with self.db() as db:
                    db.execute("INSERT OR REPLACE INTO meta VALUES ('cursor',?)", (json.dumps(previous),))
                    db.execute(
                        "UPDATE batches SET payload=? WHERE id=?",
                        (json.dumps(body, sort_keys=True), row["id"]),
                    )
            code, receipt = send("POST", "/v1/sync/batches", body)
            if code not in (200, 201, 202):
                return self._failure(row, code, now)
            if "cursor" not in receipt or receipt["cursor"] != body["next_cursor"]:
                return self._failure(row, 502, now)
            with self.db() as db:
                db.execute(
                    "INSERT OR REPLACE INTO meta VALUES ('cursor',?)", (json.dumps(body["next_cursor"]),)
                )
                db.execute(
                    "UPDATE batches SET state='acknowledged',payload=NULL,error=NULL WHERE id=?", (row["id"],)
                )
            return {"status": "acknowledged", "batch_id": row["id"]}
        except (OSError, ValueError):
            return self._failure(row, 503, now)

    def _failure(self, row, code, now):
        retry = code in (408, 429) or code >= 500
        state = "pending" if retry else "blocked"
        attempts = row["attempts"] + 1
        due = now + min(300, 2 ** min(attempts, 9))
        with self.db() as db:
            db.execute(
                "UPDATE batches SET state=?,attempts=?,due=?,error=? WHERE id=?",
                (state, attempts, due, f"http_{code}", row["id"]),
            )
        return {"status": "retry" if retry else "blocked", "reason": f"http_{code}"}

    def resume(self):
        """Explicit retry after operator repair. Never change a pinned cursor/body."""
        with self.db() as db:
            db.execute("UPDATE batches SET state='pending',due=0,error=NULL WHERE state='blocked'")
