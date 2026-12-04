"""Platform envelopes end here. The domain receives versioned canonical groups."""

from ..core.domain import DomainError, instant, validate_timezone
from .ingest import fingerprint, health_connect_record


def health_connect_groups(body):
    validate_timezone(body["timezone"])
    groups = []
    for record in body["records"]:
        try:
            metadata = record["metadata"]
            parent = metadata["id"]
            version = metadata["lastModifiedTime"]
            if not isinstance(parent, str) or not 1 <= len(parent) <= 120:
                raise ValueError("Invalid source identity")
            instant(version)
            rows = health_connect_record(record, body["source_id"], body["timezone"])
            if not rows:
                raise ValueError("Unsupported record type")
            # Sleep stages can disappear, reappear or be renumbered after an edit.
            # Versioned child identities prevent a removed stage from resurrecting a tombstone.
            if record["recordType"] == "SleepSessionRecord":
                for i, row in enumerate(rows):
                    row["external_id"] = f"{parent}:v:{fingerprint(version)[:16]}:{i}"
            groups.append(
                {
                    "external_id": parent,
                    "source_version": version,
                    "version_at": version,
                    "observations": rows,
                }
            )
        except (KeyError, TypeError, ValueError, AttributeError):
            raise DomainError(
                "PLATFORM_RECORD_INVALID", "Check the record identity, type, version and required fields."
            ) from None
    return {k: body[k] for k in ("source_id", "batch_id", "previous_cursor", "next_cursor", "deletions")} | {
        "groups": groups
    }
