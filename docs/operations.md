# Operations and recovery

Run `uv run python -m somafold.cli serve --with-worker` for local development, or `docker compose up --build -d` for separate API and worker processes. Defaults bind to 127.0.0.1:8765. `/healthz` checks the process; `/readyz` checks the database, not worker liveness. Inspect job status and container logs for processing progress. Health payloads and tokens are not logged.

`SOMAFOLD_DB` sets the SQLite path; `SOMAFOLD_TOKEN` is the single-user administrator credential. Rotate it by changing the environment and restarting the API. The service has no customer registration, password recovery or billing system. Keep `.env` private; initialization uses mode 0600.

Compose uses a non-root container and persistent named volume. `SOMAFOLD_DATA_VOLUME` can select an existing volume during migration. `docker compose down` preserves it; `down -v` destroys it. Do not use SQLite WAL over a network filesystem or as a multi-primary cluster. The server can read the records; storage encryption and controlled backups belong to the deployment.

## Backup and restore

```sh
uv run python -m somafold.cli backup /private/backup/health.db
uv run python -m somafold.cli restore /private/backup/health.db \
  --ledger-from /private/current/health.db --destination /private/restored/health.db
```

Backup uses SQLite's consistent backup API and refuses to overwrite. Stop writes and workers before restore. The deletion ledger must come from the latest database, not an old backup. Restore creates a new file, applies current tombstones/deletion requests, clears derived output, connector credentials and sync batches, then recomputes. Devices need new authorization and reconciliation. Inspect the result before switching database paths. If the latest deletion ledger is lost, the tool cannot establish which old records must remain deleted.

`secure_delete` does not guarantee forensic erasure of flash, historical WAL files, backups or OS snapshots. Set backup retention and deletion separately. API receipts explicitly distinguish active-store deletion from operator-managed copies.

## Jobs and reminders

Jobs use at-least-once execution with generation and lease checks at publication. Five-minute expired leases are recoverable; more than three claims fail the job. Calculation failures are explicit. Re-request a summary/report/export when appropriate; never treat superseded output as current.

Reminders are an in-app inbox, not OS push, SMS or email. Actions require confirmation. Quiet hours are 21:00–08:00 in the analysis time zone; unsent reminders expire one hour after due time.

Public deployment additionally needs a real host, HTTPS, backups and appropriate account isolation. The supplied deployment is local and single-user. No cloud service or app-store release is implied.
