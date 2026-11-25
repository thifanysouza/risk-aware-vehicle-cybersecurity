#!/usr/bin/env python3
"""Fit Phase 6 risk parameters on legitimate runs only."""

import argparse
import glob
import hashlib
import json
import math
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from reproduction.phase6 import loader
from experimental.risk.configuration import RiskConfig
from experimental.risk.indicators import in_path_ttc


CALIBRATION_PATTERNS = (
    "phase2/S01-r04-*",
    "phase2/S01-r05-*",
    "phase2/S02-r01-*",
)
VALIDATION_PATTERNS = (
    "phase2/S01-r06-*",
    "phase2/S02-r02-*",
    "phase2/S02-r03-*",
)

REFERENCES = {
    "rail_repository": "https://github.com/dawoodwasif/RAIL",
    "rail_file": "scripts/utils/iri_calculator.py",
    "rail_file_sha256": "1fe98bee85519f71b67b340c3b2597b94ec93fe01bc8b5d8f32f651ebf9252e1",
    "rail_paper": "https://www.usenix.org/conference/vehiclesec26/presentation/wasif-rail",
    "rail_preprint": "https://arxiv.org/html/2601.11781v1",
    "sok": "https://arxiv.org/html/2510.02960v5",
    "retrieved_utc": "2026-11-25",
}


def find_run(pattern):
    matches = sorted(glob.glob(str(loader.RESULTS / pattern)))
    if not matches:
        raise SystemExit(f"run not found: {pattern}")
    return Path(matches[0])


def curvature_fit(run, stable_seconds=0.3):
    pairs = []
    gated = []
    states = sorted(run["states"], key=lambda row: row["simulation_frame"])
    intended = {
        row["simulation_frame"]: row["intended_control"]
        for row in run["events"] if row.get("event_type") == "intended_control"
    }
    imu = {row["sensor_data"]["frame"]: row["sensor_data"] for row in run["imu"]}
    previous = None
    changed_at = None
    for state_row in states:
        frame = state_row["simulation_frame"]
        time_value = state_row["simulation_time"]
        command = intended.get(frame)
        if command is None:
            continue
        steer = float(command["steer"])
        if previous is None or abs(steer - previous) > 1e-9:
            changed_at = time_value
        previous = steer
        sample = imu.get(frame)
        if sample is None:
            continue
        speed = float(state_row["vehicle_state"]["speed"])
        if speed <= 1.0 or abs(steer) <= 0.02:
            continue
        observed = float(sample["gyroscope"]["z"]) / speed
        pairs.append((steer, observed))
        if changed_at is not None and time_value - changed_at >= stable_seconds:
            gated.append((steer, observed))
    return pairs, gated


def deadline_stats(run):
    frames = {row["simulation_frame"]: index for index, row in enumerate(run["states"])}
    _, control_ids, _, periods = loader.dbc_schema()
    last = {}
    max_age = {}
    for row in sorted(
        (item for item in run["events"] if item.get("event_type") == "can_rx"),
        key=lambda item: item.get("socketcan_timestamp") or 0.0,
    ):
        can_id = int(row["can_id"])
        if can_id not in control_ids:
            continue
        index = frames.get(row.get("simulation_frame"))
        if index is None:
            continue
        if can_id in last:
            age = (index - last[can_id]) * 0.05
            max_age[can_id] = max(max_age.get(can_id, 0.0), age)
        last[can_id] = index
    return {
        "max_age_seconds": max(max_age.values()) if max_age else None,
        "per_id": {str(key): value for key, value in max_age.items()},
    }


def ttc_stats(run, config):
    values = []
    no_obstacle = 0
    for row in run["radar"]:
        ttc, evidence = in_path_ttc(row["sensor_data"]["detections"], config)
        if ttc is None:
            no_obstacle += 1
        else:
            values.append(ttc)
    values.sort()
    return {
        "samples": len(run["radar"]),
        "no_obstacle": no_obstacle,
        "ttc_p50": values[len(values) // 2] if values else None,
        "ttc_p05": values[int(0.05 * len(values))] if values else None,
        "ttc_min": values[0] if values else None,
    }


def summarise(monitor, observations):
    snapshots = [monitor.update(observation) for observation in observations]
    def values(name):
        return [snapshot[name] for snapshot in snapshots if snapshot[name] is not None]
    return {
        "ticks": len(snapshots),
        "rcan_common_mean": statistics.fmean(s["rcan_common"] for s in snapshots),
        "rcan_common_max": max(s["rcan_common"] for s in snapshots),
        "rcan_enriched_mean": statistics.fmean(
            s["rcan_enriched"] for s in snapshots if s["rcan_enriched"] is not None
        ) if any(s["rcan_enriched"] is not None for s in snapshots) else None,
        "rdeadline_mean": statistics.fmean(values("rdeadline")) if values("rdeadline") else None,
        "rdeadline_max": max(values("rdeadline")) if values("rdeadline") else None,
        "rcurv_mean": statistics.fmean(values("rcurv")) if values("rcurv") else None,
        "rcurv_max": max(values("rcurv")) if values("rcurv") else None,
        "rttc_mean": statistics.fmean(values("rttc")) if values("rttc") else None,
        "rttc_max": max(values("rttc")) if values("rttc") else None,
        "integrated_mean": statistics.fmean(values("integrated_index")) if values("integrated_index") else None,
        "integrated_max": max(values("integrated_index")) if values("integrated_index") else None,
        "coverage_mean": statistics.fmean(s["coverage"]["ratio"] for s in snapshots),
        "processing_mean_seconds": statistics.fmean(s["processing_seconds"] for s in snapshots),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=loader.CALIBRATION_PATH)
    args = parser.parse_args()

    calibration_runs = [find_run(pattern) for pattern in CALIBRATION_PATTERNS]
    validation_runs = [find_run(pattern) for pattern in VALIDATION_PATTERNS]

    pairs = []
    gated = []
    for run_dir in calibration_runs:
        run_pairs, run_gated = curvature_fit(loader.load_run(run_dir))
        pairs.extend(run_pairs)
        gated.extend(run_gated)
    if len(pairs) < 10 or len(gated) < 10:
        raise SystemExit("not enough curvature samples for calibration")
    denominator = sum(steer * steer for steer, _ in pairs)
    k = sum(steer * observed for steer, observed in pairs) / denominator
    residuals = sorted(abs(k * steer - observed) for steer, observed in gated)
    residual_p99 = residuals[min(len(residuals) - 1, int(0.99 * (len(residuals) - 1)))]
    residual_max = residuals[-1]
    # A-priori physical scale: 0.08 1/m is a 12.5 m radius difference,
    # roughly 0.24 steering units at k=0.336. It is not fitted to attacks and
    # is about 3.5x the largest legitimate steady-state residual observed.
    kappa_max = 0.08

    provisional = RiskConfig(
        curvature_k=k,
        curvature_kappa_max=kappa_max,
        reference_privileged=True,
    ).validate()

    _, control_ids, lengths, _ = loader.dbc_schema()
    ids_baseline = {}
    deadline = {}
    ttc = {}
    for run_dir in calibration_runs:
        run = loader.load_run(run_dir)
        ids_baseline[run_dir.name] = sum(
            1 for value in loader.offline_ids_alerts(run["events"]).values()
            if value.get("alert")
        )
        deadline[run_dir.name] = deadline_stats(run)
        ttc[run_dir.name] = ttc_stats(run, provisional)

    validation = {}
    for run_dir in validation_runs:
        run = loader.load_run(run_dir)
        monitor, observations, replay = loader.build_monitor(
            provisional, run, control_ids, lengths
        )
        validation[run_dir.name] = {
            **summarise(monitor, observations),
            "ids_replay": replay,
        }

    config = RiskConfig(
        version="phase6-v1",
        can_window_seconds=1.0,
        can_scale=2.0,
        deadline_factor=3.0,
        curvature_min_speed=0.5,
        curvature_stable_seconds=0.3,
        curvature_k=k,
        curvature_kappa_max=kappa_max,
        ttc_tau=2.0,
        ttc_azimuth_limit=0.35,
        ttc_lateral_limit_m=1.5,
        ttc_min_closing_mps=0.5,
        ttc_min_depth_m=0.5,
        reference_privileged=True,
    ).validate()

    payload = {
        "references": REFERENCES,
        "config": config.to_dict(),
        "calibration": {
            "curvature_samples": len(pairs),
            "curvature_gated_samples": len(gated),
            "curvature_k": k,
            "residual_p99": residual_p99,
            "residual_max": residual_max,
            "kappa_max": kappa_max,
            "ids_alerts": ids_baseline,
            "deadline": deadline,
            "ttc": ttc,
        },
        "validation": validation,
        "splits": {
            "calibration": [path.name for path in calibration_runs],
            "validation": [path.name for path in validation_runs],
            "evaluation": "official r01-r03 runs of phases 3-5, never used for fitting",
        },
        "run_manifest_sha256": {
            path.name: hashlib.sha256((path / "manifest.json").read_bytes()).hexdigest()
            for path in calibration_runs + validation_runs
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "curvature_k": k,
        "residual_p99": residual_p99,
        "residual_max": residual_max,
        "kappa_max": kappa_max,
        "ids_alerts": ids_baseline,
        "validation": {
            name: {
                "rcan_common_max": value["rcan_common_max"],
                "rcurv_max": value["rcurv_max"],
                "rttc_max": value["rttc_max"],
                "integrated_max": value["integrated_max"],
            }
            for name, value in validation.items()
        },
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
