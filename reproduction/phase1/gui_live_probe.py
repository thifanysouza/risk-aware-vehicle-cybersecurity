#!/usr/bin/env python3
"""Observe the running original GUI client while injecting legitimate CAN input."""

import argparse
import json
import sys
import time
from pathlib import Path

import carla

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from can_network.network import CAN_Network


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    client = carla.Client("127.0.0.1", 2000)
    client.set_timeout(10.0)
    world = client.get_world()
    heroes = [
        actor for actor in world.get_actors().filter("vehicle.*")
        if actor.attributes.get("role_name") == "hero"
    ]
    if len(heroes) != 1:
        raise RuntimeError(f"expected one GUI hero vehicle, found {len(heroes)}")
    vehicle = heroes[0]
    initial = vehicle.get_location()
    network = CAN_Network()
    controls = carla.VehicleControl(throttle=0.35, steer=0.0)
    try:
        for _ in range(20):
            network.send_msg(controls)
            time.sleep(0.1)
        network.send_current_lights_msg(carla.VehicleLightState.HighBeam)
        time.sleep(0.25)
        final = vehicle.get_location()
        applied = vehicle.get_control()
        attached_sensors = [
            actor.type_id for actor in world.get_actors().filter("sensor.*")
            if actor.parent and actor.parent.id == vehicle.id
        ]
        result = {
            "hero_actor_id": vehicle.id,
            "distance_m": final.distance(initial),
            "applied_control": {
                "throttle": applied.throttle,
                "steer": applied.steer,
                "brake": applied.brake,
            },
            "high_beam_applied": bool(
                vehicle.get_light_state() & carla.VehicleLightState.HighBeam
            ),
            "attached_sensors": sorted(attached_sensors),
            "map": world.get_map().name,
            "synchronous": world.get_settings().synchronous_mode,
            "fixed_delta_seconds": world.get_settings().fixed_delta_seconds,
        }
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        print(json.dumps(result, indent=2, sort_keys=True))
    finally:
        network.bus.shutdown()


if __name__ == "__main__":
    main()
