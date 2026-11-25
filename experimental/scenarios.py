import carla


def intended_control(config, simulation_time):
    elapsed = float(simulation_time)
    selected = None
    for segment in config.control_segments:
        if float(segment["start"]) <= elapsed < float(segment["end"]):
            selected = segment
            break
    selected = selected or {}
    return carla.VehicleControl(
        throttle=float(selected.get("throttle", 0.0)),
        steer=float(selected.get("steer", 0.0)),
        brake=float(selected.get("brake", 0.0)),
        hand_brake=bool(selected.get("hand_brake", False)),
        reverse=bool(selected.get("reverse", False)),
    )
