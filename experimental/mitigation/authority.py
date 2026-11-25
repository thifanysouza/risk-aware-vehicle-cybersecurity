"""Graded authority and command blending."""

from dataclasses import dataclass


@dataclass(frozen=True)
class AuthorityLimits:
    max_lateral: float = 0.8
    max_longitudinal: float = 0.6
    up_rate_per_second: float = 4.0
    down_rate_per_second: float = 0.5

    def validate(self):
        for name in ("max_lateral", "max_longitudinal"):
            value = float(getattr(self, name))
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must be in [0,1]")
        if self.up_rate_per_second <= 0 or self.down_rate_per_second <= 0:
            raise ValueError("authority rates must be positive")
        return self


class AuthorityController:
    def __init__(self, limits):
        self.limits = limits.validate()
        self.alpha_lateral = 0.0
        self.alpha_longitudinal = 0.0

    def update(self, target_lateral, target_longitudinal, dt):
        dt = float(dt)
        if dt <= 0:
            raise ValueError("dt must be positive")
        self.alpha_lateral = self._ramp(
            self.alpha_lateral, target_lateral, self.limits.max_lateral, dt
        )
        self.alpha_longitudinal = self._ramp(
            self.alpha_longitudinal, target_longitudinal, self.limits.max_longitudinal, dt
        )
        return self.alpha_lateral, self.alpha_longitudinal

    def _ramp(self, current, target, maximum, dt):
        target = min(max(float(target), 0.0), 1.0) * maximum
        if target > current:
            step = self.limits.up_rate_per_second * dt
        else:
            step = self.limits.down_rate_per_second * dt
        value = current + max(-step, min(step, target - current))
        return min(max(value, 0.0), maximum)

    def reset(self):
        self.alpha_lateral = 0.0
        self.alpha_longitudinal = 0.0


def blend_control(nominal, shield, alpha_lateral, alpha_longitudinal):
    """u_final = (1-alpha) u_nominal + alpha u_shield, per channel."""
    if shield is None:
        return dict(nominal)
    return {
        "steer": (1 - alpha_lateral) * float(nominal["steer"]) + alpha_lateral * float(shield["steer"]),
        "throttle": (1 - alpha_longitudinal) * float(nominal["throttle"]) + alpha_longitudinal * float(shield["throttle"]),
        "brake": (1 - alpha_longitudinal) * float(nominal["brake"]) + alpha_longitudinal * float(shield["brake"]),
        "hand_brake": bool(nominal.get("hand_brake", False)),
        "reverse": bool(nominal.get("reverse", False)),
        "manual_gear_shift": bool(nominal.get("manual_gear_shift", False)),
        "gear": int(nominal.get("gear", 0)),
    }
