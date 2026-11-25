#!/usr/bin/env python3
"""Bounded CARLA baseline probe for Phase 1.

The probe uses only synthetic CARLA actors.  It records continuous sensor frame
and timestamp consistency in synchronous mode and always restores world settings.
"""

import argparse
import json
import math
import time
from collections import defaultdict
from pathlib import Path

import carla


def vector_length(vector):
    return math.sqrt(vector.x**2 + vector.y**2 + vector.z**2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=2000)
    parser.add_argument("--ticks", type=int, default=40)
    parser.add_argument("--fixed-delta", type=float, default=0.05)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    client = carla.Client(args.host, args.port)
    client.set_timeout(10.0)
    world = client.get_world()
    original_settings = world.get_settings()
    vehicle = None
    sensors = []
    observations = defaultdict(list)
    callback_errors = []
    tick_frames = []
    started = time.monotonic()

    def observe(name):
        def callback(data):
            try:
                observations[name].append(
                    {"frame": int(data.frame), "timestamp": float(data.timestamp)}
                )
            except Exception as exc:  # evidence must retain callback failures
                callback_errors.append(f"{name}: {type(exc).__name__}: {exc}")

        return callback

    try:
        settings = world.get_settings()
        settings.synchronous_mode = True
        settings.fixed_delta_seconds = args.fixed_delta
        settings.no_rendering_mode = False
        world.apply_settings(settings)

        blueprints = world.get_blueprint_library()
        vehicle_bp = blueprints.filter("vehicle.tesla.model3")[0]
        for spawn_point in world.get_map().get_spawn_points():
            vehicle = world.try_spawn_actor(vehicle_bp, spawn_point)
            if vehicle is not None:
                break
        if vehicle is None:
            raise RuntimeError("no free vehicle spawn point")

        sensor_specs = [
            ("gnss", "sensor.other.gnss", carla.Transform(carla.Location(z=2.0))),
            ("imu", "sensor.other.imu", carla.Transform()),
            ("radar", "sensor.other.radar", carla.Transform(carla.Location(x=2.0, z=1.0))),
            ("collision", "sensor.other.collision", carla.Transform()),
            ("lane_invasion", "sensor.other.lane_invasion", carla.Transform()),
            ("rgb", "sensor.camera.rgb", carla.Transform(carla.Location(x=-5.5, z=2.8))),
        ]
        for name, blueprint_id, transform in sensor_specs:
            blueprint = blueprints.find(blueprint_id)
            if name == "rgb":
                blueprint.set_attribute("image_size_x", "320")
                blueprint.set_attribute("image_size_y", "180")
                blueprint.set_attribute("sensor_tick", str(args.fixed_delta))
            sensor = world.spawn_actor(blueprint, transform, attach_to=vehicle)
            sensor.listen(observe(name))
            sensors.append(sensor)

        vehicle.apply_control(carla.VehicleControl(throttle=0.45))
        initial_location = None
        for _ in range(args.ticks):
            frame = world.tick()
            tick_frames.append(int(frame))
            if initial_location is None:
                initial_location = vehicle.get_location()

        final_location = vehicle.get_location()
        final_velocity = vehicle.get_velocity()
        continuous = ("gnss", "imu", "radar", "rgb")
        sensor_summary = {}
        tick_set = set(tick_frames)
        for name in continuous:
            samples = observations[name]
            frames = [sample["frame"] for sample in samples]
            timestamps = [sample["timestamp"] for sample in samples]
            sensor_summary[name] = {
                "count": len(samples),
                "first_frame": frames[0] if frames else None,
                "last_frame": frames[-1] if frames else None,
                "frames_strictly_increasing": all(
                    right > left for left, right in zip(frames, frames[1:])
                ),
                "timestamps_strictly_increasing": all(
                    right > left for left, right in zip(timestamps, timestamps[1:])
                ),
                "frames_within_tick_window": all(frame in tick_set for frame in frames),
                "effective_hz": (
                    (len(timestamps) - 1) / (timestamps[-1] - timestamps[0])
                    if len(timestamps) > 1 and timestamps[-1] > timestamps[0]
                    else None
                ),
            }
        for name in ("collision", "lane_invasion"):
            sensor_summary[name] = {
                "count": len(observations[name]),
                "note": (
                    "event-driven sensor; no event was explicitly triggered; "
                    "events may arise from vehicle motion"
                ),
            }

        displacement = (
            final_location.distance(initial_location) if initial_location else None
        )
        result = {
            "client_version": client.get_client_version(),
            "server_version": client.get_server_version(),
            "map": world.get_map().name,
            "mode": "synchronous",
            "fixed_delta_seconds": args.fixed_delta,
            "ticks_requested": args.ticks,
            "tick_first": tick_frames[0],
            "tick_last": tick_frames[-1],
            "tick_frames_contiguous": tick_frames
            == list(range(tick_frames[0], tick_frames[0] + len(tick_frames))),
            "simulated_seconds": args.ticks * args.fixed_delta,
            "wall_seconds": time.monotonic() - started,
            "vehicle_displacement_m": displacement,
            "vehicle_final_speed_mps": vector_length(final_velocity),
            "sensors": sensor_summary,
            "callback_errors": callback_errors,
        }
        print(json.dumps(result, indent=2, sort_keys=True))
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    finally:
        for sensor in sensors:
            try:
                sensor.stop()
            except RuntimeError:
                pass
        for sensor in reversed(sensors):
            try:
                sensor.destroy()
            except RuntimeError:
                pass
        if vehicle is not None:
            try:
                vehicle.destroy()
            except RuntimeError:
                pass
        world.apply_settings(original_settings)


if __name__ == "__main__":
    main()
