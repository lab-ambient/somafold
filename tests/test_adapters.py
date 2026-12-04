import json

import pytest
from conftest import row, source, write

from somafold.adapters.ingest import convert
from somafold.core.domain import DomainError

APPLE = {
    "type": "HKQuantityTypeIdentifierHeartRateVariabilitySDNN",
    "unit": "s",
    "value": "0.052",
    "startDate": "2026-12-01 08:00:00 -0600",
    "endDate": "2026-12-01 08:00:00 -0600",
    "creationDate": "2026-12-01 08:01:00 -0600",
    "sourceName": "Fixture",
    "uuid": "sample-1",
}


def test_apple_units_identity_and_time():
    result = convert("healthkit-json", json.dumps([APPLE]), "s", "America/Chicago")
    item = result["observations"][0]
    assert item["value"] == 52
    assert item["metric_key"] == "heart.hrv_sdnn"
    assert item["external_id"] == "sample-1"
    assert item["event_start"].endswith("-06:00")
    assert convert("healthkit-json", json.dumps([APPLE]), "s", "America/Chicago") == result


def test_xml_matches_native_mapping_and_reports_unsupported():
    attrs = " ".join(f'{k}="{v}"' for k, v in APPLE.items())
    xml = f'<?xml version="1.0"?><HealthData><Record {attrs}/><Record type="Unknown"/></HealthData>'
    result = convert("apple-health-xml", xml, "s", "UTC")
    assert result["supported_observations"] == 1
    assert result["skipped_types"] == {"Unknown": 1}
    assert (
        result["observations"] == convert("healthkit-json", json.dumps([APPLE]), "s", "UTC")["observations"]
    )


@pytest.mark.parametrize(
    "payload", ['<!DOCTYPE x [<!ENTITY private SYSTEM "file:///etc/passwd">]><x>&private;</x>', "<broken>"]
)
def test_xml_entities_and_malformed_input_are_rejected(payload):
    with pytest.raises(DomainError, match="Could not parse"):
        convert("apple-health-xml", payload, "s", "UTC")


def test_health_connect_sleep_preserves_unknown_and_rmssd():
    metadata = {"id": "a", "lastModifiedTime": "2026-12-01T12:00:00Z", "dataOrigin": "test"}
    sleep = {
        "metadata": metadata,
        "recordType": "SleepSessionRecord",
        "startTime": "2026-12-01T00:00:00Z",
        "endTime": "2026-12-01T08:00:00Z",
    }
    result = convert("health-connect-json", json.dumps([sleep]), "s", "UTC")
    assert result["observations"][0]["category"] == "in_bed"
    sleep["stages"] = [{"startTime": sleep["startTime"], "endTime": sleep["endTime"], "stage": 4}]
    result = convert("health-connect-json", json.dumps([sleep]), "s", "UTC")
    assert result["observations"][0]["category"] == "light"
    assert result["observations"][0]["external_id"] == "a:stage:0"
    hrv = {
        "metadata": metadata,
        "recordType": "HeartRateVariabilityRmssdRecord",
        "time": sleep["endTime"],
        "heartRateVariabilityMillis": 55,
    }
    assert (
        convert("health-connect-json", json.dumps([hrv]), "s", "UTC")["observations"][0]["metric_key"]
        == "heart.hrv_rmssd"
    )


def test_adapter_preview_commit_and_no_partial_import(env):
    client, _, _ = env
    sid = source(client)
    valid = row(sid)
    response = write(
        client, "/v1/adapters/canonical-json/preview", {"source_id": sid, "content": json.dumps([valid])}
    )
    assert response.status_code == 201
    preview = response.json()
    assert preview["status"] == "validated"
    assert client.get("/v1/observations").json()["total"] == 0
    assert write(client, f"/v1/imports/{preview['id']}/commit").status_code == 202
    broken = write(
        client,
        "/v1/adapters/canonical-json/preview",
        {"source_id": sid, "content": json.dumps([valid, {"bad": "private text"}])},
    ).json()
    assert broken["status"] == "invalid" and broken["id"] is None
    assert "private text" not in json.dumps(broken["errors"])
    assert client.get("/v1/observations").json()["total"] == 1


def test_csv_and_invalid_unit():
    csv = "external_id,source_version,metric_key,event_start,event_end,recorded_at,timezone,origin_kind,value,unit\na,1,activity.steps,2026-12-01T00:00:00Z,2026-12-01T01:00:00Z,2026-12-01T01:00:00Z,UTC,device_derived,500,count\n"
    assert convert("canonical-csv", csv, "s", "UTC")["observations"][0]["value"] == 500
    assert convert("healthkit-json", json.dumps([{**APPLE, "unit": "unknown"}]), "s", "UTC")["errors"]
