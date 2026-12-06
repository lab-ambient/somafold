import argparse
import json
import os
import secrets
import signal
import threading
from pathlib import Path

from .adapters.sqlite import SQLiteRepository
from .core.analysis import BaselineAnalyst, TemplateExplainer
from .core.domain import SystemClock
from .core.service import HealthService


def load_env():
    path = Path(".env")
    if path.exists():
        for line in path.read_text().splitlines():
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())


def build_service(path=None):
    return HealthService(
        SQLiteRepository(path or os.environ.get("SOMAFOLD_DB", "data/health.db")),
        BaselineAnalyst(),
        TemplateExplainer(),
        SystemClock(),
    )


def worker_loop(service, stopped):
    while not stopped.is_set():
        try:
            worked = service.work_once()
        except Exception:
            # Deliberately no payload/exception repr: adapters may contain health data.
            print("Worker iteration failed; retrying", flush=True)
            worked = False
        if not worked:
            stopped.wait(1)


def main():
    parser = argparse.ArgumentParser(description="Somafold independent service")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="Create a private local .env with a random admin token")
    serve = commands.add_parser("serve")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--with-worker", action="store_true")
    commands.add_parser("worker")
    ingest = commands.add_parser(
        "import-file", help="Preflight a CSV/XML export; --commit sends resumable batches"
    )
    ingest.add_argument("path")
    ingest.add_argument("--adapter", required=True, choices=["canonical-csv", "apple-health-xml"])
    ingest.add_argument("--source-id", required=True)
    ingest.add_argument("--timezone", default="UTC")
    ingest.add_argument("--url", default="http://127.0.0.1:8765")
    ingest.add_argument("--batch-size", type=int, default=1000)
    ingest.add_argument("--commit", action="store_true")
    for command in ("sync-enqueue", "sync-worker", "sync-status", "sync-resume"):
        sync = commands.add_parser(command, help="Persistent source-scoped delivery queue")
        sync.add_argument("--outbox", required=True)
        sync.add_argument("--url", default="http://127.0.0.1:8765")
        sync.add_argument("--source-id", required=True)
        if command == "sync-enqueue":
            sync.add_argument("changes", help="JSON next_cursor/upserts/deletions")
            sync.add_argument(
                "--collection-key", help="stable page ID; atomically advance the collection checkpoint"
            )
            sync.add_argument(
                "--previous-cursor",
                default="null",
                help="JSON prior collection cursor; requires --collection-key",
            )
        if command == "sync-worker":
            sync.add_argument("--once", action="store_true")
    browser = commands.add_parser("open", help="Open a one-time browser sign-in link")
    browser.add_argument("--url", default="http://127.0.0.1:8765")
    backup = commands.add_parser("backup")
    backup.add_argument("destination")
    restore = commands.add_parser("restore")
    restore.add_argument("backup")
    restore.add_argument(
        "--ledger-from", required=True, help="Current live DB; required to prevent deleted data resurrection"
    )
    restore.add_argument("--destination", required=True, help="New destination; never overwrites the live DB")
    commands.add_parser("openapi")
    args = parser.parse_args()
    if args.command == "init":
        path = Path(".env")
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as stream:
            stream.write(f"SOMAFOLD_TOKEN={secrets.token_urlsafe(32)}\nSOMAFOLD_DB=data/health.db\n")
        print("Created .env (0600). Use its SOMAFOLD_TOKEN to sign into the local UI.")
        return
    load_env()
    if args.command.startswith("sync-"):
        from .adapters.sync_outbox import SyncHTTP, SyncOutbox

        try:
            queue = SyncOutbox(args.outbox, args.url, args.source_id)
            if args.command == "sync-enqueue":
                with open(args.changes, "rb") as stream:
                    raw = stream.read(1900001)
                if len(raw) > 1900000:
                    parser.error("Changes file exceeds 1.9 MB")
                if args.previous_cursor != "null" and not args.collection_key:
                    parser.error("--previous-cursor requires --collection-key")
                changes = json.loads(raw)
                if args.collection_key:
                    result = queue.enqueue_collected(
                        changes, key=args.collection_key, previous_cursor=json.loads(args.previous_cursor)
                    )
                else:
                    result = queue.enqueue(changes)
            elif args.command == "sync-resume":
                queue.resume()
                result = queue.status()
            elif args.command == "sync-status":
                result = {**queue.status(), "collection_cursor": queue.collection_cursor()}
            else:
                send = SyncHTTP(args.url, os.environ.get("SOMAFOLD_CONNECTOR_TOKEN", ""))
                stopped = threading.Event()
                signal.signal(signal.SIGTERM, lambda *_: stopped.set())
                signal.signal(signal.SIGINT, lambda *_: stopped.set())
                while not stopped.is_set():
                    result = queue.step(send)
                    if args.once or result["status"] == "blocked":
                        break
                    if result["status"] == "acknowledged":
                        print(json.dumps(result), flush=True)
                    else:
                        stopped.wait(1)
                else:
                    result = {"status": "stopped"}
            print(json.dumps(result))
            if result.get("status") == "blocked":
                raise SystemExit(2)
        except (OSError, ValueError):
            parser.error(
                "Sync operation failed; check source, URL, credential and input format. Private details suppressed."
            )
        return
    if args.command == "import-file":
        from .adapters.file_import import HTTPImporter, prepare_file
        from .core.domain import DomainError

        if not 1 <= args.batch_size <= 1000:
            parser.error("Batch size must be between 1 and 1000")
        try:
            with prepare_file(args.path, args.adapter, args.source_id, args.timezone) as prepared:
                if args.commit:
                    result = prepared.commit(
                        HTTPImporter(args.url, os.environ.get("SOMAFOLD_TOKEN", "")),
                        args.batch_size,
                        lambda item: print(json.dumps(item), flush=True),
                    )
                else:
                    result = {**prepared.counts, "input_sha256": prepared.checksum, "committed": False}
                print(json.dumps(result))
        except DomainError as exc:
            parser.error(exc.message)
        except Exception:
            parser.error(
                "Import interrupted. Earlier batches may be committed. Repeat the same command "
                "to replay receipts and continue; private error details are suppressed."
            )
        return
    if args.command == "restore":
        destination = Path(args.destination).resolve()
        if destination.exists():
            parser.error("Restore destination must not already exist")
        if not Path(args.backup).is_file() or not Path(args.ledger_from).is_file():
            parser.error("Both backup and current deletion ledger database must exist")
        original, current = SQLiteRepository(args.backup), SQLiteRepository(args.ledger_from)
        destination.parent.mkdir(parents=True, exist_ok=True)
        original.backup(destination)
        restored = build_service(destination)
        for subject in current.subjects():
            with current.transaction(subject) as source_tx:
                tombstones = source_tx.list("tombstones")
                requests = source_tx.list("deletion_requests")
                sources = source_tx.list("sources")
            with restored.repository.transaction(subject) as tx:
                restored.purge_derived(tx)
                for record in tx.list("observations"):
                    if any(
                        (r["source_id"] is None or r["source_id"] == record["data"]["source_id"])
                        and record["received_at"] <= r["created_at"]
                        for r in requests
                    ):
                        tx.delete("observations", record["id"])
                for tombstone in tombstones:
                    tx.delete("observations", tombstone["id"])
                    tx.put("tombstones", tombstone["id"], tombstone)
                for request in requests:
                    tx.put("deletion_requests", request["id"], request)
                # Never restore bridge credentials; reconnect explicitly after recovery.
                tx.clear("tokens")
                tx.clear("sync_batches")
                tx.clear("browser_sessions")
                tx.clear("access_links")
                tx.clear("record_groups")
                for old in tx.list("sources"):
                    latest = next((s for s in sources if s["id"] == old["id"]), None)
                    old["status"] = "disconnected" if latest is None else latest["status"]
                    old["cursor"] = None
                    tx.put("sources", old["id"], old)
                restored.invalidate(tx)
        print("Restored to a NEW database, applied current deletion ledger; adapter tokens removed.")
        return
    if args.command == "open":
        import urllib.request
        import webbrowser
        from urllib.parse import urlparse

        base = args.url.rstrip("/")
        parsed = urlparse(base)
        if parsed.scheme != "https" and not (
            parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"}
        ):
            parser.error("Use HTTPS outside loopback development")

        if not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            parser.error("Use a plain service URL without credentials, query or fragment")

        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, request, fp, code, message, headers, newurl):
                return None

        request = urllib.request.Request(
            base + "/v1/access-links",
            data=b"",
            headers={"Authorization": "Bearer " + os.environ.get("SOMAFOLD_TOKEN", "")},
            method="POST",
        )
        with urllib.request.build_opener(NoRedirect).open(request, timeout=10) as response:
            result = json.load(response)
        if not webbrowser.open(base + "/workspace#access=" + result["code"]):
            parser.error("The browser could not open. Use the workspace's manual token sign-in.")
        print(
            "Opened a one-time sign-in link. It expires in two minutes; the browser session lasts twelve hours."
        )
        return
    service = build_service()
    if args.command == "backup":
        target = Path(args.destination)
        if target.exists():
            parser.error("Backup destination already exists")
        target.parent.mkdir(parents=True, exist_ok=True)
        service.repository.backup(target)
        os.chmod(target, 0o600)
        print("Backup created. It contains private data; retention/deletion is operator-managed.")
        return
    if args.command == "worker":
        stopped = threading.Event()
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, lambda *_: stopped.set())
        worker_loop(service, stopped)
        return
    from .api import create_app

    token = os.environ.get("SOMAFOLD_TOKEN", "")
    if len(token) < 32:
        parser.error("Run 'somafold init' or configure SOMAFOLD_TOKEN (32+ random characters)")
    app = create_app(service, {token: "owner"})
    if args.command == "openapi":
        print(json.dumps(app.openapi(), indent=2, ensure_ascii=False))
        return
    import uvicorn

    stopped = threading.Event()
    thread = None
    if args.with_worker:
        thread = threading.Thread(target=worker_loop, args=(service, stopped), daemon=True)
        thread.start()
    try:
        uvicorn.run(app, host=args.host, port=args.port, access_log=False)
    finally:
        stopped.set()
        if thread:
            thread.join(timeout=10)


if __name__ == "__main__":
    main()
