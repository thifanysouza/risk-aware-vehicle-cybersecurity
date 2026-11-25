#!/usr/bin/env python3
"""Plot Phase 5 session-availability results from real run artifacts."""

import argparse
import json
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

DEFAULT_RESULTS = Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase5")
CONDITIONS = ("E12", "E13", "E14", "E15", "E16", "E17")
LABELS = {
    "E12": "E12 legitimate baseline",
    "E13": "E13 A2 without specific defense",
    "E14": "E14 A2 with temporal IDS",
    "E15": "E15 A2 with session management",
    "E16": "E16 legitimate with defense",
    "E17": "E17 high legitimate demand",
}
COLORS = {
    "E12": "#1f4e79",
    "E13": "#c0392b",
    "E14": "#e67e22",
    "E15": "#2e86c1",
    "E16": "#117a65",
    "E17": "#7fb3d5",
}
BLUE = "#1f4e79"
MID_BLUE = "#2e86c1"
LIGHT_BLUE = "#aed6f1"
RED = "#c0392b"
ORANGE = "#e67e22"
GRAY = "#5d6d7e"


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line]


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


def load_runs(results, include_smoke):
    runs = defaultdict(list)
    for path in sorted(results.glob("S05-E*")):
        manifest = json.loads((path / "manifest.json").read_text())
        repetition = int(manifest.get("repetition", -1))
        if repetition == 0 and not include_smoke:
            continue
        summary = json.loads((path / "summary.json").read_text())
        if summary.get("status") != "complete":
            continue
        runs[manifest["condition"]].append(path)
    return runs


def fig_occupancy(runs, output):
    conditions = [c for c in CONDITIONS if runs.get(c)]
    figure, axes = plt.subplots(
        len(conditions), 1, figsize=(8.4, 1.25 * len(conditions) + 1.0),
        sharex=True,
    )
    for axis, condition in zip(axes, conditions):
        events = read_jsonl(runs[condition][0] / "events.jsonl")
        samples = [
            row for row in events if row["event_type"] == "session_state"
        ]
        times = [row["simulation_time"] for row in samples]
        occupied = [row["session"]["occupied"] for row in samples]
        capacity = samples[0]["session"]["capacity"] if samples else 0
        axis.fill_between(times, 0, occupied, color=BLUE, alpha=0.75, step="post")
        axis.plot(times, [capacity] * len(times), color=GRAY, linewidth=1.0, linestyle="--")
        saturated = [row["simulation_time"] for row in samples if row["session"]["free"] == 0]
        if saturated:
            axis.axvspan(min(saturated), max(saturated) + 0.05, color=RED, alpha=0.10, linewidth=0)
        axis.set_ylim(0, max(capacity, 1) + 1)
        axis.set_ylabel("sessions", fontsize=7)
        axis.set_title(LABELS[condition], fontsize=8, loc="left")
    axes[-1].set_xlabel("simulation time (s)")
    axes[-1].set_xlim(0, 8)
    figure.suptitle("Session occupancy (dashed: capacity; shaded: no free slot)", y=0.995)
    figure.tight_layout()
    figure.savefig(output / "fig1_session_occupancy.png")
    plt.close(figure)


def fig_availability(analysis, output):
    conditions = [c for c in CONDITIONS if c in analysis["aggregate"]]
    rates = [analysis["aggregate"][c]["capacity_available_rate"]["mean"] for c in conditions]
    sds = [analysis["aggregate"][c]["capacity_available_rate"]["stdev"] or 0 for c in conditions]
    figure, axis = plt.subplots(figsize=(7.4, 3.6))
    bars = axis.bar(range(len(conditions)), rates, yerr=sds, capsize=4,
                    color=[COLORS[c] for c in conditions])
    for bar, rate, condition in zip(bars, rates, conditions):
        seconds = analysis["aggregate"][condition]["saturated_seconds"]["mean"]
        axis.text(bar.get_x() + bar.get_width() / 2, rate + 0.02,
                  f"{rate*100:.0f}%\n{seconds:.2f} s full", ha="center", va="bottom", fontsize=6)
    axis.set_xticks(range(len(conditions)))
    axis.set_xticklabels(conditions)
    axis.set_ylim(0, 1.2)
    axis.set_ylabel("ticks with a free slot / total ticks")
    axis.set_title("Service capacity available by condition (mean ± sd, n=3)")
    figure.tight_layout()
    figure.savefig(output / "fig2_service_availability.png")
    plt.close(figure)


def fig_legit_service(analysis, output):
    conditions = [c for c in CONDITIONS if c in analysis["aggregate"]]
    admitted = [analysis["aggregate"][c]["legitimate_admitted"]["mean"] for c in conditions]
    rejected = [analysis["aggregate"][c]["legitimate_rejected"]["mean"] for c in conditions]
    figure, axis = plt.subplots(figsize=(7.4, 3.6))
    axis.bar(range(len(conditions)), admitted, color=MID_BLUE, label="served")
    axis.bar(range(len(conditions)), rejected, bottom=admitted, color=RED, label="rejected")
    axis.set_xticks(range(len(conditions)))
    axis.set_xticklabels(conditions)
    axis.set_ylabel("legitimate session requests")
    axis.set_title("Legitimate service outcomes (mean of three repetitions)")
    axis.legend(fontsize=7)
    for index, (served, denied) in enumerate(zip(admitted, rejected)):
        axis.text(index, served + denied, f"{served:.0f}/{served+denied:.0f}",
                  ha="center", va="bottom", fontsize=7)
    figure.tight_layout()
    figure.savefig(output / "fig3_legit_service.png")
    plt.close(figure)


def fig_timeline(runs, output):
    conditions = [c for c in CONDITIONS if runs.get(c)]
    figure, axis = plt.subplots(figsize=(9.0, 0.55 * len(conditions) + 1.8))
    for row, condition in enumerate(conditions):
        events = read_jsonl(runs[condition][0] / "events.jsonl")
        truth = read_jsonl(runs[condition][0] / "ground_truth.jsonl")
        labels = {
            item["emission_id"]: item.get("experimental_label")
            for item in truth if item.get("event_type") == "emission_truth"
        }
        frame_time = {
            item["simulation_frame"]: item["simulation_time"]
            for item in events
            if item["event_type"] == "vehicle_state" and "simulation_time" in item
        }
        t0 = min(frame_time.values()) if frame_time else 0.0
        axis.axhline(row, color="#d5d8dc", linewidth=0.8, zorder=0)
        for item in events:
            if item["event_type"] == "session_transition":
                time = item["simulation_time"]
                if item["event"] == "created":
                    marker = "v"
                    color = RED if item.get("client_id", 0) >= 16 else MID_BLUE
                elif item["event"] == "expired":
                    marker, color = "x", ORANGE
                else:
                    marker, color = "s", GRAY
                axis.scatter([time], [row + 0.18], marker=marker, s=34, color=color, zorder=4)
        for item in events:
            if item["event_type"] != "admission_decision":
                continue
            label = labels.get(item.get("source_emission_id"))
            if label is None:
                continue
            time = frame_time.get(item.get("simulation_frame"))
            if time is None:
                continue
            time -= t0
            rejected = item.get("decision_status") in ("rejected",)
            axis.scatter([time], [row - 0.18], marker="x" if rejected else "o",
                         s=34, color=(RED if (rejected or label == "sybil_session") else BLUE), zorder=5)
    axis.set_yticks(range(len(conditions)))
    axis.set_yticklabels([LABELS[c] for c in conditions], fontsize=7)
    axis.set_xlim(0, 8)
    axis.set_xlabel("simulation time (s)")
    axis.set_title("Session admission and lifecycle (first repetition)")
    handles = [
        plt.Line2D([], [], marker="v", color=MID_BLUE, linestyle="", label="admitted"),
        plt.Line2D([], [], marker="x", color=RED, linestyle="", label="rejected"),
        plt.Line2D([], [], marker="x", color=ORANGE, linestyle="", label="expired"),
        plt.Line2D([], [], marker="s", color=GRAY, linestyle="", label="closed"),
        plt.Line2D([], [], marker="o", color=BLUE, linestyle="", label="legit request"),
        plt.Line2D([], [], marker="o", color=RED, linestyle="", label="sybil request"),
    ]
    axis.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.18),
                ncol=6, fontsize=7)
    figure.tight_layout()
    figure.savefig(output / "fig4_session_timeline.png")
    plt.close(figure)


def fig_latency(runs, output):
    figure, (left, right) = plt.subplots(1, 2, figsize=(9.2, 3.6))
    admission = defaultdict(list)
    validation = defaultdict(list)
    for condition, paths in runs.items():
        for path in paths:
            events = read_jsonl(path / "events.jsonl")
            for item in events:
                if item["event_type"] != "admission_decision":
                    continue
                if item.get("latency_seconds") is not None and item.get("reason") not in (
                    "awaiting_authentication", "authentication_timeout",
                ):
                    admission[condition].append(item["latency_seconds"] * 1e6)
    conditions = [c for c in CONDITIONS if admission.get(c)]
    if conditions:
        left.boxplot([admission[c] for c in conditions], labels=conditions)
        left.set_ylabel("admission latency (us)")
        left.set_title("Admission decision latency")
    messages = []
    for condition in CONDITIONS:
        paths = runs.get(condition, [])
        values = []
        for path in paths:
            summary = json.loads((path / "summary.json").read_text())
            values.append((summary.get("authentication_overhead") or {}).get("additional_messages") or 0)
        messages.append(statistics.fmean(values) if values else 0)
    right.bar(range(len(CONDITIONS)), messages, color=[COLORS[c] for c in CONDITIONS])
    right.set_xticks(range(len(CONDITIONS)))
    right.set_xticklabels(CONDITIONS)
    right.set_ylabel("additional CAN frames per run")
    right.set_title("Fleet authentication companion traffic")
    for index, value in enumerate(messages):
        right.text(index, value, f"{value:.0f}", ha="center", va="bottom", fontsize=7)
    figure.tight_layout()
    figure.savefig(output / "fig5_latency_overhead.png")
    plt.close(figure)


def fig_comparison(analysis, output):
    groups = [("E13", "unprotected"), ("E14", "unprotected + IDS"),
              ("E15", "protected"), ("E16", "protected legit"),
              ("E17", "protected high demand")]
    labels, sybil_admitted, legit_served, legit_denied = [], [], [], []
    for condition, label in groups:
        if condition not in analysis["aggregate"]:
            continue
        stats = analysis["aggregate"][condition]
        labels.append(f"{condition}\n{label}")
        sybil_admitted.append(stats["sybil_admitted"]["mean"] if stats.get("sybil_admitted") else 0)
        legit_served.append(stats["legitimate_admitted"]["mean"])
        legit_denied.append(stats["legitimate_rejected"]["mean"])
    figure, axis = plt.subplots(figsize=(8.0, 3.8))
    positions = range(len(labels))
    axis.bar(positions, sybil_admitted, color=RED, label="sybil sessions admitted")
    axis.bar(positions, legit_served, bottom=sybil_admitted, color=MID_BLUE, label="legit requests served")
    axis.bar(positions, legit_denied,
             bottom=[a + b for a, b in zip(sybil_admitted, legit_served)],
             color=LIGHT_BLUE, label="legit requests rejected")
    axis.set_xticks(list(positions))
    axis.set_xticklabels(labels, fontsize=7)
    axis.set_ylabel("session requests per run")
    axis.set_title("Protected versus unprotected behaviour (mean of three repetitions)")
    axis.legend(fontsize=7)
    figure.tight_layout()
    figure.savefig(output / "fig6_protected_comparison.png")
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

    fig_occupancy(runs, output)
    fig_availability(analysis, output)
    fig_legit_service(analysis, output)
    fig_timeline(runs, output)
    fig_latency(runs, output)
    fig_comparison(analysis, output)

    manifest = {
        "analysis": str(analysis_path),
        "results": str(args.results),
        "include_smoke": args.include_smoke,
        "runs": {key: [path.name for path in value] for key, value in sorted(runs.items())},
        "figures": sorted(path.name for path in output.glob("fig*.png")),
        "note": "figures use only on-disk run artifacts",
    }
    (output / "figures_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))
    print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
