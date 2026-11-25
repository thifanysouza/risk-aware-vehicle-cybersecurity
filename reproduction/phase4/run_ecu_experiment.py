#!/usr/bin/env python3
"""Run one S04 synthetic ECU availability condition through CAN and CARLA.

The assistance ECU is shadow-only: its availability is logged and compared with
the scenario demand, but it never actuates the vehicle.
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
from experimental.access_control import DiagnosticAccessPolicy
from experimental.authentication import MessageAuthenticator, SequenceCounters
from experimental.clock import TemporalAssociator
from experimental.config import load_config
from experimental.control import ControlFrameRejected, decode_control_frame
from experimental.diagnostic import (
    DATA_CAN_ID,
    DiagnosticRequest,
    DiagnosticRequestRejected,
    PHASE_EXECUTE,
    PHASE_REQUEST,
    decode_request,
)
from experimental.diagnostic_gateway import AUTH_BASES, DiagnosticGateway
from experimental.ecu import (
    BEGIN_RECOVERY,
    FORCE_DISABLE,
    AssistanceECU,
    ECUTransitionRejected,
    load_diagnostic_config,
)
from experimental.events import event
from experimental.logger import RunLogger
from experimental.provenance import ProvenanceLedger
from experimental.replay import require_virtual_can
from experimental.scenarios import intended_control
from experimental.serializers import control, gnss, imu, radar, vehicle_state


CONDITIONS = {
    "E06": {"event": "none", "ids": False, "access_control": False},
    "E07": {"event": "adversarial", "ids": False, "access_control": False},
    "E08": {"event": "adversarial", "ids": True, "access_control": False},
    "E09": {"event": "adversarial", "ids": False, "access_control": True},
    "E10": {"event": "maintenance", "ids": False, "access_control": True},
    "E11": {"event": "authenticated_unauthorized", "ids": False, "access_control": True},
}

DIAGNOSTIC_LABELS = {
    "none": None,
    "adversarial": "adversarial_a1",
    "maintenance": "legitimate_maintenance",
    "authenticated_unauthorized": "authenticated_unauthorized",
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


def config_hash(value):
    encoded = json.dumps(asdict(value), sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--condition", choices=sorted(CONDITIONS), required=True)
    parser.add_argument("--repetition", type=int, required=True)
    parser.add_argument("--config", type=Path, default=ROOT / "configs/experiments/S04.json")
    parser.add_argument(
        "--diagnostic-config", type=Path,
        default=ROOT / "configs/experiments/S04_diagnostic.json",
    )
    parser.add_argument("--ids-config", type=Path, default=ROOT / "configs/ids/phase2_temporal_20hz.json")
    parser.add_argument("--interface", default="vcan0")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=2000)
    args = parser.parse_args()

    require_virtual_can(args.interface)
    condition = CONDITIONS[args.condition]
    config = load_config(args.config)
    diagnostic = load_diagnostic_config(args.diagnostic_config, config.duration_seconds)
    database, cycle_times = load_and_validate("data/carla.dbc")

    started_utc = datetime.now(timezone.utc)
    run_id = (
        f"S04-{args.condition}-r{args.repetition:02d}-"
        f"{started_utc.strftime('%Y%m%dT%H%M%SZ')}-{config.config_hash()[:8]}"
    )
    run_dir = Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase4") / run_id
    session_id = secrets.randbelow(0xFFFF) + 1
    keys = {
        "control": secrets.token_bytes(32),
        "maintenance": secrets.token_bytes(32),
    }
    manifest = {
        "run_id": run_id,
        "scenario_id": "S04",
        "condition": args.condition,
        "repetition": args.repetition,
        "started_utc": started_utc.isoformat(),
        "code": git_state(),
        "config": config.canonical_dict(),
        "config_sha256": config.config_hash(),
        "diagnostic_config": asdict(diagnostic),
        "diagnostic_config_sha256": config_hash(diagnostic),
        "condition_features": condition,
        "access_control": condition["access_control"],
        "interface": args.interface,
        "interface_verified_virtual": True,
        "shadow_mode": True,
        "authentication": {
            "enabled": condition["access_control"],
            "algorithm": "HMAC-SHA-256",
            "tag_bits": 32,
            "session_id": session_id if condition["access_control"] else None,
            "credentials": [
                {"credential": name, "role": name, "auth_base": base}
                for name, base in sorted(AUTH_BASES.items())
            ],
            "key_logged": False,
            "pending_timeout_seconds": 0.04,
            "grant_ttl_seconds": diagnostic.grant_ttl_seconds,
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

    ecu = AssistanceECU(
        unavailable_timeout_seconds=diagnostic.unavailable_timeout_seconds,
        recovery_seconds=diagnostic.recovery_seconds,
    )
    policy = DiagnosticAccessPolicy(grant_ttl_seconds=diagnostic.grant_ttl_seconds)
    gateway = None
    if condition["access_control"]:
        gateway = DiagnosticGateway(keys, session_id, ecu, policy)
    authenticators = {
        name: MessageAuthenticator(keys[name], session_id) for name in keys
    }
    counters = SequenceCounters()
    for name in keys:
        counters._values[AUTH_BASES[name] + (DATA_CAN_ID - 0x600)] = 0

    authentication_processing_seconds = []
    validation_latencies = []
    application_latencies = []
    policy_latencies = []
    decision_counts = Counter()
    decision_reasons = Counter()
    provenance_counts = Counter()
    ids_confusion = Counter()
    can_tx_count = can_rx_count = 0
    auth_messages = auth_bytes = 0
    transitions_logged = 0
    last_grant_id = None
    fired_events = set()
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

    def emit(can_id, payload, target_frame, origin, label, frame_role, original_emission_id=None):
        nonlocal can_tx_count, auth_messages, auth_bytes
        emission = ledger.record(can_id, payload, origin=origin, experimental_label=label)
        emission_meta[emission.emission_id] = {
            "label": label,
            "frame_role": frame_role,
            "original_emission_id": original_emission_id,
        }
        logger.append_ground_truth(event(
            "emission_truth", run_id, "S04",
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
            "can_tx", run_id, "S04",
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
            sensor_frame = payload.get("frame") if payload else current_frame
            sensor_frames[name].add(sensor_frame)
            logger.append_sensor(name, event(
                "sensor", run_id, "S04",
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

    def log_transitions():
        nonlocal transitions_logged
        for transition in ecu.history[transitions_logged:]:
            logger.append_event(event(
                "ecu_transition", run_id, "S04",
                simulation_frame=target_frame,
                simulation_time=scenario_time,
                **transition.record(),
                event_status="state_changed",
            ))
        transitions_logged = len(ecu.history)

    def emit_diagnostic(request_object, secure, label, origin):
        """Emit one diagnostic data frame and its companion authentication."""
        nonlocal auth_messages, auth_bytes
        payload = request_object.encode()
        data_emission = emit(
            DATA_CAN_ID, payload, target_frame, origin, label, "data",
        )
        if secure:
            credential = request_object.credential
            started = time.perf_counter_ns()
            pair = authenticators[credential].protect(
                DATA_CAN_ID, payload,
                counters.next(AUTH_BASES[credential] + (DATA_CAN_ID - 0x600)),
                auth_base_id=AUTH_BASES[credential],
            )
            authentication_processing_seconds.append((time.perf_counter_ns() - started) / 1e9)
            auth_id, auth_payload = pair.auth_can_id, pair.auth_payload
        else:
            auth_id = AUTH_BASES[request_object.credential] + (DATA_CAN_ID - 0x600)
            auth_payload = struct.pack(">HH4s", session_id, 1, secrets.token_bytes(4))
        emit(
            auth_id, auth_payload, target_frame, origin, label, "authentication",
            original_emission_id=data_emission.emission_id,
        )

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
        blueprint.set_attribute("role_name", "phase4-ecu-experimental")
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
        ecu.state_since = wall_started
        operational_ticks = 0
        demand_ticks = 0
        mismatch_ticks = 0

        for tick_index in range(ticks):
            cycle_started = time.monotonic()
            scenario_time = tick_index * config.fixed_delta_seconds
            intended = intended_control(config, scenario_time)
            target_frame = snapshot.frame + 1
            logger.append_event(event(
                "intended_control", run_id, "S04",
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

            due = (
                abs(scenario_time - diagnostic.event_seconds)
                <= config.fixed_delta_seconds / 10
            )
            if due and "event" not in fired_events and condition["event"] != "none":
                fired_events.add("event")
                label = DIAGNOSTIC_LABELS[condition["event"]]
                if condition["event"] == "adversarial":
                    request_object = DiagnosticRequest("maintenance", "DISABLE_ASSIST", PHASE_REQUEST, 1)
                    secure = False
                    origin = "synthetic_attacker"
                elif condition["event"] == "maintenance":
                    request_object = DiagnosticRequest("maintenance", "DISABLE_ASSIST", PHASE_REQUEST, 1)
                    secure = True
                    origin = "legitimate_maintenance"
                else:
                    request_object = DiagnosticRequest("control", "DISABLE_ASSIST", PHASE_REQUEST, 1)
                    secure = True
                    origin = "authenticated_unauthorized"
                emit_diagnostic(request_object, secure, label, origin)
                sent_this_tick += 2
                logger.append_ground_truth(event(
                    "diagnostic_truth", run_id, "S04",
                    experimental_label=label,
                    credential=request_object.credential,
                    operation=request_object.operation,
                    phase=request_object.phase,
                    request_id=request_object.request_id,
                    expected="rejected" if condition["event"] != "maintenance" else "accepted",
                    simulation_frame=target_frame,
                    simulation_time=scenario_time,
                ))

            execute_due = (
                abs(
                    scenario_time
                    - (diagnostic.event_seconds + diagnostic.execute_offset_seconds)
                ) <= config.fixed_delta_seconds / 10
            )
            if execute_due and "execute" not in fired_events and condition["event"] == "maintenance":
                fired_events.add("execute")
                request_object = DiagnosticRequest(
                    "maintenance", "DISABLE_ASSIST", PHASE_EXECUTE, 2,
                    last_grant_id or 0,
                )
                emit_diagnostic(request_object, True, "legitimate_maintenance", "legitimate_maintenance")
                sent_this_tick += 2

            exit_due = (
                abs(scenario_time - diagnostic.maintenance_exit_seconds)
                <= config.fixed_delta_seconds / 10
            )
            if exit_due and "exit" not in fired_events and condition["event"] == "maintenance":
                fired_events.add("exit")
                request_object = DiagnosticRequest("maintenance", "ENABLE_ASSIST", PHASE_REQUEST, 3)
                emit_diagnostic(request_object, True, "legitimate_maintenance", "legitimate_maintenance")
                sent_this_tick += 2

            exit_execute_due = (
                abs(
                    scenario_time
                    - (diagnostic.maintenance_exit_seconds + diagnostic.execute_offset_seconds)
                ) <= config.fixed_delta_seconds / 10
            )
            if exit_execute_due and "exit_execute" not in fired_events and condition["event"] == "maintenance":
                fired_events.add("exit_execute")
                request_object = DiagnosticRequest(
                    "maintenance", "ENABLE_ASSIST", PHASE_EXECUTE, 4,
                    last_grant_id or 0,
                )
                emit_diagnostic(request_object, True, "legitimate_maintenance", "legitimate_maintenance")
                sent_this_tick += 2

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
                is_auth_frame = observed.arbitration_id >= 0x700
                alert = False
                if detector is not None and not is_auth_frame:
                    before = sum(detector.intrusion_counter.values())
                    with contextlib.redirect_stdout(io.StringIO()):
                        detector.run(observed)
                    alert = sum(detector.intrusion_counter.values()) > before
                    if label in {"legitimate", "adversarial_a1"}:
                        ids_confusion[(label, alert)] += 1
                    if label == "adversarial_a1" and first_adversarial_reception is None:
                        first_adversarial_reception = received_monotonic
                    if label == "adversarial_a1" and alert and first_true_alert is None:
                        first_true_alert = received_monotonic

                decoded = None
                decision_status = None
                rejection_reason = None
                accepted = False
                decision_can_id = observed.arbitration_id
                authenticated = None
                decision_latency = None

                if observed.arbitration_id == DATA_CAN_ID:
                    if gateway is not None:
                        decision = gateway.receive_data(observed.data, received_monotonic)
                        decision_status = decision.status
                        rejection_reason = decision.reason
                        accepted = decision.allowed
                    else:
                        try:
                            request_object = decode_request(observed.data)
                        except DiagnosticRequestRejected as exc:
                            decision_status = "rejected"
                            rejection_reason = exc.reason
                        else:
                            operation = (
                                FORCE_DISABLE if request_object.operation == "DISABLE_ASSIST"
                                else BEGIN_RECOVERY
                            )
                            try:
                                transition = ecu.apply(
                                    operation, received_monotonic, authorized=False,
                                    credential="unprotected", role="unprotected",
                                )
                                decision_status = "accepted_unprotected"
                                rejection_reason = None
                                accepted = True
                            except ECUTransitionRejected as exc:
                                decision_status = "rejected"
                                rejection_reason = exc.reason
                    logger.append_event(event(
                        "diagnostic_request", run_id, "S04",
                        simulation_frame=association.simulation_frame,
                        simulation_time=association.target_simulation_time,
                        can_id=observed.arbitration_id,
                        payload=observed.data.hex(),
                        credential=_safe_credential(observed.data),
                        event_status="received",
                    ))
                elif is_auth_frame:
                    if gateway is not None:
                        started = time.perf_counter_ns()
                        decision = gateway.receive_auth(
                            observed.arbitration_id, observed.data, received_monotonic
                        )
                        validation_latencies.append(
                            (time.perf_counter_ns() - started) / 1e9
                        )
                        decision_status = decision.status
                        rejection_reason = decision.reason
                        accepted = decision.allowed
                        decision_can_id = DATA_CAN_ID
                        authenticated = decision.authenticated
                        decision_latency = decision.latency_seconds
                        if decision.status == "granted":
                            last_grant_id = decision.grant_id
                        if decision.latency_seconds is not None:
                            policy_latencies.append(decision.latency_seconds)
                    else:
                        decision_status = "ignored_unprotected"
                        rejection_reason = "no_access_control"
                else:
                    try:
                        current_control, _, decoded = decode_control_frame(
                            database, current_control, observed.arbitration_id, observed.data
                        )
                        decision_status = "accepted_control"
                        accepted = True
                    except ControlFrameRejected as exc:
                        decision_status = "rejected"
                        rejection_reason = exc.reason

                is_diagnostic = (
                    observed.arbitration_id == DATA_CAN_ID or is_auth_frame
                )
                if is_diagnostic and decision_status is not None:
                    decision_counts[decision_status] += 1
                    if rejection_reason:
                        decision_reasons[rejection_reason] += 1
                    logger.append_event(event(
                        "access_decision", run_id, "S04",
                        simulation_frame=association.simulation_frame,
                        can_id=decision_can_id,
                        source_emission_id=provenance["emission_id"],
                        decision=decision_status,
                        accepted=accepted,
                        authenticated=authenticated,
                        rejection_reason=rejection_reason,
                        decision_latency_seconds=decision_latency,
                        event_status="complete",
                    ))
                if accepted and provenance["emission_id"]:
                    accepted_sources.append(provenance["emission_id"])

                logger.append_event(event(
                    "can_rx", run_id, "S04",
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
                can_rx_count += 1

            ecu.tick(received_monotonic)
            log_transitions()
            if gateway is not None:
                expired = gateway.expire(received_monotonic)
                for _credential, decision in expired["pending_timeouts"]:
                    logger.append_event(event(
                        "access_decision", run_id, "S04",
                        simulation_frame=target_frame,
                        can_id=DATA_CAN_ID,
                        decision=decision.status,
                        accepted=False,
                        rejection_reason=decision.reason,
                        event_status="expired",
                    ))
                    decision_counts["expired"] += 1
                    decision_reasons[decision.reason] += 1

            demand = (
                diagnostic.assist_demand_start
                <= scenario_time
                < diagnostic.assist_demand_end
            )
            available = ecu.assist_available
            operational_ticks += int(available)
            demand_ticks += int(demand)
            mismatch_ticks += int(demand and not available)
            logger.append_event(event(
                "ecu_state", run_id, "S04",
                simulation_frame=target_frame,
                simulation_time=scenario_time,
                monotonic_time=received_monotonic,
                ecu=ecu.snapshot(received_monotonic),
                assist_demand=demand,
                assist_mismatch=bool(demand and not available),
                event_status="shadow_observation",
            ))

            logger.append_event(event(
                "received_control", run_id, "S04",
                simulation_frame=target_frame,
                received_control=control(current_control),
                event_status="post_validation",
            ))
            apply_started = time.monotonic()
            vehicle.apply_control(current_control)
            application_latencies.append(time.monotonic() - apply_started)
            logger.append_event(event(
                "control_applied", run_id, "S04",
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
                "vehicle_state", run_id, "S04",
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
                    "sensor_missing", run_id, "S04",
                    simulation_frame=missing_frame,
                    sensor_reference=name,
                    event_status="missing",
                ))

        wall_seconds = time.monotonic() - wall_started
        usage = resource.getrusage(resource.RUSAGE_SELF)
        process_cpu_seconds = time.process_time() - process_started
        tp = ids_confusion[("adversarial_a1", True)]
        fn = ids_confusion[("adversarial_a1", False)]
        fp = ids_confusion[("legitimate", True)]
        tn = ids_confusion[("legitimate", False)]
        summary = {
            "status": "complete",
            "run_id": run_id,
            "scenario_id": "S04",
            "condition": args.condition,
            "frames": ticks,
            "simulated_seconds": ticks * config.fixed_delta_seconds,
            "wall_seconds": wall_seconds,
            "sim_to_wall_ratio": ticks * config.fixed_delta_seconds / wall_seconds,
            "can_tx_count": can_tx_count,
            "can_rx_count": can_rx_count,
            "sensor_counts": dict(sensor_counts),
            "provenance_counts": dict(provenance_counts),
            "ecu": {
                "final_state": ecu.state,
                "assist_available": ecu.assist_available,
                "operational_ticks": operational_ticks,
                "non_operational_ticks": ticks - operational_ticks,
                "operational_rate": operational_ticks / ticks,
                "transitions": [item.record() for item in ecu.history],
                "unprotected_state_changes": sum(
                    1 for item in ecu.history if item.operation == FORCE_DISABLE
                ),
                "demand_ticks": demand_ticks,
                "mismatch_ticks": mismatch_ticks,
                "mismatch_rate": mismatch_ticks / demand_ticks if demand_ticks else 0.0,
            },
            "access": {
                "decisions": dict(decision_counts),
                "reasons": dict(decision_reasons),
                "policy_latency_mean_seconds": (
                    statistics.fmean(policy_latencies) if policy_latencies else None
                ),
                "policy_latency_p95_seconds": percentile(policy_latencies, 0.95),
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
                "application_mean_seconds": (
                    statistics.fmean(application_latencies) if application_latencies else None
                ),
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


def _safe_credential(payload):
    try:
        return decode_request(payload).credential
    except DiagnosticRequestRejected:
        return None


if __name__ == "__main__":
    main()
