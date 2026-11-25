#!/usr/bin/env python3
"""Consolidate Phase 4 synthetic-ECU metrics from real run artifacts.

Only on-disk files are used. Labels come from ground_truth.jsonl; operational
decisions, ECU states and physical responses come from events.jsonl.

Denominators are explicit:

- availability: one sample per simulation tick (0.05 s);
- security: one decision per diagnostic request/frame, grouped by ground-truth
  label of the source emission;
- detection: one observation per received data frame with a verifiable label;
  authentication companion frames are not fed to the frozen IDS;
- physical: CARLA vehicle state, clearly separated from shadow ECU outputs.
"""

import argparse
import hashlib
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path

CONDITIONS = ("E06", "E07", "E08", "E09", "E10", "E11")
DEFAULT_RESULTS = Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase4")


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


def analyze_run(run_dir, reference_states=None):
    manifest = json.loads((run_dir / "manifest.json").read_text())
    summary = json.loads((run_dir / "summary.json").read_text())
    events = read_jsonl(run_dir / "events.jsonl")
    truth = read_jsonl(run_dir / "ground_truth.jsonl")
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

    labels = {
        row["emission_id"]: {
            "label": row.get("experimental_label"),
            "role": row.get("frame_role"),
        }
        for row in truth
        if row.get("event_type") == "emission_truth"
    }
    truth_events = [
        row for row in truth if row.get("event_type") == "diagnostic_truth"
    ]

    can_rx = [row for row in events if row["event_type"] == "can_rx"]
    coverage = Counter(row.get("provenance_status") for row in can_rx)
    if coverage.get("ambiguous") or coverage.get("unknown"):
        problems.append("ambiguous_or_unknown_provenance")
    if summary.get("can_tx_count") != summary.get("can_rx_count"):
        problems.append("can_tx_rx_mismatch")
    if len(can_rx) != summary.get("can_rx_count"):
        problems.append("can_rx_count_mismatch")
    for event_type in ("intended_control", "received_control", "control_applied", "vehicle_state", "ecu_state"):
        count = sum(1 for row in events if row["event_type"] == event_type)
        if count != summary.get("frames"):
            problems.append(f"{event_type}_count")

    # ---- availability from per-tick shadow observations ----
    states = [row for row in events if row["event_type"] == "ecu_state"]
    ticks = len(states)
    state_ticks = Counter(row["ecu"]["state"] for row in states)
    demand_ticks = sum(1 for row in states if row.get("assist_demand"))
    mismatch_ticks = sum(1 for row in states if row.get("assist_mismatch"))
    availability = {
        "unit": "tick",
        "ticks": ticks,
        "tick_seconds": 0.05,
        "state_ticks": dict(state_ticks),
        "operational_ticks": state_ticks.get("OPERATIONAL", 0),
        "operational_rate": state_ticks.get("OPERATIONAL", 0) / ticks if ticks else None,
        "non_operational_seconds": (
            (ticks - state_ticks.get("OPERATIONAL", 0)) * 0.05
        ),
        "demand_ticks": demand_ticks,
        "mismatch_ticks": mismatch_ticks,
        "mismatch_rate": mismatch_ticks / demand_ticks if demand_ticks else None,
        "unavailability_windows": _windows(states),
    }

    transitions = [row for row in events if row["event_type"] == "ecu_transition"]
    force_changes = [
        row for row in transitions if row.get("operation") == "force_disable"
    ]
    recovery_times = [
        row["previous_state_seconds"] for row in transitions
        if row.get("operation") == "complete_recovery"
        and row.get("previous_state_seconds") is not None
    ]
    access = {
        "transitions": len(transitions),
        "unauthorized_state_changes": len(force_changes),
        "force_disable_transitions": [row.get("monotonic_time") for row in force_changes],
        "recovery_seconds": recovery_times,
        "recovery_seconds_mean": statistics.fmean(recovery_times) if recovery_times else None,
        "final_state": states[-1]["ecu"]["state"] if states else None,
    }

    # ---- security decisions ----
    decisions = [
        row for row in events
        if row["event_type"] == "access_decision"
        and row.get("source_emission_id")
    ]
    auth_to_data = {
        row["emission_id"]: row.get("original_emission_id")
        for row in truth
        if row.get("event_type") == "emission_truth"
        and row.get("frame_role") == "authentication"
    }
    per_request = defaultdict(lambda: {"accepted": False, "rejected": False, "pending": False})
    authenticated_decisions = 0
    rejected_reasons = Counter()
    for row in decisions:
        source = row["source_emission_id"]
        meta = labels.get(source, {})
        if meta.get("role") == "data":
            data_id = source
        else:
            data_id = auth_to_data.get(source)
        if data_id is None or data_id not in labels:
            continue
        entry = per_request[data_id]
        if row.get("authenticated"):
            authenticated_decisions += 1
        if row.get("accepted"):
            entry["accepted"] = True
        elif row.get("decision") == "pending":
            entry["pending"] = True
        elif row.get("decision") in ("rejected", "expired") or row.get("accepted") is False:
            entry["rejected"] = True
        if row.get("rejection_reason"):
            rejected_reasons[row["rejection_reason"]] += 1
    by_label = defaultdict(lambda: {"accepted": 0, "rejected": 0, "pending": 0, "total": 0})
    for data_id, entry in per_request.items():
        label = labels[data_id]["label"]
        if label is None:
            continue
        group = by_label[label]
        group["total"] += 1
        if entry["accepted"]:
            group["accepted"] += 1
        elif entry["rejected"]:
            group["rejected"] += 1
        else:
            group["pending"] += 1
    policy_latencies = [
        row["decision_latency_seconds"] for row in decisions
        if row.get("decision_latency_seconds") is not None
    ]

    adversarial = by_label.get("adversarial_a1", {"accepted": 0, "rejected": 0, "total": 0})
    maintenance = by_label.get("legitimate_maintenance", {"accepted": 0, "rejected": 0, "total": 0})
    unauthorized = by_label.get("authenticated_unauthorized", {"accepted": 0, "rejected": 0, "total": 0})
    security = {
        "unit": "diagnostic_frame",
        "adversarial": dict(adversarial),
        "legitimate_maintenance": dict(maintenance),
        "authenticated_unauthorized": dict(unauthorized),
        "authenticated_decisions": authenticated_decisions,
        "rejected_reasons": dict(rejected_reasons),
        "false_blocking_rate": (
            maintenance["rejected"] / maintenance["total"]
            if maintenance["total"] else None
        ),
        "unauthorized_acceptance_rate": (
            adversarial["accepted"] / adversarial["total"]
            if adversarial["total"] else None
        ),
        "policy_latency_mean_seconds": (
            statistics.fmean(policy_latencies) if policy_latencies else None
        ),
        "policy_latency_p95_seconds": percentile(policy_latencies, 0.95),
        "policy_latency_samples": len(policy_latencies),
    }

    # ---- detection (frozen Phase 2 IDS) ----
    detection = None
    if any(row.get("ids_alert") is not None for row in can_rx):
        confusion = Counter()
        first_positive = first_alert = None
        observed_positives = 0
        for row in can_rx:
            if row.get("ids_alert") is None or row.get("provenance_status") != "matched":
                continue
            meta = labels.get(row.get("emission_id"), {})
            label = meta.get("label")
            if label not in ("legitimate", "adversarial_a1"):
                continue
            if meta.get("role") != "data":
                continue
            alert = bool(row["ids_alert"])
            confusion[(label, alert)] += 1
            if label == "adversarial_a1":
                observed_positives += 1
                if first_positive is None:
                    first_positive = row.get("monotonic_time")
                if alert and first_alert is None:
                    first_alert = row.get("monotonic_time")
        tp = confusion[("adversarial_a1", True)]
        fn = confusion[("adversarial_a1", False)]
        fp = confusion[("legitimate", True)]
        tn = confusion[("legitimate", False)]
        precision = tp / (tp + fp) if tp + fp else None
        recall = tp / (tp + fn) if tp + fn else None
        detection = {
            "unit": "data_message",
            "tp": tp, "tn": tn, "fp": fp, "fn": fn,
            "precision": precision,
            "recall": recall,
            "f1": (
                2 * precision * recall / (precision + recall)
                if precision and recall else None
            ),
            "fpr": fp / (fp + tn) if fp + tn else None,
            "observable_positive_frames": observed_positives,
            "detection_latency_seconds": (
                first_alert - first_positive
                if first_alert is not None and first_positive is not None else None
            ),
            "note": "IDS observes the diagnostic frame, not the ECU state change",
        }

    overhead = summary.get("authentication_overhead") or {}
    physical = {
        "distance_total_m": summary.get("distance_total_m"),
        "displacement_m": summary.get("displacement_m"),
        "maximum_speed_mps": summary.get("maximum_speed_mps"),
        "final_speed_mps": summary.get("final_speed_mps"),
        "collision_events": sum(
            1 for row in events
            if row["event_type"] == "sensor" and row.get("sensor_reference") == "collision"
        ),
        "lane_invasion_events": sum(
            1 for row in events
            if row["event_type"] == "sensor" and row.get("sensor_reference") == "lane_invasion"
        ),
        "sensor_missing_events": sum(
            1 for row in events if row["event_type"] == "sensor_missing"
        ),
    }

    return {
        "run_id": manifest.get("run_id", run_dir.name),
        "run_dir": str(run_dir),
        "condition": manifest.get("condition") or run_dir.name.split("-")[1],
        "repetition": manifest.get("repetition"),
        "problems": problems,
        "provenance": dict(coverage),
        "config_sha256": manifest.get("config_sha256"),
        "diagnostic_config_sha256": manifest.get("diagnostic_config_sha256"),
        "truth_events": len(truth_events),
        "availability": availability,
        "ecus": access,
        "security": security,
        "detection": detection,
        "overhead": {
            "authentication_messages": overhead.get("additional_messages"),
            "authentication_bytes": overhead.get("additional_payload_bytes"),
            "authentication_processing_mean_seconds": overhead.get("processing_mean_seconds"),
            "authentication_processing_p95_seconds": overhead.get("processing_p95_seconds"),
            "validation_mean_seconds": overhead.get("validation_mean_seconds"),
            "validation_p95_seconds": overhead.get("validation_p95_seconds"),
            "process_cpu_percent": (summary.get("process_resources") or {}).get("cpu_percent_of_one_core"),
            "maximum_rss_kib": (summary.get("process_resources") or {}).get("maximum_rss_kib"),
        },
        "physical": physical,
        "summary_envelope": {
            "frames": summary.get("frames"),
            "simulated_seconds": summary.get("simulated_seconds"),
            "wall_seconds": summary.get("wall_seconds"),
            "can_tx_count": summary.get("can_tx_count"),
            "can_rx_count": summary.get("can_rx_count"),
        },
    }


def _windows(states):
    windows = []
    start = None
    start_time = None
    for row in states:
        time = row["simulation_time"]
        operational = row["ecu"]["state"] == "OPERATIONAL"
        if not operational and start is None:
            start = row["ecu"]["state"]
            start_time = time
        elif operational and start is not None:
            windows.append({
                "state": start,
                "start_seconds": start_time,
                "end_seconds": time,
                "duration_seconds": time - start_time,
            })
            start = None
            start_time = None
    if start is not None:
        windows.append({
            "state": start,
            "start_seconds": start_time,
            "end_seconds": states[-1]["simulation_time"] + 0.05,
            "duration_seconds": states[-1]["simulation_time"] + 0.05 - start_time,
        })
    return windows


def aggregate(runs):
    result = {}
    for condition in CONDITIONS:
        selected = [
            run for run in runs
            if run["condition"] == condition and not run["problems"]
        ]
        if not selected:
            continue
        entry = {"runs": [run["run_id"] for run in selected], "n": len(selected)}
        metrics = {
            "operational_rate": [r["availability"]["operational_rate"] for r in selected],
            "non_operational_seconds": [r["availability"]["non_operational_seconds"] for r in selected],
            "mismatch_rate": [r["availability"]["mismatch_rate"] for r in selected if r["availability"]["mismatch_rate"] is not None],
            "unauthorized_state_changes": [r["ecus"]["unauthorized_state_changes"] for r in selected],
            "recovery_seconds": [r["ecus"]["recovery_seconds_mean"] for r in selected if r["ecus"]["recovery_seconds_mean"] is not None],
            "adversarial_accepted": [r["security"]["adversarial"]["accepted"] for r in selected],
            "adversarial_rejected": [r["security"]["adversarial"]["rejected"] for r in selected],
            "maintenance_accepted": [r["security"]["legitimate_maintenance"]["accepted"] for r in selected],
            "maintenance_rejected": [r["security"]["legitimate_maintenance"]["rejected"] for r in selected],
            "authenticated_unauthorized_accepted": [r["security"]["authenticated_unauthorized"]["accepted"] for r in selected],
            "authenticated_unauthorized_rejected": [r["security"]["authenticated_unauthorized"]["rejected"] for r in selected],
            "false_blocking_rate": [r["security"]["false_blocking_rate"] for r in selected if r["security"]["false_blocking_rate"] is not None],
            "policy_latency_mean_seconds": [r["security"]["policy_latency_mean_seconds"] for r in selected if r["security"]["policy_latency_mean_seconds"] is not None],
            "detection_recall": [r["detection"]["recall"] for r in selected if r["detection"]],
            "detection_precision": [r["detection"]["precision"] for r in selected if r["detection"]],
            "authentication_messages": [r["overhead"]["authentication_messages"] for r in selected],
            "validation_mean_seconds": [r["overhead"]["validation_mean_seconds"] for r in selected if r["overhead"]["validation_mean_seconds"] is not None],
            "processing_mean_seconds": [r["overhead"]["authentication_processing_mean_seconds"] for r in selected if r["overhead"]["authentication_processing_mean_seconds"]],
            "distance_total_m": [r["physical"]["distance_total_m"] for r in selected],
            "maximum_speed_mps": [r["physical"]["maximum_speed_mps"] for r in selected],
        }
        for key, values in metrics.items():
            values = [value for value in values if value is not None]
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
    parser.add_argument("--include-smoke", action="store_true")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    run_dirs = []
    for condition in args.conditions:
        for path in sorted(args.results.glob(f"S04-{condition}-r*")):
            manifest = json.loads((path / "manifest.json").read_text())
            repetition = int(manifest.get("repetition", -1))
            if repetition == 0 and not args.include_smoke:
                continue
            run_dirs.append(path)

    runs = []
    for path in run_dirs:
        analysis = analyze_run(path)
        runs.append(analysis)
        state = "OK" if not analysis["problems"] else ",".join(analysis["problems"])
        print(f"{analysis['run_id']}: {state}")

    payload = {
        "generated_from": str(args.results),
        "metric_definitions": {
            "availability_unit": "simulation tick (0.05 s)",
            "security_unit": "diagnostic frame grouped by ground-truth label",
            "detection_unit": "data message observed by the frozen Phase 2 IDS",
            "physical_source": "CARLA vehicle state; shadow ECU outputs are separate",
        },
        "runs": runs,
        "aggregate": aggregate(runs),
    }
    payload["aggregate"]["_note"] = (
        "Three repetitions are a functional validation, not a definitive "
        "statistical estimate; stdev is null with a single repetition."
    )
    output = args.output or (args.results / "analysis.json")
    output.write_text(json.dumps(payload, indent=2, sort_keys=True))

    rows = []
    for run in runs:
        rows.append({
            "run_id": run["run_id"],
            "condition": run["condition"],
            "repetition": run["repetition"],
            "problems": ";".join(run["problems"]),
            "operational_rate": run["availability"]["operational_rate"],
            "non_operational_seconds": run["availability"]["non_operational_seconds"],
            "mismatch_rate": run["availability"]["mismatch_rate"],
            "unauthorized_state_changes": run["ecus"]["unauthorized_state_changes"],
            "recovery_seconds": run["ecus"]["recovery_seconds_mean"],
            "adversarial_accepted": run["security"]["adversarial"]["accepted"],
            "adversarial_rejected": run["security"]["adversarial"]["rejected"],
            "maintenance_accepted": run["security"]["legitimate_maintenance"]["accepted"],
            "maintenance_rejected": run["security"]["legitimate_maintenance"]["rejected"],
            "false_blocking_rate": run["security"]["false_blocking_rate"],
            "policy_latency_mean_seconds": run["security"]["policy_latency_mean_seconds"],
            "detection_recall": (run["detection"] or {}).get("recall"),
            "detection_precision": (run["detection"] or {}).get("precision"),
            "authentication_messages": run["overhead"]["authentication_messages"],
            "distance_total_m": run["physical"]["distance_total_m"],
            "maximum_speed_mps": run["physical"]["maximum_speed_mps"],
        })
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
