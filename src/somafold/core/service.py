"""Application use cases. All infrastructure enters through constructor ports."""

import hashlib
import json
import secrets
from datetime import timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

from .domain import DomainError, instant, observation, validate_timezone
from .ports import Analyst, Clock, Explainer, Repository


def uid():
    return uuid4().hex


def digest(value):
    try:
        return hashlib.sha256(
            json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()
        ).hexdigest()
    except (ValueError, TypeError):
        raise DomainError(
            "INVALID_JSON", "The request contains non-finite numbers or unsupported types."
        ) from None


def require(tx, collection, key):
    value = tx.get(collection, key)
    if value is None:
        raise DomainError("NOT_FOUND", "Resource not found.", 404)
    return value


class HealthService:
    def __init__(self, repository: Repository, analyst: Analyst, explainer: Explainer, clock: Clock):
        self.repository, self.analyst, self.explainer, self.clock = repository, analyst, explainer, clock

    def meta(self, tx):
        return tx.get("meta", "profile") or {
            "id": "profile",
            "timezone": "UTC",
            "generation": 0,
            "analysis_day": self.clock.now().date().isoformat(),
        }

    def read(self, subject, collection, key=None):
        with self.repository.transaction(subject) as tx:
            return require(tx, collection, key) if key else tx.list(collection)

    def profile(self, subject):
        with self.repository.transaction(subject) as tx:
            return self.meta(tx)

    def write(self, subject, operation, body, key, handler):
        if not key or len(key) > 200:
            raise DomainError(
                "IDEMPOTENCY_REQUIRED", "Writes require an Idempotency-Key of 1–200 characters."
            )
        fingerprint = digest({"operation": operation, "body": body})
        with self.repository.transaction(subject) as tx:
            previous = tx.get("idempotency", key)
            if previous:
                if previous["fingerprint"] != fingerprint:
                    raise DomainError(
                        "IDEMPOTENCY_CONFLICT", "This idempotency key was used for a different request.", 409
                    )
                return previous["response"]
            result = handler(tx)
            tx.put(
                "idempotency",
                key,
                {
                    "id": key,
                    "fingerprint": fingerprint,
                    "response": result,
                    "created_at": self.clock.now().isoformat(),
                },
            )
            return result

    def enqueue(self, tx, kind, resource_id=None):
        job_id = uid()
        resource_id = resource_id or uid()
        job = {
            "id": job_id,
            "kind": kind,
            "resource_id": resource_id,
            "status": "queued",
            "attempts": 0,
            "generation": self.meta(tx)["generation"],
            "created_at": self.clock.now().isoformat(),
            "lease_until": None,
            "error": None,
        }
        tx.put("jobs", job_id, job)
        return {
            "resource_id": resource_id,
            "job_id": job_id,
            "generation": job["generation"],
            "status": "queued",
            "status_url": f"/v1/jobs/{job_id}",
        }

    def invalidate(self, tx):
        meta = self.meta(tx)
        meta["generation"] += 1
        meta["analysis_day"] = self.clock.now().astimezone(ZoneInfo(meta["timezone"])).date().isoformat()
        tx.put("meta", "profile", meta)
        for collection in ("snapshots", "answers", "reports", "exports"):
            for item in tx.list(collection):
                item["status"] = "stale"
                if collection == "exports":
                    item.pop("payload", None)
                tx.put(collection, item["id"], item)
        for action in tx.list("actions"):
            if action["status"] == "confirmed":
                action["status"] = "needs_reconfirmation"
                action["version"] += 1
                tx.put("actions", action["id"], action)
        for job in tx.list("jobs"):
            if job["status"] in {"queued", "running"}:
                job["status"] = "superseded"
                tx.put("jobs", job["id"], job)
                collection = {"answer": "answers", "report": "reports", "export": "exports"}.get(job["kind"])
                if collection:
                    resource = tx.get(collection, job["resource_id"])
                    if resource:
                        resource["status"] = "stale"
                        tx.put(collection, resource["id"], resource)
        return self.enqueue(tx, "snapshot", "current")

    def configure(self, subject, body, key):
        validate_timezone(body["timezone"])

        def change(tx):
            meta = self.meta(tx)
            meta["timezone"] = body["timezone"]
            tx.put("meta", "profile", meta)
            receipt = self.invalidate(tx)
            return {**self.meta(tx), **receipt}

        return self.write(subject, "configure", body, key, change)

    def create_source(self, subject, body, key):
        def create(tx):
            item = {
                "id": uid(),
                "name": body["name"],
                "kind": body["kind"],
                "priority": body["priority"],
                "status": "active",
                "cursor": None,
                "created_at": self.clock.now().isoformat(),
                "last_sync_at": None,
            }
            tx.put("sources", item["id"], item)
            return item

        return self.write(subject, "source:create", body, key, create)

    def update_source(self, subject, source_id, body, key):
        def update(tx):
            item = require(tx, "sources", source_id)
            if body.get("priority") == 0:
                for other in tx.list("sources"):
                    if other["id"] != source_id and other["priority"] == 0:
                        other["priority"] = 100
                        tx.put("sources", other["id"], other)
            item.update(body)
            tx.put("sources", source_id, item)
            if item["status"] == "disconnected":
                for token in tx.list("tokens"):
                    if token["source_id"] == source_id:
                        tx.delete("tokens", token["id"])
            receipt = self.invalidate(tx)
            return {**item, "recompute": receipt}

        return self.write(subject, f"source:{source_id}", body, key, update)

    def issue_token(self, subject, source_id):
        # Raw secret returned once, never written to the database or idempotency cache.
        token = secrets.token_urlsafe(32)
        hashed = hashlib.sha256(token.encode()).hexdigest()
        with self.repository.transaction(subject) as tx:
            source = require(tx, "sources", source_id)
            if source["status"] != "active":
                raise DomainError("SOURCE_INACTIVE", "The source must be active.", 409)
            for old in tx.list("tokens"):
                if old["source_id"] == source_id:
                    tx.delete("tokens", old["id"])
            tx.put("tokens", hashed, {"id": hashed, "source_id": source_id})
        return {"token": token, "source_id": source_id, "scope": "sync:write"}

    def resolve_token(self, token):
        hashed = hashlib.sha256(token.encode()).hexdigest()
        for subject in self.repository.subjects():
            with self.repository.transaction(subject) as tx:
                grant = tx.get("tokens", hashed)
                if grant:
                    source = tx.get("sources", grant["source_id"])
                    if source and source["status"] == "active":
                        return {"subject": subject, "source_id": source["id"]}
        return None

    def stage_import(self, subject, source_id, rows, key):
        normalized, errors = [], []
        for index, raw in enumerate(rows):
            try:
                row = observation(raw)
                if row["source_id"] != source_id:
                    raise DomainError(
                        "SOURCE_MISMATCH", "The imported records do not belong to the selected source."
                    )
                normalized.append(row)
            except DomainError as exc:
                errors.append({"row": index + 1, "code": exc.code, "message": exc.message})

        def stage(tx):
            require(tx, "sources", source_id)
            item = {
                "id": uid(),
                "source_id": source_id,
                "status": "invalid" if errors else "validated",
                "rows": normalized,
                "errors": errors,
                "total": len(rows),
                "created_at": self.clock.now().isoformat(),
            }
            tx.put("imports", item["id"], item)
            return {k: v for k, v in item.items() if k != "rows"}

        return self.write(subject, "import:stage", {"source_id": source_id, "rows": rows}, key, stage)

    def apply_observation(self, tx, row, expected=None):
        identity = digest([row["source_id"], row["external_id"]])
        if tx.get("tombstones", identity):
            raise DomainError("DELETED_RECORD", "This record was deleted. Late data cannot restore it.", 409)
        old = tx.get("observations", identity)
        if old:
            if old["data"] == row:
                return False
            if old["data"]["source_version"] == row["source_version"]:
                raise DomainError(
                    "SOURCE_VERSION_CONFLICT", "The same source version has different content.", 409
                )
            if expected != old["revision"]:
                raise DomainError(
                    "REVISION_CONFLICT", "An update requires the current expected_revision.", 409
                )
        item = {
            "id": identity,
            "revision": old["revision"] + 1 if old else 1,
            "status": "active",
            "data": row,
            "override": old.get("override") if old else None,
            "received_at": self.clock.now().isoformat(),
        }
        tx.put("observations", identity, item)
        return True

    def commit_import(self, subject, import_id, key):
        def commit(tx):
            item = require(tx, "imports", import_id)
            if item["status"] == "committed":
                return item["receipt"]
            if item["status"] != "validated":
                raise DomainError("INVALID_IMPORT", "Correct all validation errors and import again.", 409)
            source = require(tx, "sources", item["source_id"])
            if source["status"] != "active":
                raise DomainError("SOURCE_INACTIVE", "This source is not active.", 409)
            changed = sum(self.apply_observation(tx, row) for row in item["rows"])
            receipt = self.invalidate(tx) if changed else {"generation": self.meta(tx)["generation"]}
            receipt.update(
                {"import_id": import_id, "inserted": changed, "duplicates": len(item["rows"]) - changed}
            )
            item["status"], item["receipt"] = "committed", receipt
            item["rows"] = []  # Do not retain a second health-data copy after commit.
            tx.put("imports", import_id, item)
            return receipt

        return self.write(subject, f"import:commit:{import_id}", {}, key, commit)

    def sync(self, subject, body, key):
        normalized = [
            {**entry, "observation": observation(entry["observation"])} for entry in body["upserts"]
        ]

        def apply(tx):
            source = require(tx, "sources", body["source_id"])
            if source["status"] != "active":
                raise DomainError("SOURCE_INACTIVE", "This source is not active.", 409)
            batch_key = digest([body["source_id"], body["batch_id"]])
            previous = tx.get("sync_batches", batch_key)
            if previous:
                if previous["fingerprint"] != digest(body):
                    raise DomainError("BATCH_CONFLICT", "This batch_id was used with different content.", 409)
                return previous["receipt"]
            if source["cursor"] != body["previous_cursor"]:
                raise DomainError(
                    "CURSOR_CONFLICT", "Cursor conflict. Read the sync status before retrying.", 409
                )
            changed = 0
            for entry in normalized:
                row = entry["observation"]
                if row["source_id"] != source["id"]:
                    raise DomainError("SOURCE_MISMATCH", "You cannot write to another source.", 403)
                changed += self.apply_observation(tx, row, entry.get("expected_revision"))
            deleted = 0
            for external_id in body["deletions"]:
                identity = digest([source["id"], external_id])
                if tx.get("observations", identity):
                    tx.delete("observations", identity)
                    deleted += 1
                tx.put("tombstones", identity, {"id": identity, "source_id": source["id"]})
            if body["deletions"]:
                self.purge_derived(tx, include_user_content=False)
            receipt = (
                self.invalidate(tx)
                if changed or body["deletions"]
                else {"generation": self.meta(tx)["generation"]}
            )
            source["cursor"], source["last_sync_at"] = body["next_cursor"], self.clock.now().isoformat()
            tx.put("sources", source["id"], source)
            receipt.update({"inserted_or_updated": changed, "deleted": deleted, "cursor": source["cursor"]})
            tx.put(
                "sync_batches", batch_key, {"id": batch_key, "fingerprint": digest(body), "receipt": receipt}
            )
            return receipt

        return self.write(subject, "sync", body, key, apply)

    def sync_groups(self, subject, body, key):
        """Atomically replace versioned source-record groups through canonical observations.

        A group can be one upstream record mapped to several observations. Platform
        conversion stays outside the domain; cursors and group versions serialize edits.
        """
        groups = []
        total = 0
        for group in body["groups"]:
            normalized = {**group, "observations": [observation(row) for row in group["observations"]]}
            instant(group["version_at"])
            total += len(normalized["observations"])
            if total > 1000:
                raise DomainError("BATCH_LIMIT", "Split this page into at most 1,000 observations.")
            if len({r["external_id"] for r in normalized["observations"]}) != len(normalized["observations"]):
                raise DomainError("DUPLICATE_CHILD", "A group contains duplicate observation identities.")
            groups.append(normalized)
        if len({g["external_id"] for g in groups}) != len(groups):
            raise DomainError("DUPLICATE_GROUP", "Send only the final version of each record in a batch.")

        def apply(tx):
            source = require(tx, "sources", body["source_id"])
            if source["status"] != "active":
                raise DomainError("SOURCE_INACTIVE", "This source is not active.", 409)
            batch_id = digest([source["id"], body["batch_id"]])
            previous = tx.get("sync_batches", batch_id)
            if previous:
                if previous["fingerprint"] != digest(body):
                    raise DomainError("BATCH_CONFLICT", "This batch ID has different content.", 409)
                return previous["receipt"]
            if source["cursor"] != body["previous_cursor"]:
                raise DomainError(
                    "CURSOR_CONFLICT", "The source cursor changed. Reconcile before retrying.", 409
                )
            owners = {child: group["id"] for group in tx.list("record_groups") for child in group["children"]}
            changed = deleted = 0

            def remove_child(child_id):
                nonlocal deleted
                if tx.get("observations", child_id):
                    tx.delete("observations", child_id)
                    deleted += 1
                tx.put("tombstones", child_id, {"id": child_id, "source_id": source["id"]})

            for group in groups:
                group_id = digest(["group", source["id"], group["external_id"]])
                if tx.get("tombstones", group_id):
                    raise DomainError("DELETED_RECORD", "This source record was deleted.", 409)
                old = tx.get("record_groups", group_id)
                fingerprint = digest(group)
                if old:
                    if old["fingerprint"] == fingerprint:
                        continue
                    if old["source_version"] == group["source_version"]:
                        raise DomainError(
                            "SOURCE_VERSION_CONFLICT", "The same group version changed content.", 409
                        )
                    if instant(group["version_at"]) <= instant(old["version_at"]):
                        raise DomainError(
                            "STALE_GROUP_VERSION", "The record is older than the stored version.", 409
                        )
                children = []
                for row in group["observations"]:
                    if row["source_id"] != source["id"]:
                        raise DomainError("SOURCE_MISMATCH", "A group cannot write to another source.", 403)
                    child_id = digest([source["id"], row["external_id"]])
                    if child_id in owners and owners[child_id] != group_id:
                        raise DomainError(
                            "CHILD_OWNERSHIP_CONFLICT",
                            "An observation belongs to another source record.",
                            409,
                        )
                    owners[child_id] = group_id
                    child = tx.get("observations", child_id)
                    changed += self.apply_observation(tx, row, child["revision"] if child else None)
                    children.append(child_id)
                for child_id in set(old["children"] if old else []) - set(children):
                    remove_child(child_id)
                tx.put(
                    "record_groups",
                    group_id,
                    {
                        "id": group_id,
                        "source_id": source["id"],
                        "source_version": group["source_version"],
                        "version_at": group["version_at"],
                        "fingerprint": fingerprint,
                        "children": children,
                    },
                )
            for external_id in body["deletions"]:
                group_id = digest(["group", source["id"], external_id])
                old = tx.get("record_groups", group_id)
                for child_id in old["children"] if old else []:
                    remove_child(child_id)
                tx.delete("record_groups", group_id)
                tx.put("tombstones", group_id, {"id": group_id, "source_id": source["id"]})
            if deleted or body["deletions"]:
                self.purge_derived(tx, include_user_content=False)
            receipt = (
                self.invalidate(tx)
                if changed or deleted or body["deletions"]
                else {"generation": self.meta(tx)["generation"]}
            )
            source["cursor"], source["last_sync_at"] = body["next_cursor"], self.clock.now().isoformat()
            tx.put("sources", source["id"], source)
            receipt.update(inserted_or_updated=changed, deleted=deleted, cursor=source["cursor"])
            tx.put(
                "sync_batches", batch_id, {"id": batch_id, "fingerprint": digest(body), "receipt": receipt}
            )
            return receipt

        return self.write(subject, "sync:groups", body, key, apply)

    def revise(self, subject, observation_id, body, expected, key):
        def update(tx):
            item = require(tx, "observations", observation_id)
            if item["revision"] != expected:
                raise DomainError("REVISION_CONFLICT", "This record changed. Refresh before retrying.", 409)
            if body["replacement"] is None:
                item["override"] = None
            else:
                replacement = observation(body["replacement"])
                for field in ("source_id", "external_id", "metric_key"):
                    if replacement[field] != item["data"][field]:
                        raise DomainError(
                            "IDENTITY_IMMUTABLE",
                            "A correction cannot change the source, external ID or metric.",
                        )
                if replacement["origin_kind"] != "self_report":
                    raise DomainError("INVALID_OVERRIDE", "Manual corrections must use self_report.")
                item["override"] = replacement
            item["revision"] += 1
            item["override_reason"] = body["reason"]
            tx.put("observations", observation_id, item)
            return {"observation_id": observation_id, "revision": item["revision"], **self.invalidate(tx)}

        return self.write(subject, f"revise:{observation_id}", {**body, "expected": expected}, key, update)

    def state(self, subject):
        with self.repository.transaction(subject) as tx:
            snapshot = tx.get("snapshots", "current")
            if snapshot:
                return snapshot
            return {
                "status": "insufficient_data",
                "generation": self.meta(tx)["generation"],
                "metrics": [],
                "warnings": [],
                "timezone": self.meta(tx)["timezone"],
            }

    def request_job(self, subject, kind, body, key):
        def request(tx):
            receipt = self.enqueue(tx, kind)
            collection = {"answer": "answers", "report": "reports", "export": "exports"}[kind]
            item = {
                "id": receipt["resource_id"],
                "generation": receipt["generation"],
                "status": "queued",
                "created_at": self.clock.now().isoformat(),
                **body,
            }
            tx.put(collection, item["id"], item)
            receipt["status_url"] = f"/v1/{collection}/{item['id']}"
            return receipt

        return self.write(subject, f"request:{kind}", body, key, request)

    def create_action(self, subject, body, key):
        validate_timezone(body["schedule_timezone"])
        due = instant(body["due_at"])
        if due <= self.clock.now():
            raise DomainError("PAST_DUE", "The reminder must be scheduled in the future.")

        def create(tx):
            item = {
                "id": uid(),
                "version": 1,
                "status": "proposed",
                "generation": self.meta(tx)["generation"],
                "created_at": self.clock.now().isoformat(),
                **body,
            }
            tx.put("actions", item["id"], item)
            return item

        return self.write(subject, "action:create", body, key, create)

    def update_action(self, subject, action_id, body, expected, key):
        def update(tx):
            item = require(tx, "actions", action_id)
            if expected != item["version"]:
                raise DomainError("REVISION_CONFLICT", "The action version has changed.", 409)
            transitions = {
                "proposed": {"confirmed", "cancelled"},
                "confirmed": {"paused", "completed", "cancelled"},
                "paused": {"confirmed", "cancelled"},
                "needs_reconfirmation": {"confirmed", "cancelled"},
            }
            if body["status"] not in transitions.get(item["status"], set()):
                raise DomainError(
                    "INVALID_TRANSITION", "This operation is not allowed in the current state.", 409
                )
            if body["status"] == "confirmed" and instant(item["due_at"]) <= self.clock.now():
                raise DomainError("PAST_DUE", "This action has expired. Create a new action.", 409)
            item.update(body)
            item["version"] += 1
            item["generation"] = self.meta(tx)["generation"]
            tx.put("actions", action_id, item)
            return item

        return self.write(subject, f"action:{action_id}", {**body, "expected": expected}, key, update)

    def outcome(self, subject, action_id, body, key):
        def create(tx):
            action = require(tx, "actions", action_id)
            if action["status"] != "completed":
                raise DomainError(
                    "ACTION_NOT_COMPLETED", "Complete the action before adding a reflection.", 409
                )
            item = {
                "id": uid(),
                "action_id": action_id,
                "action_version": action["version"],
                "created_at": self.clock.now().isoformat(),
                **body,
            }
            tx.put("outcomes", item["id"], item)
            return item

        return self.write(subject, f"outcome:{action_id}", body, key, create)

    def purge_derived(self, tx, include_user_content=True):
        # Remove all potentially health-bearing derived text, staging and cached replies.
        for collection in (
            "snapshots",
            "evidence",
            "answers",
            "reports",
            "exports",
            "imports",
            "notifications",
            "idempotency",
            "jobs",
        ):
            tx.clear(collection)
        if include_user_content:
            tx.clear("actions")
            tx.clear("outcomes")

    def delete_data(self, subject, body, key):
        def delete(tx):
            source_id = body.get("source_id")
            if source_id:
                require(tx, "sources", source_id)
            self.purge_derived(tx, include_user_content=source_id is None)
            removed = 0
            for item in tx.list("observations"):
                if source_id is None or item["data"]["source_id"] == source_id:
                    tx.put(
                        "tombstones", item["id"], {"id": item["id"], "source_id": item["data"]["source_id"]}
                    )
                    tx.delete("observations", item["id"])
                    removed += 1
            for source in tx.list("sources"):
                if source_id is None or source["id"] == source_id:
                    source["status"], source["name"] = "disconnected", "Deleted source"
                    source["cursor"] = None
                    tx.put("sources", source["id"], source)
            for group in tx.list("record_groups"):
                if source_id is None or group["source_id"] == source_id:
                    tx.put("tombstones", group["id"], {"id": group["id"], "source_id": group["source_id"]})
                    tx.delete("record_groups", group["id"])
            for token in tx.list("tokens"):
                if source_id is None or token["source_id"] == source_id:
                    tx.delete("tokens", token["id"])
            tx.clear("sync_batches")
            receipt = self.invalidate(tx)
            item = {
                "id": uid(),
                "source_id": source_id,
                "status": "active_store_deleted",
                "removed": removed,
                "created_at": self.clock.now().isoformat(),
                "backups": "operator_managed_not_erased",
                "generation": receipt["generation"],
            }
            tx.put("deletion_requests", item["id"], item)
            return item

        return self.write(subject, "delete", body, key, delete)

    def tick(self, subject):
        with self.repository.transaction(subject) as tx:
            now = self.clock.now()
            meta = self.meta(tx)
            day = now.astimezone(ZoneInfo(meta["timezone"])).date().isoformat()
            if meta.get("analysis_day") != day:
                meta["analysis_day"] = day
                tx.put("meta", "profile", meta)
                self.invalidate(tx)
                meta = self.meta(tx)
            for record in tx.list("idempotency"):
                if now - instant(record["created_at"]) > timedelta(days=30):
                    tx.delete("idempotency", record["id"])
            for action in tx.list("actions"):
                if action["status"] != "confirmed":
                    continue
                due = instant(action["due_at"])
                if now > due + timedelta(hours=1):
                    action["status"] = "expired"
                    action["version"] += 1
                    tx.put("actions", action["id"], action)
                elif due <= now and action["generation"] == meta["generation"]:
                    local_hour = now.astimezone(ZoneInfo(action["schedule_timezone"])).hour
                    if 8 <= local_hour < 21 and not tx.get("notifications", action["id"]):
                        tx.put(
                            "notifications",
                            action["id"],
                            {
                                "id": action["id"],
                                "action_id": action["id"],
                                "action_version": action["version"],
                                "title": action["title"],
                                "created_at": now.isoformat(),
                                "channel": "in_app",
                            },
                        )

    def work_once(self):
        for subject in self.repository.subjects():
            self.tick(subject)
            with self.repository.transaction(subject) as tx:
                now = self.clock.now()
                jobs = sorted(tx.list("jobs"), key=lambda j: j["created_at"])
                job = next(
                    (
                        j
                        for j in jobs
                        if j["status"] == "queued"
                        or (j["status"] == "running" and instant(j["lease_until"]) <= now)
                    ),
                    None,
                )
                if not job:
                    continue
                if job["attempts"] >= 3:
                    job["status"], job["error"] = "failed", "RETRY_LIMIT"
                    tx.put("jobs", job["id"], job)
                    failed_collection = {"answer": "answers", "report": "reports", "export": "exports"}.get(
                        job["kind"]
                    )
                    failed_resource = (
                        tx.get(failed_collection, job["resource_id"]) if failed_collection else None
                    )
                    if failed_resource:
                        failed_resource["status"] = "failed"
                        tx.put(failed_collection, failed_resource["id"], failed_resource)
                    return True
                job.update(
                    status="running",
                    attempts=job["attempts"] + 1,
                    lease_token=uid(),
                    lease_until=(now + timedelta(minutes=5)).isoformat(),
                )
                tx.put("jobs", job["id"], job)
                meta = self.meta(tx)
                inputs = tx.list("observations")
                sources = tx.list("sources")
                resource_collection = {"answer": "answers", "report": "reports", "export": "exports"}.get(
                    job["kind"]
                )
                resource = tx.get(resource_collection, job["resource_id"]) if resource_collection else None
                export = {
                    "schema_version": "0.1",
                    "profile": meta,
                    "observations": inputs,
                    "sources": sources,
                    "actions": tx.list("actions"),
                    "outcomes": tx.list("outcomes"),
                }
            try:
                snapshot = self.analyst.build(inputs, sources, meta["timezone"], now)
                snapshot.update(id="current", generation=meta["generation"])
                evidences = []
                for metric in snapshot["metrics"]:
                    eid = uid()
                    metric["evidence_id"] = eid
                    evidences.append(
                        {
                            "id": eid,
                            "generation": meta["generation"],
                            "computed_at": now.isoformat(),
                            **metric,
                        }
                    )
                result = None
                if job["kind"] in {"answer", "report"}:
                    result = self.explainer.explain(
                        (resource or {}).get("question", "weekly summary"), snapshot
                    )
                    valid_ids = {e["id"] for e in evidences}
                    for claim in result["claims"]:
                        if (
                            claim["kind"] != "measured_comparison"
                            or not claim["evidence_ids"]
                            or not set(claim["evidence_ids"]) <= valid_ids
                        ):
                            raise DomainError(
                                "INVALID_EVIDENCE", "The explanation contains invalid evidence references."
                            )
                with self.repository.transaction(subject) as tx:
                    current = tx.get("jobs", job["id"])
                    if (
                        not current
                        or current["status"] != "running"
                        or current.get("lease_token") != job["lease_token"]
                    ):
                        return True
                    if self.meta(tx)["generation"] != meta["generation"]:
                        current["status"] = "superseded"
                        tx.put("jobs", job["id"], current)
                        return True
                    for evidence in evidences:
                        tx.put("evidence", evidence["id"], evidence)
                    if job["kind"] == "snapshot":
                        tx.put("snapshots", "current", snapshot)
                    elif job["kind"] == "export":
                        resource.update(status="ready", payload=export)
                        tx.put("exports", resource["id"], resource)
                    else:
                        resource.update(result, status="valid", generation=meta["generation"])
                        tx.put(resource_collection, resource["id"], resource)
                    current["status"], current["completed_at"] = "succeeded", self.clock.now().isoformat()
                    tx.put("jobs", job["id"], current)
            except Exception:
                with self.repository.transaction(subject) as tx:
                    current = tx.get("jobs", job["id"])
                    if (
                        current
                        and current["status"] == "running"
                        and current.get("lease_token") == job["lease_token"]
                    ):
                        current["status"], current["error"] = "failed", "PROCESSING_FAILED"
                        tx.put("jobs", job["id"], current)
                        if resource_collection and resource:
                            resource["status"] = "failed"
                            tx.put(resource_collection, resource["id"], resource)
            return True
        return False
