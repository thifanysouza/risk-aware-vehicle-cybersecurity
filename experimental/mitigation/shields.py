"""Protection commands proposed by the mitigation layer."""

from experimental.mitigation.safety_constraints import normalize


def lateral_shield(nominal, reference_steer):
    """Keep throttle/brake nominal and replace steering by the trusted reference."""
    command = normalize(nominal)
    command["steer"] = max(-1.0, min(1.0, float(reference_steer)))
    return command


def longitudinal_shield(nominal, ttc_seconds, closing_mps):
    """Conservative braking proposal; only used when the mechanism is enabled."""
    command = normalize(nominal)
    if ttc_seconds is None or closing_mps is None or closing_mps < 0.5:
        return command
    ttc = float(ttc_seconds)
    if ttc < 1.0:
        brake = 0.60
    elif ttc < 1.5:
        brake = 0.40
    elif ttc < 2.0:
        brake = 0.20
    else:
        return command
    command["brake"] = max(command["brake"], brake)
    command["throttle"] = 0.0
    return command
