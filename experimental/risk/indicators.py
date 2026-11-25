"""Risk indicators for the Phase 6 RAIL-inspired assessment.

Reproduced from RAIL (iri_calculator.py):
  - curvature cue sigmoid shape (Eq. 2);
  - TTC exponential decay (Eq. 3).

Project adaptations:
  - rCAN and rDEADLINE are new indicators;
  - the curvature reference is the experimental intended steering, an explicit
    privileged-reference hypothesis;
  - TTC uses CARLA radar detections filtered by lateral offset.
"""

import math
from collections import deque


def clamp01(value):
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("indicator input must be finite")
    return min(1.0, max(0.0, value))


def sigmoid(value):
    value = float(value)
    if value >= 0:
        return 1.0 / (1.0 + math.exp(-value))
    exp_value = math.exp(value)
    return exp_value / (1.0 + exp_value)


# ---------------------------------------------------------------------------
# rCURV — RAIL Eq. (2), adapted reference
# ---------------------------------------------------------------------------

def curvature_risk(kappa_reference, kappa_observed, kappa_max):
    """r_CURV = sigma(6 * (|k_ref - k_obs| / kappa_max - 0.5))."""
    kappa_max = float(kappa_max)
    if not kappa_max > 0:
        raise ValueError("kappa_max must be positive")
    mismatch = abs(float(kappa_reference) - float(kappa_observed))
    return clamp01(sigmoid(6.0 * (mismatch / kappa_max - 0.5)))


def observed_curvature(gyro_z_rad_s, speed_mps):
    """kappa = yaw_rate / speed, with an explicit low-speed guard."""
    speed = float(speed_mps)
    if speed <= 0:
        raise ValueError("speed must be positive")
    return float(gyro_z_rad_s) / speed


# ---------------------------------------------------------------------------
# rTTC — RAIL Eq. (3)
# ---------------------------------------------------------------------------

def in_path_ttc(detections, config):
    """Return (ttc_seconds or None, evidence) for the most threatening detection.

    ``None`` TTC means no in-path closing detection was present in a valid
    radar observation; it is not the same as a missing observation.
    """
    best = None
    considered = 0
    for item in detections:
        depth = float(item.get("depth", 0.0))
        azimuth = float(item.get("azimuth", 0.0))
        velocity = float(item.get("velocity", 0.0))
        if depth < config.ttc_min_depth_m:
            continue
        if abs(azimuth) > config.ttc_azimuth_limit:
            continue
        if config.ttc_altitude_limit is not None and abs(float(item.get("altitude", 0.0))) > config.ttc_altitude_limit:
            continue
        lateral = abs(depth * math.tan(azimuth))
        if lateral > config.ttc_lateral_limit_m:
            continue
        closing = max(0.0, -velocity)
        if closing < config.ttc_min_closing_mps:
            continue
        ttc = depth / closing
        considered += 1
        if best is None or ttc < best[0]:
            best = (ttc, depth, closing, azimuth, lateral)
    if best is None:
        return None, {"in_path_detections": considered, "reason": "no_in_path_closing_detection"}
    return best[0], {
        "in_path_detections": considered,
        "ttc_seconds": best[0],
        "depth_m": best[1],
        "closing_mps": best[2],
        "azimuth_rad": best[3],
        "lateral_m": best[4],
    }


def ttc_risk(ttc_seconds, tau):
    """r_TTC = exp(-TTC / tau); RAIL Eq. (3) written in TTC form."""
    tau = float(tau)
    if not tau > 0:
        raise ValueError("tau must be positive")
    if ttc_seconds is None:
        raise ValueError("missing TTC must not be encoded as zero")
    return clamp01(math.exp(-max(0.0, float(ttc_seconds)) / tau))


# ---------------------------------------------------------------------------
# rDEADLINE — project indicator
# ---------------------------------------------------------------------------

def deadline_risk(age_seconds, period_seconds, factor):
    """Linear ramp from one nominal period to the deadline (factor × period)."""
    age = float(age_seconds)
    period = float(period_seconds)
    factor = float(factor)
    if period <= 0 or factor <= 1.0:
        raise ValueError("invalid deadline parameters")
    if age <= period:
        return 0.0
    return clamp01((age - period) / (period * (factor - 1.0)))


# ---------------------------------------------------------------------------
# rCAN — project indicator
# ---------------------------------------------------------------------------

AUTH_REASONS = frozenset({
    "invalid_authentication", "session_mismatch", "stale_counter",
    "authentication_timeout", "incomplete_authentication",
    "ambiguous_pending_data", "credential_mismatch", "out_of_order_time",
    "unrecognized_authentication_id",
})

POLICY_REASONS = frozenset({
    "operation_not_permitted", "state_not_allowed", "unknown_grant",
    "grant_already_used", "grant_credential_mismatch",
    "grant_operation_mismatch", "authorization_expired",
})

FORMAT_REASONS = frozenset({
    "invalid_length", "unknown_credential", "unknown_operation",
    "invalid_phase", "missing_grant_id", "unexpected_grant_id",
    "invalid_request_id", "invalid_grant_id", "invalid_client_id",
    "invalid_action", "unknown_can_id", "invalid_payload_length",
    "decode_error", "invalid_request",
})

BENIGN_REASONS = frozenset({
    "no_capacity", "quota_exceeded", "duplicate_request", "no_active_session",
    "awaiting_authentication", "admitted", "granted", "accepted", "closed",
    "status_read", "authorized_execute", "authorization_granted",
})


def classify_reason(reason):
    if reason is None:
        return None
    if reason in AUTH_REASONS:
        return "authentication"
    if reason in POLICY_REASONS:
        return "policy"
    if reason in FORMAT_REASONS:
        return "structural"
    if reason in BENIGN_REASONS:
        return None
    return None


class CANEvidenceWindow:
    """Causal sliding window with per-event de-duplication."""

    def __init__(self, window_seconds, scale):
        self.window_seconds = float(window_seconds)
        self.scale = float(scale)
        if self.window_seconds <= 0 or self.scale <= 0:
            raise ValueError("invalid CAN window parameters")
        self._events = deque()
        self._keys = set()

    def add(self, monotonic_time, key, family):
        if key in self._keys:
            return False
        self._events.append((float(monotonic_time), key, family))
        self._keys.add(key)
        return True

    def prune(self, now):
        limit = float(now) - self.window_seconds
        while self._events and self._events[0][0] < limit:
            _, key, _ = self._events.popleft()
            self._keys.discard(key)

    def weight(self, now, families, weights):
        self.prune(now)
        return sum(
            weights.get(family, 0.0)
            for _, _, family in self._events
            if family in families
        )

    def value_from_weight(self, weight):
        return clamp01(1.0 - math.exp(-float(weight) / self.scale))

    def count(self, now, families=None):
        self.prune(now)
        if families is None:
            return len(self._events)
        return sum(1 for _, _, family in self._events if family in families)

    def reset(self):
        self._events.clear()
        self._keys.clear()
