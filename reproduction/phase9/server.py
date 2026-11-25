#!/usr/bin/env python3
"""Phase 9 local demonstrator backend (standard library only).

Serves the static interface and read-only JSON built from recorded artifacts.
It never talks to CARLA or SocketCAN and never modifies logs.
"""

import argparse
import hashlib
import json
import math
import mimetypes
import os
import statistics
import sys
from bisect import bisect_left
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

STATIC = Path(__file__).resolve().parent / "static"
DEFAULT_RESULTS = Path(
    os.environ.get("RA9_RESULTS", "/mnt/yes-carla/risk-aware-cybersecurity/results")
)

PHASE_DIRS = {
    "phase3": "phase3",
    "phase4": "phase4",
    "phase5": "phase5",
    "phase7": "phase7",
}
DATASET_SOURCE = {
    "phase3": "Phase 3 functional campaign",
    "phase4": "Phase 4 A1 campaign",
    "phase5": "Phase 5 A2 campaign",
    "phase7": "Phase 7 exploratory reconstruction",
    "phase8": "Phase 8 confirmatory campaign",
}
ECU_CONDITIONS = ("E06", "E07", "E08", "E09", "E10", "E11")
SYBIL_CONDITIONS = ("E13", "E14", "E15", "E16", "E17")
REPLAY_CONDITIONS = ("M01", "M02", "M03", "M04", "M05", "M06", "E01", "E02", "E03", "E04", "E05")


def read_json(path):
    return json.loads(Path(path).read_text())


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def condition_of(run_id):
    return run_id.split("-")[1]


def classify(run_id, phase, repetition):
    if repetition == 0 or "-r00-" in run_id:
        return "smoke"
    if phase == "phase8":
        return "official"
    if phase in ("phase3", "phase4", "phase5") and repetition is not None and 1 <= repetition <= 3:
        return "official"
    return "exploratory"


def has_vehicle_state(path):
    """Light check used to mark a preserved smoke as non-playable."""
    events = path / "events.jsonl"
    if not events.exists():
        return False
    try:
        with events.open() as handle:
            for line in handle:
                if '"vehicle_state"' in line:
                    return True
    except OSError:
        return False
    return False


def nearest_index(sorted_frames, frame):
    """Return the tick index whose simulation frame is closest to frame."""
    if not sorted_frames:
        return None
    position = bisect_left(sorted_frames, frame)
    if position <= 0:
        return 0
    if position >= len(sorted_frames):
        return len(sorted_frames) - 1
    before, after = sorted_frames[position - 1], sorted_frames[position]
    return position - 1 if abs(frame - before) <= abs(after - frame) else position


def run_paths(results):
    found = []
    phase8_manifest = results / "phase8" / "campaign_manifest.json"
    if phase8_manifest.exists():
        for record in read_json(phase8_manifest).get("records", []):
            path = Path(record["run_dir"])
            if path.exists():
                found.append((path, "phase8", record))
    for phase, relative in PHASE_DIRS.items():
        directory = results / relative
        if not directory.exists():
            continue
        seen = set()
        for path in sorted(directory.glob("S0*")):
            if path.name in seen:
                continue
            seen.add(path.name)
            if not (path / "manifest.json").exists():
                continue
            found.append((path, phase, {"manifest": read_json(path / "manifest.json")}))
    return found


def build_meta(path, phase, record, results):
    manifest = read_json(path / "manifest.json")
    summary = read_json(path / "summary.json")
    run_id = manifest.get("run_id", path.name)
    condition = manifest.get("condition") or condition_of(run_id)
    repetition = manifest.get("repetition")
    if repetition is None:
        repetition = 0 if "-r00-" in run_id else 1
    scenario = manifest.get("scenario_id") or ("S06" if run_id.startswith("S06") else "S03")
    category = "replay"
    if condition in ECU_CONDITIONS:
        category = "ecu"
    elif condition in SYBIL_CONDITIONS:
        category = "sybil"
    run_type = classify(run_id, phase, repetition)
    code = manifest.get("code") or {}
    return {
        "run_id": run_id,
        "phase": phase,
        "dataset_source": DATASET_SOURCE.get(phase, phase),
        "condition": condition,
        "scenario": scenario,
        "category": category,
        "repetition": repetition,
        "block": (record or {}).get("block"),
        "run_type": run_type,
        "started_utc": manifest.get("started_utc"),
        "code_head": code.get("head"),
        "config_sha256": manifest.get("config_sha256"),
        "manifest_sha256": sha(path / "manifest.json"),
        "summary_sha256": sha(path / "summary.json"),
        "path": str(path),
        "summary": {
            key: summary.get(key) for key in (
                "frames", "final_yaw_degree", "displacement_m", "maximum_speed_mps",
                "replay_events", "replay_commands_accepted", "replay_commands_rejected",
                "safety_timeout_events",
            )
        },
        "features": manifest.get("condition_features") or {},
    }


def build_run(path, meta, results):
    events = read_jsonl(path / "events.jsonl")
    states = sorted(
        (row for row in events if row.get("event_type") == "vehicle_state"),
        key=lambda row: row["simulation_frame"],
    )
    if not states:
        return {
            "run_id": meta["run_id"], "meta": meta, "timeline": [], "frames": [],
            "vehicle": {"x": [], "y": [], "yaw": [], "speed": [], "acceleration": []},
            "controls": {"intended": [], "received": [], "applied": []},
            "risk": None, "response": None, "detections": [], "rejections": [],
            "decisions": [], "replay_window": [], "replay_frames": [], "replay_events": 0,
            "adversarial_labels": [], "ground_truth_available": False, "ecu": None,
            "sessions": None, "timeline_events": [],
            "load_error": "no vehicle_state records in this preserved smoke",
        }
    frames = [row["simulation_frame"] for row in states]
    t0 = states[0]["simulation_time"]
    timeline = [row["simulation_time"] - t0 for row in states]
    frame_time = {frame: timeline[index] for index, frame in enumerate(frames)}
    length = len(states)

    def time_for(row):
        # Frames are the only common clock: some scenario events store a
        # scenario-relative simulation_time while vehicle_state stores the
        # absolute CARLA clock. Mapping by frame keeps one timeline.
        frame = row.get("simulation_frame")
        if frame is not None:
            index = nearest_index(frames, frame)
            if index is not None:
                return timeline[index]
        value = row.get("simulation_time")
        if value is not None:
            return value - t0
        return None

    def tick_for(row):
        return nearest_index(frames, row.get("simulation_frame"))

    def aligned(mapping, default=None):
        return [mapping.get(frame, default) for frame in frames]

    intended = {row["simulation_frame"]: row["intended_control"] for row in events if row.get("event_type") == "intended_control"}
    received = {row["simulation_frame"]: row["received_control"] for row in events if row.get("event_type") == "received_control"}
    applied = {row["simulation_frame"]: row["applied_control"] for row in events if row.get("event_type") == "control_applied"}
    intended = {frame: value for frame, value in intended.items() if value}
    received = {frame: value for frame, value in received.items() if value}
    applied = {frame: value for frame, value in applied.items() if value}

    vehicle = {
        "x": [row["vehicle_state"]["position"]["x"] for row in states],
        "y": [row["vehicle_state"]["position"]["y"] for row in states],
        "yaw": [row["vehicle_state"]["orientation"]["yaw"] for row in states],
        "speed": [row["vehicle_state"]["speed"] for row in states],
        "acceleration": [
            math.sqrt(
                row["vehicle_state"]["acceleration"]["x"] ** 2
                + row["vehicle_state"]["acceleration"]["y"] ** 2
            ) for row in states
        ],
    }
    controls = {
        "intended": [intended.get(frame) for frame in frames],
        "received": [received.get(frame) for frame in frames],
        "applied": [applied.get(frame) for frame in frames],
    }

    # Ground truth is retrospective analysis material. It is never an
    # operational input in the recorded experiments.
    ground_truth = []
    gt_path = path / "ground_truth.jsonl"
    if gt_path.exists():
        ground_truth = read_jsonl(gt_path)
    replay_events = [row for row in ground_truth if row.get("event_type") == "replay_event"]
    replay_ticks = sorted(filter(lambda value: value is not None, (tick_for(row) for row in replay_events)))
    replay_window = []
    replay_frames = []
    if replay_ticks:
        replay_window = [timeline[replay_ticks[0]], timeline[replay_ticks[-1]]]
        replay_frames = [frames[replay_ticks[0]], frames[replay_ticks[-1]]]
        if len(replay_window) == 2 and replay_window[1] <= replay_window[0]:
            replay_window[1] = timeline[min(len(timeline) - 1, replay_ticks[-1] + 1)]
    adversarial_labels = sorted({
        row.get("experimental_label") for row in ground_truth
        if row.get("experimental_label") and row.get("experimental_label") != "legitimate"
    }) if ground_truth else []

    detection_rows = [row for row in events if row.get("event_type") == "can_rx" and row.get("ids_alert")]
    detections = []
    seen_detections = set()
    for row in detection_rows:
        key = (row.get("simulation_frame"), row.get("can_id"))
        if key in seen_detections:
            continue
        seen_detections.add(key)
        detections.append({
            "time": time_for(row),
            "frame": row.get("simulation_frame"),
            "can_id": row.get("can_id"),
            "kind": "ids_alert",
        })
    detections.sort(key=lambda item: item["time"] if item["time"] is not None else 0.0)

    rejections = []
    all_decisions = []
    seen_rejections = set()
    for row in events:
        event_type = row.get("event_type")
        if event_type not in ("validation_decision", "access_decision", "admission_decision"):
            continue
        decision = str(row.get("decision") or row.get("decision_status") or "").lower()
        reason = row.get("rejection_reason") or row.get("reason")
        moment = time_for(row)
        item = {
            "time": moment,
            "frame": row.get("simulation_frame"),
            "decision": decision,
            "reason": reason,
            "authenticated": row.get("authenticated"),
            "source": event_type,
        }
        all_decisions.append(item)
        if decision not in ("rejected", "expired"):
            continue
        key = (row.get("simulation_frame"), decision, reason)
        if key in seen_rejections:
            continue
        seen_rejections.add(key)
        rejections.append(item)
    rejections.sort(key=lambda item: item["time"] if item["time"] is not None else 0.0)

    risk = None
    response = None
    risk_rows = [row for row in events if row.get("event_type") == "risk_mitigation"]
    if risk_rows:
        by_frame = {row["simulation_frame"]: row for row in risk_rows}

        def value(name):
            return [by_frame.get(frame, {}).get(name) for frame in frames]

        rcan = value("rcan")
        rdeadline = value("rdeadline")
        rcurv = value("rcurv")
        rttc = value("rttc")
        cyber, physical, integrated = [], [], []
        coverage = []
        for index in range(length):
            available = [
                ("can", rcan[index]),
                ("deadline", rdeadline[index]),
                ("curv", rcurv[index]),
                ("ttc", rttc[index]),
            ]
            present = [(name, item) for name, item in available if item is not None]
            coverage.append({
                "ratio": len(present) / 4.0,
                "count": len(present),
                "total": 4,
                "available": {name: item is not None for name, item in available},
            })

            def noisy(family):
                family = [(name, item) for name, item in family if item is not None]
                if not family:
                    return None
                product = 1.0
                for _, item in family:
                    product *= 1.0 - min(1.0, max(0.0, item))
                return 1.0 - product

            cyber_value = noisy([("can", rcan[index]), ("deadline", rdeadline[index])])
            physical_value = noisy([("curv", rcurv[index]), ("ttc", rttc[index])])
            terms = [item for item in (cyber_value, physical_value) if item is not None]
            integrated_value = None
            if terms:
                product = 1.0
                for item in terms:
                    product *= 1.0 - min(1.0, max(0.0, item))
                integrated_value = 1.0 - product
            cyber.append(cyber_value)
            physical.append(physical_value)
            integrated.append(integrated_value)
        risk = {
            "rcan": rcan,
            "rdeadline": rdeadline,
            "rcurv": rcurv,
            "rttc": rttc,
            "cyber": cyber,
            "physical": physical,
            "integrated": integrated,
            "coverage": coverage,
            "basis": "computed from recorded indicators (frozen noisy-OR, unit weights)",
            "perspective": "in-run mitigation monitor",
        }
        response = {
            "response": value("response"),
            "reason": value("reason"),
            "alpha_lateral": value("alpha_lateral"),
            "alpha_longitudinal": value("alpha_longitudinal"),
            "shadow": value("shadow"),
            "event_status": value("event_status"),
            "protection": [by_frame.get(frame, {}).get("protection_control") for frame in frames],
            "final": [by_frame.get(frame, {}).get("final_control") for frame in frames],
            "reference_status": value("reference_status"),
        }
    else:
        risk_path = results / "phase6" / "risk" / f"{meta['run_id']}.jsonl"
        if risk_path.exists():
            rows = read_jsonl(risk_path)
            by_frame = {row["simulation_frame"]: row for row in rows}

            def value(name):
                return [by_frame.get(frame, {}).get(name) for frame in frames]

            def coverage_value(frame):
                raw = by_frame.get(frame, {}).get("coverage")
                if isinstance(raw, dict):
                    return raw
                if isinstance(raw, (int, float)):
                    return {"ratio": raw, "count": None, "total": None, "available": None}
                return None

            first = rows[0] if rows else {}
            risk = {
                "rcan": value("rcan_used"),
                "rcan_common": value("rcan_common"),
                "rcan_common_raw": value("rcan_common_raw"),
                "rdeadline": value("rdeadline"),
                "rcurv": value("rcurv"),
                "rttc": value("rttc"),
                "cyber": value("cyber_index"),
                "physical": value("physical_index"),
                "integrated": value("integrated_index"),
                "coverage": [coverage_value(frame) for frame in frames],
                "basis": "Phase 6 offline monitor (recomputed from recorded logs)",
                "perspective": first.get("rcan_basis") or "common",
                "reference_privileged": first.get("reference_privileged"),
            }

    ecu = None
    ecu_rows = [row for row in events if row.get("event_type") == "ecu_state"]
    if ecu_rows:
        by_frame = {row["simulation_frame"]: row for row in ecu_rows}
        ecu = {
            "state": [by_frame.get(frame, {}).get("ecu", {}).get("state") for frame in frames],
            "assist_available": [by_frame.get(frame, {}).get("ecu", {}).get("assist_available") for frame in frames],
            "state_seconds": [by_frame.get(frame, {}).get("ecu", {}).get("state_seconds") for frame in frames],
            "demand": [by_frame.get(frame, {}).get("assist_demand") for frame in frames],
            "mismatch": [by_frame.get(frame, {}).get("assist_mismatch") for frame in frames],
            "transitions": [
                {
                    "time": time_for(row),
                    "frame": row.get("simulation_frame"),
                    "previous": row.get("previous_state"),
                    "current": row.get("new_state"),
                    "operation": row.get("operation"),
                    "authorized": row.get("authorized"),
                    "reason": row.get("reason"),
                }
                for row in events if row.get("event_type") == "ecu_transition"
            ],
            "decisions": [
                {
                    "time": time_for(row),
                    "frame": row.get("simulation_frame"),
                    "decision": row.get("decision"),
                    "status": row.get("decision_status") or row.get("event_status"),
                    "reason": row.get("rejection_reason") or row.get("reason"),
                    "authenticated": row.get("authenticated"),
                }
                for row in events if row.get("event_type") == "access_decision"
            ],
            "requests": [
                {
                    "time": time_for(row),
                    "frame": row.get("simulation_frame"),
                    "credential": row.get("credential"),
                    "payload": row.get("payload"),
                }
                for row in events if row.get("event_type") == "diagnostic_request"
            ],
        }
    sessions = None
    session_rows = [row for row in events if row.get("event_type") == "session_state"]
    if session_rows:
        by_frame = {row["simulation_frame"]: row for row in session_rows}
        sessions = {
            "occupied": [by_frame.get(frame, {}).get("session", {}).get("occupied") for frame in frames],
            "free": [by_frame.get(frame, {}).get("session", {}).get("free") for frame in frames],
            "occupancy_rate": [by_frame.get(frame, {}).get("session", {}).get("occupancy_rate") for frame in frames],
            "capacity": (session_rows[0]["session"].get("capacity") if session_rows else None),
            "active_sessions": [by_frame.get(frame, {}).get("session", {}).get("active_sessions") for frame in frames],
            "transitions": [
                {
                    "time": time_for(row),
                    "frame": row.get("simulation_frame"),
                    "event": row.get("event"),
                    "client": row.get("client_id"),
                    "session": row.get("session_id"),
                }
                for row in events if row.get("event_type") == "session_transition"
            ],
            "decisions": [
                {
                    "time": time_for(row),
                    "frame": row.get("simulation_frame"),
                    "decision": row.get("decision_status"),
                    "reason": row.get("reason"),
                    "action": row.get("action"),
                    "client": row.get("client_id"),
                    "authenticated": row.get("authenticated"),
                    "occupied": row.get("occupied"),
                }
                for row in events if row.get("event_type") == "admission_decision"
            ],
        }

    # Unified timeline markers, derived strictly from recorded events.
    timeline_events = []
    if replay_window:
        timeline_events.append({
            "kind": "attack", "start": replay_window[0], "end": replay_window[1],
            "label": "replay window", "source": "ground truth (retrospective)",
        })
    for item in detections:
        timeline_events.append({
            "kind": "detection", "time": item["time"], "frame": item["frame"],
            "label": f"IDS alert CAN {item['can_id']}",
        })
    for item in rejections:
        timeline_events.append({
            "kind": "rejection", "time": item["time"], "frame": item["frame"],
            "label": f"rejected: {item['reason'] or item['decision']}",
        })
    if response:
        previous = None
        for index in range(length):
            current = response["response"][index]
            if current == "LATERAL_PROTECTION" and previous != "LATERAL_PROTECTION":
                timeline_events.append({
                    "kind": "mitigation", "time": timeline[index], "frame": frames[index],
                    "label": "lateral protection activated",
                })
            previous = current
    if ecu:
        for transition in ecu["transitions"]:
            timeline_events.append({
                "kind": "state", "time": transition["time"], "frame": transition["frame"],
                "label": f"ECU {transition['current']}",
            })
    if sessions:
        for transition in sessions["transitions"]:
            timeline_events.append({
                "kind": "session", "time": transition["time"], "frame": transition["frame"],
                "label": f"session {transition['event']}",
            })
    timeline_events.sort(key=lambda item: item.get("time", item.get("start", 0.0)) or 0.0)
    for item in timeline_events:
        item["tick"] = nearest_index(frames, item.get("frame")) if item.get("frame") is not None else None

    if (meta.get("summary") or {}).get("final_yaw_degree") is None:
        meta["summary"]["final_yaw_degree"] = states[-1]["vehicle_state"]["orientation"]["yaw"]

    return {
        "run_id": meta["run_id"],
        "meta": meta,
        "timeline": timeline,
        "frames": frames,
        "vehicle": vehicle,
        "controls": controls,
        "risk": risk,
        "response": response,
        "detections": detections,
        "rejections": rejections,
        "decisions": all_decisions,
        "replay_window": replay_window,
        "replay_frames": replay_frames,
        "replay_events": len(replay_events),
        "adversarial_labels": adversarial_labels,
        "ground_truth_available": bool(ground_truth),
        "ecu": ecu,
        "sessions": sessions,
        "timeline_events": timeline_events,
    }


class Application:
    def __init__(self, results):
        self.results = Path(results)
        self._runs = None
        self._cache = {}
        self._analysis = None
        self.errors = []

    def index(self):
        if self._runs is not None:
            return self._runs
        analysis = self.analysis()
        metrics = {row.get("run_id"): row for row in analysis.get("runs", [])}
        entries = []
        seen = set()
        self.errors = []
        for path, phase, payload in run_paths(self.results):
            if not (path / "manifest.json").exists() or not (path / "summary.json").exists():
                self.errors.append(f"{path.name}: incomplete artifact directory")
                continue
            try:
                meta = build_meta(path, phase, payload.get("record"), self.results)
            except Exception as exc:  # defensive: a broken directory must not hide the rest
                self.errors.append(f"{path.name}: {type(exc).__name__}: {exc}")
                continue
            if meta["run_id"] in seen:
                continue
            seen.add(meta["run_id"])
            meta["playable"] = has_vehicle_state(path)
            if not meta["playable"]:
                self.errors.append(f"{meta['run_id']}: no vehicle_state records (preserved, not playable)")
            if meta["run_id"] in metrics:
                meta["max_lateral_deviation_m"] = metrics[meta["run_id"]].get("max_lateral_deviation_m")
                meta["mean_lateral_deviation_m"] = metrics[meta["run_id"]].get("mean_lateral_deviation_m")
                meta["lateral_ticks"] = metrics[meta["run_id"]].get("lateral_ticks")
            entries.append(meta)
        self._runs = entries
        return entries

    def summary(self):
        entries = self.index()
        categories = {}
        types = {}
        for entry in entries:
            categories[entry["category"]] = categories.get(entry["category"], 0) + 1
            types[entry["run_type"]] = types.get(entry["run_type"], 0) + 1
        return {
            "runs": len(entries),
            "categories": categories,
            "run_types": types,
            "phase8_official": sum(
                1 for entry in entries if entry["phase"] == "phase8" and entry["run_type"] == "official"
            ),
            "errors": self.errors,
        }

    def run(self, run_id):
        if run_id in self._cache:
            return self._cache[run_id]
        for entry in self.index():
            if entry["run_id"] == run_id:
                data = build_run(Path(entry["path"]), entry, self.results)
                self._cache[run_id] = data
                return data
        return None

    def reference(self):
        key = "reference"
        if key in self._cache:
            return self._cache[key]
        vectors = []
        for entry in self.index():
            if entry["condition"] == "M01" and entry["run_type"] == "official" and entry["phase"] == "phase8":
                data = self.run(entry["run_id"])
                vectors.append((data["vehicle"]["x"], data["vehicle"]["y"]))
        length = min((len(x) for x, _ in vectors), default=0)
        x = [statistics.fmean(vector_x[index] for vector_x, _ in vectors) for index in range(length)]
        y = [statistics.fmean(vector_y[index] for _, vector_y in vectors) for index in range(length)]
        value = {
            "x": x,
            "y": y,
            "source": "mean of official M01 phase 8 runs",
            "runs": len(vectors),
            "note": "reference is not an operational input and is never used online",
        }
        self._cache[key] = value
        return value

    def analysis(self):
        if self._analysis is None:
            path = self.results / "phase8" / "analysis.json"
            self._analysis = read_json(path) if path.exists() else {}
        return self._analysis


class Handler(BaseHTTPRequestHandler):
    app = None

    def log_message(self, format, *args):
        pass

    def _send(self, status, body, content_type="application/json"):
        payload = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)
        try:
            if path == "/api/health":
                return self._send(200, {
                    "ok": True,
                    "results": str(self.app.results),
                    "carla_required": False,
                    "socketcan_required": False,
                    **self.app.summary(),
                })
            if path == "/api/index":
                entries = [
                    {key: value for key, value in entry.items() if key != "path"}
                    for entry in self.app.index()
                ]
                return self._send(200, {"runs": entries, "summary": self.app.summary()})
            if path.startswith("/api/run/"):
                run_id = path.split("/api/run/", 1)[1]
                data = self.app.run(run_id)
                return self._send(200, data) if data else self._send(404, {"error": "run not found"})
            if path == "/api/reference":
                return self._send(200, self.app.reference())
            if path == "/api/results":
                return self._send(200, self.app.analysis())
            if path == "/api/provenance":
                provenance = self.app.results / "phase8" / "PROVENANCE.json"
                if provenance.exists():
                    return self._send(200, read_json(provenance))
                return self._send(404, {"error": "provenance file not found"})
            if path == "/api/compare":
                left = query.get("left", [None])[0]
                right = query.get("right", [None])[0]
                if not left or not right:
                    return self._send(400, {"error": "left and right required"})
                first, second = self.app.run(left), self.app.run(right)
                if not first or not second:
                    return self._send(404, {"error": "run not found"})
                size = min(len(first["timeline"]), len(second["timeline"]))
                return self._send(200, {
                    "left": first,
                    "right": second,
                    "aligned_ticks": size,
                    "note": "aligned by simulated time from each run start; durations may differ",
                })
            if path.startswith("/figures/"):
                name = Path(path).name
                base = (self.app.results / "phase8" / "figures").resolve()
                candidate = (base / name).resolve()
                if candidate.is_file() and base in candidate.parents:
                    return self._send(200, candidate.read_bytes(), mimetypes.guess_type(str(candidate))[0] or "application/octet-stream")
                return self._send(404, {"error": "figure not found"})
            return self._static(path)
        except Exception as exc:  # defensive: interface must not crash the server
            return self._send(500, {"error": f"{type(exc).__name__}: {exc}"})

    def _static(self, path):
        relative = "index.html" if path in ("", "/") else path.lstrip("/")
        candidate = (STATIC / relative).resolve()
        if not str(candidate).startswith(str(STATIC.resolve())) or not candidate.is_file():
            return self._send(404, {"error": "not found"})
        content_type = mimetypes.guess_type(str(candidate))[0] or "application/octet-stream"
        return self._send(200, candidate.read_bytes(), content_type)


def main():
    parser = argparse.ArgumentParser(description="Phase 9 offline demonstrator")
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if not (args.results / "phase8" / "analysis.json").exists():
        raise SystemExit(f"results directory does not contain phase8 analysis: {args.results}")
    Handler.app = Application(args.results)
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Demonstrator: http://{args.host}:{args.port}")
    print(f"Results: {args.results}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
