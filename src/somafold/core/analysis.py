"""Deterministic, auditable personal comparisons. No model or medical score."""

from collections import defaultdict
from datetime import timedelta
from statistics import median
from zoneinfo import ZoneInfo

from .domain import instant


class BaselineAnalyst:
    version = "baseline-0.1.0"

    def build(self, observations, sources, timezone, now):
        zone = ZoneInfo(timezone)
        today = now.astimezone(zone).date()
        source_map = {s["id"]: s for s in sources}
        by_metric = defaultdict(list)
        warnings = set()
        for record in observations:
            if record["status"] != "active":
                continue
            row = record.get("override") or record["data"]
            if instant(row["event_start"]) > now or (row["event_end"] and instant(row["event_end"]) > now):
                warnings.add("future_observations_excluded")
                continue
            if row["quality"] in {"invalid", "questionable"}:
                warnings.add("flagged_observations_excluded")
                continue
            if row["metric_key"] == "diary.note" or (
                row["value"] is None and row["metric_key"] != "sleep.interval"
            ):
                continue
            by_metric[row["metric_key"]].append((record, row))
        metrics = []
        for metric, pairs in sorted(by_metric.items()):
            real_pairs = [
                (o, r)
                for o, r in pairs
                if o["data"]["origin_kind"] != "synthetic" and r["origin_kind"] != "synthetic"
            ]
            if real_pairs and len(real_pairs) != len(pairs):
                pairs = real_pairs
                warnings.add("synthetic_excluded_from_real_metric")
            source_ids = {r["source_id"] for _, r in pairs}
            chosen = min(source_ids, key=lambda sid: (source_map.get(sid, {}).get("priority", 100), sid))
            selected = [(o, r) for o, r in pairs if r["source_id"] == chosen]
            if len(source_ids) > 1:
                warnings.add("multiple_sources_selected_by_priority")
            latest = max(selected, key=lambda pair: instant(pair[1]["event_start"]))[1]
            segment = (latest["device_model"], latest["algorithm_version"])
            if any((r["device_model"], r["algorithm_version"]) != segment for _, r in selected):
                warnings.add("device_or_algorithm_change_segmented")
            selected = [(o, r) for o, r in selected if (r["device_model"], r["algorithm_version"]) == segment]
            if any(r["quality"] == "unknown" for _, r in selected):
                warnings.add("quality_unknown_present")
            if any(
                r["origin_kind"] == "synthetic" or o["data"]["origin_kind"] == "synthetic"
                for o, r in selected
            ):
                warnings.add("synthetic_data_present")
            daily = defaultdict(list)
            used = []
            unit = "hours" if metric == "sleep.interval" else latest["unit"]
            if metric == "sleep.interval":
                intervals = sorted(
                    (instant(r["event_start"]), instant(r["event_end"]), o["id"])
                    for o, r in selected
                    if r["category"] in {"asleep", "light", "deep", "rem"}
                )
                awake = [
                    (instant(r["event_start"]), instant(r["event_end"]), o["id"])
                    for o, r in selected
                    if r["category"] == "awake"
                ]
                # Group a sleep session with <=3h gaps, but never count those gaps as asleep.
                sessions = []
                for start, end, oid in intervals:
                    if sessions and start <= sessions[-1]["end"] + timedelta(hours=3):
                        session = sessions[-1]
                        session["end"] = max(session["end"], end)
                        session["intervals"].append((start, end))
                        session["ids"].append(oid)
                    else:
                        sessions.append({"end": end, "intervals": [(start, end)], "ids": [oid]})
                for session in sessions:
                    merged = []
                    for start, end in session["intervals"]:
                        if merged and start <= merged[-1][1]:
                            merged[-1][1] = max(merged[-1][1], end)
                        else:
                            merged.append([start, end])
                    for awake_start, awake_end, awake_id in awake:
                        remaining = []
                        for start, end in merged:
                            if awake_start < end and awake_end > start:
                                warnings.add("sleep_awake_overlap_subtracted")
                                used.append(awake_id)
                                if start < awake_start:
                                    remaining.append([start, awake_start])
                                if awake_end < end:
                                    remaining.append([awake_end, end])
                            else:
                                remaining.append([start, end])
                        merged = remaining
                    if not merged:
                        warnings.add("sleep_conflict_session_excluded")
                        continue
                    day = session["end"].astimezone(zone).date()
                    daily[day].append(sum((b - a).total_seconds() for a, b in merged) / 3600)
                    used.extend(session["ids"])
            else:
                for record, row in selected:
                    day = instant(row["event_start"]).astimezone(zone).date()
                    daily[day].append((record, row))
                for day, samples in list(daily.items()):
                    if metric == "activity.steps":
                        intervals = sorted(samples, key=lambda pair: instant(pair[1]["event_start"]))
                        previous_end = None
                        accepted = []
                        for record, row in intervals:
                            start, end = instant(row["event_start"]), instant(row["event_end"])
                            if (end - timedelta(microseconds=1)).astimezone(zone).date() != day:
                                warnings.add("cross_day_steps_need_source_split")
                                continue
                            if previous_end is not None and start < previous_end:
                                warnings.add("overlapping_steps_day_excluded")
                                accepted = []
                                break
                            previous_end = end
                            accepted.append((record, row))
                        if not accepted:
                            del daily[day]
                            continue
                        daily[day] = [sum(r["value"] for _, r in accepted)]
                        used.extend(o["id"] for o, _ in accepted)
                    else:
                        daily[day] = [median(r["value"] for _, r in samples)]
                        used.extend(o["id"] for o, _ in samples)
            daily_values = {d: sum(v) for d, v in daily.items() if d <= today}
            recent = [v for d, v in daily_values.items() if today - timedelta(days=6) <= d <= today]
            baseline = [v for d, v in daily_values.items() if today - timedelta(days=28) <= d < today]
            enough = len(recent) >= 3 and len(baseline) >= 14
            recent_value = median(recent) if recent else None
            baseline_value = median(baseline) if len(baseline) >= 14 else None
            used_ids = set(used)
            metrics.append(
                {
                    "metric_key": metric,
                    "source_id": chosen,
                    "unit": unit,
                    "status": "ready" if enough else "insufficient_data",
                    "recent_median": recent_value,
                    "baseline_median": baseline_value,
                    "difference": recent_value - baseline_value if enough else None,
                    "recent_valid_days": len(recent),
                    "baseline_valid_days": len(baseline),
                    "coverage_fraction": None,
                    "input_revision_ids": [
                        f"{o['id']}:{o['revision']}" for o, _ in selected if o["id"] in used_ids
                    ],
                    "daily": [{"date": d.isoformat(), "value": v} for d, v in sorted(daily_values.items())],
                    "device_model": segment[0],
                    "source_algorithm_version": segment[1],
                    "query_spec": {
                        "metric_key": metric,
                        "source_id": chosen,
                        "window_start": (today - timedelta(days=28)).isoformat(),
                        "window_end": today.isoformat(),
                        "timezone": timezone,
                    },
                }
            )
        return {
            "status": "ready" if any(m["status"] == "ready" for m in metrics) else "insufficient_data",
            "as_of": now.isoformat(),
            "timezone": timezone,
            "algorithm_version": self.version,
            "metrics": metrics,
            "warnings": sorted(warnings),
        }


class TemplateExplainer:
    version = "template-0.2.0"

    def explain(self, question, snapshot):
        claims = []
        names = {
            "sleep.interval": "Sleep duration",
            "activity.steps": "Steps",
            "heart.resting_rate": "Resting heart rate",
            "heart.hrv_sdnn": "HRV (SDNN)",
            "heart.hrv_rmssd": "HRV (RMSSD)",
            "diary.energy": "Self-reported energy",
        }
        units = {"hours": "hours", "count": "steps", "bpm": "bpm", "ms": "ms", "ordinal_1_5": "out of 5"}
        for metric in snapshot["metrics"]:
            if metric["recent_median"] is None:
                continue
            unit = units.get(metric["unit"], metric["unit"])
            text = (
                f"{names.get(metric['metric_key'], metric['metric_key'])}: "
                f"a median of {metric['recent_median']:.2f} {unit} across "
                f"{metric['recent_valid_days']} recorded days in the last 7 days."
            )
            if metric["difference"] is not None:
                text += (
                    f" This is {metric['difference']:+.2f} {unit} relative to your preceding 28-day baseline."
                )
            else:
                text += " There is not enough history to assess a change."
            claims.append(
                {"kind": "measured_comparison", "evidence_ids": [metric["evidence_id"]], "text": text}
            )
        return {
            "claims": claims,
            "text": "\n".join(c["text"] for c in claims)
            or "Connect a source or add records to build your baseline.",
            "provider_version": self.version,
            "mode": "deterministic_summary",
            "limitations": "An evidence summary, not a diagnosis or a causal explanation. Free-form medical advice is not supported.",
        }
