"""Shared loaders for Phase 6 offline risk analysis."""

import contextlib
import io
import json
from bisect import bisect_right
from pathlib import Path

import can

from can_network.dbc import load_and_validate
from defense.id_time_intrusion_detection import IdTimeIntrusionDetection
from experimental.risk.configuration import RiskConfig

ROOT = Path(__file__).resolve().parents[2]
RESULTS = Path("/mnt/yes-carla/risk-aware-cybersecurity/results")
CALIBRATION_PATH = ROOT / "configs/risk/phase6_calibration.json"
IDS_CONFIG = ROOT / "configs/ids/phase2_temporal_20hz.json"

SYNTHETIC_IDS = {0x610, 0x611}
AUTH_ID_RANGE = range(0x700, 0x760)


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line]


def dbc_schema():
    database, cycle_times = load_and_validate(str(ROOT / "data/carla.dbc"))
    control_ids = {
        message.frame_id for message in database.messages
        if message.name not in {"AUTOPILOT", "DOORS", "GENERAL_LIGHTS"}
    }
    lengths = {message.frame_id: message.length for message in database.messages}
    periods = {
        database.get_message_by_name(name).frame_id: float(period)
        for name, period in cycle_times.items()
        if name not in {"AUTOPILOT", "DOORS", "GENERAL_LIGHTS"}
    }
    return database, control_ids, lengths, periods


def load_run(run_dir):
    run_dir = Path(run_dir)
    manifest = json.loads((run_dir / "manifest.json").read_text())
    events = read_jsonl(run_dir / "events.jsonl")
    truth = read_jsonl(run_dir / "ground_truth.jsonl") if (run_dir / "ground_truth.jsonl").exists() else []
    imu = read_jsonl(run_dir / "sensors/imu.jsonl") if (run_dir / "sensors/imu.jsonl").exists() else []
    radar = read_jsonl(run_dir / "sensors/radar.jsonl") if (run_dir / "sensors/radar.jsonl").exists() else []
    states = sorted(
        (row for row in events if row.get("event_type") == "vehicle_state"),
        key=lambda row: row["simulation_frame"],
    )
    if not states:
        raise ValueError(f"run has no vehicle_state: {run_dir}")
    return {
        "dir": run_dir,
        "manifest": manifest,
        "events": events,
        "truth": truth,
        "imu": imu,
        "radar": radar,
        "states": states,
    }


def offline_ids_alerts(events, ids_config=IDS_CONFIG):
    """Replay the frozen Phase 2 IDS over recorded CAN observations (causal)."""
    detector = IdTimeIntrusionDetection()
    with contextlib.redirect_stdout(io.StringIO()):
        detector.load(str(ids_config))
    alerts = {}
    can_rx = sorted(
        (row for row in events if row.get("event_type") == "can_rx"),
        key=lambda row: (row.get("socketcan_timestamp") or 0.0, row.get("simulation_frame") or 0),
    )
    for row in can_rx:
        if int(row["can_id"]) >= 0x700:
            continue
        message = can.Message(
            arbitration_id=int(row["can_id"]),
            data=bytes.fromhex(row["payload"]),
            is_extended_id=False,
            timestamp=float(row["socketcan_timestamp"]),
        )
        before = sum(detector.intrusion_counter.values())
        with contextlib.redirect_stdout(io.StringIO()):
            detector.run(message)
        alerts[row["event_id"]] = {
            "alert": sum(detector.intrusion_counter.values()) > before,
            "unknown_id": int(row["can_id"]) not in detector.known_ids,
        }
    return alerts


def truth_emissions(truth):
    return {
        row["emission_id"]: row
        for row in truth if row.get("event_type") == "emission_truth"
    }


def accepted_control_emission_ids(events, truth):
    """Return the set of accepted control data emissions, or None if unprotected."""
    decisions = [row for row in events if row.get("event_type") == "validation_decision"]
    if not decisions:
        return None
    emissions = truth_emissions(truth)
    accepted = set()
    for decision in decisions:
        if not decision.get("accepted"):
            continue
        emission_id = decision.get("source_emission_id")
        meta = emissions.get(emission_id)
        if meta and meta.get("frame_role") == "authentication":
            emission_id = meta.get("original_emission_id")
        if emission_id:
            accepted.add(emission_id)
    return accepted


def structural_flag(row, lengths):
    can_id = int(row["can_id"])
    if can_id in lengths:
        if row.get("dlc") != lengths[can_id]:
            return True
        return row.get("decoded_signals") is None
    if can_id in SYNTHETIC_IDS or can_id in AUTH_ID_RANGE:
        return False
    return True


def defense_rejections(events):
    rejections = []
    for row in events:
        if row.get("event_type") not in (
            "validation_decision", "access_decision", "admission_decision",
        ):
            continue
        if row.get("accepted"):
            continue
        reason = row.get("rejection_reason") or row.get("reason")
        if not reason:
            continue
        rejections.append({
            "reason": reason,
            "frame": row.get("simulation_frame"),
            "can_id": row.get("can_id"),
        })
    return rejections


def has_defense_telemetry(events):
    return any(
        row.get("event_type") in ("validation_decision", "access_decision", "admission_decision")
        for row in events
    )


def build_observations(run, control_ids, lengths, ids_alerts, accepted_ids):
    """Build one observation per CARLA tick, using only causal data."""
    states = run["states"]
    frames = [row["simulation_frame"] for row in states]
    start_time = states[0]["simulation_time"]
    can_rx = [row for row in run["events"] if row.get("event_type") == "can_rx"]
    defense = defense_rejections(run["events"])
    imu_by_frame = {row["sensor_data"]["frame"]: row["sensor_data"] for row in run["imu"]}
    radar_by_frame = {row["sensor_data"]["frame"]: row["sensor_data"] for row in run["radar"]}
    intended = {
        row["simulation_frame"]: row["intended_control"]
        for row in run["events"] if row.get("event_type") == "intended_control"
    }

    def tick_index(frame):
        index = bisect_right(frames, frame) - 1
        return min(max(index, 0), len(frames) - 1)

    can_by_tick = {}
    for row in can_rx:
        index = tick_index(row.get("simulation_frame", frames[0]))
        can_by_tick.setdefault(index, []).append(row)
    defense_by_tick = {}
    for row in defense:
        index = tick_index(row.get("frame", frames[0]))
        defense_by_tick.setdefault(index, []).append(row)

    observations = []
    for index, state in enumerate(states):
        frame = state["simulation_frame"]
        time_value = state["simulation_time"] - start_time
        can_items = []
        accepts = []
        for row in can_by_tick.get(index, ()):
            can_id = int(row["can_id"])
            can_items.append({
                "can_id": can_id,
                "ids_alert": bool(ids_alerts.get(row["event_id"], {}).get("alert")),
                "ids_unknown_id": bool(ids_alerts.get(row["event_id"], {}).get("unknown_id")),
                "structural": structural_flag(row, lengths),
                "key": row["event_id"],
            })
            if can_id in control_ids and (accepted_ids is None or row.get("emission_id") in accepted_ids):
                accepts.append({"can_id": can_id, "time": time_value})
        imu_sample = None
        for offset in (0, -1, 1, -2, 2):
            candidate = imu_by_frame.get(frame + offset)
            if candidate is not None:
                imu_sample = candidate
                break
        radar_sample = None
        for offset in (0, -1, 1, -2, 2):
            candidate = radar_by_frame.get(frame + offset)
            if candidate is not None:
                radar_sample = candidate
                break
        reference = intended.get(frame)
        observations.append({
            "run_id": run["manifest"].get("run_id"),
            "frame": frame,
            "time": time_value,
            "can": can_items,
            "defense": defense_by_tick.get(index, ()),
            "accepts": accepts,
            "imu": None if imu_sample is None else {
                "gyro_z": float(imu_sample["gyroscope"]["z"]),
                "speed": float(state["vehicle_state"]["speed"]),
            },
            "reference": None if reference is None else {"steer": float(reference["steer"])},
            "radar": None if radar_sample is None else {"detections": radar_sample["detections"]},
        })
    return observations


def build_monitor(config, run, control_ids, lengths):
    """Create a monitor and the causal observations for one run."""
    ids_alerts = offline_ids_alerts(run["events"])
    accepted = accepted_control_emission_ids(run["events"], run["truth"])
    observations = build_observations(run, control_ids, lengths, ids_alerts, accepted)
    _, _, _, periods = dbc_schema()
    from experimental.risk.monitor import RiskMonitor
    monitor = RiskMonitor(
        config, periods, enriched_supported=has_defense_telemetry(run["events"]),
    )
    can_rx = [row for row in run["events"] if row.get("event_type") == "can_rx"]
    has_live_ids = any("ids_alert" in row for row in can_rx)
    live_alerts = sum(1 for row in can_rx if row.get("ids_alert"))
    offline_alerts = sum(1 for value in ids_alerts.values() if value.get("alert"))
    return monitor, observations, {
        "live_ids_available": has_live_ids,
        "live_ids_alerts": live_alerts,
        "offline_ids_alerts": offline_alerts,
        "ids_replay_matches": (not has_live_ids) or live_alerts == offline_alerts,
        "accepted_control_emissions": len(accepted) if accepted is not None else None,
    }


def load_risk_config(path=CALIBRATION_PATH):
    raw = json.loads(Path(path).read_text())
    return RiskConfig.from_dict(raw["config"])
