import fcntl
import os

import pytest
from conftest import row, source

from somafold.adapters.sync_outbox import SyncOutbox


def transport(client):
    def send(method, path, body=None):
        response = client.request(
            method, path, json=body, headers={"Idempotency-Key": body["batch_id"]} if body else {}
        )
        return response.status_code, response.json()

    return send


def test_lost_response_restart_cursor_chain_and_payload_cleanup(env, tmp_path):
    client, service, _ = env
    sid = source(client)
    path = tmp_path / "outbox.db"
    queue = SyncOutbox(path, "http://localhost:8765", sid)
    queue.enqueue({"next_cursor": "page-1", "upserts": [{"observation": row(sid)}]})
    queue.enqueue({"next_cursor": "page-2", "upserts": [{"observation": row(sid, day=2)}]})
    sent = []

    def lose(method, route, body=None):
        response = transport(client)(method, route, body)
        if method == "POST":
            sent.append(body)
            assert response[0] < 300, response
            raise OSError("response lost after commit")
        return response

    assert queue.step(lose, now=0)["status"] == "retry"
    queue = SyncOutbox(path, "http://localhost:8765", sid)

    def recover(method, route, body=None):
        assert method == "POST"  # no rebasing from current remote cursor
        assert body == sent[0]
        return transport(client)(method, route, body)

    assert queue.step(recover, now=10)["status"] == "acknowledged"
    assert queue.step(transport(client), now=11)["status"] == "acknowledged"
    assert client.get("/v1/sync/status", params={"source_id": sid}).json()["cursor"] == "page-2"
    assert queue.status()["counts"] == {"acknowledged": 2}
    with queue.db() as db:
        assert all(r[0] is None for r in db.execute("SELECT payload FROM batches"))
    assert os.stat(path).st_mode & 0o777 == 0o600
    assert queue.step(transport(client))["status"] == "idle"


@pytest.mark.parametrize("code", [401, 403, 409, 422])
def test_terminal_errors_do_not_drop_or_rebase(env, tmp_path, code):
    client, _, _ = env
    sid = source(client)
    q = SyncOutbox(tmp_path / "outbox.db", "http://localhost", sid)
    q.enqueue({"next_cursor": "next", "upserts": [{"observation": row(sid)}]})
    bodies = []

    def blocked(method, path, body=None):
        if method == "GET":
            return 200, {"cursor": "original"}
        bodies.append(body)
        return code, {}

    assert q.step(blocked)["status"] == "blocked"
    assert q.step(lambda *a: pytest.fail("blocked queue made request"))["status"] == "blocked"
    q.resume()
    assert q.step(blocked)["status"] == "blocked"
    assert len(bodies) == 2 and bodies[0] == bodies[1]


def test_binding_and_worker_lock(env, tmp_path):
    client, _, _ = env
    sid = source(client)
    path = tmp_path / "queue.db"
    q = SyncOutbox(path, "http://localhost", sid)
    with pytest.raises(ValueError, match="bound"):
        SyncOutbox(path, "https://example.com", sid)
    with pytest.raises(ValueError):
        q.enqueue({"next_cursor": "x", "upserts": [{"observation": row("different")}]})
    with open(str(path) + ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        assert q.step(lambda *a: pytest.fail("concurrent send"))["status"] == "busy"


def test_queue_delivers_tombstone_and_respects_retry_delay(env, tmp_path):
    client, service, _ = env
    sid = source(client)
    q = SyncOutbox(tmp_path / "outbox.db", "http://localhost", sid)
    item = row(sid)
    q.enqueue({"next_cursor": "one", "upserts": [{"observation": item}]})
    assert q.step(lambda *args: (429, {}), now=0)["status"] == "retry"
    assert q.step(lambda *args: pytest.fail("retry too early"), now=1)["status"] == "waiting"
    assert q.step(transport(client), now=10)["status"] == "acknowledged"
    q.enqueue({"next_cursor": "two", "deletions": [item["external_id"]]})
    assert q.step(transport(client), now=11)["status"] == "acknowledged"
    with service.repository.transaction("owner") as tx:
        assert not tx.list("observations")
        assert len(tx.list("tombstones")) == 1


def test_collection_checkpoint_and_replay_after_delivery(env, tmp_path):
    client, _, _ = env
    sid = source(client)
    path = tmp_path / "outbox.db"
    q = SyncOutbox(path, "http://localhost", sid)
    changes = {"next_cursor": "page1", "upserts": [{"observation": row(sid)}]}
    first = q.enqueue_collected(changes, key="page-1", previous_cursor=None)
    assert q.collection_cursor() == "page1"
    assert q.step(transport(client))["status"] == "acknowledged"
    q = SyncOutbox(path, "http://localhost", sid)
    replay = q.enqueue_collected(changes, key="page-1", previous_cursor=None)
    assert replay == {"batch_id": first["batch_id"], "status": "already_queued"}
    assert q.status()["counts"] == {"acknowledged": 1}
    with pytest.raises(ValueError, match="different content"):
        q.enqueue_collected({**changes, "next_cursor": "changed"}, key="page-1", previous_cursor=None)
    with pytest.raises(ValueError, match="cursor conflict"):
        q.enqueue_collected({**changes, "next_cursor": "page2"}, key="page-2", previous_cursor=None)


def test_collection_enqueue_failure_rolls_back_checkpoint(env, tmp_path):
    import sqlite3

    client, _, _ = env
    sid = source(client)
    q = SyncOutbox(tmp_path / "queue.db", "http://localhost", sid)
    with q.db() as db:
        db.execute(
            "CREATE TRIGGER fail_cursor BEFORE INSERT ON meta WHEN NEW.key='collection_cursor' BEGIN SELECT RAISE(ABORT,'injected crash boundary'); END"
        )
    with pytest.raises(sqlite3.IntegrityError):
        q.enqueue_collected(
            {"next_cursor": "one", "upserts": [{"observation": row(sid)}]}, key="one", previous_cursor=None
        )
    assert q.collection_cursor() is None
    assert q.status()["counts"] == {}
    with q.db() as db:
        assert db.execute("SELECT count(*) FROM collected").fetchone()[0] == 0


def test_concurrent_collectors_cannot_advance_same_checkpoint_twice(env, tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    client, _, _ = env
    sid = source(client)
    q = SyncOutbox(tmp_path / "outbox.db", "http://localhost", sid)

    def collect(key):
        try:
            return q.enqueue_collected(
                {"next_cursor": key, "upserts": [{"observation": row(sid)}]}, key=key, previous_cursor=None
            )["status"]
        except ValueError:
            return "conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(collect, ["a", "b"]))
    assert sorted(results) == ["conflict", "queued"]
    assert q.status()["counts"] == {"pending": 1}


@pytest.mark.parametrize("atomic", [True, False])
def test_no_mixed_collection_modes_after_restart(env, tmp_path, atomic):
    client, _, _ = env
    sid = source(client)
    path = tmp_path / "queue.db"
    q = SyncOutbox(path, "http://localhost", sid)
    page = {"next_cursor": "one", "upserts": [{"observation": row(sid)}]}
    if atomic:
        q.enqueue_collected(page, key="one", previous_cursor=None)
    else:
        q.enqueue(page)
    assert q.step(transport(client))["status"] == "acknowledged"
    q = SyncOutbox(path, "http://localhost", sid)
    next_page = {**page, "next_cursor": "two"}
    with pytest.raises(ValueError, match="atomic collection|manual outbox"):
        if atomic:
            q.enqueue(next_page)
        else:
            q.enqueue_collected(next_page, key="two", previous_cursor=None)
    assert q.status()["head"] is None
    assert q.collection_cursor() == ("one" if atomic else None)
