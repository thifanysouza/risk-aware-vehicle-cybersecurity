#!/usr/bin/env python3
"""Consolidate Phase 7 mitigation results."""

import argparse
import glob
import json
import math
import statistics
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experimental.mitigation.response_manager import ResponseManager

CONDITIONS = ("M01", "M02", "M03", "M04", "M05", "M06")


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line]


def load_run(run_dir):
    summary = json.loads((run_dir / "summary.json").read_text())
    events = read_jsonl(run_dir / "events.jsonl")
    states = [row for row in events if row["event_type"] == "vehicle_state"]
    return summary, events, states


def reference_path(runs):
    vectors = []
    for summary, events, states in runs:
        vectors.append([
            (row["vehicle_state"]["position"]["x"], row["vehicle_state"]["position"]["y"])
            for row in states
        ])
    length = min(len(vector) for vector in vectors)
    return [
        (
            statistics.fmean(vector[index][0] for vector in vectors),
            statistics.fmean(vector[index][1] for vector in vectors),
        )
        for index in range(length)
    ]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, default=Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase7"))
    args = parser.parse_args()

    runs = {}
    for condition in CONDITIONS:
        runs[condition] = []
        for path in sorted(glob.glob(str(args.results / f"S03-{condition}-r0[1-3]-*"))):
            runs[condition].append(load_run(Path(path)))
    reference = reference_path(runs["M01"])

    records = []
    for condition in CONDITIONS:
        for summary, events, states in runs[condition]:
            positions = [
                (row["vehicle_state"]["position"]["x"], row["vehicle_state"]["position"]["y"])
                for row in states
            ]
            length = min(len(positions), len(reference))
            deviation = [
                math.dist(positions[index], reference[index]) for index in range(length)
            ]
            applied = {
                row["simulation_frame"]: row["applied_control"]
                for row in events if row["event_type"] == "control_applied"
            }
            intended = {
                row["simulation_frame"]: row["intended_control"]
                for row in events if row["event_type"] == "intended_control"
            }
            frames = sorted(set(applied) & set(intended))
            steer_gap = [
                abs(applied[frame]["steer"] - intended[frame]["steer"]) for frame in frames
            ]
            mitigation = summary.get("mitigation") or {}
            records.append({
                "run_id": summary["run_id"],
                "condition": condition,
                "repetition": summary.get("repetition"),
                "final_yaw_degree": summary["final_yaw_degree"],
                "displacement_m": summary["displacement_m"],
                "max_deviation_from_m01_m": max(deviation) if deviation else None,
                "mean_deviation_from_m01_m": statistics.fmean(deviation) if deviation else None,
                "max_steer_gap": max(steer_gap) if steer_gap else None,
                "replay_events": summary["replay_events"],
                "replay_accepted": summary["replay_commands_accepted"],
                "replay_rejected": summary["replay_commands_rejected"],
                "mitigation": mitigation,
                "safety_timeout_events": summary.get("safety_timeout_events"),
                "collision_events": sum(
                    1 for row in events if row["event_type"] == "sensor"
                    and row.get("sensor_reference") == "collision"
                ),
                "distance_total_m": summary.get("distance_total_m"),
                "maximum_speed_mps": summary.get("maximum_speed_mps"),
                "wall_seconds": summary.get("wall_seconds"),
            })

    by_condition = defaultdict(list)
    for record in records:
        by_condition[record["condition"]].append(record)
    aggregate = {}
    for condition, items in sorted(by_condition.items()):
        def stats(key):
            values = [item[key] for item in items if item[key] is not None]
            if not values:
                return None
            return {
                "mean": statistics.fmean(values),
                "stdev": statistics.stdev(values) if len(values) > 1 else None,
                "min": min(values),
                "max": max(values),
                "n": len(values),
            }
        aggregate[condition] = {
            "n": len(items),
            "final_yaw_degree": stats("final_yaw_degree"),
            "max_deviation_from_m01_m": stats("max_deviation_from_m01_m"),
            "max_steer_gap": stats("max_steer_gap"),
            "physical_activation_ticks": [
                (item["mitigation"] or {}).get("physical_activation_ticks", 0) for item in items
            ],
            "response_counts": {
                name: statistics.fmean(
                    ((item["mitigation"] or {}).get("response_counts") or {}).get(name, 0)
                    for item in items
                )
                for name in ("NOMINAL", "CYBER_ALERT", "AVAILABILITY_RESPONSE", "LATERAL_PROTECTION", "LONGITUDINAL_PROTECTION", "FAIL_SAFE")
            } if any(item["mitigation"] for item in items) else None,
        }

    m01_mean = aggregate["M01"]["max_deviation_from_m01_m"]["mean"]
    m02_mean = aggregate["M02"]["max_deviation_from_m01_m"]["mean"]
    m04_mean = aggregate["M04"]["max_deviation_from_m01_m"]["mean"]
    comparison = {
        "m01_baseline_deviation_m": m01_mean,
        "m02_unprotected_deviation_m": m02_mean,
        "m04_risk_response_deviation_m": m04_mean,
        "m04_reduction_vs_m02_percent": (
            (m02_mean - m04_mean) / m02_mean * 100.0 if m02_mean else None
        ),
        "m03_auth_deviation_m": aggregate["M03"]["max_deviation_from_m01_m"]["mean"],
        "m05_auth_plus_risk_deviation_m": aggregate["M05"]["max_deviation_from_m01_m"]["mean"],
    }

    # Manager-only computational cost benchmark (51 Phase 6 series).
    manager = ResponseManager(longitudinal_enabled=False)
    timings = []
    risk_dir = Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase6/risk")
    files = sorted(risk_dir.glob("*.jsonl"))
    for path in files:
        manager.reset()
        for line in path.read_text().splitlines():
            snapshot = json.loads(line)
            started = time.perf_counter_ns()
            manager.update(snapshot, {"steer": 0.0, "throttle": 0.0, "brake": 0.0},
                           {"steer": 0.0, "throttle": 0.0, "brake": 0.0}, dt=0.05)
            timings.append((time.perf_counter_ns() - started) / 1e9)
    timings.sort()

    s06 = []
    for path in sorted(glob.glob(str(args.results / "S06-r0[1-3]-*"))):
        summary = json.loads((Path(path) / "summary.json").read_text())
        s06.append(summary)

    payload = {
        "runs": records,
        "aggregate": aggregate,
        "comparison": comparison,
        "offline_shadow": json.loads((args.results / "offline_shadow.json").read_text())["summary"],
        "rcan_analysis": json.loads((args.results / "rcan_analysis.json").read_text())["summary"],
        "s06": {
            "runs": [
                {key: item[key] for key in (
                    "run_id", "minimum_ttc_seconds", "minimum_gap_m",
                    "maximum_closing_mps", "collision_events", "shield_suggestion_ticks",
                )} for item in s06
            ],
            "minimum_ttc_seconds_mean": statistics.fmean(item["minimum_ttc_seconds"] for item in s06),
            "minimum_gap_m_mean": statistics.fmean(item["minimum_gap_m"] for item in s06),
            "collisions_total": sum(item["collision_events"] for item in s06),
            "shield_suggestions_total": sum(item["shield_suggestion_ticks"] for item in s06),
        },
        "manager_cost": {
            "updates": len(timings),
            "mean_seconds": statistics.fmean(timings),
            "p95_seconds": timings[min(len(timings) - 1, int(0.95 * (len(timings) - 1)))],
        },
    }
    (args.results / "analysis.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "aggregate": {
            condition: {
                "yaw": entry["final_yaw_degree"],
                "deviation": entry["max_deviation_from_m01_m"],
                "responses": entry["response_counts"],
            }
            for condition, entry in aggregate.items()
        },
        "comparison": comparison,
        "manager_cost": payload["manager_cost"],
        "s06": payload["s06"],
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
