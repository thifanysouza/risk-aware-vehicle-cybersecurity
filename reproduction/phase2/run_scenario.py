#!/usr/bin/env python3
"""Run a bounded legitimate Phase 2 scenario through DBC, vcan0 and CARLA."""

import argparse
import contextlib
import io
import json
import math
import queue
import random
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import can
import carla

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from can_network.dbc import REQUIRED_SIGNALS
from can_network.network import CAN_Network
from defense.id_time_intrusion_detection import IdTimeIntrusionDetection
from experimental.clock import TemporalAssociator
from experimental.config import load_config
from experimental.events import event
from experimental.logger import RunLogger
from experimental.provenance import ProvenanceLedger
from experimental.scenarios import intended_control
from experimental.serializers import control, gnss, imu, radar, rgb, vehicle_state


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


def vector_speed(vector):
    return math.sqrt(vector.x ** 2 + vector.y ** 2 + vector.z ** 2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--repetition", type=int, required=True)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=2000)
    parser.add_argument("--ids-config", type=Path)
    args = parser.parse_args()

    config = load_config(args.config)
    random.seed(config.seed + args.repetition)
    started_utc = datetime.now(timezone.utc)
    run_id = (
        f"{config.scenario_id}-r{args.repetition:02d}-"
        f"{started_utc.strftime('%Y%m%dT%H%M%SZ')}-{config.config_hash()[:8]}"
    )
    run_dir = Path(config.logging_root) / run_id
    manifest = {
        "run_id": run_id,
        "scenario_id": config.scenario_id,
        "repetition": args.repetition,
        "started_utc": started_utc.isoformat(),
        "config": config.canonical_dict(),
        "config_sha256": config.config_hash(),
        "baseline_commit": "f14678d518740657d54289ef948a3f5e28d71f06",
        "temporal_policy": TemporalAssociator.POLICY,
        "ground_truth_separate": True,
    }
    # JSONL is line-buffered, so every record reaches the OS incrementally.
    # Physical fsync is reserved for controlled close/interrupt: fsync inside
    # the 20 Hz loop created paired long/short CAN intervals on the HDD.
    logger = RunLogger(run_dir, manifest, flush_every=1_000_000)
    client = carla.Client(args.host, args.port)
    client.set_timeout(20.0)
    world = client.get_world()
    original_settings = world.get_settings()
    vehicle = None
    sensor_actors = []
    producer = receiver = observer = None
    sensor_queue = queue.Queue()
    sensor_counts = Counter()
    sensor_frames = defaultdict(set)
    ids_alerts = 0
    detector = None
    if args.ids_config:
        detector = IdTimeIntrusionDetection()
        with contextlib.redirect_stdout(io.StringIO()):
            detector.load(args.ids_config)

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

    status = "failed"
    summary = {}
    try:
        if not world.get_map().name.endswith(config.map_name):
            raise RuntimeError(
                f"expected map {config.map_name}, found {world.get_map().name}"
            )
        settings = world.get_settings()
        settings.synchronous_mode = True
        settings.fixed_delta_seconds = config.fixed_delta_seconds
        settings.no_rendering_mode = not config.sensors.rgb
        world.apply_settings(settings)

        spawn_points = world.get_map().get_spawn_points()
        spawn = spawn_points[config.spawn_point_index]
        blueprint = world.get_blueprint_library().filter(config.vehicle_filter)[0]
        blueprint.set_attribute("role_name", "phase2-experimental")
        vehicle = world.try_spawn_actor(blueprint, spawn)
        if vehicle is None:
            raise RuntimeError("configured spawn point is occupied")

        library = world.get_blueprint_library()
        specs = []
        if config.sensors.gnss:
            specs.append(("gnss", "sensor.other.gnss", carla.Transform(carla.Location(z=2)), gnss))
        if config.sensors.imu:
            specs.append(("imu", "sensor.other.imu", carla.Transform(), imu))
        if config.sensors.radar:
            specs.append(("radar", "sensor.other.radar", carla.Transform(carla.Location(x=2, z=1)), radar))
        if config.sensors.collision:
            specs.append(("collision", "sensor.other.collision", carla.Transform(), None))
        if config.sensors.lane_invasion:
            specs.append(("lane_invasion", "sensor.other.lane_invasion", carla.Transform(), None))
        if config.sensors.rgb:
            specs.append(("rgb", "sensor.camera.rgb", carla.Transform(carla.Location(x=-5.5, z=2.8)), rgb))
        for name, blueprint_id, transform, serializer in specs:
            sensor_bp = library.find(blueprint_id)
            if name == "rgb":
                sensor_bp.set_attribute("image_size_x", str(config.sensors.rgb_width))
                sensor_bp.set_attribute("image_size_y", str(config.sensors.rgb_height))
                sensor_bp.set_attribute("sensor_tick", str(config.fixed_delta_seconds))
            actor = world.spawn_actor(sensor_bp, transform, attach_to=vehicle)
            actor.listen(callback(name, serializer) if serializer else event_callback(name))
            sensor_actors.append(actor)

        producer = CAN_Network()
        receiver = CAN_Network()
        observer = can.Bus(interface="socketcan", channel="vcan0")
        ledger = ProvenanceLedger(match_window_seconds=0.1)
        associator = TemporalAssociator(config.fixed_delta_seconds)
        initial_frame = world.tick()
        snapshot = world.get_snapshot()
        associator.update_snapshot(initial_frame, snapshot.timestamp.elapsed_seconds)
        initial_location = vehicle.get_location()
        previous_location = initial_location
        distance_total = 0.0
        maximum_speed = 0.0
        wall_started = time.monotonic()
        ticks = int(round(config.duration_seconds / config.fixed_delta_seconds))
        # AUTOPILOT is declared in the legacy DBC but its original sender is a
        # no-op.  Excluding it preserves the baseline behaviour explicitly.
        periodic_names = tuple(
            name for name in producer.cycle_times if name != "AUTOPILOT"
        )
        can_tx_count = can_rx_count = 0

        for tick_index in range(ticks):
            cycle_started = time.monotonic()
            scenario_time = tick_index * config.fixed_delta_seconds
            intended = intended_control(config, scenario_time)
            target_frame = snapshot.frame + 1
            logger.append_event(event(
                "intended_control", run_id, config.scenario_id,
                simulation_frame=target_frame,
                simulation_time=snapshot.timestamp.elapsed_seconds + config.fixed_delta_seconds,
                intended_control=control(intended),
                event_status="scheduled",
            ))

            sent = 0
            for name in periodic_names:
                period_ticks = max(1, round(producer.cycle_times[name] / config.fixed_delta_seconds))
                if tick_index % period_ticks:
                    continue
                msg = producer._build_msg(name, message_value(name, intended))
                emission = ledger.record(msg.arbitration_id, msg.data)
                ground_truth = event(
                    "emission_truth", run_id, config.scenario_id,
                    emission_id=emission.emission_id,
                    origin=emission.origin,
                    experimental_label=emission.experimental_label,
                    can_id=msg.arbitration_id,
                    payload=msg.data.hex(),
                    intended_control=control(intended),
                    simulation_frame=target_frame,
                )
                logger.append_ground_truth(ground_truth)
                producer.bus.send(msg, timeout=1.0)
                logger.append_event(event(
                    "can_tx", run_id, config.scenario_id,
                    simulation_frame=target_frame,
                    can_id=msg.arbitration_id,
                    dlc=msg.dlc,
                    payload=msg.data.hex(),
                    event_status="transmitted",
                ))
                sent += 1
                can_tx_count += 1

            for _ in range(sent):
                observed = observer.recv(timeout=1.0)
                if observed is None:
                    raise RuntimeError("missing SocketCAN observation")
                received_monotonic = time.monotonic()
                association = associator.associate_can(
                    observed.timestamp, received_monotonic
                )
                provenance = ledger.match(
                    observed.arbitration_id, observed.data, received_monotonic
                )
                dbc_message = receiver.db.get_message_by_frame_id(observed.arbitration_id)
                decoded = dbc_message.decode(observed.data)
                alert = False
                if detector is not None:
                    before = sum(detector.intrusion_counter.values())
                    with contextlib.redirect_stdout(io.StringIO()):
                        detector.run(observed)
                    alert = sum(detector.intrusion_counter.values()) > before
                    ids_alerts += int(alert)
                logger.append_event(event(
                    "can_rx", run_id, config.scenario_id,
                    simulation_frame=association.simulation_frame,
                    simulation_time=association.target_simulation_time,
                    monotonic_time=received_monotonic,
                    socketcan_timestamp=observed.timestamp,
                    can_id=observed.arbitration_id,
                    dlc=observed.dlc,
                    payload=observed.data.hex(),
                    decoded_signals=decoded,
                    provenance_status=provenance["status"],
                    emission_id=provenance["emission_id"],
                    temporal_policy=association.policy,
                    event_status=association.status,
                    ids_alert=alert if detector is not None else None,
                ))
                can_rx_count += 1

            received = receiver.recv_msg()
            logger.append_event(event(
                "received_control", run_id, config.scenario_id,
                simulation_frame=target_frame,
                received_control=control(received),
                event_status="decoded",
            ))
            vehicle.apply_control(received)
            vehicle.set_light_state(receiver.current_lights)
            logger.append_event(event(
                "control_applied", run_id, config.scenario_id,
                simulation_frame=target_frame,
                applied_control=control(received),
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
                "vehicle_state", run_id, config.scenario_id,
                simulation_frame=frame,
                simulation_time=snapshot.timestamp.elapsed_seconds,
                vehicle_state=vehicle_state(vehicle),
                event_status="observed_after_tick",
            ))

            while True:
                try:
                    name, payload, callback_monotonic, error = sensor_queue.get_nowait()
                except queue.Empty:
                    break
                sensor_counts[name] += 1
                sensor_frame = payload.get("frame") if payload else frame
                sensor_frames[name].add(sensor_frame)
                logger.append_sensor(name, event(
                    "sensor", run_id, config.scenario_id,
                    simulation_frame=sensor_frame,
                    simulation_time=payload.get("timestamp") if payload else snapshot.timestamp.elapsed_seconds,
                    monotonic_time=callback_monotonic,
                    sensor_reference=name,
                    sensor_data=payload,
                    event_status=(
                        f"serialization_error:{error}" if error
                        else associator.sensor_status(sensor_frame, frame)
                    ),
                ))

            if config.pace_realtime:
                remaining = config.fixed_delta_seconds - (time.monotonic() - cycle_started)
                if remaining > 0:
                    time.sleep(remaining)

        # Allow callbacks from the final tick to reach the queue, then make
        # missing continuous-sensor frames explicit instead of inferring them
        # only from aggregate counts.
        time.sleep(config.fixed_delta_seconds)
        while True:
            try:
                name, payload, callback_monotonic, error = sensor_queue.get_nowait()
            except queue.Empty:
                break
            sensor_counts[name] += 1
            sensor_frame = payload.get("frame") if payload else snapshot.frame
            sensor_frames[name].add(sensor_frame)
            logger.append_sensor(name, event(
                "sensor", run_id, config.scenario_id,
                simulation_frame=sensor_frame,
                simulation_time=payload.get("timestamp") if payload else snapshot.timestamp.elapsed_seconds,
                monotonic_time=callback_monotonic,
                sensor_reference=name,
                sensor_data=payload,
                event_status=(
                    f"serialization_error:{error}" if error
                    else associator.sensor_status(sensor_frame, snapshot.frame)
                ),
            ))
        expected_frames = set(range(initial_frame + 1, initial_frame + ticks + 1))
        for name in ("gnss", "imu", "radar", "rgb"):
            if not getattr(config.sensors, name):
                continue
            for missing_frame in sorted(expected_frames - sensor_frames[name]):
                logger.append_event(event(
                    "sensor_missing", run_id, config.scenario_id,
                    simulation_frame=missing_frame,
                    sensor_reference=name,
                    event_status="missing",
                ))

        wall_seconds = time.monotonic() - wall_started
        final_location = vehicle.get_location()
        summary = {
            "status": "complete",
            "run_id": run_id,
            "scenario_id": config.scenario_id,
            "frames": ticks,
            "simulated_seconds": ticks * config.fixed_delta_seconds,
            "wall_seconds": wall_seconds,
            "sim_to_wall_ratio": ticks * config.fixed_delta_seconds / wall_seconds,
            "can_tx_count": can_tx_count,
            "can_rx_count": can_rx_count,
            "sensor_counts": dict(sensor_counts),
            "distance_total_m": distance_total,
            "displacement_m": final_location.distance(initial_location),
            "final_speed_mps": vector_speed(vehicle.get_velocity()),
            "maximum_speed_mps": maximum_speed,
            "ids_alerts": ids_alerts if detector is not None else None,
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
        for bus in (observer,):
            if bus is not None:
                bus.shutdown()
        for network in (receiver, producer):
            if network is not None:
                network.bus.shutdown()
        world.apply_settings(original_settings)
        if status != "complete":
            summary = {"status": "failed", "run_id": run_id}
        logger.close(summary)


if __name__ == "__main__":
    main()
