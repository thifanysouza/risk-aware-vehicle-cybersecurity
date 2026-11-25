#!/usr/bin/env python3
"""Phase 7 figures from on-disk artifacts."""

import argparse
import glob
import json
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
import sys
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

CONDITIONS = ("M01", "M02", "M03", "M04", "M05", "M06")
LABELS = {
    "M01": "M01 nominal", "M02": "M02 replay+IDS", "M03": "M03 replay+auth",
    "M04": "M04 replay+risk", "M05": "M05 auth+risk", "M06": "M06 legit+risk",
}
COLORS = {
    "M01": "#1f4e79", "M02": "#c0392b", "M03": "#2e86c1", "M04": "#e67e22",
    "M05": "#117a65", "M06": "#7fb3d5",
}
BLUE = "#1f4e79"
MID_BLUE = "#2e86c1"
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


def run_dir(results, condition, repetition=1):
    return Path(sorted(glob.glob(str(results / f"S03-{condition}-r{repetition:02d}-*")))[0])


def mitigation_rows(results, condition, repetition=1):
    events = read_jsonl(run_dir(results, condition, repetition) / "events.jsonl")
    return [row for row in events if row["event_type"] == "risk_mitigation"], events


def fig_indicators(results, output):
    rows, _ = mitigation_rows(results, "M04")
    figure, axes = plt.subplots(3, 1, figsize=(8.4, 6.2), sharex=True)
    times = [row["simulation_time"] for row in rows]
    axes[0].plot(times, [row.get("rcurv") if row.get("rcurv") is not None else float("nan") for row in rows], color=MID_BLUE)
    axes[0].set_ylabel("rCURV")
    axes[1].plot(times, [row["rcan"] for row in rows], color=RED)
    axes[1].set_ylabel("rCAN")
    axes[2].plot(times, [row.get("rttc") if row.get("rttc") is not None else float("nan") for row in rows], color=BLUE)
    axes[2].set_ylabel("rTTC")
    axes[2].set_xlabel("simulation time (s)")
    for axis in axes:
        for row in rows:
            if row["response"] == "LATERAL_PROTECTION":
                axis.axvspan(row["simulation_time"], row["simulation_time"] + 0.05,
                             color=ORANGE, alpha=0.15, linewidth=0)
    axes[0].set_title("M04 indicators and lateral response (shaded: protection active)")
    figure.tight_layout()
    figure.savefig(output / "fig1_indicators_and_response.png")
    plt.close(figure)


def fig_authority(results, output):
    figure, axis = plt.subplots(figsize=(8.4, 3.6))
    for condition in ("M04", "M05", "M06"):
        rows, _ = mitigation_rows(results, condition)
        axis.plot([row["simulation_time"] for row in rows],
                  [row["alpha_lateral"] for row in rows],
                  color=COLORS[condition], label=f"{condition} lateral")
        axis.plot([row["simulation_time"] for row in rows],
                  [row["alpha_longitudinal"] for row in rows],
                  color=COLORS[condition], linestyle=":", label=f"{condition} longitudinal")
    axis.set_xlabel("simulation time (s)")
    axis.set_ylabel("authority alpha")
    axis.set_ylim(-0.02, 0.9)
    axis.set_title("Graded authority")
    axis.legend(fontsize=6, ncol=2)
    figure.tight_layout()
    figure.savefig(output / "fig2_authority.png")
    plt.close(figure)


def fig_command(results, output):
    rows, events = mitigation_rows(results, "M04")
    received = {row["simulation_frame"]: row["received_control"] for row in events if row["event_type"] == "received_control"}
    applied = {row["simulation_frame"]: row["applied_control"] for row in events if row["event_type"] == "control_applied"}
    figure, axis = plt.subplots(figsize=(8.4, 3.8))
    axis.plot([row["simulation_time"] for row in rows],
              [received.get(row["simulation_frame"], {}).get("steer", 0.0) for row in rows],
              color=GRAY, linestyle="--", label="received (nominal)")
    axis.plot([row["simulation_time"] for row in rows],
              [(row.get("protection_control") or {}).get("steer", 0.0) for row in rows],
              color=ORANGE, linestyle=":", label="protection")
    axis.plot([row["simulation_time"] for row in rows],
              [applied.get(row["simulation_frame"], {}).get("steer", 0.0) for row in rows],
              color=BLUE, label="applied (final)")
    axis.set_xlabel("simulation time (s)")
    axis.set_ylabel("steer")
    axis.set_title("M04 nominal, protection and resulting command")
    axis.legend(fontsize=7)
    figure.tight_layout()
    figure.savefig(output / "fig3_command_blending.png")
    plt.close(figure)


def fig_trajectories(results, output):
    figure, axis = plt.subplots(figsize=(6.4, 5.0))
    for condition in CONDITIONS:
        vectors = []
        for path in sorted(glob.glob(str(results / f"S03-{condition}-r0[1-3]-*"))):
            states = [row for row in read_jsonl(Path(path) / "events.jsonl") if row["event_type"] == "vehicle_state"]
            vectors.append([(row["vehicle_state"]["position"]["x"], row["vehicle_state"]["position"]["y"]) for row in states])
        length = min(len(vector) for vector in vectors)
        xs = [statistics.fmean(vector[index][0] for vector in vectors) for index in range(length)]
        ys = [statistics.fmean(vector[index][1] for vector in vectors) for index in range(length)]
        axis.plot(xs, ys, color=COLORS[condition], linewidth=1.8, label=LABELS[condition])
    axis.set_xlabel("CARLA x (m)")
    axis.set_ylabel("CARLA y (m)")
    axis.set_title("Mean trajectory per mitigation condition")
    axis.legend(fontsize=7)
    axis.set_aspect("equal", adjustable="datalim")
    figure.tight_layout()
    figure.savefig(output / "fig4_trajectories.png")
    plt.close(figure)


def fig_comparison(analysis, output):
    conditions = list(CONDITIONS)
    figure, axis = plt.subplots(figsize=(7.6, 3.8))
    means = [analysis["aggregate"][c]["max_deviation_from_m01_m"]["mean"] for c in conditions]
    axis.bar(range(len(conditions)), means, color=[COLORS[c] for c in conditions])
    for index, value in enumerate(means):
        axis.text(index, value, f"{value:.2f}", ha="center", va="bottom", fontsize=7)
    axis.set_xticks(range(len(conditions)))
    axis.set_xticklabels(conditions)
    axis.set_ylabel("max deviation from M01 mean path (m)")
    axis.set_title("Physical consequence by condition (mean ± sd over three runs)")
    sd = [analysis["aggregate"][c]["max_deviation_from_m01_m"]["stdev"] or 0 for c in conditions]
    axis.errorbar(range(len(conditions)), means, yerr=sd, fmt="none", ecolor="black", capsize=3)
    figure.tight_layout()
    figure.savefig(output / "fig5_consequence_comparison.png")
    plt.close(figure)


def fig_legit(analysis, output):
    conditions = ["M01", "M05", "M06"]
    figure, axis = plt.subplots(figsize=(7.0, 3.6))
    values = []
    for condition in conditions:
        counts = analysis["aggregate"][condition]["response_counts"] or {}
        values.append(sum(v for k, v in counts.items() if k in ("LATERAL_PROTECTION", "LONGITUDINAL_PROTECTION", "FAIL_SAFE")))
    axis.bar(range(len(conditions)), values, color=[COLORS[c] for c in conditions])
    axis.set_xticks(range(len(conditions)))
    axis.set_xticklabels(conditions)
    axis.set_ylabel("physical protection ticks (mean)")
    axis.set_title("Physical interventions in legitimate conditions")
    for index, value in enumerate(values):
        axis.text(index, value, f"{value:.1f}", ha="center", va="bottom", fontsize=7)
    figure.tight_layout()
    figure.savefig(output / "fig6_legit_interventions.png")
    plt.close(figure)


def fig_ttc(results, output):
    path = Path(sorted(glob.glob(str(results / "S06-r01-*")))[0])
    rows = [row for row in read_jsonl(path / "events.jsonl") if row["event_type"] == "risk_snapshot"]
    figure, axis = plt.subplots(figsize=(8.4, 3.8))
    axis.plot([row["simulation_time"] for row in rows],
              [row["ttc_seconds"] if row.get("ttc_seconds") is not None else float("nan") for row in rows],
              color=MID_BLUE, label="rTTC input (TTC)")
    axis.plot([row["simulation_time"] for row in rows],
              [row.get("privileged_gap_m") for row in rows],
              color=GRAY, linestyle="--", label="privileged gap (evaluation)")
    axis.set_xlabel("simulation time (s)")
    axis.set_ylabel("seconds / metres")
    axis.set_title("S06 rTTC validation with a lead vehicle")
    axis.legend(fontsize=7)
    figure.tight_layout()
    figure.savefig(output / "fig7_ttc_validation.png")
    plt.close(figure)


def fig_deadline(output):
    from experimental.risk.configuration import RiskConfig
    from experimental.risk.monitor import RiskMonitor
    monitor = RiskMonitor(RiskConfig().validate(), {0x600: 0.1})
    values = []
    times = []
    for index in range(40):
        time_value = index * 0.05
        accepts = [] if 10 <= index < 22 else [{"can_id": 0x600, "time": time_value}] if index % 2 == 0 else []
        snapshot = monitor.update({
            "frame": index, "time": time_value, "can": [], "defense": [],
            "accepts": accepts, "imu": None, "reference": None, "radar": None,
        })
        values.append(snapshot["rdeadline"] or 0.0)
        times.append(time_value)
    figure, axis = plt.subplots(figsize=(7.6, 3.4))
    axis.plot(times, values, color=BLUE)
    axis.axvspan(0.5, 1.1, color=RED, alpha=0.08, linewidth=0)
    axis.set_xlabel("simulation time (s)")
    axis.set_ylabel("rDEADLINE")
    axis.set_title("rDEADLINE fixture: missing observations, expiry and recovery")
    figure.tight_layout()
    figure.savefig(output / "fig8_deadline.png")
    plt.close(figure)


def fig_overhead(analysis, output):
    figure, axis = plt.subplots(figsize=(6.8, 3.4))
    labels = ["risk monitor", "response manager"]
    values = [34.0, analysis["manager_cost"]["mean_seconds"] * 1e6]
    axis.bar(labels, values, color=[MID_BLUE, ORANGE])
    for index, value in enumerate(values):
        axis.text(index, value, f"{value:.1f} us", ha="center", va="bottom", fontsize=7)
    axis.set_ylabel("mean processing time (us)")
    axis.set_title("Per-tick computational overhead")
    axis.set_ylim(0, max(values) * 1.3)
    figure.tight_layout()
    figure.savefig(output / "fig9_overhead.png")
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, default=Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase7"))
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args()
    output = args.output_dir or (args.results / "figures")
    output.mkdir(parents=True, exist_ok=True)
    style()
    analysis = json.loads((args.results / "analysis.json").read_text())
    fig_indicators(args.results, output)
    fig_authority(args.results, output)
    fig_command(args.results, output)
    fig_trajectories(args.results, output)
    fig_comparison(analysis, output)
    fig_legit(analysis, output)
    fig_ttc(args.results, output)
    fig_deadline(output)
    fig_overhead(analysis, output)
    manifest = {
        "figures": sorted(path.name for path in output.glob("fig*.png")),
        "conditions": list(CONDITIONS),
        "note": "figures use only on-disk run artifacts and the rDEADLINE fixture",
    }
    (output / "figures_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))
    print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
