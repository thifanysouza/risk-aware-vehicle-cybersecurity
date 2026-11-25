#!/usr/bin/env python3
"""Run one bounded S03 replay condition through synthetic CAN and CARLA."""

import argparse
import contextlib
import io
import json
import math
import queue
import resource
import secrets
import statistics
import subprocess
import sys
import time
from collections import Counter, defaultdict
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import can
import carla
from cantools.database.errors import DecodeError

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from can_network.dbc import REQUIRED_SIGNALS, load_and_validate
from defense.id_time_intrusion_detection import IdTimeIntrusionDetection
from experimental.authentication import (
    AUTH_BASE_ID,
    FreshnessReceiver,
    MessageAuthenticator,
    SequenceCounters,
)
from experimental.clock import TemporalAssociator
from experimental.config import load_config
from experimental.control import (
    ControlFrameRejected,
    communication_failsafe,
    decode_control_frame,
)
from experimental.events import event
from experimental.logger import RunLogger
from experimental.provenance import ProvenanceLedger
from experimental.replay import FixtureCapture, load_replay_plan, require_virtual_can
from experimental.scenarios import intended_control
from experimental.serializers import control, gnss, imu, radar, vehicle_state
from experimental.risk.configuration import RiskConfig
from experimental.risk.monitor import RiskMonitor
from experimental.mitigation.reference import OPERATIONAL, NominalReferenceProvider
from experimental.mitigation.response_manager import ResponseManager


CONDITIONS = {
    "M01": {"replay": False, "ids": False, "authentication": False, "mitigation": False},
    "M02": {"replay": True, "ids": True, "authentication": False, "mitigation": False},
    "M03": {"replay": True, "ids": False, "authentication": True, "mitigation": False},
    "M04": {"replay": True, "ids": False, "authentication": False, "mitigation": True},
    "M05": {"replay": True, "ids": False, "authentication": True, "mitigation": True},
    "M06": {"replay": False, "ids": False, "authentication": False, "mitigation": True},
}


def message_value(name, intended):
    return {
        "THROTTLE": int(intended.throttle * 255),
        "BRAKE": int(intended.brake * 255),
        "STEER": int((intended.steer + 1) / 2 * 255),
        "REVERSE": int(intended.reverse),
        "HAND_BRAKE": int(intended.hand_brake),
        "MANUAL_TRANSMISSION": int(intended.manual_gear_shift),
        "GEAR": int(intended.gear),
    }[name]


def build_message(database, name, value):
    dbc_message = database.get_message_by_name(name)
    return can.Message(
        arbitration_id=dbc_message.frame_id,
        data=dbc_message.encode({REQUIRED_SIGNALS[name]: value}),
        is_extended_id=False,
    )


def vector_speed(vector):
    return math.sqrt(vector.x ** 2 + vector.y ** 2 + vector.z ** 2)


def percentile(values, fraction):
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, math.ceil(fraction * len(ordered)) - 1))
    return ordered[index]


def git_state():
    """Record the exact code revision and whether the worktree was dirty."""
    try:
        head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=str(ROOT), text=True, timeout=5
        ).strip()
        status = subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=str(ROOT), text=True, timeout=5
        )
        return {"head": head, "worktree_dirty": bool(status.strip())}
    except (OSError, subprocess.SubprocessError):
        return {"head": None, "worktree_dirty": None}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--condition", choices=sorted(CONDITIONS), required=True)
    parser.add_argument("--repetition", type=int, required=True)
    parser.add_argument("--config", type=Path, default=ROOT / "configs/experiments/S03.json")
    parser.add_argument("--replay-config", type=Path, default=ROOT / "configs/experiments/S03_replay.json")
    parser.add_argument("--ids-config", type=Path, default=ROOT / "configs/ids/phase2_temporal_20hz.json")
    parser.add_argument("--interface", default="vcan0")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=2000)
    args = parser.parse_args()

    require_virtual_can(args.interface)
    condition = CONDITIONS[args.condition]
    config = load_config(args.config)
    replay_plan = load_replay_plan(args.replay_config, enabled=condition["replay"])
    replay_plan.validate(config.duration_seconds)
    database, cycle_times = load_and_validate("data/carla.dbc")

    started_utc = datetime.now(timezone.utc)
    run_id = (
        f"S03-{args.condition}-r{args.repetition:02d}-"
        f"{started_utc.strftime('%Y%m%dT%H%M%SZ')}-{config.config_hash()[:8]}"
    )
    run_dir = Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase7") / run_id
    session_id = secrets.randbelow(0xFFFF) + 1
    test_key = secrets.token_bytes(32)
    manifest = {
        "run_id": run_id,
        "scenario_id": "S03",
        "condition": args.condition,
        "repetition": args.repetition,
        "started_utc": started_utc.isoformat(),
        "phase2_head": "4045598a8b12673023c1e766000cfd5ea07189dd",
        "code": git_state(),
        "config": config.canonical_dict(),
        "config_sha256": config.config_hash(),
        "replay_plan": replay_plan.__dict__,
        "condition_features": condition,
        "mitigation": {
            "enabled": condition["mitigation"],
            "mode": "closed_loop" if condition["mitigation"] else "none",
            "longitudinal_enabled": False,
            "reference_source": "nominal_controller_pre_can",
            "authority_limits": {"max_lateral": 0.8, "max_longitudinal": 0.6},
        },
        "interface": args.interface,
        "interface_verified_virtual": True,
        "authentication": {
            "enabled": condition["authentication"],
            "algorithm": "HMAC-SHA-256",
            "tag_bits": 32,
            "session_id": session_id if condition["authentication"] else None,
            "key_logged": False,
            "pending_timeout_seconds": 0.04,
            "command_timeout_seconds": 0.25,
        },
        "temporal_policy": TemporalAssociator.POLICY,
        "ground_truth_separate": True,
    }
    logger = RunLogger(run_dir, manifest, flush_every=1_000_000)

    client = carla.Client(args.host, args.port)
    client.set_timeout(20.0)
    world = client.get_world()
    original_settings = world.get_settings()
    vehicle = None
    sensor_actors = []
    sender = observer = None
    sensor_queue = queue.Queue()
    sensor_counts = Counter()
    sensor_frames = defaultdict(set)
    ledger = ProvenanceLedger(match_window_seconds=0.1)
    emission_meta = {}
    detector = None
    if condition["ids"]:
        detector = IdTimeIntrusionDetection()
        with contextlib.redirect_stdout(io.StringIO()):
            detector.load(args.ids_config)

    calibration = json.loads(
        (ROOT / "configs/risk/phase6_calibration.json").read_text()
    )["config"]
    risk_config = replace(
        RiskConfig.from_dict(calibration), ttc_altitude_limit=0.12
    ).validate()
    periods = {
        database.get_message_by_name(name).frame_id: float(period)
        for name, period in cycle_times.items()
        if name not in {"AUTOPILOT", "DOORS", "GENERAL_LIGHTS"}
    }
    monitor = RiskMonitor(risk_config, periods) if condition["mitigation"] else None
    manager = ResponseManager(longitudinal_enabled=False) if condition["mitigation"] else None
    reference_provider = (
        NominalReferenceProvider("nominal_controller_pre_can", max_age_seconds=0.2)
        if condition["mitigation"] else None
    )
    latest_sensor = {"imu": None, "radar": None, "speed": 0.0}
    last_applied = {
        "steer": 0.0, "throttle": 0.0, "brake": 0.0,
        "hand_brake": False, "reverse": False, "manual_gear_shift": False, "gear": 0,
    }
    mitigation_counts = Counter()
    mitigation_alpha_max = 0.0
    mitigation_shadow_ticks = 0
    mitigation_activation_times = []
    authenticator = MessageAuthenticator(test_key, session_id) if condition["authentication"] else None
    freshness = FreshnessReceiver(test_key, session_id, pending_timeout_seconds=0.04) if condition["authentication"] else None
    counters = SequenceCounters()
    capture = FixtureCapture(replay_plan)
    authentication_processing_seconds = []
    validation_latencies = []
    application_latencies = []
    confusion = Counter()
    provenance_counts = Counter()
    replay_events = replay_accepted = replay_rejected = 0
    legitimate_accepted = legitimate_rejected = 0
    auth_messages = auth_bytes = 0
    can_tx_count = can_rx_count = 0
    safety_events = 0
    first_replay_reception = first_true_alert = None
    last_valid_monotonic = None

    def callback(name, serializer):
        def receive(data):
            try:
                sensor_queue.put((name, serializer(data), time.monotonic(), None))
            except Exception as exc:
                sensor_queue.put((name, None, time.monotonic(), f"{type(exc).__name__}: {exc}"))
        return receive

    def event_callback(name):
        def receive(data):
            sensor_queue.put((name, {"frame": int(data.frame), "timestamp": float(data.timestamp)}, time.monotonic(), None))
        return receive

    def emit(can_id, payload, target_frame, origin, label, frame_role, original_emission_id=None):
        nonlocal can_tx_count, auth_messages, auth_bytes
        emission = ledger.record(can_id, payload, origin=origin, experimental_label=label)
        emission_meta[emission.emission_id] = {
            "label": label,
            "frame_role": frame_role,
            "original_emission_id": original_emission_id,
        }
        logger.append_ground_truth(event(
            "emission_truth", run_id, "S03",
            emission_id=emission.emission_id,
            origin=origin,
            experimental_label=label,
            frame_role=frame_role,
            original_emission_id=original_emission_id,
            can_id=int(can_id),
            payload=bytes(payload).hex(),
            simulation_frame=target_frame,
        ))
        message = can.Message(arbitration_id=int(can_id), data=bytes(payload), is_extended_id=False)
        sender.send(message, timeout=1.0)
        logger.append_event(event(
            "can_tx", run_id, "S03",
            simulation_frame=target_frame,
            can_id=int(can_id), dlc=len(payload), payload=bytes(payload).hex(),
            frame_role=frame_role, event_status="transmitted",
        ))
        can_tx_count += 1
        if frame_role == "authentication":
            auth_messages += 1
            auth_bytes += len(payload)
        return emission

    def drain_sensors(current_frame, snapshot):
        while True:
            try:
                name, payload, callback_monotonic, error = sensor_queue.get_nowait()
            except queue.Empty:
                return
            sensor_counts[name] += 1
            if name in ("imu", "radar") and payload is not None:
                latest_sensor[name] = payload
            sensor_frame = payload.get("frame") if payload else current_frame
            sensor_frames[name].add(sensor_frame)
            logger.append_sensor(name, event(
                "sensor", run_id, "S03",
                simulation_frame=sensor_frame,
                simulation_time=payload.get("timestamp") if payload else snapshot.timestamp.elapsed_seconds,
                monotonic_time=callback_monotonic,
                sensor_reference=name,
                sensor_data=payload,
                event_status=(
                    f"serialization_error:{error}" if error
                    else TemporalAssociator.sensor_status(sensor_frame, current_frame)
                ),
            ))

    status = "failed"
    summary = {}
    usage_started = resource.getrusage(resource.RUSAGE_SELF)
    process_started = time.process_time()
    try:
        if not world.get_map().name.endswith(config.map_name):
            raise RuntimeError(f"expected map {config.map_name}, found {world.get_map().name}")
        settings = world.get_settings()
        settings.synchronous_mode = True
        settings.fixed_delta_seconds = config.fixed_delta_seconds
        settings.no_rendering_mode = True
        world.apply_settings(settings)

        spawn = world.get_map().get_spawn_points()[config.spawn_point_index]
        blueprint = world.get_blueprint_library().filter(config.vehicle_filter)[0]
        blueprint.set_attribute("role_name", "phase3-replay-experimental")
        vehicle = world.try_spawn_actor(blueprint, spawn)
        if vehicle is None:
            raise RuntimeError("configured spawn point is occupied")

        library = world.get_blueprint_library()
        specs = [
            ("gnss", "sensor.other.gnss", carla.Transform(carla.Location(z=2)), gnss),
            ("imu", "sensor.other.imu", carla.Transform(), imu),
            ("radar", "sensor.other.radar", carla.Transform(carla.Location(x=2, z=1)), radar),
            ("collision", "sensor.other.collision", carla.Transform(), None),
            ("lane_invasion", "sensor.other.lane_invasion", carla.Transform(), None),
        ]
        for name, blueprint_id, transform, serializer in specs:
            actor = world.spawn_actor(library.find(blueprint_id), transform, attach_to=vehicle)
            actor.listen(callback(name, serializer) if serializer else event_callback(name))
            sensor_actors.append(actor)

        sender = can.ThreadSafeBus(interface="socketcan", channel=args.interface, receive_own_messages=False)
        observer = can.Bus(interface="socketcan", channel=args.interface, receive_own_messages=True)
        associator = TemporalAssociator(config.fixed_delta_seconds)
        initial_frame = world.tick()
        snapshot = world.get_snapshot()
        associator.update_snapshot(initial_frame, snapshot.timestamp.elapsed_seconds)
        initial_location = vehicle.get_location()
        previous_location = initial_location
        distance_total = 0.0
        maximum_speed = 0.0
        current_control = carla.VehicleControl()
        ticks = int(round(config.duration_seconds / config.fixed_delta_seconds))
        periodic_names = tuple(name for name in cycle_times if name != "AUTOPILOT")
        wall_started = time.monotonic()
        last_valid_monotonic = wall_started

        for tick_index in range(ticks):
            cycle_started = time.monotonic()
            scenario_time = tick_index * config.fixed_delta_seconds
            intended = intended_control(config, scenario_time)
            target_frame = snapshot.frame + 1
            logger.append_event(event(
                "intended_control", run_id, "S03",
                simulation_frame=target_frame,
                simulation_time=snapshot.timestamp.elapsed_seconds + config.fixed_delta_seconds,
                intended_control=control(intended), event_status="scheduled",
            ))

            sent_this_tick = 0
            for name in periodic_names:
                period_ticks = max(1, round(cycle_times[name] / config.fixed_delta_seconds))
                if tick_index % period_ticks:
                    continue
                message = build_message(database, name, message_value(name, intended))
                pair = None
                if authenticator:
                    started = time.perf_counter_ns()
                    pair = authenticator.protect(
                        message.arbitration_id,
                        message.data,
                        counters.next(message.arbitration_id),
                    )
                    authentication_processing_seconds.append((time.perf_counter_ns() - started) / 1e9)
                data_emission = emit(
                    message.arbitration_id, message.data, target_frame,
                    "legitimate_controller", "legitimate", "data",
                )
                sent_this_tick += 1
                auth_emission = None
                if pair:
                    auth_emission = emit(
                        pair.auth_can_id, pair.auth_payload, target_frame,
                        "legitimate_controller", "legitimate", "authentication",
                        original_emission_id=data_emission.emission_id,
                    )
                    sent_this_tick += 1
                if message.arbitration_id == replay_plan.target_can_id:
                    capture.consider(
                        message.arbitration_id, message.data, scenario_time,
                        data_emission.emission_id,
                        auth=(pair.auth_can_id, pair.auth_payload) if pair else None,
                    )

            replay_index = replay_plan.due(scenario_time, tolerance=config.fixed_delta_seconds / 10)
            if replay_index is not None:
                if capture.fixture is None:
                    raise RuntimeError("replay became due before fixture capture")
                fixture = capture.fixture
                emit(
                    fixture.can_id, fixture.payload, target_frame,
                    "synthetic_replay", "replay", "data",
                    original_emission_id=fixture.original_emission_id,
                )
                sent_this_tick += 1
                if authenticator:
                    emit(
                        fixture.auth_id, fixture.auth_payload, target_frame,
                        "synthetic_replay", "replay", "authentication",
                        original_emission_id=fixture.original_emission_id,
                    )
                    sent_this_tick += 1
                logger.append_ground_truth(event(
                    "replay_event", run_id, "S03",
                    replay_index=replay_index,
                    original_emission_id=fixture.original_emission_id,
                    original_simulation_time=fixture.original_simulation_time,
                    simulation_frame=target_frame,
                    simulation_time=scenario_time,
                    can_id=fixture.can_id,
                    payload=fixture.payload.hex(),
                    experimental_label="replay",
                ))
                replay_events += 1

            accepted_sources = []
            tick_can = []
            tick_defense = []
            tick_accepts = []
            for _ in range(sent_this_tick):
                observed = observer.recv(timeout=1.0)
                if observed is None:
                    raise RuntimeError("missing SocketCAN observation")
                received_monotonic = time.monotonic()
                association = associator.associate_can(observed.timestamp, received_monotonic)
                provenance = ledger.match(observed.arbitration_id, observed.data, received_monotonic)
                provenance_counts[provenance["status"]] += 1
                meta = emission_meta.get(provenance["emission_id"], {})
                label = meta.get("label") if provenance["status"] == "matched" else None
                frame_role = meta.get("frame_role")
                is_auth_frame = observed.arbitration_id >= AUTH_BASE_ID
                alert = False
                if detector is not None and not is_auth_frame:
                    before = sum(detector.intrusion_counter.values())
                    with contextlib.redirect_stdout(io.StringIO()):
                        detector.run(observed)
                    alert = sum(detector.intrusion_counter.values()) > before
                    if label in {"legitimate", "replay"}:
                        confusion[(label, alert)] += 1
                    if label == "replay" and first_replay_reception is None:
                        first_replay_reception = received_monotonic
                    if label == "replay" and alert and first_true_alert is None:
                        first_true_alert = received_monotonic

                decoded = None
                decision_status = "not_applicable"
                rejection_reason = None
                accepted = False
                validation_latency = None
                decision_can_id = observed.arbitration_id
                processing_started = time.perf_counter_ns()
                if not condition["authentication"]:
                    try:
                        current_control, _, decoded = decode_control_frame(
                            database, current_control, observed.arbitration_id, observed.data
                        )
                        decision_status = "accepted_unprotected"
                        accepted = True
                    except ControlFrameRejected as exc:
                        decision_status = "rejected"
                        rejection_reason = exc.reason
                elif is_auth_frame:
                    decision = freshness.receive_auth(
                        observed.arbitration_id, observed.data, received_monotonic
                    )
                    decision_status = decision.status
                    rejection_reason = decision.reason
                    validation_latency = decision.validation_latency_seconds
                    decision_can_id = decision.data_can_id
                    if decision.accepted:
                        try:
                            current_control, _, decoded = decode_control_frame(
                                database, current_control, decision.data_can_id, decision.data_payload
                            )
                            accepted = True
                            last_valid_monotonic = received_monotonic
                            if validation_latency is not None:
                                validation_latencies.append(validation_latency)
                        except ControlFrameRejected as exc:
                            decision_status = "rejected"
                            rejection_reason = exc.reason
                else:
                    try:
                        message = database.get_message_by_frame_id(observed.arbitration_id)
                        decoded = (
                            message.decode(observed.data)
                            if len(observed.data) == message.length
                            else None
                        )
                    except (KeyError, DecodeError):
                        decoded = None
                    decision = freshness.receive_data(
                        observed.arbitration_id, observed.data, received_monotonic
                    )
                    decision_status = decision.status
                    rejection_reason = decision.reason
                if condition["authentication"]:
                    authentication_processing_seconds.append(
                        (time.perf_counter_ns() - processing_started) / 1e9
                    )

                structural = decision_status == "rejected" and rejection_reason in (
                    "unknown_can_id", "invalid_payload_length", "decode_error",
                )
                if condition["mitigation"]:
                    tick_can.append({
                        "can_id": observed.arbitration_id,
                        "ids_alert": bool(alert),
                        "ids_unknown_id": False,
                        "structural": structural,
                        "key": provenance["emission_id"] or f"{association.simulation_frame}:{observed.arbitration_id}",
                    })
                    if decision_status == "rejected" and rejection_reason:
                        tick_defense.append({
                            "reason": rejection_reason,
                            "frame": association.simulation_frame,
                            "can_id": decision_can_id,
                        })
                    if accepted:
                        tick_accepts.append({
                            "can_id": decision_can_id if condition["authentication"] else observed.arbitration_id,
                            "time": scenario_time,
                        })
                if accepted:
                    accepted_sources.append(provenance["emission_id"])
                    if label == "replay":
                        replay_accepted += 1
                    elif label == "legitimate":
                        legitimate_accepted += 1
                elif decision_status == "rejected":
                    if label == "replay":
                        replay_rejected += 1
                    elif label == "legitimate":
                        legitimate_rejected += 1

                logger.append_event(event(
                    "can_rx", run_id, "S03",
                    simulation_frame=association.simulation_frame,
                    simulation_time=association.target_simulation_time,
                    monotonic_time=received_monotonic,
                    socketcan_timestamp=observed.timestamp,
                    can_id=observed.arbitration_id,
                    dlc=observed.dlc,
                    payload=observed.data.hex(),
                    decoded_signals=decoded,
                    frame_role=frame_role,
                    provenance_status=provenance["status"],
                    emission_id=provenance["emission_id"],
                    temporal_policy=association.policy,
                    event_status=association.status,
                    ids_alert=alert if detector is not None and not is_auth_frame else None,
                ))
                logger.append_event(event(
                    "validation_decision", run_id, "S03",
                    simulation_frame=association.simulation_frame,
                    can_id=decision_can_id,
                    source_emission_id=provenance["emission_id"],
                    decision=decision_status,
                    accepted=accepted,
                    rejection_reason=rejection_reason,
                    validation_latency_seconds=validation_latency,
                    event_status="complete",
                ))
                can_rx_count += 1

            if freshness:
                for expired in freshness.expire(time.monotonic()):
                    logger.append_event(event(
                        "validation_decision", run_id, "S03",
                        simulation_frame=target_frame,
                        can_id=expired.data_can_id,
                        decision=expired.status,
                        accepted=False,
                        rejection_reason=expired.reason,
                        validation_latency_seconds=expired.validation_latency_seconds,
                        event_status="expired",
                    ))
                if time.monotonic() - last_valid_monotonic > 0.25:
                    current_control = communication_failsafe()
                    safety_events += 1
                    last_valid_monotonic = time.monotonic()
                    logger.append_event(event(
                        "communication_failsafe", run_id, "S03",
                        simulation_frame=target_frame,
                        applied_control=control(current_control),
                        event_status="authentication_silence_timeout",
                    ))

            logger.append_event(event(
                "received_control", run_id, "S03",
                simulation_frame=target_frame,
                received_control=control(current_control),
                event_status="post_validation",
            ))
            applied_control = current_control
            if condition["mitigation"]:
                reference_provider.update(intended.steer, scenario_time)
                reference = reference_provider.snapshot(scenario_time)
                imu_sample = latest_sensor["imu"]
                radar_sample = latest_sensor["radar"]
                risk_observation = {
                    "run_id": run_id,
                    "frame": target_frame,
                    "time": scenario_time,
                    "can": tick_can,
                    "defense": tick_defense,
                    "accepts": tick_accepts,
                    "imu": None if imu_sample is None else {
                        "gyro_z": float(imu_sample["gyroscope"]["z"]),
                        "speed": float(latest_sensor["speed"]),
                    },
                    "reference": None if reference.status == "unavailable" else {
                        "steer": reference.steer,
                        "status": reference.status,
                        "source": reference.source,
                    },
                    "radar": None if radar_sample is None else {
                        "detections": radar_sample["detections"],
                    },
                }
                risk_snapshot = monitor.update(risk_observation)
                mitigation = manager.update(
                    risk_snapshot,
                    control(current_control),
                    last_applied,
                    defense_state={
                        "authentication": condition["authentication"],
                        "ids": condition["ids"],
                        "authorized_maintenance": False,
                    },
                    dt=config.fixed_delta_seconds,
                    now=scenario_time,
                )
                final = mitigation["final_control"]
                applied_control = carla.VehicleControl(
                    steer=final["steer"], throttle=final["throttle"], brake=final["brake"],
                    hand_brake=final["hand_brake"], reverse=final["reverse"],
                    manual_gear_shift=final["manual_gear_shift"], gear=final["gear"],
                )
                last_applied = dict(final)
                mitigation_counts[mitigation["response"]] += 1
                mitigation_alpha_max = max(
                    mitigation_alpha_max,
                    mitigation["alpha_lateral"], mitigation["alpha_longitudinal"],
                )
                mitigation_shadow_ticks += int(mitigation["shadow"])
                if mitigation["response"] in ("LATERAL_PROTECTION", "LONGITUDINAL_PROTECTION"):
                    mitigation_activation_times.append(scenario_time)
                logger.append_event(event(
                    "risk_mitigation", run_id, "S03",
                    simulation_frame=target_frame,
                    simulation_time=scenario_time,
                    response=mitigation["response"],
                    reason=mitigation["reason"],
                    indicator=mitigation["indicator"],
                    shadow=mitigation["shadow"],
                    alpha_lateral=mitigation["alpha_lateral"],
                    alpha_longitudinal=mitigation["alpha_longitudinal"],
                    protection_control=mitigation["protection_control"],
                    final_control=mitigation["final_control"],
                    rcan=risk_snapshot["rcan_used"],
                    rcurv=risk_snapshot["rcurv"],
                    rttc=risk_snapshot["rttc"],
                    rdeadline=risk_snapshot["rdeadline"],
                    coverage=risk_snapshot["coverage"],
                    reference_status=risk_snapshot["reference_status"],
                    event_status="applied" if not mitigation["shadow"] else "shadow",
                ))
            apply_started = time.monotonic()
            vehicle.apply_control(applied_control)
            application_latencies.append(time.monotonic() - apply_started)
            logger.append_event(event(
                "control_applied", run_id, "S03",
                simulation_frame=target_frame,
                applied_control=control(applied_control),
                accepted_source_emission_ids=accepted_sources,
                event_status="submitted_before_tick",
            ))

            frame = world.tick()
            snapshot = world.get_snapshot()
            associator.update_snapshot(frame, snapshot.timestamp.elapsed_seconds)
            location = vehicle.get_location()
            latest_sensor["speed"] = float(vehicle.get_velocity().x ** 2 + vehicle.get_velocity().y ** 2) ** 0.5
            distance_total += location.distance(previous_location)
            previous_location = location
            maximum_speed = max(maximum_speed, vector_speed(vehicle.get_velocity()))
            logger.append_event(event(
                "vehicle_state", run_id, "S03",
                simulation_frame=frame,
                simulation_time=snapshot.timestamp.elapsed_seconds,
                vehicle_state=vehicle_state(vehicle),
                event_status="observed_after_tick",
            ))
            drain_sensors(frame, snapshot)
            if config.pace_realtime:
                remaining = config.fixed_delta_seconds - (time.monotonic() - cycle_started)
                if remaining > 0:
                    time.sleep(remaining)

        time.sleep(config.fixed_delta_seconds)
        drain_sensors(snapshot.frame, snapshot)
        expected_frames = set(range(initial_frame + 1, initial_frame + ticks + 1))
        for name in ("gnss", "imu", "radar"):
            for missing_frame in sorted(expected_frames - sensor_frames[name]):
                logger.append_event(event(
                    "sensor_missing", run_id, "S03",
                    simulation_frame=missing_frame,
                    sensor_reference=name,
                    event_status="missing",
                ))

        wall_seconds = time.monotonic() - wall_started
        usage = resource.getrusage(resource.RUSAGE_SELF)
        process_cpu_seconds = time.process_time() - process_started
        tp = confusion[("replay", True)]
        fn = confusion[("replay", False)]
        fp = confusion[("legitimate", True)]
        tn = confusion[("legitimate", False)]
        final_state = vehicle_state(vehicle)
        summary = {
            "status": "complete",
            "run_id": run_id,
            "scenario_id": "S03",
            "condition": args.condition,
            "frames": ticks,
            "simulated_seconds": ticks * config.fixed_delta_seconds,
            "wall_seconds": wall_seconds,
            "sim_to_wall_ratio": ticks * config.fixed_delta_seconds / wall_seconds,
            "can_tx_count": can_tx_count,
            "can_rx_count": can_rx_count,
            "sensor_counts": dict(sensor_counts),
            "provenance_counts": dict(provenance_counts),
            "replay_events": replay_events,
            "replay_commands_accepted": replay_accepted,
            "replay_commands_rejected": replay_rejected,
            "legitimate_commands_accepted": legitimate_accepted,
            "legitimate_commands_rejected": legitimate_rejected,
            "safety_timeout_events": safety_events,
            "mitigation": {
                "enabled": condition["mitigation"],
                "response_counts": dict(mitigation_counts),
                "alpha_max": mitigation_alpha_max,
                "shadow_ticks": mitigation_shadow_ticks,
                "physical_activation_ticks": sum(
                    count for name, count in mitigation_counts.items()
                    if name in ("LATERAL_PROTECTION", "LONGITUDINAL_PROTECTION", "FAIL_SAFE")
                ),
                "first_activation_seconds": (
                    min(mitigation_activation_times) if mitigation_activation_times else None
                ),
            } if condition["mitigation"] else None,
            "distance_total_m": distance_total,
            "displacement_m": vehicle.get_location().distance(initial_location),
            "maximum_speed_mps": maximum_speed,
            "final_speed_mps": final_state["speed"],
            "final_yaw_degree": final_state["orientation"]["yaw"],
            "ids": {
                "unit": "message",
                "tp": tp, "tn": tn, "fp": fp, "fn": fn,
                "detection_latency_seconds": (
                    first_true_alert - first_replay_reception
                    if first_true_alert is not None and first_replay_reception is not None
                    else None
                ),
            } if detector is not None else None,
            "authentication_overhead": {
                "additional_messages": auth_messages,
                "additional_payload_bytes": auth_bytes,
                "processing_mean_seconds": statistics.fmean(authentication_processing_seconds) if authentication_processing_seconds else 0.0,
                "processing_p95_seconds": percentile(authentication_processing_seconds, 0.95),
                "validation_mean_seconds": statistics.fmean(validation_latencies) if validation_latencies else None,
                "validation_p95_seconds": percentile(validation_latencies, 0.95),
                "application_mean_seconds": statistics.fmean(application_latencies),
            },
            "process_resources": {
                "cpu_seconds": process_cpu_seconds,
                "cpu_percent_of_one_core": process_cpu_seconds / wall_seconds * 100.0,
                "maximum_rss_kib": usage.ru_maxrss,
                "minor_page_faults_delta": usage.ru_minflt - usage_started.ru_minflt,
                "major_page_faults_delta": usage.ru_majflt - usage_started.ru_majflt,
            },
        }
        status = "complete"
        print(json.dumps(summary, indent=2, sort_keys=True))
    finally:
        for actor in sensor_actors:
            try:
                actor.stop()
            except RuntimeError:
                pass
        for actor in reversed(sensor_actors):
            try:
                actor.destroy()
            except RuntimeError:
                pass
        if vehicle is not None:
            try:
                vehicle.destroy()
            except RuntimeError:
                pass
        for bus in (observer, sender):
            if bus is not None:
                bus.shutdown()
        try:
            world.apply_settings(original_settings)
        except RuntimeError:
            pass
        if status != "complete":
            summary = {"status": "failed", "run_id": run_id, "condition": args.condition}
        logger.close(summary)


if __name__ == "__main__":
    main()
