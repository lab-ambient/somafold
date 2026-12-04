"""Source compatibility lives outside the domain. No provider account is required."""

import csv
import hashlib
import io
import json
from datetime import datetime

from defusedxml.ElementTree import iterparse

from ..core.domain import DomainError, observation, validate_timezone

CATALOG = [
    {
        "id": "canonical-json",
        "name": "Standard JSON",
        "accept": ".json",
        "status": "tested",
        "description": "Canonical observations from your own devices and applications.",
    },
    {
        "id": "canonical-csv",
        "name": "Standard CSV",
        "accept": ".csv",
        "status": "tested",
        "description": "Tabular observations with explicit units and time zones.",
    },
    {
        "id": "apple-health-xml",
        "name": "Apple Health export",
        "accept": ".xml",
        "status": "tested",
        "description": "Read an export.xml file. Supported records only; unsupported types are reported.",
    },
    {
        "id": "healthkit-json",
        "name": "HealthKit records",
        "accept": ".json",
        "status": "tested_mapping",
        "description": "HealthKit bridge records. The optional native package handles authorization and anchors.",
    },
    {
        "id": "health-connect-json",
        "name": "Health Connect records",
        "accept": ".json",
        "status": "tested_mapping",
        "description": "Android record envelopes. The optional native library handles platform reads.",
    },
]

APPLE = {
    "HKQuantityTypeIdentifierStepCount": ("activity.steps", "count"),
    "HKQuantityTypeIdentifierRestingHeartRate": ("heart.resting_rate", "bpm"),
    "HKQuantityTypeIdentifierHeartRateVariabilitySDNN": ("heart.hrv_sdnn", "ms"),
    "HKCategoryTypeIdentifierSleepAnalysis": ("sleep.interval", None),
}
SLEEP = {
    "HKCategoryValueSleepAnalysisInBed": "in_bed",
    "HKCategoryValueSleepAnalysisAsleep": "asleep",
    "HKCategoryValueSleepAnalysisAsleepUnspecified": "asleep",
    "HKCategoryValueSleepAnalysisAwake": "awake",
    "HKCategoryValueSleepAnalysisAsleepCore": "light",
    "HKCategoryValueSleepAnalysisAsleepDeep": "deep",
    "HKCategoryValueSleepAnalysisAsleepREM": "rem",
    "0": "in_bed",
    "1": "asleep",
    "2": "awake",
    "3": "light",
    "4": "deep",
    "5": "rem",
}


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("A timestamp is missing")
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S %z").isoformat()
    except ValueError:
        return value


def apple_record(raw, source_id, zone):
    kind = raw.get("type")
    if kind not in APPLE:
        return []
    metric, unit = APPLE[kind]
    start, end = timestamp(raw.get("startDate")), timestamp(raw.get("endDate"))
    identity = raw.get("uuid") or fingerprint(
        [kind, raw.get("sourceName"), raw.get("sourceBundle"), start, end, raw.get("creationDate")]
    )
    result = {
        "source_id": source_id,
        "external_id": identity,
        "source_version": fingerprint(raw),
        "metric_key": metric,
        "event_start": start,
        "event_end": end if metric in {"sleep.interval", "activity.steps"} else None,
        "recorded_at": timestamp(raw.get("creationDate", raw.get("endDate"))),
        "timezone": zone,
        "origin_kind": "device_derived",
        "quality": "unknown",
        "unit": unit,
        "device_model": str(raw.get("sourceBundle") or raw.get("sourceName") or "Apple Health")[:200],
        "algorithm_version": "apple-map-1:" + str(raw.get("sourceVersion", "unknown"))[:100],
    }
    if metric == "sleep.interval":
        category = SLEEP.get(str(raw.get("value")))
        if category is None:
            raise ValueError("Unsupported Apple sleep category")
        result.update(value=None, category=category)
    else:
        value = float(raw["value"])
        raw_unit = raw.get("unit")
        expected = {"count": {"count"}, "bpm": {"count/min", "bpm"}, "ms": {"ms", "s"}}[unit]
        if raw_unit not in expected:
            raise ValueError("Unsupported Apple measurement unit")
        if unit == "ms" and raw_unit == "s":
            value *= 1000
        result["value"] = value
    return [observation(result)]


def health_connect_record(raw, source_id, zone):
    kind = raw.get("recordType")
    supported = {
        "StepsRecord",
        "RestingHeartRateRecord",
        "HeartRateVariabilityRmssdRecord",
        "SleepSessionRecord",
    }
    if kind not in supported:
        return []
    metadata = raw.get("metadata", {})
    identity = metadata["id"]
    modified = metadata["lastModifiedTime"]
    common = {
        "source_id": source_id,
        "source_version": modified,
        "recorded_at": modified,
        "timezone": zone,
        "quality": "unknown",
        "origin_kind": "device_derived",
        "device_model": str(metadata.get("dataOrigin", "Health Connect"))[:200],
        "algorithm_version": "health-connect-map-1",
    }
    if kind == "SleepSessionRecord":
        stages = raw.get("stages", [])
        if not stages:
            return [
                observation(
                    {
                        **common,
                        "external_id": identity,
                        "metric_key": "sleep.interval",
                        "event_start": raw["startTime"],
                        "event_end": raw["endTime"],
                        "category": "in_bed",
                        "value": None,
                        "unit": None,
                    }
                )
            ]
        mapping = {1: "awake", 2: "asleep", 3: "awake", 4: "light", 5: "deep", 6: "rem"}
        rows = []
        for index, stage in enumerate(stages):
            category = mapping.get(stage["stage"])
            if category is None:
                # Unknown stages must not silently become asleep.
                category = "in_bed"
            rows.append(
                observation(
                    {
                        **common,
                        "external_id": f"{identity}:stage:{index}",
                        "metric_key": "sleep.interval",
                        "event_start": stage["startTime"],
                        "event_end": stage["endTime"],
                        "category": category,
                        "value": None,
                        "unit": None,
                    }
                )
            )
        return rows
    metric, unit, key = {
        "StepsRecord": ("activity.steps", "count", "count"),
        "RestingHeartRateRecord": ("heart.resting_rate", "bpm", "beatsPerMinute"),
        "HeartRateVariabilityRmssdRecord": ("heart.hrv_rmssd", "ms", "heartRateVariabilityMillis"),
    }[kind]
    return [
        observation(
            {
                **common,
                "external_id": identity,
                "metric_key": metric,
                "event_start": raw.get("time", raw.get("startTime")),
                "event_end": raw.get("endTime") if kind == "StepsRecord" else None,
                "value": raw[key],
                "unit": unit,
            }
        )
    ]


def convert(adapter_id, content, source_id, zone):
    """Return a preview; no mutation, account lookup or network request occurs here."""
    validate_timezone(zone)
    if adapter_id not in {entry["id"] for entry in CATALOG}:
        raise DomainError("UNSUPPORTED_ADAPTER", "Choose an adapter from the supported catalog.")
    rows, errors, skipped = [], [], {}
    count = 0
    try:
        if adapter_id == "apple-health-xml":
            records = (
                element.attrib
                for _, element in iterparse(io.StringIO(content), events=("end",))
                if element.tag == "Record"
            )
        elif adapter_id == "canonical-csv":
            records = csv.DictReader(io.StringIO(content))
        else:
            parsed = json.loads(content)
            records = (
                parsed if isinstance(parsed, list) else parsed.get("records", parsed.get("observations"))
            )
            if not isinstance(records, list):
                raise ValueError("Expected an array of records")
        for count, record in enumerate(records, 1):
            if count > 10000:
                raise DomainError(
                    "ADAPTER_LIMIT",
                    "Split files into at most 10,000 input records and 1,000 supported observations per import.",
                )
            try:
                if not isinstance(record, dict):
                    raise ValueError("Each record must be an object")
                if adapter_id.startswith("canonical"):
                    value = dict(record)
                    if adapter_id == "canonical-csv":
                        if None in value:
                            raise ValueError("CSV row has extra columns")
                        value = {k: v if v != "" else None for k, v in value.items()}
                        for key in ("value", "coverage_fraction"):
                            if value.get(key) is not None and not (
                                key == "value" and value.get("metric_key") == "diary.note"
                            ):
                                value[key] = float(value[key])
                    converted = [observation({**value, "source_id": source_id})]
                elif adapter_id in {"apple-health-xml", "healthkit-json"}:
                    converted = apple_record(record, source_id, zone)
                else:
                    converted = health_connect_record(record, source_id, zone)
                if not converted:
                    kind = str(record.get("type", record.get("recordType", "unknown")))[:150]
                    skipped[kind] = skipped.get(kind, 0) + 1
                rows.extend(converted)
                if len(rows) > 1000:
                    raise DomainError(
                        "ADAPTER_LIMIT",
                        "Split this export into batches of at most 1,000 supported observations.",
                    )
            except DomainError as exc:
                if exc.code == "ADAPTER_LIMIT":
                    raise
                errors.append({"row": count, "code": exc.code, "message": exc.message})
            except (KeyError, ValueError, TypeError, AttributeError):
                errors.append(
                    {
                        "row": count,
                        "code": "ADAPTER_RECORD_INVALID",
                        "message": "Check the record fields, units and timestamps against the adapter contract.",
                    }
                )
    except DomainError:
        raise
    except Exception:
        # Parser exceptions can include private record content. Never echo their text.
        raise DomainError(
            "ADAPTER_PARSE_ERROR",
            "Could not parse the file. Use valid JSON, CSV or XML without external entities.",
        ) from None
    return {
        "observations": rows,
        "errors": errors,
        "input_records": count,
        "supported_observations": len(rows),
        "skipped_types": skipped,
        "adapter_id": adapter_id,
        "adapter_version": "1",
    }
