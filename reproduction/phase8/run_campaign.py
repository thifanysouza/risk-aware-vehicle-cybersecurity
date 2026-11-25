#!/usr/bin/env python3
"""Phase 8 blocked campaign: 10 blocks x M01-M06."""

import argparse
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experimental.replay import require_virtual_can

RESULTS = Path("/mnt/yes-carla/risk-aware-cybersecurity/results")
SOURCE = RESULTS / "phase7"
OUTPUT = RESULTS / "phase8" / "runs"
LOGS = RESULTS / "phase8" / "logs"
EXECUTOR = ROOT / "reproduction/phase7/run_mitigation_experiment.py"
CONDITIONS = ("M01", "M02", "M03", "M04", "M05", "M06")
EXPECTED = {
    "M01": {"replay": False, "authentication": False, "ids": False, "mitigation": False},
    "M02": {"replay": True, "authentication": False, "ids": True, "mitigation": False},
    "M03": {"replay": True, "authentication": True, "ids": False, "mitigation": False},
    "M04": {"replay": True, "authentication": False, "ids": False, "mitigation": True},
    "M05": {"replay": True, "authentication": True, "ids": False, "mitigation": True},
    "M06": {"replay": False, "authentication": False, "ids": False, "mitigation": True},
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def free_gib(path):
    return shutil.disk_usage(path).free / (1024 ** 3)


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line]


def validate(run_dir, condition):
    problems = []
    manifest = json.loads((run_dir / "manifest.json").read_text())
    summary = json.loads((run_dir / "summary.json").read_text())
    events = read_jsonl(run_dir / "events.jsonl")
    if summary.get("status") != "complete":
        problems.append("status")
    if manifest.get("run_id") != summary.get("run_id"):
        problems.append("run_id")
    checksums = run_dir / "SHA256SUMS"
    if not checksums.exists():
        problems.append("checksums_missing")
    else:
        for line in checksums.read_text().splitlines():
            digest, relative = line.split("  ", 1)
            if sha(run_dir / relative) != digest:
                problems.append(f"checksum:{relative}")
    counts = {}
    for row in events:
        counts[row["event_type"]] = counts.get(row["event_type"], 0) + 1
    for name in ("vehicle_state", "received_control", "control_applied"):
        if counts.get(name) != 160:
            problems.append(f"{name}_count")
    if summary.get("frames") != 160:
        problems.append("frames")
    for sensor in ("gnss", "imu", "radar"):
        if (summary.get("sensor_counts") or {}).get(sensor, 0) < 160:
            problems.append(f"sensor_{sensor}")
    if counts.get("sensor_missing", 0):
        problems.append("sensor_missing")
    features = manifest.get("condition_features") or {}
    for key, expected in EXPECTED[condition].items():
        if bool(features.get(key)) != expected:
            problems.append(f"feature_{key}")
    if EXPECTED[condition]["replay"] and summary.get("replay_events") != 6:
        problems.append("replay_events")
    if not EXPECTED[condition]["replay"] and summary.get("replay_events", 0) != 0:
        problems.append("unexpected_replay")
    overhead = summary.get("authentication_overhead") or {}
    if EXPECTED[condition]["authentication"] and overhead.get("additional_messages", 0) <= 0:
        problems.append("authentication_missing")
    if EXPECTED[condition]["mitigation"]:
        if counts.get("risk_mitigation", 0) != 160:
            problems.append("mitigation_count")
        reference_operational = sum(
            1 for row in events
            if row["event_type"] == "risk_mitigation"
            and row.get("reference_status") == "operational"
        )
        if reference_operational < 50:
            problems.append("reference_not_operational")
    wall = summary.get("wall_seconds")
    if wall is None or not 5.0 <= wall <= 30.0:
        problems.append("wall_seconds")
    if not 5.0 <= free_gib("/") <= 1000:
        problems.append("storage")
    return manifest, summary, problems


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--blocks", type=int, default=10)
    parser.add_argument("--interface", default="vcan0")
    parser.add_argument("--port", type=int, default=2000)
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args()

    require_virtual_can(args.interface)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    campaign_log = LOGS / f"campaign-{stamp}.log"
    executor_sha = sha(EXECUTOR)
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(ROOT), text=True).strip()
    status_dirty = bool(
        subprocess.check_output(["git", "status", "--porcelain"], cwd=str(ROOT), text=True).strip()
    )
    environment = dict(os.environ)
    environment.update({
        "TMPDIR": "/mnt/yes-carla/risk-aware-cybersecurity/temp",
        "MPLCONFIGDIR": "/mnt/yes-carla/risk-aware-cybersecurity/temp/mpl",
        "XDG_CACHE_HOME": "/mnt/yes-carla/risk-aware-cybersecurity/cache",
    })
    records = []

    def log(message):
        line = f"[{datetime.now(timezone.utc).isoformat()}] {message}"
        print(line, flush=True)
        with campaign_log.open("a") as handle:
            handle.write(line + "\n")

    log(f"campaign start blocks={args.blocks} head={head} dirty={status_dirty} executor={executor_sha[:12]}")
    for block in range(1, args.blocks + 1):
        order = list(CONDITIONS)
        random.Random(20261125 + block).shuffle(order)
        log(f"block {block:02d} order={order}")
        for position, condition in enumerate(order):
            repetition = 100 + block
            run_campaign_run(condition, repetition, block, position, order, executor_sha, head, environment, args, log, records)
        log(f"block {block:02d} complete")
    payload = {
        "code_head": head,
        "worktree_dirty": status_dirty,
        "executor_sha256": executor_sha,
        "block_seed_base": 20261125,
        "scenario_seed": 20261124,
        "blocks": args.blocks,
        "records": records,
    }
    (RESULTS / "phase8" / "campaign_manifest.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n"
    )
    valid = sum(1 for record in records if not record["problems"])
    log(f"campaign complete: {len(records)} runs, {valid} valid")


def run_campaign_run(condition, repetition, block, position, order, executor_sha, head, environment, args, log, records):
    command = [
        str(ROOT / ".venv/bin/python"), str(EXECUTOR),
        "--condition", condition, "--repetition", str(repetition),
        "--interface", args.interface, "--port", str(args.port),
    ]
    started = time.time()
    started_utc = datetime.now(timezone.utc).isoformat()
    try:
        process = subprocess.run(
            command, cwd=str(ROOT), env=environment,
            capture_output=True, text=True, timeout=args.timeout,
        )
    except subprocess.TimeoutExpired:
        log(f"FAILED {condition} block {block}: timeout")
        records.append({
            "block": block, "position": position, "order": order, "condition": condition,
            "run_id": None, "problems": ["timeout"], "started_utc": started_utc,
        })
        return
    if process.returncode != 0:
        log(f"FAILED {condition} block {block}: rc={process.returncode}")
        log(process.stderr[-2000:])
        records.append({
            "block": block, "position": position, "order": order, "condition": condition,
            "run_id": None, "problems": [f"returncode:{process.returncode}"],
            "started_utc": started_utc,
        })
        return
    candidates = sorted(SOURCE.glob(f"S03-{condition}-r{repetition:02d}-*"), key=lambda path: path.stat().st_mtime)
    candidates = [path for path in candidates if path.stat().st_mtime >= started - 1.0]
    if not candidates:
        log(f"FAILED {condition} block {block}: run dir not found")
        records.append({
            "block": block, "position": position, "order": order, "condition": condition,
            "run_id": None, "problems": ["run_dir_missing"], "started_utc": started_utc,
        })
        return
    run_dir = candidates[-1]
    manifest, summary, problems = validate(run_dir, condition)
    destination = OUTPUT / run_dir.name
    if destination.exists():
        problems.append("destination_exists")
    else:
        shutil.move(str(run_dir), str(destination))
    current_code = manifest.get("code") or {}
    if current_code.get("head") not in (None, head):
        problems.append("code_head_mismatch")
    record = {
        "block": block,
        "position": position,
        "order": order,
        "condition": condition,
        "repetition": repetition,
        "run_id": manifest.get("run_id"),
        "run_dir": str(destination),
        "seed_scenario": 20261124,
        "seed_order": 20261125 + block,
        "started_utc": started_utc,
        "duration_seconds": time.time() - started,
        "code_head": current_code.get("head"),
        "config_sha256": manifest.get("config_sha256"),
        "executor_sha256": executor_sha,
        "final_yaw_degree": summary.get("final_yaw_degree"),
        "final_state": summary.get("status"),
        "problems": problems,
    }
    records.append(record)
    log(f"{'ok' if not problems else 'INVALID'} {condition} block {block:02d} {manifest.get('run_id')} {problems}")


if __name__ == "__main__":
    main()
