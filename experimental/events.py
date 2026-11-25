import math
import time
import uuid
from datetime import datetime, timezone


SCHEMA_VERSION = "1.0"


def event(event_type, run_id, scenario_id, **fields):
    if not event_type or not run_id or not scenario_id:
        raise ValueError("event_type, run_id and scenario_id are required")
    record = {
        "schema_version": SCHEMA_VERSION,
        "event_id": fields.pop("event_id", str(uuid.uuid4())),
        "run_id": run_id,
        "scenario_id": scenario_id,
        "event_type": event_type,
        "monotonic_time": fields.pop("monotonic_time", time.monotonic()),
        "wall_time_utc": fields.pop(
            "wall_time_utc", datetime.now(timezone.utc).isoformat()
        ),
    }
    record.update({key: value for key, value in fields.items() if value is not None})
    validate_event(record)
    return record


def validate_event(record):
    required = {"schema_version", "event_id", "run_id", "scenario_id", "event_type"}
    missing = required - set(record)
    if missing:
        raise ValueError(f"missing event fields: {sorted(missing)}")
    for name in ("simulation_time", "monotonic_time", "socketcan_timestamp"):
        if name in record and not math.isfinite(float(record[name])):
            raise ValueError(f"{name} must be finite")
    if "simulation_frame" in record and int(record["simulation_frame"]) < 0:
        raise ValueError("simulation_frame must be non-negative")
    return record


def ids_view(record):
    """Return only fields that a detector may legitimately observe."""
    allowed = {
        "simulation_frame",
        "simulation_time",
        "monotonic_time",
        "socketcan_timestamp",
        "can_id",
        "dlc",
        "payload",
    }
    return {key: record[key] for key in allowed if key in record}
