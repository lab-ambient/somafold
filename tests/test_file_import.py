import csv

import pytest
from conftest import row, source, write

from somafold.adapters.file_import import HTTPImporter, prepare_file
from somafold.core.domain import DomainError


def csv_file(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def test_large_preflight_resume_and_snapshot(env, tmp_path):
    client, service, _ = env
    sid = source(client)
    path = tmp_path / "records.csv"
    csv_file(path, [row(sid, day=i + 1) for i in range(1005)])
    calls = []

    def post(path, body, key):
        response = write(client, path, body, key=key)
        assert response.status_code in {200, 201, 202}, response.text
        calls.append(path)
        return response.json()

    with prepare_file(path, "canonical-csv", sid) as prepared:
        assert prepared.counts["supported_observations"] == 1005

        def dropped_response(path, body, key):
            result = post(path, body, key)
            if path.endswith("/commit"):
                raise ConnectionError("lost response after commit")
            return result

        with pytest.raises(ConnectionError):
            prepared.commit(dropped_response)
    with prepare_file(path, "canonical-csv", sid) as prepared:
        path.write_text("corrupted after preflight")
        result = prepared.commit(post)
        assert result["confirmed_observations"] == 1005
        # Receipt replay remains safe even after all batches have completed.
        assert prepared.commit(post) == result
        spool = prepared.spool
    assert not spool.exists()
    with service.repository.transaction("owner") as tx:
        assert len(tx.list("observations")) == 1005
        assert len(tx.list("imports")) == 2


def test_invalid_last_row_sends_nothing(env, tmp_path):
    client, _, _ = env
    sid = source(client)
    path = tmp_path / "bad.csv"
    rows = [row(sid, day=i + 1) for i in range(1001)]
    rows[-1]["timezone"] = "not-a-zone"
    csv_file(path, rows)
    with pytest.raises(DomainError, match="no batches were sent"):
        with prepare_file(path, "canonical-csv", sid):
            pytest.fail("invalid file reached commit phase")


def test_xml_unsupported_entities_and_cleanup(tmp_path):
    path = tmp_path / "export.xml"
    path.write_text(
        '<HealthData><Record type="unsupported"/><Record type="HKQuantityTypeIdentifierStepCount" '
        'value="100" unit="count" startDate="2026-01-01 00:00:00 +0000" '
        'endDate="2026-01-01 01:00:00 +0000"/></HealthData>'
    )
    with prepare_file(path, "apple-health-xml", "source-1") as prepared:
        assert prepared.counts["skipped_types"] == {"unsupported": 1}
        assert prepared.counts["supported_observations"] == 1
    path.write_text('<!DOCTYPE a [<!ENTITY e "secret">]><HealthData>&e;</HealthData>')
    with pytest.raises(DomainError):
        with prepare_file(path, "apple-health-xml", "source-1"):
            pass
    for url in ["http://example.com", "https://name:secret@example.com", "https://example.com?q=1"]:
        with pytest.raises(ValueError):
            HTTPImporter(url, "token")
