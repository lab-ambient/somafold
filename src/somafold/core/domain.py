"""Canonical observation validation shared by every input adapter."""

import math
from datetime import UTC, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class DomainError(Exception):
    def __init__(self, code: str, message: str, status: int = 422):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


class SystemClock:
    def now(self):
        return datetime.now(UTC)


def instant(value: str) -> datetime:
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if result.tzinfo is None:
            raise ValueError()
        return result
    except (ValueError, TypeError, AttributeError):
        raise DomainError("INVALID_TIME", "Use an ISO 8601 timestamp with an explicit UTC offset.") from None


def validate_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, TypeError, ValueError):
        raise DomainError("INVALID_TIMEZONE", "Use a valid IANA time zone.") from None
    return value


UNITS = {
    "activity.steps": "count",
    "heart.resting_rate": "bpm",
    "heart.hrv_sdnn": "ms",
    "heart.hrv_rmssd": "ms",
    "diary.energy": "ordinal_1_5",
    "diary.note": None,
    "sleep.interval": None,
}
FIELDS = {
    "schema_version",
    "source_id",
    "external_id",
    "source_version",
    "metric_key",
    "event_start",
    "event_end",
    "timezone",
    "recorded_at",
    "origin_kind",
    "value",
    "unit",
    "category",
    "quality",
    "coverage_fraction",
    "missing_reason",
    "device_model",
    "algorithm_version",
}


def observation(raw: dict) -> dict:
    if not isinstance(raw, dict) or set(raw) - FIELDS:
        raise DomainError("INVALID_OBSERVATION", "The observation contains unsupported fields.")
    row = {
        "schema_version": "0.1",
        "source_version": "1",
        "event_end": None,
        "value": None,
        "unit": None,
        "category": None,
        "quality": "unknown",
        "coverage_fraction": None,
        "missing_reason": None,
        "device_model": None,
        "algorithm_version": None,
        **raw,
    }
    for key in ("source_id", "external_id", "source_version", "metric_key", "timezone", "origin_kind"):
        if not isinstance(row.get(key), str) or not 0 < len(row[key]) <= 200:
            raise DomainError("INVALID_OBSERVATION", f"Field {key} must be a string of 1–200 characters.")
    if row["schema_version"] != "0.1":
        raise DomainError("UNSUPPORTED_SCHEMA", "Only schema_version 0.1 is supported.")
    start = instant(row.get("event_start"))
    instant(row.get("recorded_at"))
    end = instant(row["event_end"]) if row["event_end"] is not None else None
    if end is not None and end <= start:
        raise DomainError("INVALID_INTERVAL", "event_end must be later than event_start.")
    validate_timezone(row["timezone"])
    metric, value = row["metric_key"], row["value"]
    if metric not in UNITS or row["unit"] != UNITS[metric]:
        raise DomainError("INVALID_METRIC", "The metric is unsupported or its unit does not match.")
    if row["origin_kind"] not in {"device_derived", "self_report", "synthetic"}:
        raise DomainError("INVALID_ORIGIN", "Unsupported observation origin.")
    if row["quality"] not in {"valid", "questionable", "invalid", "unknown"}:
        raise DomainError("INVALID_QUALITY", "Unsupported data quality status.")
    coverage = row["coverage_fraction"]
    if coverage is not None and (type(coverage) not in (int, float) or not 0 <= coverage <= 1):
        raise DomainError("INVALID_COVERAGE", "Coverage must be between 0 and 1.")
    for key in ("missing_reason", "device_model", "algorithm_version"):
        if row[key] is not None and (not isinstance(row[key], str) or len(row[key]) > 500):
            raise DomainError("INVALID_OBSERVATION", f"Field {key} must not exceed 500 characters.")
    if metric.startswith("diary.") and row["origin_kind"] == "device_derived":
        raise DomainError("INVALID_ORIGIN", "Journal entries must be self-reported or synthetic.")
    if metric == "sleep.interval":
        if (
            end is None
            or value is not None
            or row["category"] not in {"asleep", "light", "deep", "rem", "awake", "in_bed"}
        ):
            raise DomainError("INVALID_SLEEP", "Sleep requires an interval, a category and a null value.")
    elif row["category"] is not None:
        raise DomainError("INVALID_CATEGORY", "Non-sleep metrics must have a null category.")
    elif metric == "diary.note":
        if not isinstance(value, str) or not 1 <= len(value) <= 2000:
            raise DomainError("INVALID_NOTE", "Journal entries must contain 1–2000 characters.")
    elif value is None:
        if not row["missing_reason"]:
            raise DomainError("MISSING_REASON", "A null value requires missing_reason.")
    else:
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise DomainError("INVALID_VALUE", "Values must be finite and nonnegative.")
        if metric in {"activity.steps", "diary.energy"} and int(value) != value:
            raise DomainError("INVALID_VALUE", "Counts and energy ratings must be integers.")
        if metric == "diary.energy" and not 1 <= value <= 5:
            raise DomainError("INVALID_VALUE", "Energy ratings must be between 1 and 5.")
    if metric == "activity.steps" and end is None:
        raise DomainError("INVALID_INTERVAL", "Step counts require an explicit measurement interval.")
    return row
