#!/usr/bin/env python3
"""Run the official Phase 3 campaign: E01-E05, three repetitions each.

The campaign runs one condition at a time and verifies the artifacts of every
run before starting the next condition. A failure stops the campaign and
preserves everything already produced; invalid runs are never deleted.
"""

import argparse
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experimental.replay import require_virtual_can  # noqa: E402

RESULTS = Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase3")
LOGS = Path("/mnt/yes-carla/risk-aware-cybersecurity/logs/phase3")
EXECUTOR = ROOT / "reproduction/phase3/run_replay_experiment.py"
CONDITIONS = ("E01", "E02", "E03", "E04", "E05")
MIN_FREE_GIB = 5.0


def free_gib(path):
    usage = shutil.disk_usage(path)
    return usage.free / (1024 ** 3)


def port_open(host, port):
    import socket

    try:
        with socket.create_connection((host, port), timeout=2.0):
            return True
    except OSError:
        return False


def verify_run(run_dir):
    problems = []
    if not (run_dir / "summary.json").exists():
        return ["missing_summary"]
    summary = json.loads((run_dir / "summary.json").read_text())
    if summary.get("status") != "complete":
        problems.append(f"status:{summary.get('status')}")
    manifest = json.loads((run_dir / "manifest.json").read_text())
    if manifest.get("code", {}).get("head") is None:
        problems.append("missing_code_head")
    checksums = run_dir / "SHA256SUMS"
    if not checksums.exists():
        problems.append("missing_checksums")
        return problems
    for line in checksums.read_text().splitlines():
        digest, relative = line.split("  ", 1)
        if hashlib.sha256((run_dir / relative).read_bytes()).hexdigest() != digest:
            problems.append(f"checksum:{relative}")
    return problems


def latest_run(condition, repetition, started_at):
    candidates = sorted(
        RESULTS.glob(f"S03-{condition}-r{repetition:02d}-*"),
        key=lambda path: path.stat().st_mtime,
    )
    fresh = [path for path in candidates if path.stat().st_mtime >= started_at - 1.0]
    return fresh[-1] if fresh else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--conditions", nargs="+", default=list(CONDITIONS))
    parser.add_argument("--repetitions", nargs="+", type=int, default=[1, 2, 3])
    parser.add_argument("--interface", default="vcan0")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=2000)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    require_virtual_can(args.interface)
    if not port_open(args.host, args.port):
        raise SystemExit(f"CARLA RPC port {args.port} is closed")
    if free_gib("/") < MIN_FREE_GIB:
        raise SystemExit(f"root filesystem below {MIN_FREE_GIB:g} GiB free")

    LOGS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    campaign_log = LOGS / f"campaign-{stamp}.log"
    environment = dict(os.environ)
    environment.update({
        "TMPDIR": "/mnt/yes-carla/risk-aware-cybersecurity/temp",
        "MPLCONFIGDIR": "/mnt/yes-carla/risk-aware-cybersecurity/temp/mpl",
        "XDG_CACHE_HOME": "/mnt/yes-carla/risk-aware-cybersecurity/cache",
    })

    def log(message):
        line = f"[{datetime.now(timezone.utc).isoformat()}] {message}"
        print(line, flush=True)
        with campaign_log.open("a") as handle:
            handle.write(line + "\n")

    log(f"campaign start: conditions={args.conditions} repetitions={args.repetitions}")
    log(f"free root={free_gib('/'):.2f} GiB free hdd={free_gib('/mnt/yes-carla'):.2f} GiB")

    completed = []
    for condition in args.conditions:
        for repetition in args.repetitions:
            command = [
                str(ROOT / ".venv/bin/python"), str(EXECUTOR),
                "--condition", condition,
                "--repetition", str(repetition),
                "--interface", args.interface,
                "--host", args.host,
                "--port", str(args.port),
            ]
            log(f"start {condition} r{repetition:02d}: {' '.join(command)}")
            if args.dry_run:
                log("dry-run: not executed")
                continue
            started = time.time()
            try:
                completed_process = subprocess.run(
                    command, cwd=str(ROOT), env=environment,
                    capture_output=True, text=True, timeout=args.timeout,
                )
            except subprocess.TimeoutExpired:
                log(f"FAILED {condition} r{repetition:02d}: timeout after {args.timeout}s")
                raise SystemExit(2)
            if completed_process.returncode != 0:
                log(f"FAILED {condition} r{repetition:02d}: returncode {completed_process.returncode}")
                log(completed_process.stdout[-4000:])
                log(completed_process.stderr[-4000:])
                raise SystemExit(2)
            run_dir = latest_run(condition, repetition, started)
            if run_dir is None:
                log(f"FAILED {condition} r{repetition:02d}: run directory not found")
                raise SystemExit(2)
            problems = verify_run(run_dir)
            if problems:
                log(f"FAILED {condition} r{repetition:02d}: {run_dir.name}: {problems}")
                raise SystemExit(2)
            summary = json.loads((run_dir / "summary.json").read_text())
            log(
                f"ok {condition} r{repetition:02d}: {run_dir.name} "
                f"frames={summary.get('frames')} can_rx={summary.get('can_rx_count')} "
                f"replay={summary.get('replay_events')} "
                f"accepted={summary.get('replay_commands_accepted')} "
                f"rejected={summary.get('replay_commands_rejected')}"
            )
            completed.append(run_dir.name)
        log(f"condition {condition} complete")
        if not args.dry_run and free_gib("/") < MIN_FREE_GIB:
            log("FAILED: root filesystem fell below the operational limit")
            raise SystemExit(3)

    log(f"campaign complete: {len(completed)} runs")
    for name in completed:
        log(f"  {name}")


if __name__ == "__main__":
    main()
