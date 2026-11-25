#!/usr/bin/env python3
"""Validate Phase 2 run integrity and summarize three-run reproducibility."""

import argparse
import hashlib
import json
import statistics
from collections import Counter
from pathlib import Path


def verify_checksums(run_dir):
    errors = []
    for line in (run_dir / "SHA256SUMS").read_text().splitlines():
        digest, relative = line.split("  ", 1)
        actual = hashlib.sha256((run_dir / relative).read_bytes()).hexdigest()
        if actual != digest:
            errors.append(relative)
    return errors


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def inspect(run_dir):
    manifest = json.loads((run_dir / "manifest.json").read_text())
    summary = json.loads((run_dir / "summary.json").read_text())
    events = read_jsonl(run_dir / "events.jsonl")
    truth = read_jsonl(run_dir / "ground_truth.jsonl")
    event_ids = [row["event_id"] for row in events + truth]
    by_type = Counter(row["event_type"] for row in events)
    can_rx = [row for row in events if row["event_type"] == "can_rx"]
    states = [row for row in events if row["event_type"] == "vehicle_state"]
    sensor_counts = {}
    for path in (run_dir / "sensors").glob("*.jsonl"):
        sensor_counts[path.stem] = len(read_jsonl(path))
    problems = []
    if len(event_ids) != len(set(event_ids)):
        problems.append("duplicate_event_id")
    if verify_checksums(run_dir):
        problems.append("checksum_mismatch")
    if any(row.get("provenance_status") != "matched" for row in can_rx):
        problems.append("unmatched_provenance")
    expected_ticks = summary["frames"]
    for event_type in ("intended_control", "received_control", "control_applied", "vehicle_state"):
        if by_type[event_type] != expected_ticks:
            problems.append(f"{event_type}_count")
    if summary["can_tx_count"] != summary["can_rx_count"] or len(can_rx) != summary["can_rx_count"]:
        problems.append("can_count")
    return {
        "run_id": manifest["run_id"],
        "scenario_id": manifest["scenario_id"],
        "problems": problems,
        "frames": summary["frames"],
        "simulated_seconds": summary["simulated_seconds"],
        "wall_seconds": summary["wall_seconds"],
        "sim_to_wall_ratio": summary["sim_to_wall_ratio"],
        "can_count": summary["can_rx_count"],
        "sensor_counts": sensor_counts,
        "distance_total_m": summary["distance_total_m"],
        "displacement_m": summary["displacement_m"],
        "maximum_speed_mps": summary["maximum_speed_mps"],
        "ids_alerts": summary["ids_alerts"],
        "initial_yaw_degree": states[0]["vehicle_state"]["orientation"]["yaw"],
        "final_yaw_degree": states[-1]["vehicle_state"]["orientation"]["yaw"],
    }


def spread(values):
    mean = statistics.fmean(values)
    return {
        "mean": mean,
        "minimum": min(values),
        "maximum": max(values),
        "relative_range": (max(values) - min(values)) / abs(mean) if mean else 0.0,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=Path, nargs="+", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    runs = [inspect(path) for path in args.runs]
    scenario_ids = {run["scenario_id"] for run in runs}
    if len(runs) != 3 or len(scenario_ids) != 1:
        raise ValueError("exactly three runs of one scenario are required")
    result = {
        "scenario_id": runs[0]["scenario_id"],
        "runs": runs,
        "all_integrity_checks_pass": all(not run["problems"] for run in runs),
        "frames_identical": len({run["frames"] for run in runs}) == 1,
        "can_counts_identical": len({run["can_count"] for run in runs}) == 1,
        "sensor_count_range": {
            sensor: [min(values), max(values)]
            for sensor in sorted(set().union(*(run["sensor_counts"] for run in runs)))
            for values in [[run["sensor_counts"].get(sensor, 0) for run in runs]]
        },
        "sim_to_wall_ratio": spread([run["sim_to_wall_ratio"] for run in runs]),
        "distance_total_m": spread([run["distance_total_m"] for run in runs]),
        "displacement_m": spread([run["displacement_m"] for run in runs]),
        "maximum_speed_mps": spread([run["maximum_speed_mps"] for run in runs]),
        "final_yaw_degree": spread([run["final_yaw_degree"] for run in runs]),
        "acceptance": {
            "time_ratio_0_95_to_1_05": all(0.95 <= run["sim_to_wall_ratio"] <= 1.05 for run in runs),
            "sensor_count_difference_at_most_one": all(
                high - low <= 1 for low, high in (
                    (min(values), max(values))
                    for sensor in set().union(*(run["sensor_counts"] for run in runs))
                    for values in [[run["sensor_counts"].get(sensor, 0) for run in runs]]
                )
            ),
            "distance_relative_range_at_most_0_05": spread([run["distance_total_m"] for run in runs])["relative_range"] <= 0.05,
            "speed_relative_range_at_most_0_02": spread([run["maximum_speed_mps"] for run in runs])["relative_range"] <= 0.02,
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
