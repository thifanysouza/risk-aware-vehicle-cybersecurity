import math


def vector3(value, unit):
    return {"x": float(value.x), "y": float(value.y), "z": float(value.z), "unit": unit}


def control(value):
    return {
        "throttle": float(value.throttle),
        "steer": float(value.steer),
        "brake": float(value.brake),
        "hand_brake": bool(value.hand_brake),
        "reverse": bool(value.reverse),
        "manual_gear_shift": bool(value.manual_gear_shift),
        "gear": int(value.gear),
    }


def vehicle_state(actor):
    transform = actor.get_transform()
    velocity = actor.get_velocity()
    return {
        "source": "carla_privileged_ground_truth",
        "coordinate_system": "CARLA Unreal world: x/y horizontal, z up; left-handed",
        "position": vector3(transform.location, "m"),
        "orientation": {
            "roll": float(transform.rotation.roll),
            "pitch": float(transform.rotation.pitch),
            "yaw": float(transform.rotation.yaw),
            "unit": "degree",
        },
        "velocity": vector3(velocity, "m/s"),
        "speed": math.sqrt(velocity.x ** 2 + velocity.y ** 2 + velocity.z ** 2),
        "acceleration": vector3(actor.get_acceleration(), "m/s^2"),
        "angular_velocity": vector3(actor.get_angular_velocity(), "degree/s"),
        "applied_control": control(actor.get_control()),
    }


def gnss(data):
    return {"frame": int(data.frame), "timestamp": float(data.timestamp), "latitude": float(data.latitude), "longitude": float(data.longitude), "altitude": float(data.altitude), "units": {"latitude": "degree", "longitude": "degree", "altitude": "m"}}


def imu(data):
    return {"frame": int(data.frame), "timestamp": float(data.timestamp), "accelerometer": vector3(data.accelerometer, "m/s^2"), "gyroscope": vector3(data.gyroscope, "rad/s"), "compass": float(data.compass), "compass_unit": "rad"}


def radar(data):
    detections = [{"azimuth": float(item.azimuth), "altitude": float(item.altitude), "depth": float(item.depth), "velocity": float(item.velocity)} for item in data]
    return {"frame": int(data.frame), "timestamp": float(data.timestamp), "detections": detections, "units": {"azimuth": "rad", "altitude": "rad", "depth": "m", "velocity": "m/s"}}


def rgb(data, path=None):
    return {"frame": int(data.frame), "timestamp": float(data.timestamp), "width": int(data.width), "height": int(data.height), "path": str(path) if path else None}
