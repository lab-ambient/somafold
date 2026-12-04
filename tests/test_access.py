from datetime import timedelta


def test_access_link_is_single_use_expiring_and_revocable(env):
    client, service, clock = env
    issued = client.post("/v1/access-links")
    assert issued.status_code == 201
    code = issued.json()["code"]
    client.headers.pop("Authorization")
    result = client.post("/v1/access-links/redeem", json={"code": code})
    assert result.status_code == 200
    assert client.post("/v1/access-links/redeem", json={"code": code}).status_code == 401
    client.headers["Authorization"] = "Bearer " + result.json()["token"]
    assert client.get("/v1/me").status_code == 200
    assert client.post("/v1/session/logout").status_code == 200
    assert client.get("/v1/me").status_code == 401
    from conftest import TOKEN

    client.headers["Authorization"] = "Bearer " + TOKEN
    code = client.post("/v1/access-links").json()["code"]
    clock.value += timedelta(minutes=3)
    assert client.post("/v1/access-links/redeem", json={"code": code}).status_code == 401


def test_connector_cannot_create_admin_browser_session(env):
    from conftest import source

    client, _, _ = env
    sid = source(client)
    token = client.post(f"/v1/sources/{sid}/token").json()["token"]
    client.headers["Authorization"] = "Bearer " + token
    assert client.post("/v1/access-links").status_code == 403
