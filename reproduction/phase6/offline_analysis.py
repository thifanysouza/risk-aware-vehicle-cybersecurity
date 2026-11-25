#!/usr/bin/env python3
"""Causal offline risk evaluation over the official Phase 3-5 runs."""

import argparse
import glob
import hashlib
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from reproduction.phase6 import loader

PHASE_CONDITIONS = {
    "phase3": [f"S03-E0{index}" for index in range(1, 6)],
    "phase4": [f"S04-E{index:02d}" for index in range(6, 12)],
    "phase5": [f"S05-E{index:02d}" for index in range(12, 18)],
}
INDICATORS = (
    "rcan_used", "rcan_used_raw", "rcan_common", "rcan_common_raw", "rcan_enriched", "rcan_enriched_raw",
    "rdeadline", "rcurv", "rttc",
    "cyber_index", "physical_index", "integrated_index",
)


def trapezoid_area(times, values):
    area = 0.0
    for index in range(1, len(values)):
        dt = times[index] - times[index - 1]
        area += 0.5 * (values[index] + values[index - 1]) * dt
    return area


def summarise_run(snapshots):
    times = [snapshot["simulation_time"] for snapshot in snapshots]
    duration = times[-1] - times[0] if len(times) > 1 else 0.0
    metrics = {}
    for name in INDICATORS:
        values = [(time, snapshot[name]) for time, snapshot in zip(times, snapshots) if snapshot[name] is not None]
        if not values:
            metrics[name] = None
            continue
        series = [value for _, value in values]
        sorted_values = sorted(series)
        area = trapezoid_area([time for time, _ in values], series)
        metrics[name] = {
            "mean": statistics.fmean(series),
            "max": max(series),
            "p95": sorted_values[min(len(sorted_values) - 1, int(0.95 * (len(sorted_values) - 1)))],
            "area": area,
            "area_per_second": area / duration if duration > 0 else None,
            "seconds_above_0_3": sum(
                1 for value in series if value >= 0.3
            ) * 0.05,
            "seconds_above_0_5": sum(
                1 for value in series if value >= 0.5
            ) * 0.05,
            "samples": len(series),
        }
    coverage = [snapshot["coverage"]["ratio"] for snapshot in snapshots]
    processing = [snapshot["processing_seconds"] for snapshot in snapshots]
    first_evidence = next(
        (
            snapshot["simulation_time"] for snapshot in snapshots
            if snapshot["evidence"]["can_events_enriched"] > 0
        ),
        None,
    )
    first_cyber_elevation = next(
        (
            snapshot["simulation_time"] for snapshot in snapshots
            if snapshot["rcan_used"] is not None and snapshot["rcan_used"] >= 0.1
        ),
        None,
    )
    first_physical_elevation = next(
        (
            snapshot["simulation_time"] for snapshot in snapshots
            if (snapshot["physical_index"] or 0.0) >= 0.3
        ),
        None,
    )
    return {
        "duration_seconds": duration,
        "ticks": len(snapshots),
        "coverage_mean": statistics.fmean(coverage),
        "coverage_min": min(coverage),
        "processing_mean_seconds": statistics.fmean(processing),
        "processing_p95_seconds": sorted(processing)[min(len(processing) - 1, int(0.95 * (len(processing) - 1)))],
        "rcan_basis": snapshots[0]["rcan_basis"] if snapshots else None,
        "first_can_evidence_seconds": first_evidence,
        "first_cyber_elevation_seconds": first_cyber_elevation,
        "cyber_latency_seconds": (
            first_cyber_elevation - first_evidence
            if first_evidence is not None and first_cyber_elevation is not None else None
        ),
        "first_physical_elevation_seconds": first_physical_elevation,
        "indicators": metrics,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, default=Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase6"))
    parser.add_argument("--calibration", type=Path, default=loader.CALIBRATION_PATH)
    args = parser.parse_args()

    config = loader.load_risk_config(args.calibration)
    _, control_ids, lengths, _ = loader.dbc_schema()
    output = args.results / "risk"
    output.mkdir(parents=True, exist_ok=True)

    runs = []
    for phase, conditions in PHASE_CONDITIONS.items():
        for condition in conditions:
            for run_dir in sorted(glob.glob(str(loader.RESULTS / phase / f"{condition}-r0[1-3]-*"))):
                run_dir = Path(run_dir)
                run = loader.load_run(run_dir)
                monitor, observations, audit = loader.build_monitor(config, run, control_ids, lengths)
                snapshots = [monitor.update(observation) for observation in observations]
                summary = summarise_run(snapshots)
                run_id = run["manifest"]["run_id"]
                with (output / f"{run_id}.jsonl").open("w") as handle:
                    for snapshot in snapshots:
                        handle.write(json.dumps(snapshot, sort_keys=True) + "\n")
                runs.append({
                    "run_id": run_id,
                    "phase": phase,
                    "condition": run["manifest"].get("condition"),
                    "repetition": run["manifest"].get("repetition"),
                    "scenario": run["manifest"].get("scenario_id"),
                    "manifest_sha256": hashlib.sha256(
                        (run_dir / "manifest.json").read_bytes()
                    ).hexdigest(),
                    "ids_replay": audit,
                    "risk": summary,
                })
                print(f"{run_id}: coverage={summary['coverage_mean']:.2f} "
                      f"rcan_max={(summary['indicators']['rcan_used'] or {}).get('max')} "
                      f"physical_max={(summary['indicators']['physical_index'] or {}).get('max')}")

    payload = {
        "generated_from": str(loader.RESULTS),
        "config": config.to_dict(),
        "runs": runs,
    }
    (args.results / "runs.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(f"wrote {len(runs)} runs and {args.results / 'runs.json'}")


if __name__ == "__main__":
    main()
