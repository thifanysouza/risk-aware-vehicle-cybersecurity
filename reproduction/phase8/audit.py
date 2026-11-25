#!/usr/bin/env python3
"""Phase 8 provenance audit of Phases 3-7 artifacts."""

import argparse
import hashlib
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

RESULTS = Path("/mnt/yes-carla/risk-aware-cybersecurity/results")
PHASES = {
    "phase3": [f"S03-E0{index}" for index in range(1, 6)],
    "phase4": [f"S04-E{index:02d}" for index in range(6, 12)],
    "phase5": [f"S05-E{index:02d}" for index in range(12, 18)],
    "phase7": [f"S03-M0{index}" for index in range(1, 7)],
}
KEY_FILES = (
    "experimental/mitigation/reference.py",
    "experimental/mitigation/policies.py",
    "experimental/mitigation/authority.py",
    "experimental/mitigation/shields.py",
    "experimental/mitigation/safety_constraints.py",
    "experimental/mitigation/response_manager.py",
    "experimental/risk/configuration.py",
    "experimental/risk/indicators.py",
    "experimental/risk/aggregation.py",
    "experimental/risk/monitor.py",
    "experimental/authentication.py",
    "experimental/control.py",
    "reproduction/phase7/run_mitigation_experiment.py",
    "configs/experiments/S03.json",
    "configs/experiments/S03_replay.json",
    "configs/experiments/S06.json",
    "configs/risk/phase6_calibration.json",
    "configs/ids/phase2_temporal_20hz.json",
    "data/carla.dbc",
)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git_show(ref, path):
    return subprocess.check_output(["git", "show", f"{ref}:{path}"], cwd=str(ROOT))


def audit_phase(phase, conditions):
    runs = []
    for condition in conditions:
        for path in sorted((RESULTS / phase).glob(f"{condition}-r*")):
            if not (path / "manifest.json").exists():
                continue
            manifest = json.loads((path / "manifest.json").read_text())
            summary = json.loads((path / "summary.json").read_text())
            problems = []
            checksum_file = path / "SHA256SUMS"
            if not checksum_file.exists():
                problems.append("missing_checksums")
            else:
                for line in checksum_file.read_text().splitlines():
                    digest, relative = line.split("  ", 1)
                    if sha(path / relative) != digest:
                        problems.append(f"checksum:{relative}")
            if summary.get("status") != "complete":
                problems.append(f"status:{summary.get('status')}")
            if manifest.get("run_id") != summary.get("run_id"):
                problems.append("run_id_mismatch")
            provenance = summary.get("provenance_counts") or {}
            if provenance.get("ambiguous") or provenance.get("unknown"):
                problems.append("ambiguous_provenance")
            runs.append({
                "run_id": manifest.get("run_id"),
                "condition": manifest.get("condition") or condition,
                "repetition": manifest.get("repetition"),
                "scenario": manifest.get("scenario_id"),
                "code": manifest.get("code"),
                "config_sha256": manifest.get("config_sha256"),
                "executor_sha256": manifest.get("executor_sha256"),
                "problems": problems,
                "official": int(manifest.get("repetition", 0)) > 0,
            })
    return runs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase8/provenance"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    phases = {}
    all_ids = []
    for phase, conditions in PHASES.items():
        runs = audit_phase(phase, conditions)
        all_ids.extend(run["run_id"] for run in runs if run["run_id"])
        phases[phase] = {
            "runs": len(runs),
            "official": sum(1 for run in runs if run["official"]),
            "smoke": sum(1 for run in runs if not run["official"]),
            "invalid": sum(1 for run in runs if run["problems"]),
            "conditions": dict(Counter(run["condition"] for run in runs)),
            "config_hashes": sorted({run["config_sha256"] for run in runs if run["config_sha256"]}),
            "code_heads": sorted({str((run["code"] or {}).get("head")) for run in runs}),
            "run_records": runs,
        }

    s06 = []
    for path in sorted((RESULTS / "phase7").glob("S06-r*")):
        if not (path / "summary.json").exists():
            continue
        summary = json.loads((path / "summary.json").read_text())
        manifest = json.loads((path / "manifest.json").read_text())
        s06.append({
            "run_id": summary.get("run_id"),
            "status": summary.get("status"),
            "repetition": manifest.get("repetition"),
            "code": manifest.get("code"),
        })
    all_ids.extend(item["run_id"] for item in s06 if item["run_id"])

    reconstruction = {}
    for path in KEY_FILES:
        committed = git_show("2f669da", path)
        current = (ROOT / path).read_bytes()
        reconstruction[path] = {
            "sha256": hashlib.sha256(current).hexdigest(),
            "identical_to_2f669da": committed == current,
        }
    changed = subprocess.check_output(
        ["git", "diff", "--name-only", "b1c2aa2", "2f669da"], cwd=str(ROOT), text=True
    ).splitlines()
    pip_freeze = subprocess.check_output(
        [str(ROOT / ".venv/bin/python"), "-m", "pip", "freeze"], text=True
    )

    payload = {
        "unique_run_ids": len(all_ids) == len(set(all_ids)),
        "total_run_ids": len(all_ids),
        "phases": phases,
        "phase7_s06": s06,
        "reconstruction": {
            "run_code_recorded": "b1c2aa2 with dirty tree",
            "frozen_code": "2f669da",
            "files_identical_to_freeze": all(item["identical_to_2f669da"] for item in reconstruction.values()),
            "files": reconstruction,
            "changed_between_b1c2aa2_and_2f669da": changed,
            "classification": (
                "exploratory with high-confidence reconstruction; manifests do not "
                "contain per-file hashes, so the exact runtime tree cannot be "
                "cryptographically proven"
            ),
        },
        "dependencies_sha256": hashlib.sha256(pip_freeze.encode()).hexdigest(),
        "dependencies": pip_freeze.splitlines(),
        "notes": [
            "historic manifests were not modified",
            "smoke runs (repetition 0) are counted separately from official runs",
            "phase 7 official total is 18 M runs plus 3 S06 runs",
        ],
    }
    (args.output / "provenance_audit.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n"
    )
    print(json.dumps({
        "unique_run_ids": payload["unique_run_ids"],
        "phases": {
            phase: {key: value for key, value in data.items() if key != "run_records"}
            for phase, data in phases.items()
        },
        "s06": len(s06),
        "reconstruction_identical": payload["reconstruction"]["files_identical_to_freeze"],
        "changed": changed,
        "dependencies_sha256": payload["dependencies_sha256"][:16],
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
