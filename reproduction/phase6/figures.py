#!/usr/bin/env python3
"""Phase 6 figures generated exclusively from on-disk run artifacts."""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

DEFAULT_RESULTS = Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase6")
RAW_RESULTS = Path("/mnt/yes-carla/risk-aware-cybersecurity/results")
CONDITIONS = (
    "E01", "E02", "E03", "E04", "E05", "E06",
    "E07", "E08", "E09", "E10", "E11",
    "E12", "E13", "E14", "E15", "E16", "E17",
)
LABELS = {
    "E01": "E01 legit baseline", "E02": "E02 replay", "E03": "E03 replay+IDS",
    "E04": "E04 replay+auth", "E05": "E05 legit+auth",
    "E06": "E06 legit baseline", "E07": "E07 A1 no defense", "E08": "E08 A1+IDS",
    "E09": "E09 A1+access", "E10": "E10 authorized maint.", "E11": "E11 auth-not-authorized",
    "E12": "E12 legit baseline", "E13": "E13 A2 no defense", "E14": "E14 A2+IDS",
    "E15": "E15 A2+sessions", "E16": "E16 legit+defense", "E17": "E17 high legit demand",
}
COLORS = {
    "E01": "#1f4e79", "E02": "#c0392b", "E03": "#e67e22", "E04": "#2e86c1", "E05": "#117a65",
    "E06": "#1f4e79", "E07": "#c0392b", "E08": "#e67e22", "E09": "#2e86c1", "E10": "#117a65",
    "E11": "#7fb3d5", "E12": "#1f4e79", "E13": "#c0392b", "E14": "#e67e22", "E15": "#2e86c1",
    "E16": "#117a65", "E17": "#7fb3d5",
}
BLUE = "#1f4e79"
MID_BLUE = "#2e86c1"
LIGHT_BLUE = "#aed6f1"
RED = "#c0392b"
ORANGE = "#e67e22"
GRAY = "#5d6d7e"


def style():
    plt.rcParams.update({
        "figure.dpi": 140, "savefig.dpi": 300, "font.size": 9,
        "axes.titlesize": 10, "axes.labelsize": 9, "axes.grid": True,
        "grid.alpha": 0.25, "grid.linewidth": 0.5,
        "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
    })


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line]


def risk_rows(results, run_id):
    return read_jsonl(results / "risk" / f"{run_id}.jsonl")


def run_by_condition(payload):
    index = {}
    for run in payload["runs"]:
        index.setdefault(run["condition"], []).append(run)
    for condition in index:
        index[condition].sort(key=lambda item: item["repetition"])
    return index


def phase_events(run):
    phase = {"S03": "phase3", "S04": "phase4", "S05": "phase5"}[run["scenario"]]
    return read_jsonl(RAW_RESULTS / phase / run["run_id"] / "events.jsonl")


def relative_times(events):
    states = [row for row in events if row["event_type"] == "vehicle_state"]
    t0 = states[0]["simulation_time"]
    return t0


def fig_replay(results, index, output):
    run = index["E02"][0]
    rows = risk_rows(results, run["run_id"])
    events = phase_events(run)
    t0 = relative_times(events)
    intended = {row["simulation_frame"]: row["intended_control"] for row in events if row["event_type"] == "intended_control"}
    applied = {row["simulation_frame"]: row["applied_control"] for row in events if row["event_type"] == "control_applied"}
    states = [row for row in events if row["event_type"] == "vehicle_state"]
    frames = [row["simulation_frame"] for row in states]
    times = [row["simulation_time"] - t0 for row in states]
    risk_times = [row["simulation_time"] for row in rows]

    figure, axes = plt.subplots(3, 1, figsize=(8.4, 6.4), sharex=True)
    axes[0].plot(times, [intended[f]["steer"] for f in frames], color=GRAY, linestyle="--", label="intended")
    axes[0].plot(times, [applied[f]["steer"] for f in frames], color=RED, label="applied")
    axes[0].set_ylabel("steer")
    axes[0].legend(fontsize=7, loc="upper right")
    axes[0].set_title("E02 replay: command, curvature and CAN evidence")
    axes[1].plot(risk_times, [row["rcurv"] if row["rcurv"] is not None else np.nan for row in rows], color=MID_BLUE)
    axes[1].set_ylabel("rCURV")
    axes[2].plot(risk_times, [row["rcan_common"] for row in rows], color=BLUE, label="filtered")
    axes[2].plot(risk_times, [row["rcan_common_raw"] for row in rows], color=RED, linestyle=":", label="raw (incl. service-ID alerts)")
    axes[2].set_ylabel("rCAN")
    axes[2].set_xlabel("simulation time (s)")
    axes[2].legend(fontsize=7, loc="upper right")
    for axis in axes:
        axis.axvspan(4.5, 5.5, color=RED, alpha=0.08, linewidth=0)
    figure.tight_layout()
    figure.savefig(output / "fig1_replay_command_and_risk.png")
    plt.close(figure)


def fig_ecu(results, index, output):
    figure, axes = plt.subplots(2, 2, figsize=(9.2, 5.8), sharex=True)
    for column, condition in enumerate(("E07", "E09")):
        run = index[condition][0]
        rows = risk_rows(results, run["run_id"])
        events = phase_events(run)
        state_rows = [row for row in events if row["event_type"] == "ecu_state"]
        states = {"OPERATIONAL": 0, "MAINTENANCE": 1, "UNAVAILABLE": 2, "RECOVERING": 3}
        colors = {"OPERATIONAL": BLUE, "MAINTENANCE": "#117a65", "UNAVAILABLE": RED, "RECOVERING": ORANGE}
        for left, right, state in zip(state_rows, state_rows[1:] + state_rows[-1:], [row["ecu"]["state"] for row in state_rows]):
            axes[0][column].axvspan(
                left["simulation_time"], right["simulation_time"] + 0.05,
                color=colors[state], alpha=0.8, linewidth=0,
            )
        axes[0][column].set_yticks([])
        axes[0][column].set_title(LABELS[condition])
        axes[1][column].plot([row["simulation_time"] for row in rows], [row["cyber_index"] or 0 for row in rows], color=BLUE, label="R_cyber")
        axes[1][column].plot([row["simulation_time"] for row in rows], [row["rcan_used"] for row in rows], color=RED, linestyle="--", label="rCAN")
        axes[1][column].set_ylim(0, 1.05)
        axes[1][column].set_xlabel("simulation time (s)")
        axes[1][column].legend(fontsize=7)
    axes[0][0].set_ylabel("ECU state")
    axes[1][0].set_ylabel("risk")
    from matplotlib.patches import Patch
    axes[0][0].legend(
        handles=[Patch(color=BLUE, label="OPERATIONAL"), Patch(color=RED, label="UNAVAILABLE"),
                 Patch(color=ORANGE, label="RECOVERING"), Patch(color="#117a65", label="MAINTENANCE")],
        loc="upper center", bbox_to_anchor=(1.05, -0.02), ncol=4, fontsize=6,
    )
    figure.tight_layout()
    figure.savefig(output / "fig2_ecu_state_and_cyber.png")
    plt.close(figure)


def fig_sybil(results, index, output):
    figure, axes = plt.subplots(2, 3, figsize=(10.0, 5.4), sharex=True)
    for column, condition in enumerate(("E13", "E15", "E17")):
        run = index[condition][0]
        rows = risk_rows(results, run["run_id"])
        events = phase_events(run)
        sessions = [row for row in events if row["event_type"] == "session_state"]
        axes[0][column].plot(
            [row["simulation_time"] for row in sessions],
            [row["session"]["occupied"] for row in sessions],
            color=BLUE,
        )
        axes[0][column].axhline(sessions[0]["session"]["capacity"], color=GRAY, linestyle="--", linewidth=0.9)
        axes[0][column].set_ylim(0, sessions[0]["session"]["capacity"] + 1)
        axes[0][column].set_title(LABELS[condition])
        axes[1][column].plot([row["simulation_time"] for row in rows], [row["rcan_used"] for row in rows], color=BLUE, label="used (filtered)")
        axes[1][column].plot([row["simulation_time"] for row in rows], [row["rcan_used_raw"] for row in rows], color=RED, linestyle=":", label="raw (incl. service-ID alerts)")
        axes[1][column].set_ylim(0, 1.05)
        axes[1][column].set_xlabel("simulation time (s)")
    axes[0][0].set_ylabel("sessions occupied")
    axes[1][0].set_ylabel("rCAN")
    axes[1][0].legend(fontsize=7)
    figure.tight_layout()
    figure.savefig(output / "fig3_sybil_occupancy_and_cyber.png")
    plt.close(figure)


def _bar_value(analysis, condition, name, field="mean_of_means"):
    entry = analysis["aggregate"][condition].get(name)
    return 0.0 if not entry else entry.get(field, 0.0)


def fig_protected(analysis, output):
    groups = [
        ("Replay", ["E02", "E04"]),
        ("A1", ["E07", "E09"]),
        ("A2", ["E13", "E15"]),
    ]
    figure, (left, right) = plt.subplots(1, 2, figsize=(9.2, 3.8))
    width = 0.35
    for index, (name, conditions) in enumerate(groups):
        for offset, condition in enumerate(conditions):
            position = index + (offset - 0.5) * width
            cyber = _bar_value(analysis, condition, "rcan_used", "max")
            physical = _bar_value(analysis, condition, "physical_index", "max")
            left.bar(position, cyber, width, color=COLORS[condition], label=LABELS[condition])
            right.bar(position, physical, width, color=COLORS[condition], label=LABELS[condition])
            left.text(position, cyber, f"{cyber:.2f}", ha="center", va="bottom", fontsize=6)
            right.text(position, physical, f"{physical:.2f}", ha="center", va="bottom", fontsize=6)
    left.set_xticks(range(len(groups)))
    left.set_xticklabels([name for name, _ in groups])
    left.set_ylabel("max rCAN")
    left.set_title("Cyber evidence (max per run)")
    right.set_xticks(range(len(groups)))
    right.set_xticklabels([name for name, _ in groups])
    right.set_ylabel("max physical index")
    right.set_title("Physical consequence (max per run)")
    right.legend(fontsize=6, loc="upper left")
    figure.tight_layout()
    figure.savefig(output / "fig4_protected_vs_unprotected.png")
    plt.close(figure)


def fig_service_confounder(analysis, output):
    conditions = ["E12", "E13", "E14", "E15", "E16", "E17"]
    figure, axis = plt.subplots(figsize=(8.0, 3.8))
    width = 0.38
    for index, condition in enumerate(conditions):
        axis.bar(index - width / 2, _bar_value(analysis, condition, "rcan_used", "max"),
                 width, color=BLUE, label="used/filtered" if index == 0 else None)
        axis.bar(index + width / 2, _bar_value(analysis, condition, "rcan_used_raw", "max"),
                 width, color=RED, label="raw (incl. service IDs)" if index == 0 else None)
    axis.set_xticks(range(len(conditions)))
    axis.set_xticklabels(conditions)
    axis.set_ylabel("max rCAN")
    axis.set_ylim(0, 1.25)
    axis.set_title(
        "Service-channel IDS alerts: raw versus topology-filtered\n"
        "E17 is the negative control: raw evidence is not intrusion-specific",
        fontsize=9,
    )
    axis.legend(fontsize=7)
    figure.tight_layout()
    figure.savefig(output / "fig5_service_channel_confounder.png")
    plt.close(figure)


def fig_indicator_curves(results, index, output):
    conditions = ["E01", "E02", "E04", "E15"]
    indicators = [("rcan_used", "rCAN"), ("rcurv", "rCURV"), ("rttc", "rTTC"), ("rdeadline", "rDEADLINE")]
    figure, axes = plt.subplots(2, 2, figsize=(9.2, 5.6), sharex=True)
    for axis, (name, label) in zip(axes.ravel(), indicators):
        for condition in conditions:
            run = index[condition][0]
            rows = risk_rows(results, run["run_id"])
            axis.plot(
                [row["simulation_time"] for row in rows],
                [row[name] if row[name] is not None else np.nan for row in rows],
                color=COLORS[condition], linewidth=1.2, label=LABELS[condition],
            )
        axis.set_ylabel(label)
        axis.set_ylim(-0.05, 1.05)
    for axis in axes[1]:
        axis.set_xlabel("simulation time (s)")
    axes[0][0].legend(fontsize=6, ncol=2)
    figure.tight_layout()
    figure.savefig(output / "fig6_indicator_curves.png")
    plt.close(figure)


def fig_indices(analysis, output):
    conditions = ["E01", "E02", "E04", "E06", "E09", "E12", "E15", "E17"]
    figure, axis = plt.subplots(figsize=(9.0, 3.8))
    width = 0.27
    for offset, (name, color) in enumerate((("cyber_index", RED), ("physical_index", MID_BLUE), ("integrated_index", GRAY))):
        values = [_bar_value(analysis, condition, name) for condition in conditions]
        axis.bar([index + (offset - 1) * width for index in range(len(conditions))],
                 values, width, color=color, label=name)
    axis.set_xticks(range(len(conditions)))
    axis.set_xticklabels(conditions)
    axis.set_ylabel("mean index")
    axis.set_ylim(0, 0.7)
    axis.set_title("Aggregated indices (mean of available terms; coverage 0.87-0.90)")
    axis.legend(fontsize=7)
    figure.tight_layout()
    figure.savefig(output / "fig7_indices.png")
    plt.close(figure)


def fig_coverage(results, index, output):
    conditions = list(CONDITIONS)
    names = ["can", "deadline", "curv", "ttc"]
    matrix = np.zeros((len(conditions), len(names)))
    for row, condition in enumerate(conditions):
        run = index[condition][0]
        rows = risk_rows(results, run["run_id"])
        for column, name in enumerate(names):
            matrix[row, column] = sum(1 for item in rows if item["availability"].get(name)) / len(rows)
    figure, axis = plt.subplots(figsize=(6.4, 7.0))
    image = axis.imshow(matrix, aspect="auto", cmap="Blues", vmin=0, vmax=1)
    axis.set_xticks(range(len(names)))
    axis.set_xticklabels(names)
    axis.set_yticks(range(len(conditions)))
    axis.set_yticklabels(conditions)
    for row in range(len(conditions)):
        for column in range(len(names)):
            axis.text(column, row, f"{matrix[row, column]:.2f}", ha="center", va="center",
                      fontsize=7, color="white" if matrix[row, column] > 0.6 else "#1b2631")
    axis.set_title("Indicator availability (first repetition per condition)")
    figure.colorbar(image, ax=axis, fraction=0.046, pad=0.04)
    figure.tight_layout()
    figure.savefig(output / "fig8_coverage.png")
    plt.close(figure)


def fig_sensitivity(analysis, output):
    presets = list(analysis["sensitivity"].keys())
    conditions = list(CONDITIONS)
    figure, axis = plt.subplots(figsize=(9.0, 3.8))
    width = 0.2
    for offset, preset in enumerate(presets):
        values = [
            analysis["sensitivity"][preset].get(condition, {}).get("integrated_index", 0.0)
            for condition in conditions
        ]
        axis.bar([index + (offset - (len(presets) - 1) / 2) * width for index in range(len(conditions))],
                 values, width, label=preset)
    axis.set_xticks(range(len(conditions)))
    axis.set_xticklabels(conditions, fontsize=7)
    axis.set_ylabel("mean integrated index")
    axis.set_title("Weight sensitivity (predefined presets)")
    axis.legend(fontsize=7, ncol=4)
    figure.tight_layout()
    figure.savefig(output / "fig9_sensitivity.png")
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args()
    output = args.output_dir or (args.results / "figures")
    output.mkdir(parents=True, exist_ok=True)
    style()
    payload = json.loads((args.results / "runs.json").read_text())
    analysis = json.loads((args.results / "analysis.json").read_text())
    index = run_by_condition(payload)

    fig_replay(args.results, index, output)
    fig_ecu(args.results, index, output)
    fig_sybil(args.results, index, output)
    fig_protected(analysis, output)
    fig_service_confounder(analysis, output)
    fig_indicator_curves(args.results, index, output)
    fig_indices(analysis, output)
    fig_coverage(args.results, index, output)
    fig_sensitivity(analysis, output)

    manifest = {
        "runs": {key: [run["run_id"] for run in value] for key, value in sorted(index.items())},
        "figures": sorted(path.name for path in output.glob("fig*.png")),
        "analysis_thresholds": analysis["thresholds"],
        "note": "figures use only on-disk run artifacts",
    }
    (output / "figures_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))
    print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
