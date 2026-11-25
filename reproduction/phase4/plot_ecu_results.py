#!/usr/bin/env python3
"""Plot Phase 4 synthetic-ECU results from real run artifacts."""

import argparse
import json
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

DEFAULT_RESULTS = Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase4")
CONDITIONS = ("E06", "E07", "E08", "E09", "E10", "E11")
LABELS = {
    "E06": "E06 legitimate baseline",
    "E07": "E07 A1 without specific defense",
    "E08": "E08 A1 with temporal IDS",
    "E09": "E09 A1 with access control",
    "E10": "E10 authorized maintenance",
    "E11": "E11 authenticated, not authorized",
}
CONDITION_COLORS = {
    "E06": "#1f4e79",
    "E07": "#c0392b",
    "E08": "#e67e22",
    "E09": "#2e86c1",
    "E10": "#117a65",
    "E11": "#7fb3d5",
}
COLORS = {
    "OPERATIONAL": "#1f4e79",
    "MAINTENANCE": "#117a65",
    "UNAVAILABLE": "#c0392b",
    "RECOVERING": "#e67e22",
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
    for path in sorted(results.glob("S04-E*")):
        manifest = json.loads((path / "manifest.json").read_text())
        repetition = int(manifest.get("repetition", -1))
        if repetition == 0 and not include_smoke:
            continue
        summary = json.loads((path / "summary.json").read_text())
        if summary.get("status") != "complete":
            continue
        runs[manifest["condition"]].append(path)
    return runs


def first_run(runs):
    for condition in CONDITIONS:
        if runs.get(condition):
            return condition, runs[condition][0]
    raise SystemExit("no runs found")


def state_segments(path):
    events = read_jsonl(path / "events.jsonl")
    samples = [
        (row["simulation_time"], row["ecu"]["state"])
        for row in events if row["event_type"] == "ecu_state"
    ]
    segments = []
    start_time, start_state = None, None
    for time, state in samples:
        if start_state is None:
            start_time, start_state = time, state
        elif state != start_state:
            segments.append((start_time, time, start_state))
            start_time, start_state = time, state
    if start_state is not None:
        segments.append((start_time, samples[-1][0] + 0.05, start_state))
    return segments


def fig_state_timeline(runs, output):
    conditions = [c for c in CONDITIONS if runs.get(c)]
    figure, axis = plt.subplots(figsize=(9.0, 0.55 * len(conditions) + 1.6))
    for row, condition in enumerate(conditions):
        for start, end, state in state_segments(runs[condition][0]):
            axis.broken_barh(
                [(start, end - start)], (row - 0.32, 0.64),
                facecolors=COLORS[state], edgecolor="none",
            )
    axis.set_yticks(range(len(conditions)))
    axis.set_yticklabels([LABELS[c] for c in conditions], fontsize=7)
    axis.set_xlim(0, 8)
    axis.set_xlabel("simulation time (s)")
    axis.set_title("Synthetic ECU state over time (first official repetition)")
    axis.legend(
        handles=[Patch(color=COLORS[state], label=state) for state in COLORS],
        loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=4, fontsize=7,
    )
    figure.tight_layout()
    figure.savefig(output / "fig1_ecu_state_timeline.png")
    plt.close(figure)


def fig_availability(analysis, output):
    conditions = [c for c in CONDITIONS if c in analysis["aggregate"]]
    means = [analysis["aggregate"][c]["operational_rate"]["mean"] for c in conditions]
    stds = [analysis["aggregate"][c]["operational_rate"]["stdev"] or 0.0 for c in conditions]
    figure, axis = plt.subplots(figsize=(7.2, 3.6))
    bars = axis.bar(
        range(len(conditions)), means, yerr=stds, capsize=4,
        color=[CONDITION_COLORS[condition] for condition in conditions],
    )
    for bar, condition, mean in zip(bars, conditions, means):
        stats = analysis["aggregate"][condition]
        seconds = stats["non_operational_seconds"]["mean"]
        axis.text(
            bar.get_x() + bar.get_width() / 2, mean + 0.02,
            f"{mean*100:.0f}%\n{seconds:.2f} s off", ha="center", va="bottom", fontsize=7,
        )
    axis.set_xticks(range(len(conditions)))
    axis.set_xticklabels(conditions)
    axis.set_ylim(0, 1.15)
    axis.set_ylabel("operational ticks / total ticks")
    axis.set_title("Assistance availability by condition (mean ± sd, n=3)")
    figure.tight_layout()
    figure.savefig(output / "fig2_availability.png")
    plt.close(figure)


def fig_decisions_timeline(runs, output):
    conditions = [c for c in CONDITIONS if runs.get(c)]
    figure, axis = plt.subplots(figsize=(9.0, 0.55 * len(conditions) + 1.8))
    for row, condition in enumerate(conditions):
        path = runs[condition][0]
        events = read_jsonl(path / "events.jsonl")
        truth = read_jsonl(path / "ground_truth.jsonl")
        emissions = {
            row["emission_id"]: row
            for row in truth if row.get("event_type") == "emission_truth"
        }
        frame_time = {
            row["simulation_frame"]: row["simulation_time"]
            for row in events
            if row["event_type"] == "vehicle_state" and "simulation_time" in row
        }
        t0 = min(frame_time.values()) if frame_time else 0.0
        auth_to_data = {
            row["emission_id"]: row.get("original_emission_id")
            for row in emissions.values()
            if row.get("frame_role") == "authentication"
        }
        outcomes = {}
        for decision in events:
            if decision["event_type"] != "access_decision":
                continue
            source = decision.get("source_emission_id")
            meta = emissions.get(source)
            if meta is None:
                continue
            data_id = source if meta.get("frame_role") == "data" else auth_to_data.get(source)
            if data_id is None or data_id not in emissions:
                continue
            entry = outcomes.setdefault(data_id, {"accepted": False, "rejected": False})
            if decision.get("accepted"):
                entry["accepted"] = True
            elif decision.get("decision") in ("rejected", "expired"):
                entry["rejected"] = True
        axis.axhline(row, color="#d5d8dc", linewidth=0.8, zorder=0)
        for emission_id, entry in outcomes.items():
            frame = emissions[emission_id].get("simulation_frame")
            time = frame_time.get(frame)
            if time is None:
                continue
            time -= t0
            label = emissions[emission_id].get("experimental_label")
            if entry["accepted"] and label == "adversarial_a1":
                axis.scatter([time], [row + 0.18], marker="o", s=46, color=RED, zorder=5)
            elif entry["accepted"]:
                axis.scatter([time], [row + 0.18], marker="v", s=46,
                             color="#117a65", zorder=5)
            else:
                axis.scatter([time], [row + 0.18], marker="x", s=46,
                             color=RED, zorder=5)
        for transition in events:
            if transition["event_type"] != "ecu_transition":
                continue
            if transition.get("operation") == "force_disable":
                axis.scatter([transition["simulation_time"]], [row - 0.18],
                             marker="s", s=40, color="#7b241c", zorder=5)
    axis.set_yticks(range(len(conditions)))
    axis.set_yticklabels([LABELS[c] for c in conditions], fontsize=7)
    axis.set_xlim(0, 8)
    axis.set_xlabel("simulation time (s)")
    axis.set_title("Diagnostic requests and access outcomes (first repetition)")
    handles = [
        plt.Line2D([], [], marker="o", color=RED, linestyle="", label="A1 request accepted"),
        plt.Line2D([], [], marker="v", color="#117a65", linestyle="", label="authorized maintenance"),
        plt.Line2D([], [], marker="x", color=RED, linestyle="", label="request rejected"),
        plt.Line2D([], [], marker="s", color="#7b241c", linestyle="", label="unauthorized disable"),
    ]
    axis.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.18),
                ncol=4, fontsize=7)
    figure.tight_layout()
    figure.savefig(output / "fig3_decisions_timeline.png")
    plt.close(figure)


def fig_access_rates(analysis, output):
    conditions = [c for c in CONDITIONS if c in analysis["aggregate"]]
    categories = [
        ("adversarial_accepted", "A1 accepted", RED, None),
        ("adversarial_rejected", "A1 rejected", LIGHT_BLUE, None),
        ("maintenance_accepted", "maintenance accepted", "#117a65", None),
        ("authenticated_unauthorized_rejected",
         "authenticated/unauthorized", MID_BLUE, "//"),
    ]
    figure, axis = plt.subplots(figsize=(7.8, 3.8))
    width = 0.2
    positions = list(range(len(conditions)))
    for index, (key, label, color, hatch) in enumerate(categories):
        values = []
        for condition in conditions:
            entry = analysis["aggregate"][condition].get(key)
            values.append(entry["mean"] if entry else 0.0)
        axis.bar(
            [position + (index - 1.5) * width for position in positions],
            values, width, color=color, hatch=hatch,
            edgecolor="white" if hatch else None, label=label,
        )
    axis.set_xticks(positions)
    axis.set_xticklabels(conditions)
    axis.set_ylabel("diagnostic requests per run")
    axis.set_title("Request outcomes by condition (mean of three repetitions)")
    axis.legend(fontsize=7, ncol=2)
    figure.tight_layout()
    figure.savefig(output / "fig4_access_rates.png")
    plt.close(figure)


def fig_latency_overhead(analysis, output):
    figure, (left, right) = plt.subplots(1, 2, figsize=(9.2, 3.6))
    conditions = [c for c in CONDITIONS if c in analysis["aggregate"]]
    selected = [
        condition for condition in conditions
        if analysis["aggregate"][condition].get("validation_mean_seconds")
    ]
    width = 0.35
    positions = list(range(len(selected)))
    validation = [
        analysis["aggregate"][c]["validation_mean_seconds"]["mean"] * 1e6
        for c in selected
    ]
    validation_sd = [
        (analysis["aggregate"][c]["validation_mean_seconds"]["stdev"] or 0) * 1e6
        for c in selected
    ]
    policy = [
        (analysis["aggregate"][c].get("policy_latency_mean_seconds") or {"mean": 0})["mean"] * 1e6
        for c in selected
    ]
    left.bar([p - width / 2 for p in positions], validation, width,
             yerr=validation_sd, capsize=3, color=MID_BLUE, label="authentication validation")
    left.bar([p + width / 2 for p in positions], policy, width,
             color=LIGHT_BLUE, label="authorization policy")
    left.set_xticks(positions)
    left.set_xticklabels(selected)
    left.set_ylabel("latency (us)")
    left.set_title("Defensive decision latency (mean ± sd per run)")
    left.legend(fontsize=7)
    messages = [
        (analysis["aggregate"][c].get("authentication_messages") or {"mean": 0})["mean"]
        for c in conditions
    ]
    right.bar(range(len(conditions)), messages,
              color=[CONDITION_COLORS[c] for c in conditions])
    right.set_xticks(range(len(conditions)))
    right.set_xticklabels(conditions)
    right.set_ylabel("additional CAN frames per run")
    right.set_title("Authentication companion traffic")
    for position, value in zip(range(len(conditions)), messages):
        right.text(position, value, f"{value:.0f}", ha="center", va="bottom", fontsize=7)
    figure.tight_layout()
    figure.savefig(output / "fig5_latency_overhead.png")
    plt.close(figure)


def fig_physical(runs, output):
    conditions = [c for c in CONDITIONS if runs.get(c)]
    figure, axis = plt.subplots(figsize=(8.0, 3.8))
    for condition in conditions:
        path = runs[condition][0]
        events = read_jsonl(path / "events.jsonl")
        states = [
            row for row in events if row["event_type"] == "vehicle_state"
        ]
        times = [row["simulation_time"] - states[0]["simulation_time"] for row in states]
        speeds = [row["vehicle_state"]["speed"] for row in states]
        axis.plot(times, speeds, linewidth=1.4, color=CONDITION_COLORS[condition],
                  alpha=0.9, label=LABELS[condition])
        mismatch = [
            row["simulation_time"] for row in events
            if row["event_type"] == "ecu_state" and row.get("assist_mismatch")
        ]
        if mismatch:
            axis.axvspan(min(mismatch), max(mismatch) + 0.05, color=RED, alpha=0.08, linewidth=0)
    axis.set_xlabel("simulation time (s)")
    axis.set_ylabel("CARLA vehicle speed (m/s)")
    axis.set_title(
        "Physical response per condition\n"
        "shadow ECU never actuates; residual differences are CARLA nondeterminism"
    )
    axis.set_ylim(0, 5.8)
    axis.legend(fontsize=6, loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=3)
    axis.text(0.99, 0.95, "shaded: shadow assistance mismatch",
              transform=axis.transAxes, fontsize=6, color=RED, ha="right", va="top")
    figure.tight_layout()
    figure.savefig(output / "fig6_physical.png")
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

    fig_state_timeline(runs, output)
    fig_availability(analysis, output)
    fig_decisions_timeline(runs, output)
    fig_access_rates(analysis, output)
    fig_latency_overhead(analysis, output)
    fig_physical(runs, output)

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
