import json
import math
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from experimental.calibration import calibrate_intervals, calibrate_runs
from experimental.clock import TemporalAssociator
from experimental.config import load_config
from experimental.events import event, ids_view, validate_event
from experimental.logger import RunLogger
from experimental.provenance import ProvenanceLedger
from experimental.scenarios import intended_control
from experimental.serializers import imu


ROOT = Path(__file__).resolve().parents[1]


class ConfigurationTests(unittest.TestCase):
    def test_scenarios_load_and_have_stable_hashes(self):
        for scenario in ("S01", "S02"):
            first = load_config(ROOT / "configs" / "experiments" / f"{scenario}.json")
            second = load_config(ROOT / "configs" / "experiments" / f"{scenario}.json")
            self.assertEqual(first.scenario_id, scenario)
            self.assertEqual(first.config_hash(), second.config_hash())
            self.assertEqual(first.fixed_delta_seconds, 0.05)

    def test_invalid_timing_and_overlapping_segments_are_rejected(self):
        raw = json.loads((ROOT / "configs/experiments/S01.json").read_text())
        raw["fixed_delta_seconds"] = 0.1
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.json"
            path.write_text(json.dumps(raw))
            with self.assertRaisesRegex(ValueError, "fixed_delta"):
                load_config(path)
        raw["fixed_delta_seconds"] = 0.05
        raw["control_segments"][1]["start"] = 4.0
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "overlap.json"
            path.write_text(json.dumps(raw))
            with self.assertRaisesRegex(ValueError, "ordered"):
                load_config(path)

    def test_intended_control_is_deterministic(self):
        config = load_config(ROOT / "configs/experiments/S02.json")
        self.assertEqual(intended_control(config, 1.0).steer, 0.0)
        self.assertAlmostEqual(intended_control(config, 3.0).steer, 0.22)
        self.assertAlmostEqual(intended_control(config, 5.0).steer, -0.18)
        self.assertAlmostEqual(intended_control(config, 7.0).brake, 0.5)


class TemporalAssociationTests(unittest.TestCase):
    def test_can_is_associated_with_next_causal_frame(self):
        clock = TemporalAssociator(monotonic=lambda: 10.02)
        clock.update_snapshot(100, 5.0, monotonic_time=10.0)
        association = clock.associate_can(1_700_000_000.0)
        self.assertEqual(association.previous_frame, 100)
        self.assertEqual(association.simulation_frame, 101)
        self.assertAlmostEqual(association.target_simulation_time, 5.05)
        self.assertEqual(association.status, "on_time")

    def test_invalid_and_out_of_order_times_are_explicit(self):
        clock = TemporalAssociator()
        clock.update_snapshot(10, 1.0, monotonic_time=20.0)
        self.assertEqual(clock.associate_can(100.0, monotonic_time=19.0).status, "out_of_order")
        with self.assertRaises(ValueError):
            clock.associate_can(math.nan)
        with self.assertRaises(ValueError):
            clock.update_snapshot(10, 1.1, monotonic_time=21.0)

    def test_sensor_lateness_is_not_relabelled(self):
        self.assertEqual(TemporalAssociator.sensor_status(9, 10), "late")
        self.assertEqual(TemporalAssociator.sensor_status(10, 10), "on_time")
        self.assertEqual(TemporalAssociator.sensor_status(11, 10), "future")


class LoggingTests(unittest.TestCase):
    def test_incremental_logging_flush_and_checksums(self):
        with tempfile.TemporaryDirectory() as directory:
            run_dir = Path(directory) / "run"
            logger = RunLogger(run_dir, {"run_id": "R1"})
            record = event("tick", "R1", "S01", event_id="E1", simulation_frame=1)
            logger.append_event(record)
            logger.append_sensor("imu", event("sensor", "R1", "S01", event_id="E2", simulation_frame=1))
            logger.close({"status": "complete"})
            self.assertEqual(len((run_dir / "events.jsonl").read_text().splitlines()), 1)
            self.assertTrue((run_dir / "sensors/imu.jsonl").exists())
            self.assertIn("events.jsonl", (run_dir / "SHA256SUMS").read_text())

    def test_duplicate_and_missing_data_handling(self):
        with tempfile.TemporaryDirectory() as directory:
            logger = RunLogger(Path(directory) / "run", {"run_id": "R1"})
            record = event("can_rx", "R1", "S01", event_id="same", event_status="missing_payload")
            logger.append_event(record)
            with self.assertRaisesRegex(ValueError, "duplicate"):
                logger.append_event(record)
            logger.close()
        with self.assertRaises(ValueError):
            validate_event({"event_id": "x"})


class ProvenanceTests(unittest.TestCase):
    def test_unique_match_and_unknown(self):
        ledger = ProvenanceLedger(match_window_seconds=0.1)
        emission = ledger.record(0x600, b"\x01", monotonic_time=1.0)
        match = ledger.match(0x600, b"\x01", monotonic_time=1.01)
        self.assertEqual(match, {"status": "matched", "emission_id": emission.emission_id})
        self.assertEqual(ledger.match(0x600, b"\x01", monotonic_time=1.02)["status"], "unknown")

    def test_identical_concurrent_messages_are_ambiguous(self):
        ledger = ProvenanceLedger(match_window_seconds=0.1)
        ledger.record(0x604, b"\x01", monotonic_time=1.0)
        ledger.record(0x604, b"\x01", origin="synthetic_event", experimental_label="attack", monotonic_time=1.001)
        self.assertEqual(ledger.match(0x604, b"\x01", monotonic_time=1.01)["status"], "ambiguous")

    def test_ids_view_excludes_ground_truth_and_intended_control(self):
        record = event("can_rx", "R1", "S01", can_id=0x600, payload="01", experimental_label="attack", intended_control={"throttle": 1})
        view = ids_view(record)
        self.assertEqual(view["can_id"], 0x600)
        self.assertNotIn("experimental_label", view)
        self.assertNotIn("intended_control", view)


class CalibrationTests(unittest.TestCase):
    def test_calibration_uses_intervals_and_records_samples(self):
        messages = [
            {"can_id": 0x600, "socketcan_timestamp": 10.0 + index * 0.1}
            for index in range(12)
        ]
        result = calibrate_intervals(messages)
        self.assertAlmostEqual(result["600"]["mean_timestamp_diff"], 0.1)
        self.assertEqual(result["600"]["sample_count"], 11)

    def test_calibration_rejects_invalid_order_and_ignores_small_groups(self):
        with self.assertRaisesRegex(ValueError, "strictly increasing"):
            calibrate_intervals([
                {"can_id": 0x600, "socketcan_timestamp": 2.0},
                {"can_id": 0x600, "socketcan_timestamp": 1.0},
            ], minimum_intervals=1)
        self.assertEqual(calibrate_intervals([
            {"can_id": 0x600, "socketcan_timestamp": 1.0},
            {"can_id": 0x600, "socketcan_timestamp": 1.1},
        ]), {})

    def test_calibration_does_not_create_cross_run_interval(self):
        runs = [
            [{"can_id": 0x600, "socketcan_timestamp": index * 0.1} for index in range(7)],
            [{"can_id": 0x600, "socketcan_timestamp": index * 0.1} for index in range(7)],
        ]
        result = calibrate_runs(runs, minimum_intervals=10)
        self.assertEqual(result["600"]["sample_count"], 12)
        self.assertAlmostEqual(result["600"]["mean_timestamp_diff"], 0.1)


class SerializerTests(unittest.TestCase):
    def test_imu_units_match_carla_sensor_contract(self):
        vector = SimpleNamespace(x=1.0, y=2.0, z=3.0)
        measurement = SimpleNamespace(
            frame=7,
            timestamp=1.25,
            accelerometer=vector,
            gyroscope=vector,
            compass=0.5,
        )

        record = imu(measurement)

        self.assertEqual(record["accelerometer"]["unit"], "m/s^2")
        self.assertEqual(record["gyroscope"]["unit"], "rad/s")
        self.assertEqual(record["compass_unit"], "rad")


if __name__ == "__main__":
    unittest.main()
