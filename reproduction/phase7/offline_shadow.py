#!/usr/bin/env python3
"""Phase 7 Stage C: offline shadow evaluation of the response manager."""

import argparse
import glob
import json
import statistics
import sys
from bisect import bisect_right
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from reproduction.phase6 import loader
from experimental.mitigation.reference import PRIVILEGED_ANALYSIS
from experimental.risk.indicators import classify_reason
from experimental.mitigation.response_manager import ResponseManager

PHASE_CONDITIONS = {
    "phase3": [f"S03-E0{index}" for index in range(1, 6)],
    "phase4": [f"S04-E{index:02d}" for index in range(6, 12)],
    "phase5": [f"S05-E{index:02d}" for index in range(12, 18)],
}
LEGIT_CONDITIONS = {"E01", "E05", "E06", "E10", "E12", "E16", "E17"}
PHYSICAL = {"LATERAL_PROTECTION", "LONGITUDINAL_PROTECTION", "FAIL_SAFE"}


def episodes(responses):
    result = []
    current = None
    start = None
    count = 0
    for index, response in enumerate(responses):
        if response != current:
            if current in PHYSICAL:
                result.append({"response": current, "start_index": start, "ticks": count})
            current = response
            start = index
            count = 1
        else:
            count += 1
    if current in PHYSICAL:
        result.append({"response": current, "start_index": start, "ticks": count})
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, default=Path("/mnt/yes-carla/risk-aware-cybersecurity/results"))
    parser.add_argument("--output", type=Path, default=Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase7"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "offline").mkdir(exist_ok=True)

    records = []
    for phase, conditions in PHASE_CONDITIONS.items():
        for condition in conditions:
            for run_dir in sorted(glob.glob(str(args.results / phase / f"{condition}-r0[1-3]-*"))):
                run_dir = Path(run_dir)
                run = loader.load_run(run_dir)
                run_id = run["manifest"]["run_id"]
                risk_path = args.results / "phase6" / "risk" / f"{run_id}.jsonl"
                snapshots = [json.loads(line) for line in risk_path.read_text().splitlines() if line]
                events = run["events"]
                applied = {
                    row["simulation_frame"]: row["applied_control"]
                    for row in events if row.get("event_type") == "control_applied"
                }
                intended = {
                    row["simulation_frame"]: row["intended_control"]
                    for row in events if row.get("event_type") == "intended_control"
                }
                features = run["manifest"].get("condition_features") or {}
                defense_state = {
                    "authentication": bool(
                        features.get("authentication") or features.get("access_control")
                    ),
                    "ids": bool(features.get("ids")),
                    "sessions": run["manifest"].get("scenario_id") == "S05",
                    "authorized_maintenance": condition == "E10",
                }
                frames = [snapshot["simulation_frame"] for snapshot in snapshots]
                families_by_tick = defaultdict(Counter)
                for row in events:
                    if row.get("event_type") not in (
                        "validation_decision", "access_decision", "admission_decision",
                    ) or row.get("accepted"):
                        continue
                    reason = row.get("rejection_reason") or row.get("reason")
                    family = classify_reason(reason)
                    if family and row.get("simulation_frame") is not None:
                        index = bisect_right(frames, int(row["simulation_frame"])) - 1
                        index = min(max(index, 0), len(frames) - 1)
                        for offset in range(20):
                            if index + offset < len(frames):
                                families_by_tick[index + offset][family] += 1
                manager = ResponseManager(longitudinal_enabled=False)
                current = None
                rows = []
                for tick_index, snapshot in enumerate(snapshots):
                    frame = snapshot["simulation_frame"]
                    nominal = applied.get(frame) or intended.get(frame) or current
                    if nominal is None:
                        nominal = {"steer": 0.0, "throttle": 0.0, "brake": 0.0}
                    if current is None:
                        current = dict(nominal)
                    reference = intended.get(frame)
                    risk_input = dict(snapshot)
                    risk_input["reference_status"] = PRIVILEGED_ANALYSIS
                    risk_input["evidence"] = dict(snapshot["evidence"])
                    risk_input["evidence"]["curvature"] = dict(
                        snapshot["evidence"].get("curvature", {})
                    )
                    risk_input["evidence"]["can_family_events"] = dict(
                        families_by_tick.get(tick_index, {})
                    )
                    if reference is not None:
                        risk_input["evidence"]["curvature"]["steer_reference"] = float(
                            reference["steer"]
                        )
                    output = manager.update(
                        risk_input, nominal, current, defense_state=defense_state, dt=0.05,
                        now=snapshot["simulation_time"],
                    )
                    current = output["final_control"]
                    rows.append({
                        "frame": frame,
                        "time": snapshot["simulation_time"],
                        "response": output["response"],
                        "reason": output["reason"],
                        "shadow": output["shadow"],
                        "alpha_lateral": output["alpha_lateral"],
                        "alpha_longitudinal": output["alpha_longitudinal"],
                        "suggested_alpha_lateral": output["suggested_alpha_lateral"],
                        "suggested_alpha_longitudinal": output["suggested_alpha_longitudinal"],
                        "rcan": snapshot["rcan_used"],
                        "rcurv": snapshot["rcurv"],
                        "rttc": snapshot["rttc"],
                        "rdeadline": snapshot["rdeadline"],
                        "nominal_steer": float(nominal["steer"]),
                        "final_steer": float(output["final_control"]["steer"]),
                    })
                with (args.output / "offline" / f"{run_id}.jsonl").open("w") as handle:
                    for row in rows:
                        handle.write(json.dumps(row, sort_keys=True) + "\n")
                responses = [row["response"] for row in rows]
                counts = Counter(responses)
                physical_episodes = episodes(responses)
                records.append({
                    "run_id": run_id,
                    "condition": condition,
                    "phase": phase,
                    "repetition": run["manifest"].get("repetition"),
                    "counts": dict(counts),
                    "physical_episodes": physical_episodes,
                    "physical_ticks": sum(
                        1 for row in rows if row["response"] in PHYSICAL
                    ),
                    "max_suggested_lateral": max(
                        (row["suggested_alpha_lateral"] for row in rows), default=0.0
                    ),
                    "max_suggested_longitudinal": max(
                        (row["suggested_alpha_longitudinal"] for row in rows), default=0.0
                    ),
                    "legit_condition": condition in LEGIT_CONDITIONS,
                    "unnecessary_physical_episodes": (
                        len(physical_episodes) if condition in LEGIT_CONDITIONS else 0
                    ),
                })

    by_condition = defaultdict(list)
    for record in records:
        by_condition[record["condition"]].append(record)
    summary = {}
    for condition, items in sorted(by_condition.items()):
        summary[condition] = {
            "n": len(items),
            "mean_physical_ticks": statistics.fmean(item["physical_ticks"] for item in items),
            "runs_with_physical": sum(1 for item in items if item["physical_ticks"] > 0),
            "mean_unnecessary_episodes": statistics.fmean(
                item["unnecessary_physical_episodes"] for item in items
            ),
            "responses": {
                name: statistics.fmean(item["counts"].get(name, 0) for item in items)
                for name in (
                    "NOMINAL", "CYBER_ALERT", "AVAILABILITY_RESPONSE",
                    "LATERAL_PROTECTION", "LONGITUDINAL_PROTECTION", "FAIL_SAFE",
                )
            },
        }
    payload = {
        "mode": "shadow",
        "reference_status": PRIVILEGED_ANALYSIS,
        "note": "physical responses are suggestions only; alpha is forced to zero",
        "summary": summary,
        "runs": records,
    }
    (args.output / "offline_shadow.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n"
    )
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
