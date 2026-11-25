#!/usr/bin/env python3
"""Provenance record for Phase 7 artifacts."""

import argparse
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase7")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, default=DEFAULT)
    args = parser.parse_args()
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(ROOT), text=True).strip()
    status = subprocess.check_output(["git", "status", "--porcelain"], cwd=str(ROOT), text=True)
    runs = {}
    for pattern in ("S03-M*-r0[1-3]-*", "S06-r0[1-3]-*"):
        for path in sorted(args.results.glob(pattern)):
            summary = path / "summary.json"
            if summary.exists():
                payload = json.loads(summary.read_text())
                runs[payload.get("run_id", path.name)] = {
                    "summary_sha256": sha(summary),
                    "condition": payload.get("condition") or "S06",
                    "status": payload.get("status"),
                }
    record = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "code": {"head": head, "worktree_dirty": bool(status.strip())},
        "code_commit_used_for_runs": "2f669da",
        "calibration_sha256": sha(ROOT / "configs/risk/phase6_calibration.json"),
        "analysis_sha256": sha(args.results / "analysis.json"),
        "offline_shadow_sha256": sha(args.results / "offline_shadow.json"),
        "rcan_analysis_sha256": sha(args.results / "rcan_analysis.json"),
        "figures": sorted(path.name for path in (args.results / "figures").glob("fig*.png")),
        "runs": runs,
        "note": "M runs used the phase 3 replay scenarios; S06 is a legitimate following scenario",
    }
    (args.results / "PROVENANCE.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: record[key] for key in (
        "generated_utc", "code", "analysis_sha256", "offline_shadow_sha256",
    )}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
