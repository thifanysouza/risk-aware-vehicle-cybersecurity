"""Explicit response-selection policy (deterministic, interpretable)."""

from dataclasses import dataclass

NOMINAL = "NOMINAL"
CYBER_ALERT = "CYBER_ALERT"
AVAILABILITY_RESPONSE = "AVAILABILITY_RESPONSE"
LATERAL_PROTECTION = "LATERAL_PROTECTION"
LONGITUDINAL_PROTECTION = "LONGITUDINAL_PROTECTION"
FAIL_SAFE = "FAIL_SAFE"

PHYSICAL = {LATERAL_PROTECTION, LONGITUDINAL_PROTECTION, FAIL_SAFE}


@dataclass(frozen=True)
class ResponseThresholds:
    cyber_alert: float = 0.3
    curvature: float = 0.5
    ttc: float = 0.6
    availability: float = 0.5
    persistence_seconds: float = 0.3
    release_seconds: float = 1.0

    def validate(self):
        for name in ("cyber_alert", "curvature", "ttc", "availability"):
            value = float(getattr(self, name))
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must be in [0,1]")
        if self.persistence_seconds <= 0 or self.release_seconds <= 0:
            raise ValueError("persistence and release must be positive")
        return self


def choose_response(
    *,
    fail_safe=False,
    lateral_ready=False,
    longitudinal_ready=False,
    availability_ready=False,
    cyber_ready=False,
):
    """Priority: fail-safe > lateral > longitudinal > availability > alert."""
    if fail_safe:
        return FAIL_SAFE, "invalid_or_missing_nominal", None
    if lateral_ready:
        return LATERAL_PROTECTION, "persistent_curvature_mismatch", "rcurv"
    if longitudinal_ready:
        return LONGITUDINAL_PROTECTION, "persistent_low_ttc", "rttc"
    if availability_ready:
        return AVAILABILITY_RESPONSE, "authentication_or_policy_evidence", "rcan"
    if cyber_ready:
        return CYBER_ALERT, "can_evidence", "rcan"
    return NOMINAL, "no_evidence", None
