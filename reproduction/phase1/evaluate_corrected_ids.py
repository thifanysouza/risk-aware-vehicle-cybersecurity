#!/usr/bin/env python3
"""Leakage-aware offline evaluation of the corrected original ID/time IDS."""

import argparse
import contextlib
import io
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import can

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from defense.id_time_intrusion_detection import IdTimeIntrusionDetection


def read_candump(path):
    messages = []
    for line in path.read_text().splitlines():
        timestamp_text, _bus, frame = line.split()
        frame_id, payload = frame.split("#", 1)
        messages.append(
            {
                "timestamp": float(timestamp_text.strip("()")),
                "can_id": int(frame_id, 16),
                "payload": bytes.fromhex(payload),
                "label": 0,
            }
        )
    return messages


def split_by_time(messages, calibration_fraction=0.60):
    first = messages[0]["timestamp"]
    last = messages[-1]["timestamp"]
    cutoff = first + (last - first) * calibration_fraction
    calibration = [message for message in messages if message["timestamp"] <= cutoff]
    evaluation = [message for message in messages if message["timestamp"] > cutoff]
    return calibration, evaluation, cutoff


def calibrate(messages):
    timestamps = defaultdict(list)
    for message in messages:
        timestamps[message["can_id"]].append(message["timestamp"])

    result = {}
    for can_id, values in timestamps.items():
        intervals = [right - left for left, right in zip(values, values[1:])]
        if intervals:
            mean = statistics.mean(intervals)
            std = statistics.stdev(intervals) if len(intervals) > 1 else 0.0
        else:
            mean = 0.0
            std = 0.0
        result[f"{can_id:X}"] = {
            "mean_timestamp_diff": mean,
            "std_timestamp_diff": std,
            "msg_type": "periodic" if len(intervals) >= 10 and std < 0.01 else "sporadic",
            "calibration_messages": len(values),
        }
    return result


def injected_messages(start, can_id, payload, count, period):
    return [
        {
            "timestamp": start + index * period,
            "can_id": can_id,
            "payload": bytes(payload),
            "label": 1,
        }
        for index in range(count)
    ]


def metric_div(numerator, denominator):
    return numerator / denominator if denominator else None


def evaluate_scenario(statistics_path, legitimate, injected=()):
    detector = IdTimeIntrusionDetection()
    with contextlib.redirect_stdout(io.StringIO()):
        detector.load(statistics_path)

    stream = sorted([*legitimate, *injected], key=lambda item: item["timestamp"])
    tp = fp = tn = fn = 0
    first_attack_timestamp = None
    first_detection_timestamp = None
    with contextlib.redirect_stdout(io.StringIO()):
        for item in stream:
            if item["label"] and first_attack_timestamp is None:
                first_attack_timestamp = item["timestamp"]
            before = sum(detector.intrusion_counter.values())
            detector.run(
                can.Message(
                    arbitration_id=item["can_id"],
                    data=item["payload"],
                    timestamp=item["timestamp"],
                    is_extended_id=item["can_id"] > 0x7FF,
                )
            )
            predicted = sum(detector.intrusion_counter.values()) > before
            if predicted and first_detection_timestamp is None and item["label"]:
                first_detection_timestamp = item["timestamp"]
            if item["label"] and predicted:
                tp += 1
            elif item["label"]:
                fn += 1
            elif predicted:
                fp += 1
            else:
                tn += 1

    precision = metric_div(tp, tp + fp)
    recall = metric_div(tp, tp + fn)
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision is not None and recall is not None and precision + recall
        else None
    )
    return {
        "unit": "message",
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "false_positive_rate": metric_div(fp, fp + tn),
        "detection_latency_seconds": (
            first_detection_timestamp - first_attack_timestamp
            if first_detection_timestamp is not None
            else None
        ),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--calibration-output", type=Path, required=True)
    args = parser.parse_args()

    messages = read_candump(args.input)
    calibration, evaluation, cutoff = split_by_time(messages)
    calibrated_statistics = calibrate(calibration)
    args.calibration_output.parent.mkdir(parents=True, exist_ok=True)
    args.calibration_output.write_text(
        json.dumps(calibrated_statistics, indent=2, sort_keys=True) + "\n"
    )

    attack_start = evaluation[0]["timestamp"] + 1.0
    scenarios = {
        "legitimate_only": [],
        "unknown_id_dos": injected_messages(
            attack_start, 0x000, [0] * 6, count=50, period=0.005
        ),
        "hand_brake_spoof": injected_messages(
            attack_start, 0x604, [1], count=40, period=0.02
        ),
        "high_beam_spoof": injected_messages(
            attack_start, 0x60D, [4, 0, 0, 0], count=40, period=0.02
        ),
    }
    results = {
        "source": str(args.input),
        "calibration_fraction": 0.60,
        "calibration_cutoff_timestamp": cutoff,
        "calibration_messages": len(calibration),
        "evaluation_legitimate_messages": len(evaluation),
        "label_source": "recorded baseline is legitimate; synthetic injected frames are attacks",
        "labels_are_not_detector_inputs": True,
        "scenarios": {
            name: evaluate_scenario(args.calibration_output, evaluation, injected)
            for name, injected in scenarios.items()
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")
    print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
