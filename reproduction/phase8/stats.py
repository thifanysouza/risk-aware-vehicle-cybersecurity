"""Pure statistical helpers for Phase 8 (testable, reproducible)."""

import math
import random
import statistics


def relative_reduction(reference, protected):
    reference = float(reference)
    protected = float(protected)
    if reference == 0:
        return None
    return 100.0 * (reference - protected) / reference


def paired_contrast(reference_values, protected_values):
    if len(reference_values) != len(protected_values):
        raise ValueError("paired series must have equal length")
    absolute = [
        float(protected) - float(reference)
        for reference, protected in zip(reference_values, protected_values)
    ]
    relative = [
        value for value in (
            relative_reduction(reference, protected)
            for reference, protected in zip(reference_values, protected_values)
        ) if value is not None
    ]
    return absolute, relative


def bootstrap_mean_ci(values, seed, samples=10000):
    values = [float(value) for value in values]
    if not values:
        raise ValueError("bootstrap requires values")
    rng = random.Random(seed)
    means = []
    for _ in range(samples):
        sample = [values[rng.randrange(len(values))] for _ in values]
        means.append(statistics.fmean(sample))
    means.sort()
    low = means[max(0, math.ceil(0.025 * len(means)) - 1)]
    high = means[min(len(means) - 1, math.ceil(0.975 * len(means)) - 1)]
    return low, high


def summarize(values):
    values = [float(value) for value in values if value is not None]
    if not values:
        return None
    ordered = sorted(values)
    return {
        "n": len(values),
        "mean": statistics.fmean(values),
        "stdev": statistics.stdev(values) if len(values) > 1 else None,
        "median": statistics.median(values),
        "min": ordered[0],
        "max": ordered[-1],
    }
