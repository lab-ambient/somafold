from conftest import source, write


def record(version="2026-12-01T12:00:00Z", count=400):
    return {
        "recordType": "StepsRecord",
        "metadata": {"id": "record-1", "lastModifiedTime": version, "dataOrigin": "example"},
        "startTime": "2026-12-01T00:00:00Z",
        "endTime": "2026-12-01T01:00:00Z",
        "count": count,
    }


def batch(sid, records, cursor=None, next_cursor="one", deletions=None):
    return {
        "source_id": sid,
        "batch_id": next_cursor,
        "previous_cursor": cursor,
        "next_cursor": next_cursor,
        "timezone": "UTC",
        "records": records,
        "deletions": deletions or [],
    }


def test_platform_replay_update_delete_and_no_resurrection(env):
    client, service, _ = env
    sid = source(client)
    first = batch(sid, [record()])
    result = write(client, "/v1/sync/health-connect", first)
    assert result.status_code == 200
    assert write(client, "/v1/sync/health-connect", first).json() == result.json()
    update = batch(sid, [record("2026-12-02T12:00:00Z", 500)], "one", "two")
    assert write(client, "/v1/sync/health-connect", update).status_code == 200
    rows = service.read("owner", "observations")
    assert len(rows) == 1 and rows[0]["data"]["value"] == 500
    assert write(client, "/v1/sync/health-connect", batch(sid, [record()], "two", "stale")).status_code == 409
    assert (
        write(client, "/v1/sync/health-connect", batch(sid, [], "two", "three", ["record-1"])).json()[
            "deleted"
        ]
        == 1
    )
    assert not service.read("owner", "observations")
    assert (
        write(
            client, "/v1/sync/health-connect", batch(sid, [record("2026-12-03T00:00:00Z")], "three", "four")
        ).status_code
        == 409
    )


def test_sleep_replacement_removes_old_stages_and_scoped_auth(env):
    client, service, _ = env
    sid = source(client)
    other = source(client, "other")
    token = client.post(f"/v1/sources/{sid}/token").json()["token"]
    client.headers["Authorization"] = f"Bearer {token}"
    sleep = {
        "recordType": "SleepSessionRecord",
        "metadata": {"id": "sleep-1", "lastModifiedTime": "2026-12-01T12:00:00Z"},
        "startTime": "2026-12-01T00:00:00Z",
        "endTime": "2026-12-01T08:00:00Z",
        "stages": [
            {"startTime": "2026-12-01T00:00:00Z", "endTime": "2026-12-01T04:00:00Z", "stage": 4},
            {"startTime": "2026-12-01T04:00:00Z", "endTime": "2026-12-01T08:00:00Z", "stage": 6},
        ],
    }
    assert write(client, "/v1/sync/health-connect", batch(other, [sleep])).status_code == 403
    assert write(client, "/v1/sync/health-connect", batch(sid, [sleep])).json()["inserted_or_updated"] == 2
    sleep["metadata"]["lastModifiedTime"] = "2026-12-02T12:00:00Z"
    sleep["stages"] = sleep["stages"][:1]
    result = write(client, "/v1/sync/health-connect", batch(sid, [sleep], "one", "two")).json()
    assert result["deleted"] == 2 and result["inserted_or_updated"] == 1
    assert len(service.read("owner", "observations")) == 1
    assert client.get("/v1/observations").status_code == 403


def test_invalid_platform_batch_is_atomic(env):
    client, service, _ = env
    sid = source(client)
    response = write(client, "/v1/sync/health-connect", batch(sid, [record(), {"recordType": "Unknown"}]))
    assert response.status_code == 422
    assert not service.read("owner", "observations")
    assert client.get("/v1/sync/status", params={"source_id": sid}).json()["cursor"] is None
