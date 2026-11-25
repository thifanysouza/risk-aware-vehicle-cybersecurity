"""Independent validation and rate limiting of resulting commands."""

import math

STEER_LIMIT = 0.15
THROTTLE_LIMIT = 0.30
BRAKE_LIMIT = 0.30


def _finite(value):
    return isinstance(value, (int, float)) and math.isfinite(float(value))


def normalize(command):
    return {
        "steer": float(command.get("steer", 0.0)),
        "throttle": float(command.get("throttle", 0.0)),
        "brake": float(command.get("brake", 0.0)),
        "hand_brake": bool(command.get("hand_brake", False)),
        "reverse": bool(command.get("reverse", False)),
        "manual_gear_shift": bool(command.get("manual_gear_shift", False)),
        "gear": int(command.get("gear", 0)),
    }


def enforce_pedal_exclusivity(command):
    command = dict(command)
    if command["brake"] > 0 and command["throttle"] > 0:
        command["throttle"] = 0.0
    return command


def rate_limit(previous, target, steer_limit=STEER_LIMIT, throttle_limit=THROTTLE_LIMIT, brake_limit=BRAKE_LIMIT):
    """Rate-limit pedals with a safety override: pressing one pedal releases the other."""
    target = enforce_pedal_exclusivity(dict(target))
    result = dict(target)
    delta = result["steer"] - previous["steer"]
    result["steer"] = previous["steer"] + max(-steer_limit, min(steer_limit, delta))
    if target["brake"] > 0:
        delta = target["brake"] - previous["brake"]
        result["brake"] = previous["brake"] + max(-brake_limit, min(brake_limit, delta))
        result["throttle"] = 0.0
    elif target["throttle"] > 0:
        delta = target["throttle"] - previous["throttle"]
        result["throttle"] = previous["throttle"] + max(-throttle_limit, min(throttle_limit, delta))
        result["brake"] = 0.0
    else:
        for key, limit in (("throttle", throttle_limit), ("brake", brake_limit)):
            delta = -previous[key]
            result[key] = previous[key] + max(-limit, min(limit, delta))
    return enforce_pedal_exclusivity(result)


def validate(command, previous=None):
    if not all(_finite(command.get(key, 0.0)) for key in ("steer", "throttle", "brake")):
        return False, "non_finite"
    if not -1.0 <= command["steer"] <= 1.0:
        return False, "steer_range"
    if not 0.0 <= command["throttle"] <= 1.0:
        return False, "throttle_range"
    if not 0.0 <= command["brake"] <= 1.0:
        return False, "brake_range"
    if command["throttle"] > 0 and command["brake"] > 0:
        return False, "pedal_conflict"
    if previous is not None:
        if abs(command["steer"] - previous["steer"]) > STEER_LIMIT + 1e-9:
            return False, "steer_rate"
        # Pressing a pedal releases the other one immediately (safety override).
        if command["brake"] <= 0 and abs(command["throttle"] - previous["throttle"]) > THROTTLE_LIMIT + 1e-9:
            return False, "throttle_rate"
        if command["throttle"] <= 0 and abs(command["brake"] - previous["brake"]) > BRAKE_LIMIT + 1e-9:
            return False, "brake_rate"
    return True, "ok"


def fail_safe_command(previous=None, brake=0.3):
    """Bounded experimental fail-safe; not a certified vehicle policy."""
    steer = 0.0 if previous is None else max(-STEER_LIMIT, min(STEER_LIMIT, -previous["steer"]))
    command = {
        "steer": float(previous["steer"] + steer) if previous is not None else 0.0,
        "throttle": 0.0,
        "brake": float(brake),
        "hand_brake": bool(previous.get("hand_brake", False)) if previous else False,
        "reverse": bool(previous.get("reverse", False)) if previous else False,
        "manual_gear_shift": bool(previous.get("manual_gear_shift", False)) if previous else False,
        "gear": int(previous.get("gear", 0)) if previous else 0,
    }
    return enforce_pedal_exclusivity(command)
