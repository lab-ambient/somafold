"""HTTP adapter and application factory. Domain code never imports this module."""

import csv
import io
import secrets
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .core.domain import DomainError, instant


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class AccessCode(Body):
    code: str = Field(min_length=32, max_length=128)


class ProfileWrite(Body):
    timezone: str = Field(min_length=1, max_length=100)


class SourceWrite(Body):
    name: str = Field(min_length=1, max_length=100)
    kind: Literal["device", "manual", "compatible", "synthetic"] = "device"
    priority: int = Field(default=100, ge=0, le=10000)


class SourcePatch(Body):
    status: Literal["active", "paused", "disconnected"] | None = None
    priority: int | None = Field(default=None, ge=0, le=10000)


class ObservationWrite(Body):
    schema_version: Literal["0.1"] = "0.1"
    source_id: str = Field(min_length=1, max_length=200)
    external_id: str = Field(min_length=1, max_length=200)
    source_version: str = Field(default="1", min_length=1, max_length=200)
    metric_key: Literal[
        "sleep.interval",
        "activity.steps",
        "heart.resting_rate",
        "heart.hrv_sdnn",
        "heart.hrv_rmssd",
        "diary.energy",
        "diary.note",
    ]
    event_start: str
    event_end: str | None = None
    timezone: str
    recorded_at: str
    origin_kind: Literal["device_derived", "self_report", "synthetic"]
    value: int | float | str | None = None
    unit: str | None = None
    category: str | None = None
    quality: Literal["valid", "questionable", "invalid", "unknown"] = "unknown"
    coverage_fraction: float | int | None = Field(default=None, ge=0, le=1)
    missing_reason: str | None = None
    device_model: str | None = None
    algorithm_version: str | None = None


class ImportWrite(Body):
    source_id: str = Field(min_length=1, max_length=200)
    observations: list[dict] = Field(min_length=1, max_length=1000)


class CSVWrite(Body):
    source_id: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=1_500_000)


class AdapterWrite(CSVWrite):
    timezone: str = Field(default="UTC", min_length=1, max_length=100)


class Upsert(Body):
    observation: ObservationWrite
    expected_revision: int | None = Field(default=None, ge=1)


class SyncWrite(Body):
    batch_id: str = Field(min_length=1, max_length=200)
    source_id: str = Field(min_length=1, max_length=200)
    previous_cursor: str | None = Field(default=None, max_length=1000)
    next_cursor: str | None = Field(default=None, max_length=1000)
    upserts: list[Upsert] = Field(default_factory=list, max_length=1000)
    deletions: list[Annotated[str, Field(min_length=1, max_length=200)]] = Field(
        default_factory=list, max_length=1000
    )


class HealthConnectSyncWrite(Body):
    batch_id: str = Field(min_length=1, max_length=200)
    source_id: str = Field(min_length=1, max_length=200)
    previous_cursor: str | None = Field(default=None, max_length=1000)
    next_cursor: str = Field(min_length=1, max_length=1000)
    timezone: str = Field(min_length=1, max_length=100)
    records: list[dict] = Field(default_factory=list, max_length=100)
    deletions: list[Annotated[str, Field(min_length=1, max_length=200)]] = Field(
        default_factory=list, max_length=1000
    )


class RevisionWrite(Body):
    replacement: ObservationWrite | None = None
    reason: str = Field(min_length=1, max_length=500)


class Question(Body):
    question: str = Field(default="Summarize my recent records", min_length=1, max_length=2000)


class ActionWrite(Body):
    title: str = Field(min_length=1, max_length=200)
    user_goal: str = Field(default="", max_length=500)
    due_at: str
    schedule_timezone: str


class ActionPatch(Body):
    status: Literal["confirmed", "paused", "completed", "cancelled"]


class OutcomeWrite(Body):
    note: str = Field(min_length=1, max_length=2000)


class DeleteWrite(Body):
    confirm: Literal["DELETE"]
    source_id: str | None = Field(default=None, min_length=1, max_length=200)


class SizeLimit:
    """Read at most 2 MiB before FastAPI parses JSON (including chunked requests)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        chunks, size = [], 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunks.append(message)
            size += len(message.get("body", b""))
            if size > 2 * 1024 * 1024:
                response = JSONResponse(
                    {"error": {"code": "BODY_TOO_LARGE", "message": "Requests must not exceed 2 MiB."}},
                    status_code=413,
                )
                return await response(scope, receive, send)
            if not message.get("more_body", False):
                break
        index = 0

        async def replay():
            nonlocal index
            if index < len(chunks):
                message = chunks[index]
                index += 1
                return message
            return await receive()

        await self.app(scope, replay, send)


def create_app(service, admin_tokens: dict[str, str]):
    if not admin_tokens or any(len(token) < 32 for token in admin_tokens):
        raise ValueError("Configure high-entropy admin tokens of at least 32 characters")
    app = FastAPI(
        title="Somafold",
        version="0.2.0",
        description="Independent source-neutral health evidence API",
        docs_url=None,
        redoc_url=None,
    )
    from .adapters.access import BrowserAccess

    browser_access = BrowserAccess(service)
    app.state.service = service
    app.add_middleware(SizeLimit)

    @app.middleware("http")
    async def headers(request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; "
            "img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        )
        return response

    @app.exception_handler(DomainError)
    async def domain_error(request, exc):
        return JSONResponse(
            {"error": {"code": exc.code, "message": exc.message, "retryable": False}}, status_code=exc.status
        )

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return JSONResponse(
            {
                "error": {
                    "code": "INVALID_REQUEST",
                    "message": "Invalid request fields. Check the reported locations.",
                    "details": [{"location": list(e["loc"]), "type": e["type"]} for e in exc.errors()],
                }
            },
            status_code=422,
        )

    def principal(authorization: str | None = Header(default=None)):
        if not authorization or not authorization.startswith("Bearer "):
            raise DomainError("UNAUTHORIZED", "A Bearer token is required.", 401)
        token = authorization[7:]
        for configured, subject in admin_tokens.items():
            if secrets.compare_digest(token, configured):
                return {"subject": subject, "source_id": None}
        session_subject = browser_access.resolve(token)
        if session_subject is not None:
            return {"subject": session_subject, "source_id": None}
        grant = service.resolve_token(token)
        if grant:
            return grant
        raise DomainError("UNAUTHORIZED", "The credential is invalid or revoked.", 401)

    def admin(user=Depends(principal)):
        if user["source_id"] is not None:
            raise DomainError("FORBIDDEN", "Connector tokens can only sync their assigned source.", 403)
        return user["subject"]

    def key(idempotency_key: str = Header(min_length=1, max_length=200)):
        return idempotency_key

    def revision(if_match: str = Header()):
        try:
            result = int(if_match.strip('"'))
            if result < 1:
                raise ValueError()
            return result
        except ValueError:
            raise DomainError(
                "INVALID_REVISION", "If-Match must contain a positive revision number."
            ) from None

    @app.post("/v1/access-links", status_code=201)
    def access_link(subject=Depends(admin)):
        return browser_access.issue(subject)

    @app.post("/v1/access-links/redeem")
    def redeem_access(body: AccessCode):
        return browser_access.redeem(body.code)

    @app.post("/v1/session/logout")
    def logout_session(authorization: str = Header(), subject=Depends(admin)):
        browser_access.revoke(subject, authorization[7:])
        return {"status": "signed_out"}

    @app.get("/healthz")
    def health():
        return {"status": "ok", "version": "0.2.0"}

    @app.get("/readyz")
    def ready():
        service.repository.subjects()
        return {"status": "ready"}

    @app.get("/docs", include_in_schema=False)
    def documentation():
        import html

        rows = "".join(
            f"<tr><td>{method.upper()}</td><td>{html.escape(path)}</td><td>{html.escape(spec.get('summary', ''))}</td></tr>"
            for path, methods in app.openapi()["paths"].items()
            for method, spec in methods.items()
        )
        return HTMLResponse(
            '<!doctype html><html lang="en"><meta charset="utf-8"><title>Somafold API</title>'
            '<link rel="stylesheet" href="/assets/style.css"><main><h1>Somafold API v0.1</h1>'
            "<p>Use Bearer authentication, Idempotency-Key for writes and If-Match for corrections.</p>"
            '<p><a href="/openapi.json">Download the OpenAPI contract</a> · <a href="/workspace">Open workspace</a></p>'
            "<p>This page runs locally without external scripts.</p><table><thead><tr><th>Method</th><th>Path</th>"
            f"<th>Operation</th></tr></thead><tbody>{rows}</tbody></table></main></html>"
        )

    @app.get("/v1/me")
    def me(subject=Depends(admin)):
        return service.profile(subject)

    @app.patch("/v1/me")
    def configure(body: ProfileWrite, subject=Depends(admin), request_key=Depends(key)):
        return service.configure(subject, body.model_dump(), request_key)

    @app.get("/v1/sources")
    def sources(subject=Depends(admin)):
        return service.read(subject, "sources")

    @app.get("/v1/adapters")
    def adapters(subject=Depends(admin)):
        from .adapters.ingest import CATALOG

        return CATALOG

    @app.post("/v1/adapters/{adapter_id}/preview", status_code=201)
    def adapter_preview(
        adapter_id: str, body: AdapterWrite, subject=Depends(admin), request_key=Depends(key)
    ):
        from .adapters.ingest import convert

        service.read(subject, "sources", body.source_id)
        preview = convert(adapter_id, body.content, body.source_id, body.timezone)
        if preview["errors"] or not preview["observations"]:
            return {**preview, "status": "invalid", "id": None}
        staged = service.stage_import(subject, body.source_id, preview["observations"], request_key)
        return {**preview, **staged}

    @app.post("/v1/sources", status_code=201)
    def add_source(body: SourceWrite, subject=Depends(admin), request_key=Depends(key)):
        return service.create_source(subject, body.model_dump(), request_key)

    @app.patch("/v1/sources/{source_id}")
    def patch_source(source_id: str, body: SourcePatch, subject=Depends(admin), request_key=Depends(key)):
        return service.update_source(subject, source_id, body.model_dump(exclude_none=True), request_key)

    @app.post("/v1/sources/{source_id}/token", status_code=201)
    def token(source_id: str, subject=Depends(admin)):
        return service.issue_token(subject, source_id)

    @app.get("/v1/sync/status")
    def sync_status(source_id: str, user=Depends(principal)):
        if user["source_id"] is not None and source_id != user["source_id"]:
            raise DomainError("FORBIDDEN", "This connector token cannot read another source.", 403)
        source = service.read(user["subject"], "sources", source_id)
        return {k: source[k] for k in ("id", "cursor", "status", "last_sync_at")}

    @app.post("/v1/sync/batches")
    def sync(body: SyncWrite, user=Depends(principal), request_key=Depends(key)):
        if user["source_id"] is not None and user["source_id"] != body.source_id:
            raise DomainError("FORBIDDEN", "Connector tokens cannot write to another source.", 403)
        return service.sync(user["subject"], body.model_dump(), request_key)

    @app.post("/v1/sync/health-connect")
    def health_connect_sync(body: HealthConnectSyncWrite, user=Depends(principal), request_key=Depends(key)):
        from .adapters.platform_sync import health_connect_groups

        if user["source_id"] is not None and user["source_id"] != body.source_id:
            raise DomainError("FORBIDDEN", "Connector tokens cannot write to another source.", 403)
        return service.sync_groups(user["subject"], health_connect_groups(body.model_dump()), request_key)

    @app.post("/v1/imports", status_code=201)
    def imports(body: ImportWrite, subject=Depends(admin), request_key=Depends(key)):
        return service.stage_import(subject, body.source_id, body.observations, request_key)

    @app.post("/v1/imports/csv", status_code=201)
    def import_csv(body: CSVWrite, subject=Depends(admin), request_key=Depends(key)):
        try:
            reader = csv.DictReader(io.StringIO(body.content))
            rows = []
            for row in reader:
                if len(rows) >= 1000 or None in row:
                    raise ValueError()
                row = {k: (v if v != "" else None) for k, v in row.items()}
                row["source_id"] = row.get("source_id") or body.source_id
                for field in ("value", "coverage_fraction"):
                    if row.get(field) is not None and not (
                        field == "value" and row.get("metric_key") == "diary.note"
                    ):
                        row[field] = float(row[field])
                rows.append(row)
            if not rows:
                raise ValueError()
        except (ValueError, TypeError, csv.Error):
            raise DomainError(
                "INVALID_CSV", "Invalid CSV or more than 1000 rows. Check columns and numeric values."
            ) from None
        return service.stage_import(subject, body.source_id, rows, request_key)

    @app.get("/v1/imports/{resource_id}")
    def get_import(resource_id: str, subject=Depends(admin)):
        item = service.read(subject, "imports", resource_id)
        return {**item, "rows": item["rows"][:10], "preview_limit": 10}

    @app.post("/v1/imports/{resource_id}/commit", status_code=202)
    def commit(resource_id: str, subject=Depends(admin), request_key=Depends(key)):
        return service.commit_import(subject, resource_id, request_key)

    @app.get("/v1/observations")
    def observations(
        subject=Depends(admin),
        limit: int = Query(default=100, ge=1, le=1000),
        offset: int = Query(default=0, ge=0),
        metric_key: str | None = None,
        source_id: str | None = None,
        start: str | None = None,
        end: str | None = None,
    ):
        rows = service.read(subject, "observations")
        start_time, end_time = instant(start) if start else None, instant(end) if end else None
        rows = [
            r
            for r in rows
            if (not metric_key or r["data"]["metric_key"] == metric_key)
            and (not source_id or r["data"]["source_id"] == source_id)
            and (not start_time or instant(r["data"]["event_start"]) >= start_time)
            and (not end_time or instant(r["data"]["event_start"]) < end_time)
        ]
        rows.sort(key=lambda r: (instant(r["data"]["event_start"]), r["id"]), reverse=True)
        return {"items": rows[offset : offset + limit], "total": len(rows), "offset": offset, "limit": limit}

    @app.post("/v1/observations/{resource_id}/revisions", status_code=202)
    def revise(
        resource_id: str,
        body: RevisionWrite,
        subject=Depends(admin),
        expected=Depends(revision),
        request_key=Depends(key),
    ):
        return service.revise(subject, resource_id, body.model_dump(), expected, request_key)

    @app.get("/v1/state")
    def state(subject=Depends(admin)):
        return service.state(subject)

    @app.get("/v1/evidence/{resource_id}")
    def evidence(resource_id: str, subject=Depends(admin)):
        item = service.read(subject, "evidence", resource_id)
        return {**item, "stale": item["generation"] != service.profile(subject)["generation"]}

    @app.post("/v1/answers", status_code=202)
    def answer(body: Question, subject=Depends(admin), request_key=Depends(key)):
        return service.request_job(subject, "answer", body.model_dump(), request_key)

    @app.get("/v1/answers/{resource_id}")
    def get_answer(resource_id: str, subject=Depends(admin)):
        return service.read(subject, "answers", resource_id)

    @app.post("/v1/reports/weekly", status_code=202)
    def report(subject=Depends(admin), request_key=Depends(key)):
        return service.request_job(subject, "report", {}, request_key)

    @app.get("/v1/reports/{resource_id}")
    def get_report(resource_id: str, subject=Depends(admin)):
        return service.read(subject, "reports", resource_id)

    @app.get("/v1/actions")
    def actions(subject=Depends(admin)):
        return service.read(subject, "actions")

    @app.get("/v1/outcomes")
    def outcomes(subject=Depends(admin)):
        return service.read(subject, "outcomes")

    @app.post("/v1/actions", status_code=201)
    def action(body: ActionWrite, subject=Depends(admin), request_key=Depends(key)):
        return service.create_action(subject, body.model_dump(), request_key)

    @app.patch("/v1/actions/{resource_id}")
    def patch_action(
        resource_id: str,
        body: ActionPatch,
        subject=Depends(admin),
        expected=Depends(revision),
        request_key=Depends(key),
    ):
        return service.update_action(subject, resource_id, body.model_dump(), expected, request_key)

    @app.post("/v1/actions/{resource_id}/outcomes", status_code=201)
    def outcome(resource_id: str, body: OutcomeWrite, subject=Depends(admin), request_key=Depends(key)):
        return service.outcome(subject, resource_id, body.model_dump(), request_key)

    @app.get("/v1/notifications")
    def notifications(subject=Depends(admin)):
        actions = {a["id"]: a for a in service.read(subject, "actions")}
        return [
            n
            for n in service.read(subject, "notifications")
            if n["action_id"] in actions
            and actions[n["action_id"]]["status"] == "confirmed"
            and actions[n["action_id"]]["version"] == n["action_version"]
        ]

    @app.get("/v1/jobs")
    def jobs(subject=Depends(admin)):
        return service.read(subject, "jobs")[-100:]

    @app.get("/v1/jobs/{resource_id}")
    def job(resource_id: str, subject=Depends(admin)):
        return service.read(subject, "jobs", resource_id)

    @app.post("/v1/exports", status_code=202)
    def export(subject=Depends(admin), request_key=Depends(key)):
        return service.request_job(subject, "export", {}, request_key)

    @app.get("/v1/exports/{resource_id}")
    def get_export(resource_id: str, subject=Depends(admin)):
        item = service.read(subject, "exports", resource_id)
        return {k: v for k, v in item.items() if k != "payload"}

    @app.get("/v1/exports/{resource_id}/download")
    def download(resource_id: str, subject=Depends(admin)):
        item = service.read(subject, "exports", resource_id)
        if item["status"] != "ready":
            raise DomainError(
                "EXPORT_NOT_READY", "This export is not ready, or a data change made it stale.", 409
            )
        return JSONResponse(
            item["payload"], headers={"Content-Disposition": 'attachment; filename="somafold.json"'}
        )

    @app.post("/v1/deletion-requests", status_code=201)
    def delete(body: DeleteWrite, subject=Depends(admin), request_key=Depends(key)):
        return service.delete_data(subject, body.model_dump(), request_key)

    @app.get("/v1/deletion-requests/{resource_id}")
    def deletion(resource_id: str, subject=Depends(admin)):
        return service.read(subject, "deletion_requests", resource_id)

    web = Path(__file__).parent / "web"
    app.mount("/assets", StaticFiles(directory=web), name="assets")

    site = Path(__file__).parent / "site"
    app.mount("/site-assets", StaticFiles(directory=site), name="site-assets")

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(site / "index.html")

    @app.get("/workspace", include_in_schema=False)
    def workspace():
        return FileResponse(web / "index.html")

    @app.get("/demo", include_in_schema=False)
    def demo():
        return FileResponse(site / "demo.html")

    @app.get("/validation", include_in_schema=False)
    def validation():
        return FileResponse(site / "validation.html")

    @app.get("/compatibility", include_in_schema=False)
    def compatibility():
        return FileResponse(site / "compatibility.html")

    @app.get("/guide", include_in_schema=False)
    def guide():
        return FileResponse(site / "guide.html")

    return app
