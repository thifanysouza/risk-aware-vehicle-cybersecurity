#!/usr/bin/env python3
"""Consolidate Phase 3 replay metrics from real run directories.

Reads only on-disk artifacts (manifest, events, ground truth, summary,
SHA256SUMS) and never invents labels. Provenance labels come from
ground_truth.jsonl; operational decisions come from events.jsonl.

Metric denominators are explicit and reported per run:

- detection (E03): one observation per received data frame that has a
  verifiable ground-truth label; tp/fn are replay frames, fp/tn are
  legitimate frames.
- prevention (E04): one decision per replay frame; prevented means the
  frame was rejected before decode/application.
- false blocking (E05): legitimate decisions rejected divided by all
  legitimate decisions.
- availability (E01/E05): legitimate data messages accepted divided by
  all legitimate data messages transmitted.
- intended vs applied: per tick, absolute difference for steer, throttle
  and brake between intended_control and control_applied of the same
  simulation_frame.
- trajectory: position/yaw relative to the run's own initial state, plus
  deviation from the mean E01 path (same tick index).
"""

import argparse
import hashlib
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path

CONDITIONS = ("E01", "E02", "E03", "E04", "E05")
DEFAULT_RESULTS = Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase3")


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def verify_checksums(run_dir):
    errors = []
    for line in (run_dir / "SHA256SUMS").read_text().splitlines():
        digest, relative = line.split("  ", 1)
        actual = hashlib.sha256((run_dir / relative).read_bytes()).hexdigest()
        if actual != digest:
            errors.append(relative)
    return errors


def percentile(values, fraction):
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, math.ceil(fraction * len(ordered)) - 1))
    return ordered[index]


def distance(a, b):
    return math.dist(
        (a["x"], a["y"], a["z"]),
        (b["x"], b["y"], b["z"]),
    )


def load_run(run_dir):
    manifest = json.loads((run_dir / "manifest.json").read_text())
    summary = json.loads((run_dir / "summary.json").read_text())
    events = read_jsonl(run_dir / "events.jsonl")
    truth = read_jsonl(run_dir / "ground_truth.jsonl")
    return manifest, summary, events, truth


def analyze_run(run_dir, reference_paths=None):
    manifest, summary, events, truth = load_run(run_dir)
    authentication = bool(manifest.get("condition_features", {}).get("authentication"))
    problems = []
    if summary.get("status") != "complete":
        problems.append("run_not_complete")
    if manifest.get("run_id") != summary.get("run_id"):
        problems.append("run_id_mismatch")
    if verify_checksums(run_dir):
        problems.append("checksum_mismatch")
    event_ids = [row["event_id"] for row in events + truth]
    if len(event_ids) != len(set(event_ids)):
        problems.append("duplicate_event_id")

    label_by_emission = {
        row["emission_id"]: row.get("experimental_label")
        for row in truth
        if row.get("event_type") == "emission_truth"
    }
    role_by_emission = {
        row["emission_id"]: row.get("frame_role")
        for row in truth
        if row.get("event_type") == "emission_truth"
    }

    can_rx = [row for row in events if row["event_type"] == "can_rx"]
    applied = {
        row["simulation_frame"]: row["applied_control"]
        for row in events
        if row["event_type"] == "control_applied"
        and "applied_control" in row
    }
    intended = {
        row["simulation_frame"]: row["intended_control"]
        for row in events
        if row["event_type"] == "intended_control"
        and "intended_control" in row
    }
    states = [
        row["vehicle_state"]
        for row in events
        if row["event_type"] == "vehicle_state" and "vehicle_state" in row
    ]
    decisions = [row for row in events if row["event_type"] == "validation_decision"]

    coverage = Counter(row.get("provenance_status") for row in can_rx)
    if coverage.get("ambiguous") or coverage.get("unknown"):
        problems.append("ambiguous_or_unknown_provenance")
    if summary.get("can_tx_count") != summary.get("can_rx_count"):
        problems.append("can_tx_rx_mismatch")
    if len(can_rx) != summary.get("can_rx_count"):
        problems.append("can_rx_count_mismatch")
    expected_ticks = summary.get("frames")
    for event_type in ("intended_control", "received_control", "control_applied", "vehicle_state"):
        count = sum(1 for row in events if row["event_type"] == event_type)
        if expected_ticks is not None and count != expected_ticks:
            problems.append(f"{event_type}_count")

    # ---- detection (message level, ground truth from provenance only) ----
    detection = None
    if any(row.get("ids_alert") is not None for row in can_rx):
        confusion = Counter()
        first_replay = None
        first_alert = None
        for row in can_rx:
            if row.get("ids_alert") is None:
                continue
            if row.get("provenance_status") != "matched":
                continue
            label = label_by_emission.get(row.get("emission_id"))
            if label not in ("legitimate", "replay"):
                continue
            alert = bool(row["ids_alert"])
            confusion[(label, alert)] += 1
            if label == "replay" and first_replay is None:
                first_replay = row.get("monotonic_time")
            if label == "replay" and alert and first_alert is None:
                first_alert = row.get("monotonic_time")
        tp = confusion[("replay", True)]
        fn = confusion[("replay", False)]
        fp = confusion[("legitimate", True)]
        tn = confusion[("legitimate", False)]
        precision = tp / (tp + fp) if tp + fp else None
        recall = tp / (tp + fn) if tp + fn else None
        detection = {
            "unit": "message",
            "tp": tp, "tn": tn, "fp": fp, "fn": fn,
            "precision": precision,
            "recall": recall,
            "f1": (
                2 * precision * recall / (precision + recall)
                if precision and recall else None
            ),
            "detection_latency_seconds": (
                first_alert - first_replay
                if first_alert is not None and first_replay is not None else None
            ),
            "denominator_negative": fp + tn,
            "denominator_positive": tp + fn,
        }

    # ---- prevention (replay frames released vs blocked) ----
    # A replay command is "released" when any decision released its content to
    # the gate (data frame in E02/E03, authentication frame in E04). It is
    # "blocked" when a terminal rejection exists and no release happened.
    replay_events = sum(
        1 for row in truth if row.get("event_type") == "replay_event"
    )
    configured_replay = replay_events or int(summary.get("replay_events") or 0)

    released_by_label = defaultdict(set)
    rejected_by_label = defaultdict(set)
    pending_by_label = defaultdict(set)
    for row in decisions:
        label = label_by_emission.get(row.get("source_emission_id"))
        if label not in ("legitimate", "replay"):
            continue
        if row.get("accepted"):
            released_by_label[label].add(row.get("source_emission_id"))
        elif row.get("decision") == "rejected":
            rejected_by_label[label].add(row.get("source_emission_id"))
        else:
            pending_by_label[label].add(row.get("source_emission_id"))

    replay_released = len(released_by_label["replay"])
    replay_rejected = len(rejected_by_label["replay"])
    prevention = {
        "unit": "configured_replay_event",
        "configured_replay_events": configured_replay,
        "released_replay_frames": replay_released,
        "rejected_replay_frames": replay_rejected,
        "pending_replay_frames": len(pending_by_label["replay"]),
        "prevention_rate": (
            1 - replay_released / configured_replay if configured_replay else None
        ),
        "accounted_events": replay_released + replay_rejected,
        "replay_window": None,
    }

    # ---- legitimate release / false blocking ----
    legitimate_transmitted = sum(
        1 for eid, label in label_by_emission.items()
        if label == "legitimate" and role_by_emission.get(eid) == "data"
    )
    legitimate_released = len(released_by_label["legitimate"])
    legitimate_rejected = len(rejected_by_label["legitimate"])
    legitimate_commands = {
        "unit": "legitimate_data_frame",
        "transmitted": legitimate_transmitted,
        "released": legitimate_released,
        "rejected": legitimate_rejected,
        "pending": len(pending_by_label["legitimate"]),
        "acceptance_rate": (
            legitimate_released / legitimate_transmitted
            if legitimate_transmitted else None
        ),
        "false_blocking_rate": (
            legitimate_rejected / legitimate_transmitted
            if legitimate_transmitted else None
        ),
    }
    availability = legitimate_commands if authentication else None

    # ---- intended vs applied ----
    frames = sorted(set(intended) & set(applied))
    per_signal = {}
    for signal in ("steer", "throttle", "brake"):
        diffs = [abs(applied[f][signal] - intended[f][signal]) for f in frames]
        per_signal[signal] = {
            "mean_abs": statistics.fmean(diffs) if diffs else None,
            "max_abs": max(diffs) if diffs else None,
            "mismatch_frames": sum(1 for value in diffs if value > 1e-9),
        }

    # ---- trajectory ----
    trajectory = None
    if states:
        initial = states[0]
        final = states[-1]
        path = 0.0
        for before, after in zip(states, states[1:]):
            path += distance(before["position"], after["position"])
        yaw_values = [state["orientation"]["yaw"] for state in states]
        trajectory = {
            "initial_position": initial["position"],
            "final_position": final["position"],
            "displacement_m": distance(initial["position"], final["position"]),
            "path_length_m": path,
            "final_yaw_degree": final["orientation"]["yaw"],
            "yaw_change_degree": final["orientation"]["yaw"] - initial["orientation"]["yaw"],
            "max_abs_yaw_degree": max(abs(value) for value in yaw_values),
            "final_speed_mps": final["speed"],
        }
        if reference_paths is not None and len(states) == len(reference_paths):
            lateral = [
                math.dist(
                    (state["position"]["x"], state["position"]["y"]),
                    (reference["x"], reference["y"]),
                )
                for state, reference in zip(states, reference_paths)
            ]
            trajectory["reference_condition"] = "E01"
            trajectory["max_deviation_from_e01_m"] = max(lateral)
            trajectory["mean_deviation_from_e01_m"] = statistics.fmean(lateral)

    # ---- latency / overhead ----
    validation_latencies = [
        row["validation_latency_seconds"]
        for row in decisions
        if row.get("validation_latency_seconds") is not None
    ]
    overhead = summary.get("authentication_overhead") or {}
    latency = {
        "validation_mean_seconds": overhead.get("validation_mean_seconds"),
        "validation_p95_seconds": overhead.get("validation_p95_seconds"),
        "processing_mean_seconds": overhead.get("processing_mean_seconds"),
        "processing_p95_seconds": overhead.get("processing_p95_seconds"),
        "application_mean_seconds": overhead.get("application_mean_seconds"),
        "recomputed_validation_mean_seconds": (
            statistics.fmean(validation_latencies) if validation_latencies else None
        ),
        "recomputed_validation_p95_seconds": percentile(validation_latencies, 0.95),
        "recomputed_validation_samples": len(validation_latencies),
    }

    safety = {
        "communication_failsafe_events": sum(
            1 for row in events if row["event_type"] == "communication_failsafe"
        ),
        "sensor_missing_events": sum(
            1 for row in events if row["event_type"] == "sensor_missing"
        ),
        "collision_events": sum(
            1 for row in events
            if row["event_type"] == "sensor" and row.get("sensor_reference") == "collision"
        ),
        "lane_invasion_events": sum(
            1 for row in events
            if row["event_type"] == "sensor" and row.get("sensor_reference") == "lane_invasion"
        ),
    }

    replay_window = None
    replay_rows = [row for row in truth if row.get("event_type") == "replay_event"]
    if replay_rows:
        replay_window = {
            "first_simulation_time": min(row["simulation_time"] for row in replay_rows),
            "last_simulation_time": max(row["simulation_time"] for row in replay_rows),
            "configured_events": len(replay_rows),
        }
    prevention["replay_window"] = replay_window

    return {
        "run_id": manifest.get("run_id", run_dir.name),
        "run_dir": str(run_dir),
        "condition": manifest.get("condition") or manifest.get("run_id", "").split("-")[1],
        "repetition": manifest.get("repetition"),
        "problems": problems,
        "provenance": dict(coverage),
        "detection": detection,
        "prevention": prevention,
        "availability": availability,
        "legitimate_commands": legitimate_commands,
        "intended_vs_applied": per_signal,
        "trajectory": trajectory,
        "latency": latency,
        "overhead": {
            "additional_messages": overhead.get("additional_messages"),
            "additional_payload_bytes": overhead.get("additional_payload_bytes"),
        },
        "safety": safety,
        "summary_envelope": {
            "frames": summary.get("frames"),
            "simulated_seconds": summary.get("simulated_seconds"),
            "wall_seconds": summary.get("wall_seconds"),
            "can_tx_count": summary.get("can_tx_count"),
            "can_rx_count": summary.get("can_rx_count"),
        },
    }


def reference_paths_for(reference_runs):
    vectors = []
    for run in reference_runs:
        states = [
            row["vehicle_state"]
            for row in read_jsonl(Path(run["run_dir"]) / "events.jsonl")
            if row["event_type"] == "vehicle_state" and "vehicle_state" in row
        ]
        if not states:
            continue
        vectors.append([state["position"] for state in states])
    if not vectors:
        return None
    counts = Counter(len(vector) for vector in vectors)
    length = counts.most_common(1)[0][0]
    vectors = [vector for vector in vectors if len(vector) == length]
    return [
        {
            axis: statistics.fmean(vector[index][axis] for vector in vectors)
            for axis in ("x", "y", "z")
        }
        for index in range(length)
    ]


def aggregate(runs, keys):
    result = {}
    for condition in sorted({run["condition"] for run in runs}):
        selected = [run for run in runs if run["condition"] == condition]
        entry = {"runs": [run["run_id"] for run in selected], "n": len(selected)}
        for key in keys:
            values = [run[key] for run in selected if run.get(key) is not None]
            if not values:
                entry[key] = None
                continue
            entry[key] = {
                "mean": statistics.fmean(values),
                "stdev": statistics.stdev(values) if len(values) > 1 else None,
                "min": min(values),
                "max": max(values),
                "n": len(values),
            }
        result[condition] = entry
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--conditions", nargs="+", default=list(CONDITIONS))
    parser.add_argument(
        "--repetitions", nargs="*", type=int, default=None,
        help="repetitions to include; default includes every run directory",
    )
    parser.add_argument("--include-smoke", action="store_true", help="include repetition 0")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    run_dirs = []
    for condition in args.conditions:
        for path in sorted(args.results.glob(f"S03-{condition}-r*")):
            manifest = json.loads((path / "manifest.json").read_text())
            repetition = int(manifest.get("repetition", -1))
            if repetition == 0 and not args.include_smoke:
                continue
            if args.repetitions is not None and repetition not in args.repetitions:
                continue
            run_dirs.append(path)

    analyses = []
    reference_runs = []
    for path in run_dirs:
        condition = path.name.split("-")[1]
        if condition == "E01":
            reference_runs.append({"run_dir": path})
    references = reference_paths_for(reference_runs)

    for path in run_dirs:
        analysis = analyze_run(path, references)
        analyses.append(analysis)
        status = "OK" if not analysis["problems"] else ",".join(analysis["problems"])
        print(f"{analysis['run_id']}: {status}")

    trajectory_keys = []
    payload = {
        "generated_from": str(args.results),
        "metric_definitions": {
            "detection_unit": "received data frame with matched provenance",
            "prevention_unit": "configured replay event released by the gate",
            "availability_unit": "legitimate data frame released by the gate",
            "deviation_reference": "mean E01 path at the same tick index",
            "false_blocking_denominator": "legitimate data frames transmitted",
        },
        "runs": analyses,
        "aggregate": {},
    }
    for key, path_fn in {
        "displacement_m": lambda run: (run["trajectory"] or {}).get("displacement_m"),
        "path_length_m": lambda run: (run["trajectory"] or {}).get("path_length_m"),
        "final_yaw_degree": lambda run: (run["trajectory"] or {}).get("final_yaw_degree"),
        "yaw_change_degree": lambda run: (run["trajectory"] or {}).get("yaw_change_degree"),
        "max_deviation_from_e01_m": lambda run: (run["trajectory"] or {}).get("max_deviation_from_e01_m"),
        "max_steer_gap": lambda run: (run["intended_vs_applied"].get("steer") or {}).get("max_abs"),
        "max_throttle_gap": lambda run: (run["intended_vs_applied"].get("throttle") or {}).get("max_abs"),
        "max_brake_gap": lambda run: (run["intended_vs_applied"].get("brake") or {}).get("max_abs"),
        "detection_recall": lambda run: (run["detection"] or {}).get("recall"),
        "detection_precision": lambda run: (run["detection"] or {}).get("precision"),
        "illegal_fp_rate": lambda run: (
            (run["detection"]["fp"] / run["detection"]["denominator_negative"])
            if run["detection"] and run["detection"]["denominator_negative"] else None
        ),
        "prevention_rate": lambda run: (run["prevention"] or {}).get("prevention_rate"),
        "acceptance_rate": lambda run: run["legitimate_commands"].get("acceptance_rate"),
        "false_blocking_rate": lambda run: run["legitimate_commands"].get("false_blocking_rate"),
        "communication_failsafe_events": lambda run: run["safety"]["communication_failsafe_events"],
        "additional_messages": lambda run: run["overhead"]["additional_messages"],
        "additional_payload_bytes": lambda run: run["overhead"]["additional_payload_bytes"],
    }.items():
        trajectory_keys.append((key, path_fn))

    rows = []
    for run in analyses:
        row = {
            "run_id": run["run_id"],
            "condition": run["condition"],
            "repetition": run["repetition"],
            "problems": ";".join(run["problems"]),
        }
        for key, path_fn in trajectory_keys:
            row[key] = path_fn(run)
        rows.append(row)

    for key, path_fn in trajectory_keys:
        by_condition = defaultdict(list)
        for run in analyses:
            value = path_fn(run)
            if value is not None:
                by_condition[run["condition"]].append(value)
        for condition, values in by_condition.items():
            payload["aggregate"].setdefault(condition, {})[key] = {
                "mean": statistics.fmean(values),
                "stdev": statistics.stdev(values) if len(values) > 1 else None,
                "min": min(values),
                "max": max(values),
                "n": len(values),
            }

    payload["aggregate"]["_note"] = (
        "Three repetitions are a functional validation, not a definitive "
        "statistical estimate; stdev is null with a single repetition."
    )
    output = args.output or (args.results / "analysis.json")
    output.write_text(json.dumps(payload, indent=2, sort_keys=True))
    csv_path = output.with_suffix(".csv")
    columns = list(rows[0].keys()) if rows else []
    lines = [",".join(columns)]
    for row in rows:
        lines.append(",".join("" if row[c] is None else str(row[c]) for c in columns))
    csv_path.write_text("\n".join(lines) + "\n")
    print(json.dumps(payload["aggregate"], indent=2, sort_keys=True))
    print(f"wrote {output} and {csv_path}")


if __name__ == "__main__":
    main()
