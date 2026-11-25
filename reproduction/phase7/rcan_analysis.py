#!/usr/bin/env python3
"""Phase 7 Stage A: characterise rCAN evidence and false positives."""

import argparse
import glob
import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from reproduction.phase6 import loader
from experimental.risk.indicators import classify_reason

PHASE_CONDITIONS = {
    "phase3": [f"S03-E0{index}" for index in range(1, 6)],
    "phase4": [f"S04-E{index:02d}" for index in range(6, 12)],
    "phase5": [f"S05-E{index:02d}" for index in range(12, 18)],
}


def episodes(values, threshold=0.1, tick=0.05):
    active = False
    start = None
    result = []
    for index, value in enumerate(values):
        if value >= threshold and not active:
            active = True
            start = index
        elif value < threshold and active:
            result.append((start, index - 1, (index - start) * tick))
            active = False
    if active:
        result.append((start, len(values) - 1, (len(values) - start) * tick))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, default=Path("/mnt/yes-carla/risk-aware-cybersecurity/results"))
    parser.add_argument("--output", type=Path, default=Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase7/rcan_analysis.json"))
    args = parser.parse_args()

    records = []
    for phase, conditions in PHASE_CONDITIONS.items():
        for condition in conditions:
            for run_dir in sorted(glob.glob(str(args.results / phase / f"{condition}-r0[1-3]-*"))):
                run_dir = Path(run_dir)
                run = loader.load_run(run_dir)
                alerts = loader.offline_ids_alerts(run["events"])
                emissions = {row["emission_id"]: row for row in run["truth"] if row.get("event_type") == "emission_truth"}
                can_rx = [row for row in run["events"] if row.get("event_type") == "can_rx"]
                families = Counter()
                service_alerts = 0
                for row in can_rx:
                    info = alerts.get(row["event_id"], {})
                    if not info.get("alert"):
                        continue
                    can_id = int(row["can_id"])
                    if info.get("unknown_id") and can_id in (0x610, 0x611):
                        service_alerts += 1
                    else:
                        families["ids_control"] += 1
                for row in run["events"]:
                    if row.get("event_type") in ("validation_decision", "access_decision", "admission_decision") and not row.get("accepted"):
                        reason = row.get("rejection_reason") or row.get("reason")
                        family = classify_reason(reason)
                        if family:
                            families[family] += 1
                structural = sum(
                    1 for row in can_rx if loader.structural_flag(row, loader.dbc_schema()[2])
                )
                families["structural"] = structural
                risk_path = args.results / "phase6" / "risk" / f"{run['manifest']['run_id']}.jsonl"
                snapshots = [json.loads(line) for line in risk_path.read_text().splitlines() if line]
                used = [row["rcan_used"] for row in snapshots]
                raw = [row["rcan_used_raw"] for row in snapshots]
                used_episodes = episodes(used)
                raw_episodes = episodes(raw)
                records.append({
                    "run_id": run["manifest"]["run_id"],
                    "phase": phase,
                    "condition": condition,
                    "repetition": run["manifest"].get("repetition"),
                    "families": dict(families),
                    "service_alerts": service_alerts,
                    "used_max": max(used),
                    "raw_max": max(raw),
                    "used_episodes": len(used_episodes),
                    "used_persistent_episodes": sum(1 for _, _, duration in used_episodes if duration >= 0.3),
                    "used_isolated_episodes": sum(1 for _, _, duration in used_episodes if duration < 0.3),
                    "used_longest_seconds": max((duration for _, _, duration in used_episodes), default=0.0),
                    "raw_episodes": len(raw_episodes),
                    "raw_longest_seconds": max((duration for _, _, duration in raw_episodes), default=0.0),
                    "used_seconds_above_0_3": sum(1 for value in used if value >= 0.3) * 0.05,
                })

    by_condition = defaultdict(list)
    for record in records:
        by_condition[record["condition"]].append(record)
    summary = {}
    for condition, items in sorted(by_condition.items()):
        summary[condition] = {
            "n": len(items),
            "runs_with_used_alerts": sum(1 for item in items if item["used_max"] > 0),
            "mean_used_max": statistics.fmean(item["used_max"] for item in items),
            "mean_raw_max": statistics.fmean(item["raw_max"] for item in items),
            "mean_persistent_episodes": statistics.fmean(item["used_persistent_episodes"] for item in items),
            "mean_isolated_episodes": statistics.fmean(item["used_isolated_episodes"] for item in items),
            "mean_families": {
                name: statistics.fmean(item["families"].get(name, 0) for item in items)
                for name in ("ids_control", "structural", "authentication", "policy")
            },
            "mean_service_alerts": statistics.fmean(item["service_alerts"] for item in items),
        }
    payload = {
        "definition": {
            "threshold": 0.1,
            "tick_seconds": 0.05,
            "isolated": "episode shorter than 0.3 s",
            "persistent": "episode of at least 0.3 s",
        },
        "summary": summary,
        "runs": records,
        "false_positive_runs": [
            record for record in records
            if record["condition"] in ("E05", "E06", "E11", "E12") and record["used_max"] >= 0.3
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
