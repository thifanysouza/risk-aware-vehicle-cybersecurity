import glob
import inspect
import json
import math
import unittest
from pathlib import Path

from experimental.risk.aggregation import coverage, cyber_index, integrated_index, noisy_or, physical_index
from experimental.risk.configuration import PRESETS, RiskConfig, RiskWeights
from experimental.risk.indicators import (
    CANEvidenceWindow,
    classify_reason,
    curvature_risk,
    deadline_risk,
    ttc_risk,
)
from experimental.risk.monitor import RiskMonitor

PERIODS = {0x600: 0.1, 0x601: 0.1}


def config(**overrides):
    values = dict(
        curvature_k=0.3358,
        curvature_kappa_max=0.08,
        curvature_stable_seconds=0.3,
        service_can_ids=(0x610, 0x611),
        filter_service_unknown_ids=True,
    )
    values.update(overrides)
    return RiskConfig(**values).validate()


def observation(time_value, frame, **overrides):
    base = {
        "frame": frame,
        "time": time_value,
        "can": (),
        "defense": (),
        "accepts": (),
        "imu": None,
        "reference": None,
        "radar": None,
    }
    base.update(overrides)
    return base


class IndicatorTests(unittest.TestCase):
    def test_curvature_is_bounded_and_monotonic(self):
        low = curvature_risk(0.05, 0.05, 0.08)
        medium = curvature_risk(0.05, 0.09, 0.08)
        high = curvature_risk(0.05, 0.20, 0.08)
        self.assertGreaterEqual(low, 0.0)
        self.assertLessEqual(high, 1.0)
        self.assertLess(low, medium)
        self.assertLess(medium, high)

    def test_ttc_grows_as_margin_shrinks(self):
        self.assertLess(ttc_risk(4.0, 2.0), ttc_risk(1.0, 2.0))
        self.assertAlmostEqual(ttc_risk(0.0, 2.0), 1.0)
        with self.assertRaises(ValueError):
            ttc_risk(None, 2.0)

    def test_deadline_ramp(self):
        self.assertEqual(deadline_risk(0.05, 0.1, 3.0), 0.0)
        self.assertAlmostEqual(deadline_risk(0.2, 0.1, 3.0), 0.5)
        self.assertEqual(deadline_risk(1.0, 0.1, 3.0), 1.0)

    def test_reason_classification(self):
        self.assertEqual(classify_reason("invalid_authentication"), "authentication")
        self.assertEqual(classify_reason("operation_not_permitted"), "policy")
        self.assertEqual(classify_reason("invalid_length"), "structural")
        self.assertIsNone(classify_reason("quota_exceeded"))
        self.assertIsNone(classify_reason("duplicate_request"))
        self.assertIsNone(classify_reason(None))

    def test_window_deduplicates_and_prunes(self):
        window = CANEvidenceWindow(1.0, 2.0)
        self.assertTrue(window.add(1.0, "event-a", "ids"))
        self.assertFalse(window.add(1.1, "event-a", "ids"))
        self.assertEqual(window.count(1.2), 1)
        window.add(1.0, "event-b", "ids")
        self.assertEqual(window.count(1.2), 2)
        self.assertEqual(window.count(2.2), 0)


class AggregationTests(unittest.TestCase):
    def test_bounds_and_limits(self):
        self.assertEqual(noisy_or({"a": (1.0, 0.0)})[0], 0.0)
        self.assertEqual(noisy_or({"a": (1.0, 1.0)})[0], 1.0)
        self.assertIsNone(noisy_or({"a": (1.0, None)})[0])

    def test_monotonic(self):
        low = cyber_index(0.2, 0.1, RiskWeights())
        high = cyber_index(0.8, 0.1, RiskWeights())
        self.assertLess(low[0], high[0])

    def test_partial_coverage_and_integrated(self):
        cov = coverage({"can": True, "deadline": False, "curv": False, "ttc": True})
        self.assertTrue(cov["partial"])
        self.assertEqual(cov["count"], 2)
        physical, _ = physical_index(None, 0.5, RiskWeights())
        self.assertAlmostEqual(physical, 0.5)
        self.assertAlmostEqual(integrated_index(0.0, physical), 0.5)
        self.assertIsNone(integrated_index(None, None))

    def test_weights_change_result(self):
        unit = cyber_index(0.5, 0.0, RiskWeights())[0]
        half = cyber_index(0.5, 0.0, RiskWeights(can=0.5))[0]
        self.assertGreater(unit, half)

    def test_invalid_weights(self):
        with self.assertRaises(ValueError):
            RiskWeights(can=1.5).validate()
        with self.assertRaises(ValueError):
            RiskConfig(deadline_factor=1.0).validate()
        self.assertIn("unit", PRESETS)


class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.monitor = RiskMonitor(config(), PERIODS)

    def test_rejects_time_travel(self):
        self.monitor.update(observation(1.0, 1))
        with self.assertRaises(ValueError):
            self.monitor.update(observation(0.9, 2))

    def test_accept_requires_past_time(self):
        with self.assertRaises(ValueError):
            self.monitor.update(observation(0.0, 1, accepts=({"can_id": 0x600, "time": 0.1},)))

    def test_deadline_gap_raises_indicator(self):
        snapshot = self.monitor.update(observation(0.0, 1, accepts=({"can_id": 0x600, "time": 0.0},)))
        self.assertEqual(snapshot["rdeadline"], 0.0)
        snapshot = self.monitor.update(observation(0.35, 8))
        self.assertGreater(snapshot["rdeadline"], 0.0)
        self.assertTrue(snapshot["availability"]["deadline"])

    def test_curvature_gate_and_low_speed(self):
        base = observation(0.0, 1, reference={"steer": 0.2}, imu={"gyro_z": 0.067, "speed": 3.0})
        snapshot = self.monitor.update(base)
        self.assertIsNone(snapshot["rcurv"])
        snapshot = self.monitor.update(observation(0.35, 8, reference={"steer": 0.2}, imu={"gyro_z": 0.067, "speed": 3.0}))
        self.assertIsNotNone(snapshot["rcurv"])
        snapshot = self.monitor.update(observation(0.4, 9, reference={"steer": 0.2}, imu={"gyro_z": 0.067, "speed": 0.1}))
        self.assertIsNone(snapshot["rcurv"])

    def test_missing_radar_is_unavailable_and_empty_observation_is_zero(self):
        snapshot = self.monitor.update(observation(0.0, 1))
        self.assertIsNone(snapshot["rttc"])
        snapshot = self.monitor.update(observation(0.05, 2, radar={"detections": []}))
        self.assertEqual(snapshot["rttc"], 0.0)
        self.assertTrue(snapshot["coverage"]["available"]["ttc"])

    def test_service_unknown_id_filter_and_raw_variant(self):
        event = {"can_id": 0x611, "ids_alert": True, "ids_unknown_id": True, "key": "s1"}
        snapshot = self.monitor.update(observation(0.0, 1, can=(event,)))
        self.assertEqual(snapshot["rcan_common"], 0.0)
        self.assertGreater(snapshot["rcan_common_raw"], 0.0)
        raw_monitor = RiskMonitor(config(filter_service_unknown_ids=False), PERIODS)
        snapshot = raw_monitor.update(observation(0.0, 1, can=(event,)))
        self.assertGreater(snapshot["rcan_common"], 0.0)

    def test_control_ids_alert_counts(self):
        event = {"can_id": 0x600, "ids_alert": True, "ids_unknown_id": False, "key": "c1"}
        snapshot = self.monitor.update(observation(0.0, 1, can=(event,)))
        self.assertGreater(snapshot["rcan_common"], 0.0)

    def test_enriched_evidence_only_with_support(self):
        event = {"reason": "invalid_authentication", "frame": 1, "can_id": 0x611}
        snapshot = self.monitor.update(observation(0.0, 1, defense=(event,)))
        self.assertEqual(snapshot["rcan_common"], 0.0)
        self.assertIsNone(snapshot["rcan_enriched"])
        enriched = RiskMonitor(config(), PERIODS, enriched_supported=True)
        snapshot = enriched.update(observation(0.0, 1, defense=(event,)))
        self.assertGreater(snapshot["rcan_enriched"], 0.0)

    def test_reset_between_runs(self):
        self.monitor.update(observation(0.0, 1, can=({"can_id": 0x600, "ids_alert": True, "key": "x"},)))
        self.monitor.reset()
        snapshot = self.monitor.update(observation(0.0, 1))
        self.assertEqual(snapshot["rcan_common"], 0.0)
        self.assertIsNone(snapshot["rdeadline"])

    def test_causality_prefix_equals_full_run(self):
        ticks = []
        for index in range(8):
            can = [{"can_id": 0x600, "ids_alert": True, "key": f"e{index}"}] if index == 6 else []
            ticks.append(observation(index * 0.05, index, can=can))
        full = RiskMonitor(config(), PERIODS)
        snapshots_full = [full.update(tick) for tick in ticks]
        prefix = RiskMonitor(config(), PERIODS)
        snapshots_prefix = [prefix.update(tick) for tick in ticks[:7]]
        for name in ("rcan_common", "rcan_common_raw", "rttc", "cyber_index", "integrated_index"):
            self.assertEqual(snapshots_full[6][name], snapshots_prefix[6][name])

    def test_deterministic_outputs(self):
        ticks = [observation(index * 0.05, index) for index in range(5)]
        monitor_a = RiskMonitor(config(), PERIODS)
        monitor_b = RiskMonitor(config(), PERIODS)
        first = [monitor_a.update(tick) for tick in ticks]
        second = [monitor_b.update(tick) for tick in ticks]
        for left, right in zip(first, second):
            left.pop("processing_seconds")
            right.pop("processing_seconds")
            self.assertEqual(left, right)

    def test_no_ground_truth_parameter(self):
        signature = inspect.signature(RiskMonitor.update)
        self.assertEqual(list(signature.parameters), ["self", "observation"])
        self.assertEqual(list(inspect.signature(RiskMonitor.__init__).parameters), ["self", "config", "periods", "enriched_supported"])


class ConfigurationTests(unittest.TestCase):
    def test_roundtrip(self):
        original = config()
        restored = RiskConfig.from_dict(original.to_dict())
        self.assertEqual(original.to_dict(), restored.to_dict())

    def test_preset_changes_weights(self):
        preset = config().with_preset("half")
        self.assertEqual(preset.weights.can, 0.5)
        with self.assertRaises(ValueError):
            config().with_preset("missing")


class RealLogCompatibilityTests(unittest.TestCase):
    def test_replay_run_produces_expected_snapshots(self):
        results = Path("/mnt/yes-carla/risk-aware-cybersecurity/results/phase3")
        matches = sorted(glob.glob(str(results / "S03-E02-r01-*")))
        if not matches:
            self.skipTest("phase 3 artifacts not available")
        from reproduction.phase6 import loader
        run = loader.load_run(Path(matches[0]))
        _, control_ids, lengths, _ = loader.dbc_schema()
        monitor, observations, audit = loader.build_monitor(config(), run, control_ids, lengths)
        snapshots = [monitor.update(item) for item in observations]
        self.assertEqual(len(snapshots), 160)
        self.assertTrue(audit["ids_replay_matches"])
        if audit["live_ids_available"]:
            self.assertEqual(audit["live_ids_alerts"], audit["offline_ids_alerts"])
        self.assertGreater(max(s["rcan_common"] for s in snapshots), 0.5)
        self.assertGreater(max(s["rcurv"] for s in snapshots if s["rcurv"] is not None), 0.5)


if __name__ == "__main__":
    unittest.main()
