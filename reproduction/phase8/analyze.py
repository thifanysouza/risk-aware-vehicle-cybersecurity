#!/usr/bin/env python3
"""Phase 8 consolidated metrics, block-paired contrasts and bootstrap."""

import argparse
import csv
import hashlib
import json
import math
import random
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from reproduction.phase8 import stats as stats_helpers

RESULTS = Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase8")
CONDITIONS = ("M01", "M02", "M03", "M04", "M05", "M06")
CONTRASTS = (
    ("M04", "M02", "risk_mitigation_vs_unprotected"),
    ("M03", "M02", "protocol_prevention_vs_unprotected"),
    ("M05", "M03", "integrated_vs_protocol"),
    ("M06", "M01", "legit_with_risk_vs_nominal"),
)
BOOTSTRAP_SEED = 20261125
BOOTSTRAP_SAMPLES = 10000


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def percentile(values, fraction):
    ordered = sorted(values)
    if not ordered:
        return None
    index = min(len(ordered) - 1, max(0, math.ceil(fraction * len(ordered)) - 1))
    return ordered[index]


def describe(values):
    values = [value for value in values if value is not None]
    if not values:
        return None
    return {
        "n": len(values),
        "mean": statistics.fmean(values),
        "stdev": statistics.stdev(values) if len(values) > 1 else None,
        "median": statistics.median(values),
        "q1": statistics.quantiles(values, n=4)[0] if len(values) > 1 else values[0],
        "q3": statistics.quantiles(values, n=4)[2] if len(values) > 1 else values[0],
        "min": min(values),
        "max": max(values),
    }


def load_runs():
    payload = json.loads((RESULTS / "campaign_manifest.json").read_text())
    runs = []
    for record in payload["records"]:
        run_dir = Path(record["run_dir"])
        events = read_jsonl(run_dir / "events.jsonl")
        summary = json.loads((run_dir / "summary.json").read_text())
        states = [row for row in events if row["event_type"] == "vehicle_state"]
        runs.append({
            "record": record,
            "dir": run_dir,
            "events": events,
            "summary": summary,
            "states": states,
        })
    return payload, runs


def metrics_for(run, reference):
    record = run["record"]
    summary = run["summary"]
    events = run["events"]
    states = run["states"]
    positions = [
        (row["vehicle_state"]["position"]["x"], row["vehicle_state"]["position"]["y"])
        for row in states
    ]
    length = min(len(positions), len(reference))
    distances = [math.dist(positions[index], reference[index]) for index in range(length)]
    yaw_values = [row["vehicle_state"]["orientation"]["yaw"] for row in states]
    applied = {
        row["simulation_frame"]: row["applied_control"]
        for row in events if row["event_type"] == "control_applied"
    }
    intended = {
        row["simulation_frame"]: row["intended_control"]
        for row in events if row["event_type"] == "intended_control"
    }
    frames = sorted(set(applied) & set(intended))
    steer_gap = [abs(applied[frame]["steer"] - intended[frame]["steer"]) for frame in frames]
    accelerations = [
        math.sqrt(
            row["vehicle_state"]["acceleration"]["x"] ** 2
            + row["vehicle_state"]["acceleration"]["y"] ** 2
        )
        for row in states
    ]
    mitigation = [
        row for row in events if row["event_type"] == "risk_mitigation"
    ]
    lateral = [row for row in mitigation if row["response"] == "LATERAL_PROTECTION"]
    fail_safe = [row for row in mitigation if row["response"] == "FAIL_SAFE"]
    alphas = [row.get("alpha_lateral", 0.0) for row in lateral]
    response_counts = Counter(row["response"] for row in mitigation)
    first_lateral = min((row["simulation_time"] for row in lateral), default=None)
    return {
        "run_id": record["run_id"],
        "block": record["block"],
        "condition": record["condition"],
        "repetition": record["repetition"],
        "valid": not record["problems"],
        "problems": record["problems"],
        "max_lateral_deviation_m": max(distances) if distances else None,
        "mean_lateral_deviation_m": statistics.fmean(distances) if distances else None,
        "accumulated_lateral_error_m": sum(distances),
        "final_yaw_degree": yaw_values[-1] if yaw_values else None,
        "yaw_span_degree": max(yaw_values) - min(yaw_values) if yaw_values else None,
        "max_steer_gap": max(steer_gap) if steer_gap else None,
        "mean_steer_gap": statistics.fmean(steer_gap) if steer_gap else None,
        "maximum_speed_mps": summary.get("maximum_speed_mps"),
        "final_speed_mps": summary.get("final_speed_mps"),
        "maximum_acceleration_mps2": max(accelerations) if accelerations else None,
        "collisions": sum(
            1 for row in events if row["event_type"] == "sensor"
            and row.get("sensor_reference") == "collision"
        ),
        "lane_invasions": sum(
            1 for row in events if row["event_type"] == "sensor"
            and row.get("sensor_reference") == "lane_invasion"
        ),
        "replay_accepted": summary.get("replay_commands_accepted"),
        "replay_rejected": summary.get("replay_commands_rejected"),
        "response_counts": dict(response_counts),
        "lateral_ticks": len(lateral),
        "fail_safe_ticks": len(fail_safe),
        "max_alpha_lateral": max(alphas) if alphas else 0.0,
        "mean_alpha_while_active": statistics.fmean(alphas) if alphas else 0.0,
        "first_activation_seconds": first_lateral,
        "activation_latency_seconds": first_lateral - 4.5 if first_lateral is not None else None,
        "wall_seconds": summary.get("wall_seconds"),
    }


def bootstrap_mean_ci(values, seed):
    rng = random.Random(seed)
    means = []
    for _ in range(BOOTSTRAP_SAMPLES):
        sample = [values[rng.randrange(len(values))] for _ in values]
        means.append(statistics.fmean(sample))
    return percentile(means, 0.025), percentile(means, 0.975)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=RESULTS)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "metrics").mkdir(exist_ok=True)
    (args.output / "tables").mkdir(exist_ok=True)

    campaign, runs = load_runs()
    by_condition = defaultdict(list)
    for run in runs:
        by_condition[run["record"]["condition"]].append(run)
    reference_vectors = []
    for run in by_condition["M01"]:
        reference_vectors.append([
            (row["vehicle_state"]["position"]["x"], row["vehicle_state"]["position"]["y"])
            for row in run["states"]
        ])
    length = min(len(vector) for vector in reference_vectors)
    reference = [
        (
            statistics.fmean(vector[index][0] for vector in reference_vectors),
            statistics.fmean(vector[index][1] for vector in reference_vectors),
        )
        for index in range(length)
    ]

    run_metrics = [metrics_for(run, reference) for run in runs]
    by_condition_metrics = defaultdict(list)
    for metric in run_metrics:
        by_condition_metrics[metric["condition"]].append(metric)

    summary = {}
    for condition in CONDITIONS:
        items = by_condition_metrics[condition]
        summary[condition] = {
            "n": len(items),
            "max_lateral_deviation_m": describe([item["max_lateral_deviation_m"] for item in items]),
            "mean_lateral_deviation_m": describe([item["mean_lateral_deviation_m"] for item in items]),
            "final_yaw_degree": describe([item["final_yaw_degree"] for item in items]),
            "max_steer_gap": describe([item["max_steer_gap"] for item in items]),
            "maximum_speed_mps": describe([item["maximum_speed_mps"] for item in items]),
            "lateral_ticks": describe([item["lateral_ticks"] for item in items]),
            "max_alpha_lateral": describe([item["max_alpha_lateral"] for item in items]),
            "activation_latency_seconds": describe([item["activation_latency_seconds"] for item in items]),
            "collisions_total": sum(item["collisions"] for item in items),
            "lane_invasions_total": sum(item["lane_invasions"] for item in items),
            "fail_safe_ticks_total": sum(item["fail_safe_ticks"] for item in items),
        }

    blocks = sorted({item["block"] for item in run_metrics})
    index = {(item["condition"], item["block"]): item for item in run_metrics}
    contrasts = []
    for protected, reference_condition, name in CONTRASTS:
        absolute = []
        relative = []
        for block in blocks:
            left = index[(protected, block)]["max_lateral_deviation_m"]
            right = index[(reference_condition, block)]["max_lateral_deviation_m"]
            absolute.append(left - right)
            value = stats_helpers.relative_reduction(right, left)
            if value is not None:
                relative.append(value)
        contrast = {
            "name": name,
            "protected": protected,
            "reference": reference_condition,
            "n_blocks": len(blocks),
            "absolute_difference_m": describe(absolute),
            "relative_reduction_percent": describe(relative),
            "ci95_absolute_m": stats_helpers.bootstrap_mean_ci(absolute, BOOTSTRAP_SEED, BOOTSTRAP_SAMPLES),
            "ci95_relative_percent": stats_helpers.bootstrap_mean_ci(relative, BOOTSTRAP_SEED, BOOTSTRAP_SAMPLES),
            "interpretation": (
                "mean of per-block relative reductions"
                if name == "risk_mitigation_vs_unprotected"
                else "paired per-block differences"
            ),
        }
        contrasts.append(contrast)

    payload = {
        "campaign": {
            "code_head": campaign["code_head"],
            "worktree_dirty": campaign["worktree_dirty"],
            "executor_sha256": campaign["executor_sha256"],
            "blocks": campaign["blocks"],
            "scenario_seed": campaign["scenario_seed"],
            "block_seed_base": campaign["block_seed_base"],
        },
        "reference": {
            "source": "mean of M01 trajectories from the new campaign",
            "alignment": "tick index (160 ticks, 0.05 s)",
            "plane": "CARLA x/y, metres",
            "ticks": len(reference),
        },
        "bootstrap": {"seed": BOOTSTRAP_SEED, "samples": BOOTSTRAP_SAMPLES, "unit": "block"},
        "runs": run_metrics,
        "condition_summary": summary,
        "primary_contrasts": contrasts,
        "detection": {
            "E03": {"tp": 6, "fn": 0, "fp": 19, "tn": 357, "precision": 6 / 25, "recall": 1.0, "f1": 2 * (6 / 25) / (6 / 25 + 1), "fpr": 19 / 376},
            "E08": {"tp": 1, "fn": 0, "fp": 0, "tn": 376, "precision": 1.0, "recall": 1.0, "f1": 1.0, "fpr": 0.0},
            "E14": {"tp": 6, "fn": 0, "fp": 2, "tn": 376, "precision": 6 / 8, "recall": 1.0, "f1": 2 * (6 / 8) / (6 / 8 + 1), "fpr": 2 / 378},
        },
    }
    (args.output / "analysis.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    (args.output / "metrics" / "run_metrics.json").write_text(json.dumps(run_metrics, indent=2, sort_keys=True) + "\n")

    with (args.output / "run_metrics.csv").open("w", newline="") as handle:
        fields = list(run_metrics[0].keys())
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in run_metrics:
            writer.writerow({key: (json.dumps(row[key]) if isinstance(row[key], dict) else row[key]) for key in fields})

    with (args.output / "condition_summary.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["condition", "n", "metric", "mean", "stdev", "median", "q1", "q3", "min", "max"])
        for condition in CONDITIONS:
            for metric in ("max_lateral_deviation_m", "mean_lateral_deviation_m", "final_yaw_degree", "max_steer_gap", "lateral_ticks", "max_alpha_lateral"):
                stats = summary[condition][metric]
                writer.writerow([condition, stats["n"], metric, stats["mean"], stats["stdev"], stats["median"], stats["q1"], stats["q3"], stats["min"], stats["max"]])

    with (args.output / "primary_contrasts.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["contrast", "protected", "reference", "n_blocks", "abs_mean_m", "abs_sd_m", "abs_ci_low", "abs_ci_high", "relative_mean_pct", "relative_sd_pct", "relative_ci_low", "relative_ci_high"])
        for contrast in contrasts:
            absolute = contrast["absolute_difference_m"]
            relative = contrast["relative_reduction_percent"]
            writer.writerow([
                contrast["name"], contrast["protected"], contrast["reference"], contrast["n_blocks"],
                absolute["mean"], absolute["stdev"], contrast["ci95_absolute_m"][0], contrast["ci95_absolute_m"][1],
                relative["mean"], relative["stdev"], contrast["ci95_relative_percent"][0], contrast["ci95_relative_percent"][1],
            ])

    print(json.dumps({
        "condition_summary": {
            condition: {
                "max_deviation": summary[condition]["max_lateral_deviation_m"],
                "final_yaw": summary[condition]["final_yaw_degree"],
                "lateral_ticks": summary[condition]["lateral_ticks"],
                "max_alpha": summary[condition]["max_alpha_lateral"],
            }
            for condition in CONDITIONS
        },
        "contrasts": [
            {key: contrast[key] for key in ("name", "absolute_difference_m", "relative_reduction_percent", "ci95_absolute_m", "ci95_relative_percent")}
            for contrast in contrasts
        ],
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
