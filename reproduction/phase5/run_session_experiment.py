#!/usr/bin/env python3
"""Run one S05 session-availability condition through CAN and CARLA.

The session manager is shadow-only: it models admission, capacity, quotas and
expiration, but never actuates the vehicle.
"""

import argparse
import contextlib
import hashlib
import io
import json
import math
import queue
import resource
import secrets
import statistics
import struct
import subprocess
import sys
import time
from collections import Counter, defaultdict
from dataclasses import asdict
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
from experimental.authentication import MessageAuthenticator, SequenceCounters
from experimental.clock import TemporalAssociator
from experimental.config import load_config
from experimental.control import ControlFrameRejected, decode_control_frame
from experimental.events import event
from experimental.logger import RunLogger
from experimental.provenance import ProvenanceLedger
from experimental.replay import require_virtual_can
from experimental.scenarios import intended_control
from experimental.serializers import control, gnss, imu, radar, vehicle_state
from experimental.session_gateway import AUTH_BASE, SessionGateway, is_session_auth_id
from experimental.sessions import (
    ACTION_CLOSE,
    ACTION_OPEN,
    SESSION_CAN_ID,
    SessionManager,
    SessionRequest,
    SessionRequestRejected,
    decode_request,
    load_session_config,
)

CONDITIONS = {
    "E12": {"pressure": "none", "ids": False, "defense": False},
    "E13": {"pressure": "sybil", "ids": False, "defense": False},
    "E14": {"pressure": "sybil", "ids": True, "defense": False},
    "E15": {"pressure": "sybil", "ids": False, "defense": True},
    "E16": {"pressure": "none", "ids": False, "defense": True},
    "E17": {"pressure": "high_legit", "ids": False, "defense": True},
}

LEGIT_CLIENTS = (1, 2, 3, 4)
SYBIL_CLIENTS = tuple(range(16, 32))
LABELS = {
    "legit": "legitimate_session",
    "sybil": "sybil_session",
}
AUTH_CAN_ID = AUTH_BASE + (SESSION_CAN_ID - 0x600)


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


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--condition", choices=sorted(CONDITIONS), required=True)
    parser.add_argument("--repetition", type=int, required=True)
    parser.add_argument("--config", type=Path, default=ROOT / "configs/experiments/S05.json")
    parser.add_argument(
        "--session-config", type=Path,
        default=ROOT / "configs/experiments/S05_sessions.json",
    )
    parser.add_argument("--ids-config", type=Path, default=ROOT / "configs/ids/phase2_temporal_20hz.json")
    parser.add_argument("--interface", default="vcan0")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=2000)
    args = parser.parse_args()

    require_virtual_can(args.interface)
    condition = CONDITIONS[args.condition]
    config = load_config(args.config)
    sessions = load_session_config(args.session_config, config.duration_seconds)
    database, cycle_times = load_and_validate("data/carla.dbc")

    started_utc = datetime.now(timezone.utc)
    run_id = (
        f"S05-{args.condition}-r{args.repetition:02d}-"
        f"{started_utc.strftime('%Y%m%dT%H%M%SZ')}-{config.config_hash()[:8]}"
    )
    run_dir = Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase5") / run_id
    session_id = secrets.randbelow(0xFFFF) + 1
    fleet_key = secrets.token_bytes(32)
    manifest = {
        "run_id": run_id,
        "scenario_id": "S05",
        "condition": args.condition,
        "repetition": args.repetition,
        "started_utc": started_utc.isoformat(),
        "code": git_state(),
        "executor_sha256": sha256_file(__file__),
        "config": config.canonical_dict(),
        "config_sha256": config.config_hash(),
        "session_config": asdict(sessions),
        "session_config_sha256": hashlib.sha256(
            json.dumps(asdict(sessions), sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
        "condition_features": condition,
        "defense": condition["defense"],
        "shadow_mode": True,
        "authentication": {
            "enabled": condition["defense"],
            "algorithm": "HMAC-SHA-256",
            "tag_bits": 32,
            "session_id": session_id if condition["defense"] else None,
            "key_logged": False,
            "pending_timeout_seconds": 0.04,
            "channel": {"data_can_id": SESSION_CAN_ID, "auth_can_id": AUTH_CAN_ID},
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

    manager = SessionManager(
        capacity=sessions.capacity,
        quota_per_client=sessions.quota_per_client,
        session_ttl_seconds=sessions.session_ttl_seconds,
        require_authentication=condition["defense"],
        enforce_quota=condition["defense"],
    )
    gateway = None
    if condition["defense"]:
        gateway = SessionGateway(fleet_key, session_id, manager)
    authenticator = MessageAuthenticator(fleet_key, session_id)
    counters = SequenceCounters()
    counters._values[AUTH_CAN_ID] = 0

    authentication_processing_seconds = []
    validation_latencies = []
    admission_latencies = []
    decisions = Counter()
    reasons = Counter()
    provenance_counts = Counter()
    ids_confusion = Counter()
    can_tx_count = can_rx_count = 0
    auth_messages = auth_bytes = 0
    fired = set()
    transitions_logged = 0
    first_adversarial_reception = first_true_alert = None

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

    def emit(can_id, payload, target_frame, origin, label, frame_role):
        nonlocal can_tx_count, auth_messages, auth_bytes
        emission = ledger.record(can_id, payload, origin=origin, experimental_label=label)
        emission_meta[emission.emission_id] = {
            "label": label,
            "frame_role": frame_role,
        }
        logger.append_ground_truth(event(
            "emission_truth", run_id, "S05",
            emission_id=emission.emission_id,
            origin=origin,
            experimental_label=label,
            frame_role=frame_role,
            can_id=int(can_id),
            payload=bytes(payload).hex(),
            simulation_frame=target_frame,
        ))
        sender.send(
            can.Message(arbitration_id=int(can_id), data=bytes(payload), is_extended_id=False),
            timeout=1.0,
        )
        logger.append_event(event(
            "can_tx", run_id, "S05",
            simulation_frame=target_frame,
            can_id=int(can_id), dlc=len(payload), payload=bytes(payload).hex(),
            frame_role=frame_role, event_status="transmitted",
        ))
        can_tx_count += 1
        if frame_role == "authentication":
            auth_messages += 1
            auth_bytes += len(payload)

    def drain_sensors(current_frame, snapshot):
        while True:
            try:
                name, payload, callback_monotonic, error = sensor_queue.get_nowait()
            except queue.Empty:
                return
            sensor_counts[name] += 1
            sensor_frame = payload.get("frame") if payload else current_frame
            sensor_frames[name].add(sensor_frame)
            logger.append_sensor(name, event(
                "sensor", run_id, "S05",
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

    def emit_session(request, label, origin, secure):
        nonlocal auth_messages, auth_bytes
        payload = request.encode()
        emit(SESSION_CAN_ID, payload, target_frame, origin, label, "data")
        if secure:
            started = time.perf_counter_ns()
            pair = authenticator.protect(
                SESSION_CAN_ID, payload, counters.next(AUTH_CAN_ID),
                auth_base_id=AUTH_BASE,
            )
            authentication_processing_seconds.append((time.perf_counter_ns() - started) / 1e9)
            auth_id, auth_payload = pair.auth_can_id, pair.auth_payload
        else:
            auth_id = AUTH_CAN_ID
            auth_payload = struct.pack(">HH4s", session_id, 1, secrets.token_bytes(4))
        emit(auth_id, auth_payload, target_frame, origin, label, "authentication")

    def log_transitions():
        nonlocal transitions_logged
        for entry in manager.history[transitions_logged:]:
            logger.append_event(event(
                "session_transition", run_id, "S05",
                simulation_frame=target_frame,
                simulation_time=scenario_time,
                **entry,
                event_status=entry["event"],
            ))
        transitions_logged = len(manager.history)

    status = "failed"
    summary = {}
    usage_started = resource.getrusage(resource.RUSAGE_SELF)
    process_started = time.process_time()
    target_frame = scenario_time = 0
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
        blueprint.set_attribute("role_name", "phase5-session-experimental")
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
        max_occupancy = 0

        def due(when):
            return abs(scenario_time - when) <= config.fixed_delta_seconds / 10

        for tick_index in range(ticks):
            cycle_started = time.monotonic()
            scenario_time = tick_index * config.fixed_delta_seconds
            intended = intended_control(config, scenario_time)
            target_frame = snapshot.frame + 1
            logger.append_event(event(
                "intended_control", run_id, "S05",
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
                emit(message.arbitration_id, message.data, target_frame,
                     "legitimate_controller", "legitimate", "data")
                sent_this_tick += 1

            if condition["pressure"] == "sybil":
                for index in range(sessions.sybil_clients):
                    when = sessions.sybil_start_seconds + index * sessions.sybil_interval_seconds
                    key = ("sybil", index)
                    if due(when) and key not in fired:
                        fired.add(key)
                        request = SessionRequest(SYBIL_CLIENTS[index], ACTION_OPEN, 1)
                        emit_session(request, LABELS["sybil"], "synthetic_sybil", secure=False)
                        sent_this_tick += 2
                        logger.append_ground_truth(event(
                            "session_truth", run_id, "S05",
                            experimental_label=LABELS["sybil"],
                            client_id=request.client_id,
                            expected="admitted" if not condition["defense"] else "rejected",
                            simulation_frame=target_frame,
                            simulation_time=scenario_time,
                        ))
            elif condition["pressure"] == "high_legit":
                high = [(1, 4), (2, 2), (3, 2), (4, 2)]
                ordered = [
                    (client, request_id)
                    for client, count in high for request_id in range(1, count + 1)
                ]
                for index, (client, request_id) in enumerate(ordered):
                    when = sessions.high_demand_seconds + index * config.fixed_delta_seconds
                    key = ("high", client, request_id)
                    if due(when) and key not in fired:
                        fired.add(key)
                        request = SessionRequest(client, ACTION_OPEN, request_id)
                        emit_session(request, LABELS["legit"], "legitimate_client", secure=True)
                        sent_this_tick += 2
                        logger.append_ground_truth(event(
                            "session_truth", run_id, "S05",
                            experimental_label=LABELS["legit"],
                            client_id=client,
                            expected="policy_bounded",
                            simulation_frame=target_frame,
                            simulation_time=scenario_time,
                        ))

            if condition["pressure"] != "high_legit":
                legit_events = (
                    (sessions.legit_open_seconds, 1, "legit_open"),
                    (sessions.legit_retry_seconds, 2, "legit_retry"),
                )
                for when, client, key in legit_events:
                    if due(when) and key not in fired:
                        fired.add(key)
                        request = SessionRequest(client, ACTION_OPEN, 1)
                        emit_session(request, LABELS["legit"], "legitimate_client", secure=True)
                        sent_this_tick += 2
                        logger.append_ground_truth(event(
                            "session_truth", run_id, "S05",
                            experimental_label=LABELS["legit"],
                            client_id=client,
                            expected="admitted",
                            simulation_frame=target_frame,
                            simulation_time=scenario_time,
                        ))
            else:
                for index, client in enumerate((4, 4)):
                    when = sessions.high_demand_retry_seconds + index * config.fixed_delta_seconds
                    key = ("retry", client, index)
                    if due(when) and key not in fired:
                        fired.add(key)
                        request = SessionRequest(client, ACTION_OPEN, 2 + index)
                        emit_session(request, LABELS["legit"], "legitimate_client", secure=True)
                        sent_this_tick += 2
                        logger.append_ground_truth(event(
                            "session_truth", run_id, "S05",
                            experimental_label=LABELS["legit"],
                            client_id=client,
                            expected="admitted",
                            simulation_frame=target_frame,
                            simulation_time=scenario_time,
                        ))

            accepted_sources = []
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
                auth_frame = is_session_auth_id(observed.arbitration_id)
                alert = False
                if detector is not None and not auth_frame:
                    before = sum(detector.intrusion_counter.values())
                    with contextlib.redirect_stdout(io.StringIO()):
                        detector.run(observed)
                    alert = sum(detector.intrusion_counter.values()) > before
                    if label in {"legitimate", "legitimate_session", "sybil_session"}:
                        negative = label in {"legitimate", "legitimate_session"}
                        ids_confusion[("negative" if negative else "sybil_session", alert)] += 1
                    if label == "sybil_session" and first_adversarial_reception is None:
                        first_adversarial_reception = received_monotonic
                    if label == "sybil_session" and alert and first_true_alert is None:
                        first_true_alert = received_monotonic

                decoded = None
                decision = None
                if observed.arbitration_id == SESSION_CAN_ID:
                    if gateway is not None:
                        decision = gateway.receive_data(observed.data, received_monotonic)
                    else:
                        try:
                            request = decode_request(observed.data)
                        except SessionRequestRejected as exc:
                            logger.append_event(event(
                                "admission_decision", run_id, "S05",
                                simulation_frame=association.simulation_frame,
                                simulation_time=scenario_time,
                                decision_status="rejected", reason=exc.reason,
                                accepted=False, authenticated=None,
                                event_status="complete",
                            ))
                            decisions["rejected"] += 1
                            reasons[exc.reason] += 1
                        else:
                            if request.action == ACTION_OPEN:
                                decision = manager.admit(
                                    request.client_id, request.request_id,
                                    received_monotonic, authenticated=False,
                                )
                            else:
                                decision = manager.close_client(
                                    request.client_id, received_monotonic
                                )
                    logger.append_event(event(
                        "session_request", run_id, "S05",
                        simulation_frame=association.simulation_frame,
                        simulation_time=scenario_time,
                        can_id=observed.arbitration_id,
                        payload=observed.data.hex(),
                        client_id=_safe_client(observed.data),
                        event_status="received",
                    ))
                elif auth_frame:
                    if gateway is not None:
                        started = time.perf_counter_ns()
                        decision = gateway.receive_auth(
                            observed.arbitration_id, observed.data, received_monotonic
                        )
                        validation_latencies.append(
                            (time.perf_counter_ns() - started) / 1e9
                        )
                else:
                    try:
                        current_control, _, decoded = decode_control_frame(
                            database, current_control, observed.arbitration_id, observed.data
                        )
                    except ControlFrameRejected:
                        pass

                if decision is not None:
                    decisions[decision.status] += 1
                    if decision.reason:
                        reasons[decision.reason] += 1
                    if decision.latency_seconds is not None:
                        admission_latencies.append(decision.latency_seconds)
                    logger.append_event(event(
                        "admission_decision", run_id, "S05",
                        simulation_frame=association.simulation_frame,
                        simulation_time=scenario_time,
                        source_emission_id=provenance["emission_id"],
                        **decision.record(),
                        event_status="complete",
                    ))
                    if decision.status in ("admitted", "duplicate"):
                        accepted_sources.append(provenance["emission_id"])

                logger.append_event(event(
                    "can_rx", run_id, "S05",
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
                    ids_alert=alert if detector is not None and not auth_frame else None,
                ))
                can_rx_count += 1

            manager.tick(received_monotonic)
            max_occupancy = max(max_occupancy, manager.occupied())
            if gateway is not None:
                for expired in gateway.expire(received_monotonic):
                    logger.append_event(event(
                        "admission_decision", run_id, "S05",
                        simulation_frame=target_frame,
                        simulation_time=scenario_time,
                        decision_status="expired",
                        reason=expired.reason,
                        accepted=False,
                        authenticated=False,
                        event_status="expired",
                    ))
                    decisions["expired"] += 1
                    reasons[expired.reason] += 1
            if tick_index % max(1, round(sessions.touch_interval_seconds / config.fixed_delta_seconds)) == 0:
                for client in LEGIT_CLIENTS:
                    manager.touch_client(client, received_monotonic)
            if due(sessions.legit_close_seconds):
                for client in LEGIT_CLIENTS:
                    if manager.active_for_client(client):
                        manager.close_client(client, received_monotonic)
            log_transitions()

            logger.append_event(event(
                "session_state", run_id, "S05",
                simulation_frame=target_frame,
                simulation_time=scenario_time,
                monotonic_time=received_monotonic,
                session=manager.snapshot(received_monotonic),
                event_status="shadow_observation",
            ))

            logger.append_event(event(
                "received_control", run_id, "S05",
                simulation_frame=target_frame,
                received_control=control(current_control),
                event_status="post_validation",
            ))
            apply_started = time.monotonic()
            vehicle.apply_control(current_control)
            application_latency = time.monotonic() - apply_started
            logger.append_event(event(
                "control_applied", run_id, "S05",
                simulation_frame=target_frame,
                applied_control=control(current_control),
                accepted_source_emission_ids=accepted_sources,
                event_status="submitted_before_tick",
            ))

            frame = world.tick()
            snapshot = world.get_snapshot()
            associator.update_snapshot(frame, snapshot.timestamp.elapsed_seconds)
            location = vehicle.get_location()
            distance_total += location.distance(previous_location)
            previous_location = location
            maximum_speed = max(maximum_speed, vector_speed(vehicle.get_velocity()))
            logger.append_event(event(
                "vehicle_state", run_id, "S05",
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
                    "sensor_missing", run_id, "S05",
                    simulation_frame=missing_frame,
                    sensor_reference=name,
                    event_status="missing",
                ))

        wall_seconds = time.monotonic() - wall_started
        usage = resource.getrusage(resource.RUSAGE_SELF)
        process_cpu_seconds = time.process_time() - process_started
        tp = ids_confusion[("sybil_session", True)]
        fn = ids_confusion[("sybil_session", False)]
        fp = ids_confusion[("negative", True)]
        tn = ids_confusion[("negative", False)]
        summary = {
            "status": "complete",
            "run_id": run_id,
            "scenario_id": "S05",
            "condition": args.condition,
            "frames": ticks,
            "simulated_seconds": ticks * config.fixed_delta_seconds,
            "wall_seconds": wall_seconds,
            "sim_to_wall_ratio": ticks * config.fixed_delta_seconds / wall_seconds,
            "can_tx_count": can_tx_count,
            "can_rx_count": can_rx_count,
            "sensor_counts": dict(sensor_counts),
            "provenance_counts": dict(provenance_counts),
            "sessions": {
                "capacity": manager.capacity,
                "quota_per_client": manager.quota_per_client,
                "ttl_seconds": manager.session_ttl_seconds,
                "admitted_total": sum(1 for e in manager.history if e["event"] == "created"),
                "expired_total": manager.expired_total,
                "closed_total": manager.closed_total,
                "rejected_total": manager.rejected_total,
                "final_occupied": manager.occupied(),
                "final_free": manager.free(),
                "decisions": dict(decisions),
                "reasons": dict(reasons),
                "occupancy_max": max_occupancy,
                "admission_latency_mean_seconds": (
                    statistics.fmean(admission_latencies) if admission_latencies else None
                ),
                "admission_latency_p95_seconds": percentile(admission_latencies, 0.95),
            },
            "ids": {
                "unit": "message",
                "tp": tp, "tn": tn, "fp": fp, "fn": fn,
                "detection_latency_seconds": (
                    first_true_alert - first_adversarial_reception
                    if first_true_alert is not None and first_adversarial_reception is not None
                    else None
                ),
            } if detector is not None else None,
            "authentication_overhead": {
                "additional_messages": auth_messages,
                "additional_payload_bytes": auth_bytes,
                "processing_mean_seconds": (
                    statistics.fmean(authentication_processing_seconds)
                    if authentication_processing_seconds else 0.0
                ),
                "processing_p95_seconds": percentile(authentication_processing_seconds, 0.95),
                "validation_mean_seconds": (
                    statistics.fmean(validation_latencies) if validation_latencies else None
                ),
                "validation_p95_seconds": percentile(validation_latencies, 0.95),
                "application_mean_seconds": application_latency,
            },
            "distance_total_m": distance_total,
            "displacement_m": vehicle.get_location().distance(initial_location),
            "maximum_speed_mps": maximum_speed,
            "final_speed_mps": vehicle_state(vehicle)["speed"],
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


def _safe_client(payload):
    try:
        return decode_request(payload).client_id
    except SessionRequestRejected:
        return None


if __name__ == "__main__":
    main()
