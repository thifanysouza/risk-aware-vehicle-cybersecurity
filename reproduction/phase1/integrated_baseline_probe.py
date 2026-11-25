#!/usr/bin/env python3
"""Bounded end-to-end validation of the corrected Yes, CARLA CAN baseline.

The scenario uses one synthetic CARLA vehicle and vcan0 only.  Ground truth is
defined by non-overlapping scenario windows and is used exclusively after the
detector decision; it is never exposed to the detector.
"""

import argparse
import contextlib
import io
import json
import math
import sys
import time
from pathlib import Path

import can
import carla

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from attacks.reverse_engineering import FEATURE_CAN_ID_PAYLOAD_MAPPER
from can_network.dbc import REQUIRED_SIGNALS
from can_network.network import CAN_Network
from defense.id_time_intrusion_detection import IdTimeIntrusionDetection


IDS_DATA = REPOSITORY_ROOT / "data" / "candump-2026-04-17_225932_parsed_statistics.json"


def norm(vector):
    return math.sqrt(vector.x * vector.x + vector.y * vector.y + vector.z * vector.z)


def intrusion_total(detector):
    return sum(detector.intrusion_counter.values())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=2000)
    args = parser.parse_args()

    client = carla.Client(args.host, args.port)
    client.set_timeout(15.0)
    world = client.get_world()
    original_settings = world.get_settings()
    vehicle = None
    camera = None
    receiver = None
    producer = None
    observer = None
    frames = []
    applications = []
    rgb_frames = []
    detector = IdTimeIntrusionDetection()
    with contextlib.redirect_stdout(io.StringIO()):
        detector.load(IDS_DATA)

    def transmit(scenario, message, is_attack):
        producer.send(message, timeout=1.0)
        observed = observer.recv(timeout=1.0)
        if observed is None:
            raise RuntimeError(f"observer did not receive frame for {scenario}")
        try:
            dbc_message = receiver.db.get_message_by_frame_id(observed.arbitration_id)
            decoded = dbc_message.decode(observed.data)
            decoded_ok = True
        except KeyError:
            decoded = None
            decoded_ok = False
        before = intrusion_total(detector)
        with contextlib.redirect_stdout(io.StringIO()):
            detector.run(observed)
        predicted = intrusion_total(detector) > before
        frames.append(
            {
                "scenario": scenario,
                "ground_truth_attack": is_attack,
                "transmitted": True,
                "received": True,
                "arbitration_id": observed.arbitration_id,
                "payload_hex": observed.data.hex(),
                "socketcan_timestamp": observed.timestamp,
                "decoded": decoded_ok,
                "decoded_values": decoded,
                "ids_alert": predicted,
            }
        )

    def send_name(scenario, name, value, is_attack=False):
        transmit(scenario, receiver._build_msg(name, value), is_attack)

    def apply_and_tick(scenario, wall_pace=0.05):
        controls = receiver.recv_msg()
        vehicle.apply_control(controls)
        vehicle.set_light_state(receiver.current_lights)
        start = time.monotonic()
        frame = world.tick()
        elapsed = time.monotonic() - start
        if elapsed < wall_pace:
            time.sleep(wall_pace - elapsed)
        applied = vehicle.get_control()
        applications.append(
            {
                "scenario": scenario,
                "carla_frame": frame,
                "sim_timestamp": world.get_snapshot().timestamp.elapsed_seconds,
                "throttle": applied.throttle,
                "steer": applied.steer,
                "brake": applied.brake,
                "hand_brake": applied.hand_brake,
                "reverse": applied.reverse,
                "gear": applied.gear,
                "manual_gear_shift": applied.manual_gear_shift,
                "lights": int(vehicle.get_light_state()),
                "speed_mps": norm(vehicle.get_velocity()),
                "location": [vehicle.get_location().x, vehicle.get_location().y, vehicle.get_location().z],
            }
        )

    try:
        settings = world.get_settings()
        settings.synchronous_mode = True
        settings.fixed_delta_seconds = 0.05
        settings.no_rendering_mode = False
        world.apply_settings(settings)

        blueprint = world.get_blueprint_library().find("vehicle.tesla.model3")
        for spawn in world.get_map().get_spawn_points():
            vehicle = world.try_spawn_actor(blueprint, spawn)
            if vehicle is not None:
                break
        if vehicle is None:
            raise RuntimeError("no free vehicle spawn point")

        camera_bp = world.get_blueprint_library().find("sensor.camera.rgb")
        camera_bp.set_attribute("image_size_x", "320")
        camera_bp.set_attribute("image_size_y", "180")
        camera_bp.set_attribute("sensor_tick", "0.05")
        camera = world.spawn_actor(
            camera_bp,
            carla.Transform(carla.Location(x=-5.5, z=2.8)),
            attach_to=vehicle,
        )
        camera.listen(lambda image: rgb_frames.append((image.frame, image.timestamp)))

        receiver = CAN_Network()
        producer = can.Bus(interface="socketcan", channel="vcan0")
        observer = can.Bus(interface="socketcan", channel="vcan0")
        initial_location = vehicle.get_location()
        wall_start = time.monotonic()
        sim_start = world.get_snapshot().timestamp.elapsed_seconds

        # Legitimate periodic traffic.  Wall pacing deliberately aligns the
        # 20 Hz simulation with the same time base used by SocketCAN.
        for tick in range(44):
            if tick % 2 == 0:
                send_name("legitimate", "THROTTLE", 115)
                send_name("legitimate", "BRAKE", 0)
                send_name("legitimate", "STEER", 128)
            if tick % 4 == 0:
                send_name("legitimate", "REVERSE", 0)
                send_name("legitimate", "HAND_BRAKE", 0)
                send_name("legitimate", "GEAR", 0)
            if tick % 10 == 0:
                send_name("legitimate", "MANUAL_TRANSMISSION", 0)
            apply_and_tick("legitimate")
        legitimate_location = vehicle.get_location()
        legitimate_speed = norm(vehicle.get_velocity())

        # Original spoofing: hand brake.  Legitimate HAND_BRAKE frames are
        # suspended in this labelled window, so vcan0 needs no source marker.
        hand_brake = FEATURE_CAN_ID_PAYLOAD_MAPPER["hand_brake"]
        for _ in range(12):
            transmit(
                "attack_hand_brake",
                can.Message(arbitration_id=hand_brake["id"], data=hand_brake["payload"], is_extended_id=False),
                True,
            )
            apply_and_tick("attack_hand_brake")
        hand_brake_speed = norm(vehicle.get_velocity())

        # Original light spoofing.  The corrected DBC makes the actual CARLA
        # light state observable; the original IDS has no payload detector.
        high_beam = FEATURE_CAN_ID_PAYLOAD_MAPPER["high_beam"]
        for _ in range(3):
            transmit(
                "attack_high_beam",
                can.Message(arbitration_id=high_beam["id"], data=high_beam["payload"], is_extended_id=False),
                True,
            )
            apply_and_tick("attack_high_beam")
        high_beam_applied = bool(vehicle.get_light_state() & carla.VehicleLightState.HighBeam)

        # Original DoS implementation, bounded to 20 frames.  vcan does not
        # emulate physical arbitration/bitrate, so only injection/rejection and
        # IDS behaviour are claimed here.
        for _ in range(20):
            transmit(
                "attack_dos",
                can.Message(arbitration_id=0x000, data=[0] * 6, is_extended_id=False),
                True,
            )
        apply_and_tick("attack_dos")

        sim_end = world.get_snapshot().timestamp.elapsed_seconds
        wall_end = time.monotonic()
        final_location = vehicle.get_location()

        tp = sum(row["ground_truth_attack"] and row["ids_alert"] for row in frames)
        fn = sum(row["ground_truth_attack"] and not row["ids_alert"] for row in frames)
        fp = sum(not row["ground_truth_attack"] and row["ids_alert"] for row in frames)
        tn = sum(not row["ground_truth_attack"] and not row["ids_alert"] for row in frames)
        precision = tp / (tp + fp) if tp + fp else None
        recall = tp / (tp + fn) if tp + fn else None
        f1 = 2 * precision * recall / (precision + recall) if precision is not None and recall and precision + recall else 0.0

        result = {
            "versions": {"client": client.get_client_version(), "server": client.get_server_version()},
            "map": world.get_map().name,
            "configuration": {"synchronous": True, "fixed_delta_seconds": 0.05, "no_rendering_mode": False, "rgb": "320x180"},
            "time_bases": {
                "simulated_seconds": sim_end - sim_start,
                "wall_seconds": wall_end - wall_start,
                "sim_to_wall_ratio": (sim_end - sim_start) / (wall_end - wall_start),
                "can_timestamp": "SocketCAN wall-clock seconds",
            },
            "physical_response": {
                "legitimate_displacement_m": legitimate_location.distance(initial_location),
                "legitimate_speed_mps": legitimate_speed,
                "hand_brake_speed_mps": hand_brake_speed,
                "final_displacement_m": final_location.distance(initial_location),
                "high_beam_applied": high_beam_applied,
            },
            "rgb": {"frames": len(rgb_frames), "first": rgb_frames[0] if rgb_frames else None, "last": rgb_frames[-1] if rgb_frames else None},
            "ids": {"unit": "message", "tp": tp, "tn": tn, "fp": fp, "fn": fn, "precision": precision, "recall": recall, "f1": f1, "ground_truth": "non-overlapping predefined scenario windows; labels not passed to detector"},
            "frames": frames,
            "applications": applications,
        }
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        print(json.dumps({k: result[k] for k in ("versions", "map", "configuration", "time_bases", "physical_response", "rgb", "ids")}, indent=2, sort_keys=True))
    finally:
        if camera is not None:
            camera.stop()
            camera.destroy()
        if vehicle is not None:
            vehicle.destroy()
        for bus in (observer, producer):
            if bus is not None:
                bus.shutdown()
        if receiver is not None:
            receiver.bus.shutdown()
        world.apply_settings(original_settings)


if __name__ == "__main__":
    main()
