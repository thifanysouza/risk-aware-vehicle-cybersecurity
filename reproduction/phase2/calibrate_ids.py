#!/usr/bin/env python3
"""Calibrate on legitimate runs and evaluate on distinct legitimate runs."""

import argparse
import contextlib
import io
import json
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from defense.id_time_intrusion_detection import IdTimeIntrusionDetection
from experimental.calibration import calibrate_runs


def load_can(run_dir):
    manifest = json.loads((run_dir / "manifest.json").read_text())
    records = []
    for line in (run_dir / "events.jsonl").read_text().splitlines():
        record = json.loads(line)
        if record["event_type"] == "can_rx":
            records.append(record)
    return manifest["run_id"], records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--calibration-runs", type=Path, nargs="+", required=True)
    parser.add_argument("--validation-runs", type=Path, nargs="+", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    calibration_ids = set()
    calibration_record_runs = []
    for run in args.calibration_runs:
        run_id, records = load_can(run)
        calibration_ids.add(run_id)
        calibration_record_runs.append(records)
    validation_ids = set()
    validation_records = []
    for run in args.validation_runs:
        run_id, records = load_can(run)
        validation_ids.add(run_id)
        validation_records.extend(records)
    if calibration_ids & validation_ids:
        raise ValueError("calibration and validation runs must be disjoint")

    statistics = calibrate_runs(calibration_record_runs, minimum_intervals=10)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(statistics, indent=2, sort_keys=True) + "\n")

    detector = IdTimeIntrusionDetection()
    with contextlib.redirect_stdout(io.StringIO()):
        detector.load(args.output)
    alerts = Counter()
    totals = Counter()
    for record in validation_records:
        can_id = int(record["can_id"])
        totals[can_id] += 1
        before = sum(detector.intrusion_counter.values())
        message = SimpleNamespace(
            arbitration_id=can_id,
            timestamp=float(record["socketcan_timestamp"]),
        )
        with contextlib.redirect_stdout(io.StringIO()):
            detector.run(message)
        alerts[can_id] += sum(detector.intrusion_counter.values()) > before
    total = sum(totals.values())
    report = {
        "calibration_run_ids": sorted(calibration_ids),
        "validation_run_ids": sorted(validation_ids),
        "unit": "message",
        "validation_messages": total,
        "false_positives": sum(alerts.values()),
        "false_positive_rate": sum(alerts.values()) / total if total else None,
        "by_can_id": {
            f"{can_id:X}": {
                "messages": totals[can_id],
                "false_positives": alerts[can_id],
                "false_positive_rate": alerts[can_id] / totals[can_id],
            }
            for can_id in sorted(totals)
        },
    }
    report_path = args.output.with_name(args.output.stem + "-validation.json")
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
