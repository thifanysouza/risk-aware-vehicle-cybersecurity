#!/usr/bin/env python3
"""Aggregate Phase 6 risk results, correlations and weight sensitivity."""

import argparse
import glob
import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from reproduction.phase6 import loader
from experimental.risk.configuration import PRESETS
from experimental.risk.monitor import RiskMonitor

INDICATORS = (
    "rcan_used", "rcan_used_raw", "rcan_common", "rcan_common_raw", "rcan_enriched", "rcan_enriched_raw",
    "rdeadline", "rcurv", "rttc",
    "cyber_index", "physical_index", "integrated_index",
)
ALERT_THRESHOLD = 0.3
HIGH_THRESHOLD = 0.5


def mean_or_none(values):
    values = [value for value in values if value is not None]
    return statistics.fmean(values) if values else None


def aggregate_condition(runs):
    entry = {"runs": [run["run_id"] for run in runs], "n": len(runs)}
    for name in INDICATORS:
        means = [
            run["risk"]["indicators"][name]["mean"]
            for run in runs if run["risk"]["indicators"].get(name)
        ]
        maxima = [
            run["risk"]["indicators"][name]["max"]
            for run in runs if run["risk"]["indicators"].get(name)
        ]
        areas = [
            run["risk"]["indicators"][name]["area_per_second"]
            for run in runs if run["risk"]["indicators"].get(name)
        ]
        above = [
            run["risk"]["indicators"][name]["seconds_above_0_3"]
            for run in runs if run["risk"]["indicators"].get(name)
        ]
        if not means:
            entry[name] = None
            continue
        entry[name] = {
            "mean_of_means": statistics.fmean(means),
            "stdev_of_means": statistics.stdev(means) if len(means) > 1 else None,
            "mean_of_max": statistics.fmean(maxima),
            "max": max(maxima),
            "area_per_second_mean": statistics.fmean(areas),
            "seconds_above_0_3_mean": statistics.fmean(above),
            "n": len(means),
        }
    entry["coverage_mean"] = statistics.fmean(run["risk"]["coverage_mean"] for run in runs)
    entry["processing_mean_seconds"] = statistics.fmean(
        run["risk"]["processing_mean_seconds"] for run in runs
    )
    latencies = [
        run["risk"]["cyber_latency_seconds"] for run in runs
        if run["risk"]["cyber_latency_seconds"] is not None
    ]
    entry["cyber_latency_seconds"] = statistics.fmean(latencies) if latencies else None
    entry["rcan_basis"] = runs[0]["risk"]["rcan_basis"] if runs else None
    return entry


def pearson(left, right):
    if len(left) < 3:
        return None
    mean_left = statistics.fmean(left)
    mean_right = statistics.fmean(right)
    numerator = sum((a - mean_left) * (b - mean_right) for a, b in zip(left, right))
    denominator = math.sqrt(
        sum((a - mean_left) ** 2 for a in left) * sum((b - mean_right) ** 2 for b in right)
    )
    if denominator == 0:
        return None
    return numerator / denominator


def correlations(results, runs_meta):
    pairs = (("rcan_used", "rcurv"), ("rcan_used", "rttc"), ("rcurv", "rttc"))
    per_condition = defaultdict(lambda: defaultdict(list))
    for meta in runs_meta:
        path = results / "risk" / f"{meta['run_id']}.jsonl"
        rows = [json.loads(line) for line in path.read_text().splitlines() if line]
        for left, right in pairs:
            left_values = [row[left] for row in rows if row[left] is not None and row[right] is not None]
            right_values = [row[right] for row in rows if row[left] is not None and row[right] is not None]
            value = pearson(left_values, right_values)
            if value is not None:
                per_condition[meta["condition"]][f"{left}~{right}"].append(value)
    return {
        condition: {
            key: statistics.fmean(values) for key, values in metrics.items() if values
        }
        for condition, metrics in per_condition.items()
    }


def sensitivity(results, primary_config, runs_meta, control_ids, lengths):
    presets = {}
    for preset_name in PRESETS:
        config = primary_config.with_preset(preset_name)
        per_condition = defaultdict(lambda: defaultdict(list))
        for meta in runs_meta:
            run = loader.load_run(loader.RESULTS / meta["phase"] / meta["run_id"])
            monitor, observations, _ = loader.build_monitor(config, run, control_ids, lengths)
            snapshots = [monitor.update(item) for item in observations]
            for name in ("cyber_index", "physical_index", "integrated_index"):
                values = [snapshot[name] for snapshot in snapshots if snapshot[name] is not None]
                if values:
                    per_condition[meta["condition"]][name].append(statistics.fmean(values))
        presets[preset_name] = {
            condition: {
                name: statistics.fmean(values) for name, values in metrics.items() if values
            }
            for condition, metrics in per_condition.items()
        }
    return presets


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, default=Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase6"))
    parser.add_argument("--calibration", type=Path, default=loader.CALIBRATION_PATH)
    args = parser.parse_args()

    payload = json.loads((args.results / "runs.json").read_text())
    runs = payload["runs"]
    config = loader.load_risk_config(args.calibration)
    _, control_ids, lengths, _ = loader.dbc_schema()

    by_condition = defaultdict(list)
    for run in runs:
        by_condition[run["condition"]].append(run)
    aggregate = {
        condition: aggregate_condition(selected)
        for condition, selected in sorted(by_condition.items())
    }

    analysis = {
        "config": payload["config"],
        "thresholds": {"alert": ALERT_THRESHOLD, "high": HIGH_THRESHOLD},
        "aggregate": aggregate,
        "correlations": correlations(args.results, runs),
        "sensitivity": sensitivity(args.results, config, runs, control_ids, lengths),
        "notes": [
            "coverage ratio counts available indicators among rCAN, rDEADLINE, rCURV and rTTC",
            "indices are partial when coverage is incomplete and are not renormalised",
            "ticks of one run are not statistically independent",
            "three repetitions are a functional validation, not a statistical estimate",
        ],
    }
    (args.results / "analysis.json").write_text(json.dumps(analysis, indent=2, sort_keys=True) + "\n")

    rows = []
    for condition, entry in aggregate.items():
        row = {"condition": condition, "n": entry["n"], "coverage": round(entry["coverage_mean"], 3)}
        for name in ("rcan_used", "rcan_common_raw", "rdeadline", "rcurv", "rttc", "cyber_index", "physical_index", "integrated_index"):
            value = entry.get(name)
            row[f"{name}_mean"] = None if not value else round(value["mean_of_means"], 4)
            row[f"{name}_max"] = None if not value else round(value["max"], 4)
        rows.append(row)
    csv_path = args.results / "analysis.csv"
    columns = list(rows[0].keys()) if rows else []
    csv_path.write_text("\n".join(
        [",".join(columns)] + [",".join("" if row[c] is None else str(row[c]) for c in columns) for row in rows]
    ) + "\n")
    print(json.dumps({
        condition: {
            "rcan_mean": entry["rcan_used"]["mean_of_means"] if entry.get("rcan_used") else None,
            "rcan_raw_mean": entry["rcan_common_raw"]["mean_of_means"] if entry.get("rcan_common_raw") else None,
            "rcurv_max": entry["rcurv"]["max"] if entry.get("rcurv") else None,
            "rttc_max": entry["rttc"]["max"] if entry.get("rttc") else None,
            "cyber_mean": entry["cyber_index"]["mean_of_means"] if entry.get("cyber_index") else None,
            "physical_mean": entry["physical_index"]["mean_of_means"] if entry.get("physical_index") else None,
            "integrated_mean": entry["integrated_index"]["mean_of_means"] if entry.get("integrated_index") else None,
            "coverage": entry["coverage_mean"],
        }
        for condition, entry in aggregate.items()
    }, indent=2, sort_keys=True))
    print(f"wrote {args.results / 'analysis.json'} and {csv_path}")


if __name__ == "__main__":
    main()
