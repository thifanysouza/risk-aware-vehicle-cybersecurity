"""Noisy-OR aggregation with explicit availability and coverage."""

from experimental.risk.indicators import clamp01


def noisy_or(terms):
    """Weighted Noisy-OR over available terms.

    ``terms`` is a mapping name -> (weight, value or None). Missing values are
    omitted, never replaced by zero; the caller must record coverage.
    """
    available = {name: (float(weight), float(value)) for name, (weight, value) in terms.items() if value is not None}
    if not available:
        return None, None
    product = 1.0
    for weight, value in available.values():
        product *= 1.0 - clamp01(weight * clamp01(value))
    return clamp01(1.0 - product), max(available, key=lambda name: available[name][0] * available[name][1])


def coverage(available):
    available = {name: bool(value) for name, value in available.items()}
    count = sum(available.values())
    total = len(available)
    return {
        "available": available,
        "count": count,
        "total": total,
        "ratio": count / total if total else 0.0,
        "partial": 0 < count < total,
        "all": count == total,
    }


def cyber_index(rcan, rdeadline, weights):
    value, dominant = noisy_or({
        "can": (weights.can, rcan),
        "deadline": (weights.deadline, rdeadline),
    })
    return value, dominant


def physical_index(rcurv, rttc, weights):
    value, dominant = noisy_or({
        "curv": (weights.curv, rcurv),
        "ttc": (weights.ttc, rttc),
    })
    return value, dominant


def integrated_index(cyber, physical):
    """R = 1 - (1 - R_cyber) * (1 - R_physical), only over available families."""
    terms = [value for value in (cyber, physical) if value is not None]
    if not terms:
        return None
    product = 1.0
    for value in terms:
        product *= 1.0 - clamp01(value)
    return clamp01(1.0 - product)
