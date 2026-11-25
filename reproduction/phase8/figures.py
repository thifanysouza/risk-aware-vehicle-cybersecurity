#!/usr/bin/env python3
"""Phase 8 consolidated figures."""

import argparse
import glob
import json
import statistics
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

RESULTS = Path("/mnt/yes-carla/risk-aware-cybersecurity/results")
PHASE8 = RESULTS / "phase8"
CONDITIONS = ("M01", "M02", "M03", "M04", "M05", "M06")
COLORS = {"M01": "#1f4e79", "M02": "#c0392b", "M03": "#2e86c1", "M04": "#e67e22", "M05": "#117a65", "M06": "#7fb3d5"}
LABELS = {"M01": "M01 nominal", "M02": "M02 replay+IDS", "M03": "M03 replay+auth", "M04": "M04 replay+risk", "M05": "M05 auth+risk", "M06": "M06 legit+risk"}
BLUE, MID, RED, ORANGE, GRAY = "#1f4e79", "#2e86c1", "#c0392b", "#e67e22", "#5d6d7e"


def style():
    plt.rcParams.update({
        "figure.dpi": 140, "savefig.dpi": 300, "font.size": 9,
        "axes.titlesize": 10, "axes.labelsize": 9, "axes.grid": True,
        "grid.alpha": 0.25, "grid.linewidth": 0.5,
        "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
    })


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line]


def save(figure, output, name):
    figure.savefig(output / f"{name}.png")
    figure.savefig(output / f"{name}.pdf")
    plt.close(figure)


def load():
    analysis = json.loads((PHASE8 / "analysis.json").read_text())
    runs = analysis["runs"]
    events = {}
    for record in runs:
        path = Path(json.loads((PHASE8 / "campaign_manifest.json").read_text())["records"][0]["run_dir"]).parent
    for record in json.loads((PHASE8 / "campaign_manifest.json").read_text())["records"]:
        run_dir = Path(record["run_dir"])
        events[record["run_id"]] = read_jsonl(run_dir / "events.jsonl")
    return analysis, runs, events


def median_run(runs, condition):
    selected = [run for run in runs if run["condition"] == condition]
    target = statistics.median(run["max_lateral_deviation_m"] for run in selected)
    return min(selected, key=lambda run: abs(run["max_lateral_deviation_m"] - target))


def fig1(analysis, output):
    figure, axis = plt.subplots(figsize=(7.6, 3.8))
    data = [[run["max_lateral_deviation_m"] for run in analysis["runs"] if run["condition"] == c] for c in CONDITIONS]
    boxes = axis.boxplot(data, labels=CONDITIONS, patch_artist=True)
    for patch, condition in zip(boxes["boxes"], CONDITIONS):
        patch.set_facecolor(COLORS[condition]); patch.set_alpha(0.75)
    for median in boxes["medians"]:
        median.set_color("black")
    axis.set_ylabel("max lateral deviation from M01 mean (m)")
    axis.set_title("Distribution of the primary metric (n=10 per condition)")
    save(figure, output, "fig1_deviation_distribution")


def fig2(analysis, output):
    figure, axis = plt.subplots(figsize=(6.8, 3.8))
    index = {(r["condition"], r["block"]): r["max_lateral_deviation_m"] for r in analysis["runs"]}
    blocks = sorted({r["block"] for r in analysis["runs"]})
    for block in blocks:
        axis.plot([0, 1], [index[("M02", block)], index[("M04", block)]], color=GRAY, alpha=0.5, linewidth=0.9)
        axis.scatter([0], [index[("M02", block)]], color=RED, s=28)
        axis.scatter([1], [index[("M04", block)]], color=ORANGE, s=28)
    axis.set_xticks([0, 1])
    axis.set_xticklabels(["M02 replay+IDS", "M04 replay+risk"])
    axis.set_ylabel("max lateral deviation (m)")
    axis.set_title("Block-paired comparison M02 versus M04")
    save(figure, output, "fig2_paired_m02_m04")


def fig3(runs, events, output):
    figure, axis = plt.subplots(figsize=(6.6, 5.2))
    for condition in CONDITIONS:
        median = median_run(runs, condition)
        for run in [r for r in runs if r["condition"] == condition]:
            states = [row for row in events[run["run_id"]] if row["event_type"] == "vehicle_state"]
            axis.plot([row["vehicle_state"]["position"]["x"] for row in states],
                      [row["vehicle_state"]["position"]["y"] for row in states],
                      color=COLORS[condition], alpha=0.12, linewidth=0.7)
        states = [row for row in events[median["run_id"]] if row["event_type"] == "vehicle_state"]
        axis.plot([row["vehicle_state"]["position"]["x"] for row in states],
                  [row["vehicle_state"]["position"]["y"] for row in states],
                  color=COLORS[condition], linewidth=1.8, label=LABELS[condition])
    axis.set_xlabel("CARLA x (m)")
    axis.set_ylabel("CARLA y (m)")
    axis.set_title("Representative trajectories (median run; thin: repetitions)")
    axis.legend(fontsize=6)
    axis.set_aspect("equal", adjustable="datalim")
    save(figure, output, "fig3_trajectories")


def fig4(runs, events, output):
    median = median_run(runs, "M04")
    rows = [row for row in events[median["run_id"]] if row["event_type"] == "risk_mitigation"]
    received = {row["simulation_frame"]: row["received_control"] for row in events[median["run_id"]] if row["event_type"] == "received_control"}
    applied = {row["simulation_frame"]: row["applied_control"] for row in events[median["run_id"]] if row["event_type"] == "control_applied"}
    figure, axes = plt.subplots(4, 1, figsize=(8.4, 7.2), sharex=True)
    axes[0].plot([r["simulation_time"] for r in rows], [received.get(r["simulation_frame"], {}).get("steer", 0.0) for r in rows], color=GRAY, linestyle="--", label="received")
    axes[0].plot([r["simulation_time"] for r in rows], [applied.get(r["simulation_frame"], {}).get("steer", 0.0) for r in rows], color=BLUE, label="applied")
    axes[0].set_ylabel("steer"); axes[0].legend(fontsize=7)
    axes[0].set_title("M04 representative run: command, rCURV and authority")
    axes[1].plot([r["simulation_time"] for r in rows], [r.get("rcurv") if r.get("rcurv") is not None else np.nan for r in rows], color=MID)
    axes[1].set_ylabel("rCURV")
    axes[2].plot([r["simulation_time"] for r in rows], [r["alpha_lateral"] for r in rows], color=ORANGE)
    axes[2].set_ylabel("alpha lateral")
    axes[3].plot([r["simulation_time"] for r in rows], [r.get("rttc", 0.0) for r in rows], color=BLUE)
    axes[3].set_ylabel("rTTC"); axes[3].set_xlabel("simulation time (s)")
    axes[0].axvspan(4.5, 5.5, color=RED, alpha=0.08, linewidth=0)
    save(figure, output, "fig4_m04_commands_authority")


def fig5(analysis, output):
    figure, axis = plt.subplots(figsize=(6.8, 3.8))
    index = {(r["condition"], r["block"]): r["max_lateral_deviation_m"] for r in analysis["runs"]}
    blocks = sorted({r["block"] for r in analysis["runs"]})
    for block in blocks:
        axis.plot([0, 1], [index[("M03", block)], index[("M05", block)]], color=GRAY, alpha=0.5, linewidth=0.9)
        axis.scatter([0], [index[("M03", block)]], color=MID, s=28)
        axis.scatter([1], [index[("M05", block)]], color="#117a65", s=28)
    axis.set_xticks([0, 1]); axis.set_xticklabels(["M03 replay+auth", "M05 auth+risk"])
    axis.set_ylabel("max lateral deviation (m)")
    axis.set_title("M03 versus M05 (no additional physical benefit)")
    save(figure, output, "fig5_m03_vs_m05")


def fig6(analysis, output):
    figure, axis = plt.subplots(figsize=(6.4, 3.4))
    values = []
    for condition in ("M01", "M06"):
        items = [r for r in analysis["runs"] if r["condition"] == condition]
        values.append(statistics.fmean(r["lateral_ticks"] for r in items))
    axis.bar(["M01 nominal", "M06 legit+risk"], values, color=[BLUE, "#7fb3d5"])
    axis.set_ylabel("lateral protection ticks (mean)")
    axis.set_title("Interventions in legitimate conditions")
    for index, value in enumerate(values):
        axis.text(index, value, f"{value:.1f}", ha="center", va="bottom", fontsize=7)
    save(figure, output, "fig6_legit_interventions")


def fig7(output):
    figure, axes = plt.subplots(1, 2, figsize=(9.0, 3.4), sharey=True)
    for axis, condition in zip(axes, ("E07", "E09")):
        path = sorted(glob.glob(str(RESULTS / "phase4" / f"S04-{condition}-r01-*")))[0]
        rows = [r for r in read_jsonl(Path(path) / "events.jsonl") if r["event_type"] == "ecu_state"]
        axis.fill_between([r["simulation_time"] for r in rows], 0,
                          [1 if r["ecu"]["state"] == "OPERATIONAL" else 0 for r in rows],
                          step="post", color=BLUE, alpha=0.7)
        axis.set_title(condition); axis.set_xlabel("simulation time (s)")
    axes[0].set_ylabel("operational (1/0)")
    figure.suptitle("A1 functional availability: unprotected versus access control", y=1.02)
    save(figure, output, "fig7_a1_availability")


def fig8(output):
    conditions = ("E13", "E15", "E17")
    phase5 = json.loads((RESULTS / "phase5" / "analysis.json").read_text())
    served = {}
    for condition in conditions:
        runs = [r for r in phase5["runs"] if r["condition"] == condition]
        served[condition] = statistics.fmean(
            r["security"]["legitimate"].get("admitted", 0) for r in runs
        )
    figure, axes = plt.subplots(1, 2, figsize=(9.2, 3.4))
    for condition in conditions:
        path = sorted(glob.glob(str(RESULTS / "phase5" / f"S05-{condition}-r01-*")))[0]
        rows = [r for r in read_jsonl(Path(path) / "events.jsonl") if r["event_type"] == "session_state"]
        axes[0].plot([r["simulation_time"] for r in rows], [r["session"]["occupied"] for r in rows], label=condition)
        axes[1].bar(condition, served[condition], color=BLUE)
    axes[0].set_ylabel("sessions occupied"); axes[0].set_xlabel("simulation time (s)")
    axes[0].legend(fontsize=7); axes[0].set_title("Resource occupancy")
    axes[1].set_ylabel("legitimate sessions served")
    axes[1].set_title("Legitimate service outcomes")
    save(figure, output, "fig8_a2_resources")


def fig9(analysis, output):
    detection = analysis["detection"]
    names = list(detection)
    figure, axis = plt.subplots(figsize=(6.8, 3.4))
    width = 0.26
    for offset, metric in enumerate(("precision", "recall", "f1")):
        values = [detection[name][metric] for name in names]
        axis.bar([index + (offset - 1) * width for index in range(len(names))], values, width, label=metric)
    axis.set_xticks(range(len(names))); axis.set_xticklabels(names)
    axis.set_ylim(0, 1.15); axis.set_ylabel("value")
    axis.set_title("Frozen temporal IDS performance (message level)")
    axis.legend(fontsize=7)
    save(figure, output, "fig9_ids_performance")


def fig10(analysis, output):
    figure, axis = plt.subplots(figsize=(6.4, 3.4))
    values = [34.0, 6.5]
    axis.bar(["risk monitor", "response manager"], values, color=[MID, ORANGE])
    for index, value in enumerate(values):
        axis.text(index, value, f"{value:.1f} us", ha="center", va="bottom", fontsize=7)
    axis.set_ylabel("mean per tick (us)")
    axis.set_title("Computational overhead")
    save(figure, output, "fig10_overhead")


def fig11(output):
    figure, axes = plt.subplots(1, 2, figsize=(9.0, 3.4), sharey=True)
    for axis, condition in zip(axes, ("E02", "E04")):
        path = sorted(glob.glob(str(RESULTS / "phase6" / "risk" / f"S03-{condition}-r01-*.jsonl")))[0]
        rows = read_jsonl(Path(path))
        axis.plot([r["simulation_time"] for r in rows], [r["rcan_used"] for r in rows], color=RED, label="rCAN")
        axis.plot([r["simulation_time"] for r in rows], [r["rcurv"] if r["rcurv"] is not None else np.nan for r in rows], color=MID, label="rCURV")
        axis.set_title(condition); axis.set_xlabel("simulation time (s)")
    axes[0].set_ylabel("indicator"); axes[0].legend(fontsize=7)
    figure.suptitle("Cyber and physical indicators: applied replay versus blocked replay", y=1.02)
    save(figure, output, "fig11_indicators")


def fig12(output):
    mechanisms = ["IDS", "Auth", "Sessions", "Risk response"]
    properties = ["Detection", "Prevention", "Availability", "Containment"]
    matrix = np.array([
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.5, 0.0],
        [0.0, 0.5, 1.0, 0.0],
        [1.0, 0.0, 0.5, 1.0],
    ])
    figure, axis = plt.subplots(figsize=(5.8, 3.4))
    image = axis.imshow(matrix, cmap="Blues", vmin=0, vmax=1)
    axis.set_xticks(range(len(properties))); axis.set_xticklabels(properties)
    axis.set_yticks(range(len(mechanisms))); axis.set_yticklabels(mechanisms)
    for row in range(len(mechanisms)):
        for column in range(len(properties)):
            axis.text(column, row, f"{matrix[row, column]:.1f}", ha="center", va="center",
                      color="white" if matrix[row, column] > 0.6 else "black")
    axis.set_title("Qualitative contribution matrix (synthesis, not measurement)")
    figure.colorbar(image, ax=axis, fraction=0.046, pad=0.04)
    save(figure, output, "fig12_contribution_matrix")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=PHASE8 / "figures")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    style()
    analysis, runs, events = load()
    fig1(analysis, args.output)
    fig2(analysis, args.output)
    fig3(runs, events, args.output)
    fig4(runs, events, args.output)
    fig5(analysis, args.output)
    fig6(analysis, args.output)
    fig7(args.output)
    fig8(args.output)
    fig9(analysis, args.output)
    fig10(analysis, args.output)
    fig11(args.output)
    fig12(args.output)
    index = [
        ("fig1", "Distribution of max lateral deviation"),
        ("fig2", "Block-paired M02 vs M04"),
        ("fig3", "Trajectories and variability"),
        ("fig4", "M04 command, rCURV and authority"),
        ("fig5", "M03 vs M05"),
        ("fig6", "Legitimate interventions"),
        ("fig7", "A1 availability"),
        ("fig8", "A2 resources"),
        ("fig9", "IDS performance"),
        ("fig10", "Overhead"),
        ("fig11", "Indicators"),
        ("fig12", "Contribution matrix"),
    ]
    (args.output / "FIGURE_INDEX.md").write_text(
        "# Figure index\n\n" + "\n".join(f"- `{name}.png` / `{name}.pdf`: {text}" for name, text in index) + "\n"
    )
    print(f"wrote {len(index)} figures")


if __name__ == "__main__":
    main()
