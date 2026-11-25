#!/usr/bin/env python3
"""Plot Phase 3 replay results using only on-disk run artifacts.

Figures follow the experiment's visual identity: blues for legitimate and
defended behaviour, red/orange reserved for attack and alert events.

Generated figures are named fig1..fig5 as referenced by REPLAY_RESULTS.md.
The script never fabricates data: missing measurements are skipped and
reported in figures_manifest.json.
"""

import argparse
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

DEFAULT_RESULTS = Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase3")
CONDITIONS = ("E01", "E02", "E03", "E04", "E05")
COLORS = {
    "E01": "#1f4e79",
    "E02": "#c0392b",
    "E03": "#e67e22",
    "E04": "#2e86c1",
    "E05": "#117a65",
}
LABELS = {
    "E01": "E01 legitimate baseline",
    "E02": "E02 replay, no defense",
    "E03": "E03 replay + temporal IDS",
    "E04": "E04 replay + authentication",
    "E05": "E05 legitimate + authentication",
}
ATTACK = "#c0392b"
ALERT = "#e67e22"
NEUTRAL = "#5d6d7e"


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def load_runs(results, include_smoke):
    runs = defaultdict(list)
    for path in sorted(results.glob("S03-E*")):
        manifest = json.loads((path / "manifest.json").read_text())
        repetition = int(manifest.get("repetition", -1))
        if repetition == 0 and not include_smoke:
            continue
        runs[manifest["condition"]].append(path)
    return runs


def run_events(path):
    return read_jsonl(path / "events.jsonl"), read_jsonl(path / "ground_truth.jsonl")


def label_map(truth):
    return {
        row["emission_id"]: {
            "label": row.get("experimental_label"),
            "role": row.get("frame_role"),
        }
        for row in truth
        if row.get("event_type") == "emission_truth"
    }


def states(events):
    return [
        row["vehicle_state"]
        for row in events
        if row["event_type"] == "vehicle_state" and "vehicle_state" in row
    ]


def style():
    plt.rcParams.update({
        "figure.dpi": 140,
        "savefig.dpi": 300,
        "font.size": 9,
        "axes.titlesize": 10,
        "axes.labelsize": 9,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "grid.linewidth": 0.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "legend.frameon": False,
    })


def representative(runs):
    for condition in CONDITIONS:
        if runs.get(condition):
            return condition, runs[condition][0]
    raise SystemExit("no run directories found")


def fig_trajectories(runs, output):
    figure, axis = plt.subplots(figsize=(6.4, 5.0))
    reference = [
        {"x": s["position"]["x"], "y": s["position"]["y"]}
        for s in states(run_events(runs["E01"][0])[0])
    ] if runs.get("E01") else None
    for condition in CONDITIONS:
        paths = runs.get(condition, [])
        if not paths:
            continue
        vectors = []
        for path in paths:
            vector = [
                (s["position"]["x"], s["position"]["y"])
                for s in states(run_events(path)[0])
            ]
            vectors.append(vector)
            axis.plot(
                [x for x, _ in vector], [y for _, y in vector],
                color=COLORS[condition], linewidth=0.7, alpha=0.35,
            )
        length = min(len(v) for v in vectors)
        mean_x = [statistics.fmean(v[i][0] for v in vectors) for i in range(length)]
        mean_y = [statistics.fmean(v[i][1] for v in vectors) for i in range(length)]
        axis.plot(
            mean_x, mean_y, color=COLORS[condition], linewidth=2.0,
            label=f"{LABELS[condition]} (n={len(paths)})",
        )
        axis.scatter([mean_x[0]], [mean_y[0]], color=COLORS[condition], marker="o", s=22, zorder=5)
        axis.scatter([mean_x[-1]], [mean_y[-1]], color=COLORS[condition], marker="s", s=22, zorder=5)
    if reference:
        axis.annotate(
            "start", (reference[0]["x"], reference[0]["y"]),
            textcoords="offset points", xytext=(6, -12), fontsize=7, color=NEUTRAL,
        )
    axis.set_xlabel("CARLA x position (m)")
    axis.set_ylabel("CARLA y position (m)")
    axis.set_title("S03 trajectory by condition (circles: start, squares: end)")
    axis.legend(loc="best", fontsize=7)
    axis.set_aspect("equal", adjustable="datalim")
    figure.tight_layout()
    figure.savefig(output / "fig1_trajectories.png")
    plt.close(figure)


def fig_commands(runs, output):
    signals = ("steer", "throttle", "brake")
    shown = [c for c in ("E02", "E04") if runs.get(c)]
    if not shown:
        return
    figure, axes = plt.subplots(
        len(signals), len(shown), figsize=(9.0, 6.4), sharex=True, squeeze=False
    )
    for column, condition in enumerate(shown):
        path = runs[condition][0]
        events, truth = run_events(path)
        intended = {
            row["simulation_frame"]: row["intended_control"]
            for row in events
            if row["event_type"] == "intended_control"
        }
        applied = {
            row["simulation_frame"]: row["applied_control"]
            for row in events
            if row["event_type"] == "control_applied"
        }
        frames = sorted(set(intended) & set(applied))
        times = [index * 0.05 for index in range(len(frames))]
        replay_times = [
            row["simulation_time"]
            for row in truth
            if row.get("event_type") == "replay_event"
        ]
        if replay_times:
            for row_axis in axes[:, column]:
                row_axis.axvspan(
                    min(replay_times) - 0.1, max(replay_times) + 0.1,
                    color=ATTACK, alpha=0.08, linewidth=0,
                )
        for row_index, signal in enumerate(signals):
            row_axis = axes[row_index][column]
            row_axis.plot(
                times, [intended[f][signal] for f in frames],
                color=NEUTRAL, linewidth=1.0, linestyle="--", label="intended",
            )
            row_axis.plot(
                times, [applied[f][signal] for f in frames],
                color=COLORS[condition], linewidth=1.6, label="applied",
            )
            row_axis.set_ylabel(signal)
            if row_index == 0:
                row_axis.set_title(LABELS[condition])
            if row_index == len(signals) - 1:
                row_axis.set_xlabel("simulation time (s)")
    axes[0][0].legend(loc="upper left", fontsize=7)
    figure.suptitle("Intended versus applied control (shaded: replay window)", y=0.995)
    figure.tight_layout()
    figure.savefig(output / "fig2_commands.png")
    plt.close(figure)


def fig_timeline(runs, output):
    conditions = [c for c in CONDITIONS if runs.get(c)]
    figure, axis = plt.subplots(figsize=(9.0, 0.6 * len(conditions) + 1.6))
    for row, condition in enumerate(conditions):
        path = runs[condition][0]
        events, truth = run_events(path)
        labels = label_map(truth)
        frame_time = {
            e["simulation_frame"]: e["simulation_time"]
            for e in events
            if e["event_type"] == "vehicle_state" and "simulation_time" in e
        }
        t0 = min(frame_time.values()) if frame_time else 0.0
        axis.axhline(row, color="#d5d8dc", linewidth=0.8, zorder=0)
        replay = [
            (c["simulation_time"], "replay sent")
            for c in truth if c.get("event_type") == "replay_event"
        ]
        axis.scatter(
            [t for t, _ in replay], [row] * len(replay),
            marker="v", s=46, color=ATTACK, zorder=4,
            label="replay frame sent" if row == 0 else None,
        )
        alerts = [
            e["simulation_time"] - t0 for e in events
            if e["event_type"] == "can_rx" and e.get("ids_alert") is True
        ]
        axis.scatter(
            alerts, [row + 0.16] * len(alerts),
            marker="o", s=16, color=ALERT, zorder=4,
            label="IDS alert" if row == 0 else None,
        )
        rejected = [
            frame_time.get(e.get("simulation_frame")) - t0 for e in events
            if e["event_type"] == "validation_decision"
            and e.get("decision") == "rejected"
            and labels.get(e.get("source_emission_id"), {}).get("label") == "replay"
            and frame_time.get(e.get("simulation_frame")) is not None
        ]
        axis.scatter(
            [t for t in rejected], [row - 0.16] * len(rejected),
            marker="x", s=34, color="#7b241c", zorder=5,
            label="replay rejected" if row == 0 else None,
        )
        failsafe = [
            frame_time.get(e.get("simulation_frame")) - t0 for e in events
            if e["event_type"] == "communication_failsafe"
            and frame_time.get(e.get("simulation_frame")) is not None
        ]
        axis.scatter(
            failsafe, [row + 0.3] * len(failsafe),
            marker="s", s=18, color="#6c3483", zorder=4,
            label="failsafe" if row == 0 else None,
        )
    axis.set_yticks(range(len(conditions)))
    axis.set_yticklabels([LABELS[c] for c in conditions], fontsize=7)
    axis.set_xlabel("simulation time (s)")
    axis.set_xlim(0, 8)
    axis.set_ylim(-0.6, len(conditions) - 0.3)
    axis.set_title("Event and decision timeline (first repetition of each condition)")
    axis.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=4, fontsize=7)
    figure.tight_layout()
    figure.savefig(output / "fig3_timeline.png")
    plt.close(figure)


def fig_detection_prevention(analysis, output):
    runs = analysis["runs"]
    figure, (left, right) = plt.subplots(1, 2, figsize=(9.0, 3.8))

    detection_runs = [r for r in runs if r["detection"]]
    if detection_runs:
        tp = sum(r["detection"]["tp"] for r in detection_runs)
        fn = sum(r["detection"]["fn"] for r in detection_runs)
        fp = sum(r["detection"]["fp"] for r in detection_runs)
        tn = sum(r["detection"]["tn"] for r in detection_runs)
        bars = left.bar(
            ["TP\nreplay", "FN\nreplay", "FP\nlegit", "TN\nlegit"],
            [tp, fn, fp, tn],
            color=[ATTACK, "#f5b7b1", "#fad7a0", "#aed6f1"],
        )
        for bar, value in zip(bars, (tp, fn, fp, tn)):
            left.text(
                bar.get_x() + bar.get_width() / 2, bar.get_height(),
                f"{value}", ha="center", va="bottom", fontsize=7,
            )
        precision = tp / (tp + fp) if tp + fp else None
        recall = tp / (tp + fn) if tp + fn else None
        subtitle = ", ".join(
            f"{name}={value:.3f}" for name, value in
            (("precision", precision), ("recall", recall))
            if value is not None
        )
        left.set_title("E03 detection (message level)\n" + subtitle)
        left.set_ylabel("received data frames")
    else:
        left.text(0.5, 0.5, "no E03 runs", ha="center", va="center", transform=left.transAxes)
        left.set_axis_off()

    names, prevented, released = [], [], []
    for condition in ("E02", "E03", "E04"):
        selected = [r for r in runs if r["condition"] == condition and r["prevention"]["configured_replay_events"]]
        if not selected:
            continue
        names.append(condition)
        prevented.append(
            sum(r["prevention"]["rejected_replay_frames"] for r in selected) / len(selected)
        )
        released.append(
            sum(r["prevention"]["released_replay_frames"] for r in selected) / len(selected)
        )
    index = range(len(names))
    right.bar(index, released, color=ATTACK, label="released (attack effective)")
    right.bar(index, prevented, bottom=released, color="#aed6f1", label="blocked before application")
    right.set_xticks(list(index))
    right.set_xticklabels(names)
    right.set_ylabel("configured replay frames per run")
    right.set_title("Prevention by condition (mean of repetitions)")
    right.set_ylim(0, 7.6)
    for position, (blocked, passed) in enumerate(zip(prevented, released)):
        if passed:
            right.text(position, passed / 2, "released", ha="center", va="center",
                       fontsize=7, color="white")
        if blocked:
            right.text(position, passed + blocked / 2, "blocked", ha="center", va="center",
                       fontsize=7, color="#1b2631")
        right.text(position, blocked + passed, f"{blocked}/{blocked + passed}",
                   ha="center", va="bottom", fontsize=7)

    figure.tight_layout()
    figure.savefig(output / "fig4_detection_prevention.png")
    plt.close(figure)


def fig_overhead(analysis, output):
    analysis_runs = analysis["runs"]
    figure, (left, right) = plt.subplots(1, 2, figsize=(9.0, 3.8))

    latencies = defaultdict(list)
    for run in analysis_runs:
        if run["condition"] not in ("E04", "E05"):
            continue
        events, _ = run_events(Path(run["run_dir"]))
        for row in events:
            if row["event_type"] == "validation_decision" and row.get("validation_latency_seconds") is not None:
                latencies[run["condition"]].append(row["validation_latency_seconds"] * 1e6)
    if latencies:
        bins = 40
        all_values = [value for values in latencies.values() for value in values]
        upper = max(all_values)
        for condition, values in latencies.items():
            left.hist(
                values, bins=bins, range=(0, upper), alpha=0.55,
                color=COLORS[condition], label=f"{condition} (n={len(values)})",
            )
        left.set_xlabel("authentication validation latency (us)")
        left.set_ylabel("decisions")
        left.set_title("Validation latency per released command")
        left.legend(fontsize=7)
    else:
        left.text(0.5, 0.5, "no authenticated runs", ha="center", va="center", transform=left.transAxes)
        left.set_axis_off()

    conditions = [c for c in CONDITIONS if any(r["condition"] == c for r in analysis_runs)]
    messages = [
        statistics.fmean(
            [r["overhead"]["additional_messages"] or 0 for r in analysis_runs if r["condition"] == c]
        ) if any(r["condition"] == c for r in analysis_runs) else 0
        for c in conditions
    ]
    bytes_ = [
        statistics.fmean(
            [r["overhead"]["additional_payload_bytes"] or 0 for r in analysis_runs if r["condition"] == c]
        ) if any(r["condition"] == c for r in analysis_runs) else 0
        for c in conditions
    ]
    positions = range(len(conditions))
    right.bar(positions, messages, color=[COLORS[c] for c in conditions])
    right.set_xticks(list(positions))
    right.set_xticklabels(conditions)
    right.set_ylabel("extra CAN frames per run")
    right.set_title("Authentication companion traffic")
    for position, (frames, payload) in enumerate(zip(messages, bytes_)):
        right.text(position, frames, f"{frames:.0f} frames\n{payload:.0f} B",
                   ha="center", va="bottom", fontsize=6)
    figure.tight_layout()
    figure.savefig(output / "fig5_overhead.png")
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--analysis", type=Path, default=None)
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--include-smoke", action="store_true")
    args = parser.parse_args()

    analysis_path = args.analysis or (args.results / "analysis.json")
    analysis = json.loads(analysis_path.read_text())
    output = args.output_dir or (args.results / "figures")
    output.mkdir(parents=True, exist_ok=True)
    style()

    runs = load_runs(args.results, args.include_smoke)
    if not runs:
        raise SystemExit("no runs found")

    fig_trajectories(runs, output)
    fig_commands(runs, output)
    fig_timeline(runs, output)
    fig_detection_prevention(analysis, output)
    fig_overhead(analysis, output)

    manifest = {
        "analysis": str(analysis_path),
        "results": str(args.results),
        "include_smoke": args.include_smoke,
        "runs": {
            condition: [path.name for path in paths]
            for condition, paths in sorted(runs.items())
        },
        "figures": sorted(path.name for path in output.glob("fig*.png")),
        "constants": {
            "fixed_delta_seconds": 0.05,
            "conditions": len(runs),
            "note": "figures use only on-disk run artifacts",
        },
    }
    (output / "figures_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))
    print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
