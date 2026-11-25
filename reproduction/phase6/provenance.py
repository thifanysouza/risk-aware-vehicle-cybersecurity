#!/usr/bin/env python3
"""Write a verifiable provenance record for the Phase 6 offline evaluation."""

import argparse
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RESULTS = Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase6")


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git_state():
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(ROOT), text=True).strip()
    status = subprocess.check_output(["git", "status", "--porcelain"], cwd=str(ROOT), text=True)
    return {"head": head, "worktree_dirty": bool(status.strip())}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    args = parser.parse_args()

    runs_payload = json.loads((args.results / "runs.json").read_text())
    risk_files = sorted((args.results / "risk").glob("*.jsonl"))
    aggregate = hashlib.sha256()
    for path in risk_files:
        aggregate.update(path.name.encode())
        aggregate.update(path.read_bytes())

    record = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "code": git_state(),
        "calibration_sha256": sha256(ROOT / "configs/risk/phase6_calibration.json"),
        "runs_json_sha256": sha256(args.results / "runs.json"),
        "analysis_json_sha256": sha256(args.results / "analysis.json"),
        "analysis_csv_sha256": sha256(args.results / "analysis.csv"),
        "risk_files": len(risk_files),
        "risk_aggregate_sha256": aggregate.hexdigest(),
        "figures": sorted(path.name for path in (args.results / "figures").glob("fig*.png")),
        "input_runs": {
            run["run_id"]: run["manifest_sha256"] for run in runs_payload["runs"]
        },
        "thresholds": {"alert": 0.3, "high": 0.5},
        "note": "risk/<run_id>.jsonl contains no ground-truth labels",
    }
    path = args.results / "PROVENANCE.json"
    path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: record[key] for key in (
        "generated_utc", "code", "calibration_sha256", "risk_files",
        "risk_aggregate_sha256", "analysis_json_sha256",
    )}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
