#!/usr/bin/env python3
"""Legitimate following scenario (S06) for rTTC validation.

A lead vehicle is spawned ahead with a safe speed profile. The ego vehicle
approaches, the lead accelerates away, and the ego brakes. No attack, no
collision, and the longitudinal shield remains in shadow mode.
"""

import argparse
import json
import math
import queue
import secrets
import statistics
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import carla

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experimental.config import load_config
from experimental.events import event
from experimental.logger import RunLogger
from experimental.mitigation.reference import UNAVAILABLE
from experimental.mitigation.response_manager import ResponseManager
from experimental.risk.indicators import in_path_ttc, ttc_risk
from experimental.serializers import control, gnss, imu, radar, vehicle_state


def scripted_control(scenario_time, segments):
    for segment in segments:
        if segment["start"] <= scenario_time < segment["end"]:
            return control_dict(segment)
    return control_dict(segments[-1])


def control_dict(segment):
    return {
        "steer": float(segment.get("steer", 0.0)),
        "throttle": float(segment.get("throttle", 0.0)),
        "brake": float(segment.get("brake", 0.0)),
        "hand_brake": bool(segment.get("hand_brake", False)),
        "reverse": bool(segment.get("reverse", False)),
        "manual_gear_shift": bool(segment.get("manual_gear_shift", False)),
        "gear": int(segment.get("gear", 0)),
    }


def apply(vehicle, command):
    vehicle.apply_control(carla.VehicleControl(**command))


LEAD_PROFILE = (
    {"start": 0.0, "end": 2.5, "throttle": 0.10, "brake": 0.0},
    {"start": 2.5, "end": 5.0, "throttle": 0.50, "brake": 0.0},
    {"start": 5.0, "end": 8.0, "throttle": 0.0, "brake": 0.20},
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repetition", type=int, required=True)
    parser.add_argument("--config", type=Path, default=ROOT / "configs/experiments/S06.json")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=2000)
    parser.add_argument("--gap", type=float, default=15.0)
    args = parser.parse_args()

    config = load_config(args.config)
    started = datetime.now(timezone.utc)
    run_id = f"S06-r{args.repetition:02d}-{started.strftime('%Y%m%dT%H%M%SZ')}-{config.config_hash()[:8]}"
    run_dir = Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase7") / run_id
    manifest = {
        "run_id": run_id,
        "scenario_id": "S06",
        "repetition": args.repetition,
        "started_utc": started.isoformat(),
        "config": config.canonical_dict(),
        "config_sha256": config.config_hash(),
        "lead_profile": LEAD_PROFILE,
        "initial_gap_m": args.gap,
        "longitudinal_shield": "shadow",
        "ground_truth_separate": True,
    }
    logger = RunLogger(run_dir, manifest, flush_every=1_000_000)

    client = carla.Client(args.host, args.port)
    client.set_timeout(20.0)
    world = client.get_world()
    original = world.get_settings()
    ego = lead = None
    sensors = []
    queue_ = queue.Queue()
    latest = {"imu": None, "radar": None}
    counts = Counter()

    def callback(name, serializer):
        def receive(data):
            try:
                queue_.put((name, serializer(data)))
            except Exception as exc:
                queue_.put((name, {"error": f"{type(exc).__name__}: {exc}"}))
        return receive

    def drain():
        while True:
            try:
                name, payload = queue_.get_nowait()
            except queue.Empty:
                return
            counts[name] += 1
            logger.append_sensor(name, event(
                "sensor", run_id, "S06",
                simulation_frame=payload.get("frame") if payload else 0,
                simulation_time=payload.get("timestamp") if payload else 0.0,
                sensor_reference=name, sensor_data=payload, event_status="on_time",
            ))
            if name in latest:
                latest[name] = payload

    status = "failed"
    summary = {}
    manager = ResponseManager(longitudinal_enabled=False)
    risk_config = config_risk()
    try:
        if not world.get_map().name.endswith(config.map_name):
            raise RuntimeError("unexpected map")
        settings = world.get_settings()
        settings.synchronous_mode = True
        settings.fixed_delta_seconds = config.fixed_delta_seconds
        settings.no_rendering_mode = True
        world.apply_settings(settings)
        spawn = world.get_map().get_spawn_points()[config.spawn_point_index]
        blueprint = world.get_blueprint_library().filter(config.vehicle_filter)[0]
        blueprint.set_attribute("role_name", "phase7-ego")
        ego = world.try_spawn_actor(blueprint, spawn)
        if ego is None:
            raise RuntimeError("ego spawn occupied")
        forward = spawn.get_forward_vector()
        lead_transform = carla.Transform(
            carla.Location(
                x=spawn.location.x + forward.x * args.gap,
                y=spawn.location.y + forward.y * args.gap,
                z=spawn.location.z,
            ),
            spawn.rotation,
        )
        lead_blueprint = world.get_blueprint_library().filter(config.vehicle_filter)[0]
        lead_blueprint.set_attribute("role_name", "phase7-lead")
        lead = world.try_spawn_actor(lead_blueprint, lead_transform)
        if lead is None:
            raise RuntimeError("lead spawn occupied")

        library = world.get_blueprint_library()
        for name, blueprint_id, transform, serializer in (
            ("gnss", "sensor.other.gnss", carla.Transform(carla.Location(z=2)), gnss),
            ("imu", "sensor.other.imu", carla.Transform(), imu),
            ("radar", "sensor.other.radar", carla.Transform(carla.Location(x=2, z=1)), radar),
            ("collision", "sensor.other.collision", carla.Transform(), None),
        ):
            actor = world.spawn_actor(library.find(blueprint_id), transform, attach_to=ego)
            actor.listen(callback(name, serializer) if serializer else callback(
                name, lambda data: {"frame": int(data.frame), "timestamp": float(data.timestamp)}
            ))
            sensors.append(actor)

        frame = world.tick()
        snapshot = world.get_snapshot()
        ticks = int(round(config.duration_seconds / config.fixed_delta_seconds))
        t0 = snapshot.timestamp.elapsed_seconds
        min_ttc = None
        max_closing = 0.0
        min_gap = None
        collision_events = 0
        shield_suggestions = 0

        for index in range(ticks):
            cycle_started = time.monotonic()
            scenario_time = index * config.fixed_delta_seconds
            ego_command = scripted_control(scenario_time, config.control_segments)
            lead_command = scripted_control(scenario_time, LEAD_PROFILE)
            apply(ego, ego_command)
            apply(lead, lead_command)
            logger.append_event(event(
                "ego_control", run_id, "S06", simulation_frame=frame + 1,
                simulation_time=scenario_time, applied_control=ego_command,
                event_status="submitted_before_tick",
            ))
            logger.append_event(event(
                "lead_control", run_id, "S06", simulation_frame=frame + 1,
                simulation_time=scenario_time, lead_control=lead_command,
                event_status="submitted_before_tick",
            ))
            frame = world.tick()
            snapshot = world.get_snapshot()
            simulation_time = snapshot.timestamp.elapsed_seconds - t0
            drain()
            radar_sample = latest["radar"]
            ttc = None
            evidence = {"reason": "missing_radar"}
            if radar_sample and "detections" in radar_sample:
                ttc, evidence = in_path_ttc(radar_sample["detections"], risk_config)
                if ttc is not None:
                    min_ttc = ttc if min_ttc is None else min(min_ttc, ttc)
            if radar_sample:
                closing = max(
                    (max(0.0, -float(item["velocity"])) for item in radar_sample["detections"]),
                    default=0.0,
                )
                max_closing = max(max_closing, closing)
            ego_location = ego.get_location()
            lead_location = lead.get_location()
            gap = ego_location.distance(lead_location)
            min_gap = gap if min_gap is None else min(min_gap, gap)
            risk_value = 0.0 if ttc is None else ttc_risk(ttc, 2.0)
            risk_snapshot = {
                "simulation_time": simulation_time,
                "rcan_used": 0.0,
                "rdeadline": 0.0,
                "rcurv": None,
                "rttc": risk_value,
                "reference_status": UNAVAILABLE,
                "coverage": {"ratio": 0.25},
                "evidence": {
                    "can_family_events": {},
                    "ttc": evidence if ttc is not None else {
                        "reason": evidence.get("reason", "missing"),
                    },
                    "curvature": {},
                },
            }
            decision = manager.update(
                risk_snapshot, ego_command, ego_command, dt=config.fixed_delta_seconds,
                now=simulation_time,
            )
            if decision["ttc_shadow_ready"]:
                shield_suggestions += 1
            logger.append_event(event(
                "risk_snapshot", run_id, "S06",
                simulation_frame=frame,
                simulation_time=simulation_time,
                rttc=risk_value,
                ttc_seconds=ttc,
                radar_evidence=evidence,
                privileged_gap_m=gap,
                shield_response=decision["response"],
                shield_shadow=decision["shadow"],
                event_status="shadow",
            ))
            logger.append_event(event(
                "vehicle_state", run_id, "S06",
                simulation_frame=frame, simulation_time=simulation_time,
                vehicle_state=vehicle_state(ego), event_status="observed_after_tick",
            ))
            logger.append_ground_truth(event(
                "lead_state", run_id, "S06",
                simulation_frame=frame, simulation_time=simulation_time,
                lead_state=vehicle_state(lead), gap_m=gap,
                event_status="privileged",
            ))
            if config.pace_realtime:
                remaining = config.fixed_delta_seconds - (time.monotonic() - cycle_started)
                if remaining > 0:
                    time.sleep(remaining)
        time.sleep(config.fixed_delta_seconds)
        drain()
        summary = {
            "status": "complete",
            "run_id": run_id,
            "frames": ticks,
            "minimum_ttc_seconds": min_ttc,
            "maximum_closing_mps": max_closing,
            "minimum_gap_m": min_gap,
            "initial_gap_m": args.gap,
            "shield_suggestion_ticks": shield_suggestions,
            "collision_events": counts.get("collision", 0),
            "ego_final_speed_mps": vehicle_state(ego)["speed"],
            "lead_final_speed_mps": vehicle_state(lead)["speed"],
            "sensor_counts": dict(counts),
        }
        status = "complete"
        print(json.dumps(summary, indent=2, sort_keys=True))
    finally:
        for actor in sensors:
            try:
                actor.stop(); actor.destroy()
            except RuntimeError:
                pass
        for actor in (lead, ego):
            if actor is not None:
                try:
                    actor.destroy()
                except RuntimeError:
                    pass
        try:
            world.apply_settings(original)
        except RuntimeError:
            pass
        if status != "complete":
            summary = {"status": "failed", "run_id": run_id}
        logger.close(summary)


def config_risk():
    from experimental.risk.configuration import RiskConfig
    return RiskConfig(ttc_altitude_limit=0.12).validate()


if __name__ == "__main__":
    main()
