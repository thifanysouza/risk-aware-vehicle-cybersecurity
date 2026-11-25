#!/usr/bin/env python3
"""Run the official Phase 5 campaign: E12-E17, three repetitions each."""

import argparse
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experimental.replay import require_virtual_can  # noqa: E402

RESULTS = Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase5")
LOGS = Path("/mnt/yes-carla/risk-aware-cybersecurity/logs/phase5")
EXECUTOR = ROOT / "reproduction/phase5/run_session_experiment.py"
CONDITIONS = ("E12", "E13", "E14", "E15", "E16", "E17")
MIN_FREE_GIB = 5.0


def free_gib(path):
    return shutil.disk_usage(path).free / (1024 ** 3)


def port_open(host, port):
    try:
        with socket.create_connection((host, port), timeout=2.0):
            return True
    except OSError:
        return False


def verify_run(run_dir, executor_hash):
    problems = []
    summary_path = run_dir / "summary.json"
    if not summary_path.exists():
        return ["missing_summary"]
    summary = json.loads(summary_path.read_text())
    if summary.get("status") != "complete":
        problems.append(f"status:{summary.get('status')}")
    manifest = json.loads((run_dir / "manifest.json").read_text())
    if manifest.get("code", {}).get("head") is None:
        problems.append("missing_code_head")
    if manifest.get("executor_sha256") != executor_hash:
        problems.append("executor_hash_mismatch")
    checksums = run_dir / "SHA256SUMS"
    if not checksums.exists():
        return problems + ["missing_checksums"]
    for line in checksums.read_text().splitlines():
        digest, relative = line.split("  ", 1)
        if hashlib.sha256((run_dir / relative).read_bytes()).hexdigest() != digest:
            problems.append(f"checksum:{relative}")
    if summary.get("can_tx_count") != summary.get("can_rx_count"):
        problems.append("can_count_mismatch")
    provenance = summary.get("provenance_counts") or {}
    if provenance.get("ambiguous") or provenance.get("unknown"):
        problems.append("ambiguous_or_unknown_provenance")
    return problems


def latest_run(condition, repetition, started_at):
    candidates = sorted(
        RESULTS.glob(f"S05-{condition}-r{repetition:02d}-*"),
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
    args = parser.parse_args()

    require_virtual_can(args.interface)
    if not port_open(args.host, args.port):
        raise SystemExit(f"CARLA RPC port {args.port} is closed")
    if free_gib("/") < MIN_FREE_GIB:
        raise SystemExit(f"root filesystem below {MIN_FREE_GIB:g} GiB free")
    executor_hash = hashlib.sha256(EXECUTOR.read_bytes()).hexdigest()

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
    log(f"executor_sha256={executor_hash}")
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
            log(f"start {condition} r{repetition:02d}")
            started = time.time()
            try:
                completed_process = subprocess.run(
                    command, cwd=str(ROOT), env=environment,
                    capture_output=True, text=True, timeout=args.timeout,
                )
            except subprocess.TimeoutExpired:
                log(f"FAILED {condition} r{repetition:02d}: timeout")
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
            problems = verify_run(run_dir, executor_hash)
            if problems:
                log(f"FAILED {condition} r{repetition:02d}: {run_dir.name}: {problems}")
                raise SystemExit(2)
            summary = json.loads((run_dir / "summary.json").read_text())
            session = summary.get("sessions") or {}
            log(
                f"ok {condition} r{repetition:02d}: {run_dir.name} "
                f"frames={summary.get('frames')} can_rx={summary.get('can_rx_count')} "
                f"admitted={session.get('admitted_total')} expired={session.get('expired_total')} "
                f"max_occupancy={session.get('occupancy_max')}"
            )
            completed.append(run_dir.name)
        log(f"condition {condition} complete")
        if free_gib("/") < MIN_FREE_GIB:
            log("FAILED: root filesystem fell below the operational limit")
            raise SystemExit(3)

    log(f"campaign complete: {len(completed)} runs")
    for name in completed:
        log(f"  {name}")


if __name__ == "__main__":
    main()
