#!/usr/bin/env python3
"""Consolidate Phase 5 session-availability metrics from real run artifacts."""

import argparse
import hashlib
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path

CONDITIONS = ("E12", "E13", "E14", "E15", "E16", "E17")
DEFAULT_RESULTS = Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase5")
POLICY_REASONS = {"quota_exceeded"}


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def verify_checksums(run_dir):
    errors = []
    for line in (run_dir / "SHA256SUMS").read_text().splitlines():
        digest, relative = line.split("  ", 1)
        if hashlib.sha256((run_dir / relative).read_bytes()).hexdigest() != digest:
            errors.append(relative)
    return errors


def analyze_run(run_dir, reference=None):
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
    can_rx = [row for row in events if row["event_type"] == "can_rx"]
    coverage = Counter(row.get("provenance_status") for row in can_rx)
    if coverage.get("ambiguous") or coverage.get("unknown"):
        problems.append("ambiguous_or_unknown_provenance")
    if summary.get("can_tx_count") != summary.get("can_rx_count"):
        problems.append("can_tx_rx_mismatch")
    if len(can_rx) != summary.get("can_rx_count"):
        problems.append("can_rx_count_mismatch")
    for event_type in ("intended_control", "received_control", "control_applied", "vehicle_state", "session_state"):
        count = sum(1 for row in events if row["event_type"] == event_type)
        if count != summary.get("frames"):
            problems.append(f"{event_type}_count")

    labels = {
        row["emission_id"]: row.get("experimental_label")
        for row in truth if row.get("event_type") == "emission_truth"
    }
    states = [row for row in events if row["event_type"] == "session_state"]
    capacity = states[0]["session"]["capacity"] if states else None
    occupied = [row["session"]["occupied"] for row in states]
    free = [row["session"]["free"] for row in states]
    availability = {
        "unit": "tick",
        "tick_seconds": 0.05,
        "capacity": capacity,
        "ticks": len(states),
        "max_occupancy": max(occupied) if occupied else None,
        "mean_occupancy_rate": (
            statistics.fmean(row["session"]["occupancy_rate"] for row in states)
            if states else None
        ),
        "saturated_ticks": sum(1 for value in free if value == 0),
        "saturated_seconds": sum(1 for value in free if value == 0) * 0.05,
        "capacity_available_rate": (
            sum(1 for value in free if value > 0) / len(free) if free else None
        ),
        "expired_total": summary["sessions"]["expired_total"],
        "closed_total": summary["sessions"]["closed_total"],
        "admitted_total": summary["sessions"]["admitted_total"],
        "final_occupied": summary["sessions"]["final_occupied"],
    }

    # ---- group decisions by diagnostic request ---------------------------------
    frame_time = {
        row["simulation_frame"]: row["simulation_time"]
        for row in events
        if row["event_type"] == "vehicle_state" and "simulation_time" in row
    }
    groups = defaultdict(lambda: {"label": None, "statuses": [], "reasons": [], "free": [], "authenticated": False, "time": None})
    for row in events:
        if row["event_type"] != "admission_decision":
            continue
        label = labels.get(row.get("source_emission_id"))
        if label is None:
            continue
        key = row.get("simulation_frame")
        group = groups[key]
        group["label"] = group["label"] or label
        group["statuses"].append(row.get("decision_status"))
        if row.get("reason"):
            group["reasons"].append(row["reason"])
        if row.get("free") is not None:
            group["free"].append(row["free"])
        if row.get("authenticated"):
            group["authenticated"] = True
        group["time"] = frame_time.get(row.get("simulation_frame"))

    outcomes = {"legitimate_session": Counter(), "sybil_session": Counter()}
    legit_reasons = Counter()
    sybil_reasons = Counter()
    false_blocking = 0
    policy_rejections = 0
    attack_denials = 0
    first_legit_denial = None
    recovery_sample = None
    for group in groups.values():
        label = group["label"]
        if label not in outcomes:
            continue
        statuses = group["statuses"]
        if "admitted" in statuses:
            outcome = "admitted"
        elif "duplicate" in statuses:
            outcome = "duplicate"
        elif "closed" in statuses:
            outcome = "closed"
        elif "rejected" in statuses:
            outcome = "rejected"
        else:
            outcome = "pending"
        outcomes[label][outcome] += 1
        target = legit_reasons if label == "legitimate_session" else sybil_reasons
        for reason in group["reasons"]:
            target[reason] += 1
        if label == "legitimate_session":
            if outcome == "rejected":
                terminal = [
                    reason for reason in group["reasons"]
                    if reason not in {"awaiting_authentication"}
                ]
                reason = terminal[0] if terminal else "unknown"
                if reason in POLICY_REASONS:
                    policy_rejections += 1
                else:
                    free_before = group["free"][0] if group["free"] else None
                    if free_before is not None and free_before > 0:
                        false_blocking += 1
                    elif reason == "no_capacity":
                        attack_denials += 1
                        if first_legit_denial is None:
                            first_legit_denial = group["time"]
            elif outcome == "admitted" and first_legit_denial is not None and recovery_sample is None:
                recovery_sample = group["time"] - first_legit_denial

    legit = outcomes["legitimate_session"]
    sybil = outcomes["sybil_session"]
    security = {
        "unit": "session_request",
        "legitimate": dict(legit),
        "sybil": dict(sybil),
        "legitimate_reasons": dict(legit_reasons),
        "sybil_reasons": dict(sybil_reasons),
        "legitimate_acceptance_rate": (
            legit["admitted"] / sum(legit.values()) if legit else None
        ),
        "sybil_rejection_rate": (
            sybil["rejected"] / sum(sybil.values()) if sybil else None
        ),
        "false_blocking": false_blocking,
        "policy_rejections": policy_rejections,
        "capacity_denials": attack_denials,
        "recovery_seconds": recovery_sample,
    }

    # ---- detection (E14) -------------------------------------------------------
    detection = None
    if any(row.get("ids_alert") is not None for row in can_rx):
        confusion = Counter()
        first_positive = first_alert = None
        for row in can_rx:
            if row.get("ids_alert") is None or row.get("provenance_status") != "matched":
                continue
            meta = labels.get(row.get("emission_id"))
            if meta not in ("legitimate", "legitimate_session", "sybil_session"):
                continue
            alert = bool(row["ids_alert"])
            positive = meta == "sybil_session"
            confusion[("positive" if positive else "negative", alert)] += 1
            if positive:
                if first_positive is None:
                    first_positive = row.get("monotonic_time")
                if alert and first_alert is None:
                    first_alert = row.get("monotonic_time")
        tp = confusion[("positive", True)]
        fn = confusion[("positive", False)]
        fp = confusion[("negative", True)]
        tn = confusion[("negative", False)]
        precision = tp / (tp + fp) if tp + fp else None
        recall = tp / (tp + fn) if tp + fn else None
        detection = {
            "unit": "data_message",
            "tp": tp, "tn": tn, "fp": fp, "fn": fn,
            "precision": precision,
            "recall": recall,
            "f1": (2 * precision * recall / (precision + recall)) if precision and recall else None,
            "fpr": fp / (fp + tn) if fp + tn else None,
            "denominator_positive": tp + fn,
            "denominator_negative": fp + tn,
            "detection_latency_seconds": (
                first_alert - first_positive if first_alert is not None and first_positive is not None else None
            ),
            "note": "IDS observes session request frames, not manager capacity or state",
        }

    overhead = summary.get("authentication_overhead") or {}
    sessions_summary = summary.get("sessions") or {}
    physical = {
        "distance_total_m": summary.get("distance_total_m"),
        "maximum_speed_mps": summary.get("maximum_speed_mps"),
        "final_speed_mps": summary.get("final_speed_mps"),
        "collision_events": sum(1 for row in events if row["event_type"] == "sensor" and row.get("sensor_reference") == "collision"),
        "lane_invasion_events": sum(1 for row in events if row["event_type"] == "sensor" and row.get("sensor_reference") == "lane_invasion"),
        "sensor_missing_events": sum(1 for row in events if row["event_type"] == "sensor_missing"),
    }

    return {
        "run_id": manifest.get("run_id", run_dir.name),
        "run_dir": str(run_dir),
        "condition": manifest.get("condition") or run_dir.name.split("-")[1],
        "repetition": manifest.get("repetition"),
        "problems": problems,
        "provenance": dict(coverage),
        "code": manifest.get("code"),
        "executor_sha256": manifest.get("executor_sha256"),
        "availability": availability,
        "security": security,
        "detection": detection,
        "overhead": {
            "authentication_messages": overhead.get("additional_messages"),
            "authentication_bytes": overhead.get("additional_payload_bytes"),
            "processing_mean_seconds": overhead.get("processing_mean_seconds"),
            "validation_mean_seconds": overhead.get("validation_mean_seconds"),
            "admission_mean_seconds": sessions_summary.get("admission_latency_mean_seconds"),
            "admission_p95_seconds": sessions_summary.get("admission_latency_p95_seconds"),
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


def aggregate(runs):
    result = {}
    for condition in CONDITIONS:
        selected = [run for run in runs if run["condition"] == condition and not run["problems"]]
        if not selected:
            continue
        entry = {"runs": [run["run_id"] for run in selected], "n": len(selected)}
        metrics = {
            "max_occupancy": [run["availability"]["max_occupancy"] for run in selected],
            "mean_occupancy_rate": [run["availability"]["mean_occupancy_rate"] for run in selected],
            "saturated_seconds": [run["availability"]["saturated_seconds"] for run in selected],
            "capacity_available_rate": [run["availability"]["capacity_available_rate"] for run in selected],
            "admitted_total": [run["availability"]["admitted_total"] for run in selected],
            "expired_total": [run["availability"]["expired_total"] for run in selected],
            "legitimate_admitted": [run["security"]["legitimate"].get("admitted", 0) for run in selected],
            "legitimate_rejected": [run["security"]["legitimate"].get("rejected", 0) for run in selected],
            "legitimate_acceptance_rate": [run["security"]["legitimate_acceptance_rate"] for run in selected if run["security"]["legitimate_acceptance_rate"] is not None],
            "sybil_admitted": [run["security"]["sybil"].get("admitted", 0) for run in selected],
            "sybil_rejected": [run["security"]["sybil"].get("rejected", 0) for run in selected],
            "false_blocking": [run["security"]["false_blocking"] for run in selected],
            "policy_rejections": [run["security"]["policy_rejections"] for run in selected],
            "capacity_denials": [run["security"]["capacity_denials"] for run in selected],
            "recovery_seconds": [run["security"]["recovery_seconds"] for run in selected if run["security"]["recovery_seconds"] is not None],
            "detection_recall": [run["detection"]["recall"] for run in selected if run["detection"]],
            "detection_precision": [run["detection"]["precision"] for run in selected if run["detection"]],
            "detection_fpr": [run["detection"]["fpr"] for run in selected if run["detection"]],
            "authentication_messages": [run["overhead"]["authentication_messages"] for run in selected],
            "validation_mean_seconds": [run["overhead"]["validation_mean_seconds"] for run in selected if run["overhead"]["validation_mean_seconds"] is not None],
            "admission_mean_seconds": [run["overhead"]["admission_mean_seconds"] for run in selected if run["overhead"]["admission_mean_seconds"] is not None],
            "distance_total_m": [run["physical"]["distance_total_m"] for run in selected],
            "maximum_speed_mps": [run["physical"]["maximum_speed_mps"] for run in selected],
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
        for path in sorted(args.results.glob(f"S05-{condition}-r*")):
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
            "security_unit": "session request grouped by ground-truth label",
            "detection_unit": "data message observed by the frozen Phase 2 IDS",
            "false_blocking": "legit rejection with free capacity and no policy reason",
            "policy_rejections": "legit rejection by quota",
            "capacity_denials": "legit rejection by no_capacity (attack or legitimate saturation)",
        },
        "runs": runs,
        "aggregate": aggregate(runs),
    }
    payload["aggregate"]["_note"] = (
        "Three repetitions are a functional validation, not a definitive "
        "statistical estimate."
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
            "max_occupancy": run["availability"]["max_occupancy"],
            "saturated_seconds": run["availability"]["saturated_seconds"],
            "capacity_available_rate": run["availability"]["capacity_available_rate"],
            "legitimate_admitted": run["security"]["legitimate"].get("admitted", 0),
            "legitimate_rejected": run["security"]["legitimate"].get("rejected", 0),
            "legitimate_acceptance_rate": run["security"]["legitimate_acceptance_rate"],
            "sybil_admitted": run["security"]["sybil"].get("admitted", 0),
            "sybil_rejected": run["security"]["sybil"].get("rejected", 0),
            "false_blocking": run["security"]["false_blocking"],
            "policy_rejections": run["security"]["policy_rejections"],
            "capacity_denials": run["security"]["capacity_denials"],
            "recovery_seconds": run["security"]["recovery_seconds"],
            "detection_recall": (run["detection"] or {}).get("recall"),
            "detection_precision": (run["detection"] or {}).get("precision"),
            "authentication_messages": run["overhead"]["authentication_messages"],
            "distance_total_m": run["physical"]["distance_total_m"],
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
