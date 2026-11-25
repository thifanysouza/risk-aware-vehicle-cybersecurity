import tempfile
import unittest
from pathlib import Path

from experimental.authentication import (
    MAX_COUNTER,
    FreshnessReceiver,
    MessageAuthenticator,
    SequenceCounters,
)
from can_network.dbc import load_and_validate
from experimental.control import ControlFrameRejected, communication_failsafe, decode_control_frame
from experimental.events import event, ids_view
from experimental.logger import RunLogger
from experimental.config import load_config
from experimental.replay import FixtureCapture, ReplayPlan, load_replay_plan, require_virtual_can


KEY = b"phase3-unit-test-key-material"
CAN_ID = 0x602
PAYLOAD = b"\x9b\x00\x00\x00"


class AuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.sender = MessageAuthenticator(KEY, session_id=7)
        self.receiver = FreshnessReceiver(KEY, session_id=7, pending_timeout_seconds=0.05)

    def protect(self, payload=PAYLOAD, counter=1):
        return self.sender.protect(CAN_ID, payload, counter)

    def receive_pair(self, pair, start=1.0):
        pending = self.receiver.receive_data(pair.data_can_id, pair.data_payload, start)
        decision = self.receiver.receive_auth(pair.auth_can_id, pair.auth_payload, start + 0.001)
        return pending, decision

    def test_accepts_legitimate_authenticated_message(self):
        pending, decision = self.receive_pair(self.protect())
        self.assertEqual(pending.status, "pending")
        self.assertTrue(decision.accepted)
        self.assertEqual(decision.status, "authenticated")
        self.assertEqual(decision.data_payload, PAYLOAD)

    def test_rejects_replayed_old_counter(self):
        pair = self.protect()
        self.assertTrue(self.receive_pair(pair)[1].accepted)
        decision = self.receive_pair(pair, start=2.0)[1]
        self.assertFalse(decision.accepted)
        self.assertEqual(decision.reason, "stale_counter")

    def test_rejects_tampered_content(self):
        pair = self.protect()
        self.receiver.receive_data(CAN_ID, b"\x00\x00\x00\x00", 1.0)
        decision = self.receiver.receive_auth(pair.auth_can_id, pair.auth_payload, 1.001)
        self.assertEqual(decision.reason, "invalid_authentication")

    def test_rejects_invalid_and_incomplete_authentication(self):
        pair = self.protect()
        self.receiver.receive_data(CAN_ID, pair.data_payload, 1.0)
        corrupted = pair.auth_payload[:-1] + bytes([pair.auth_payload[-1] ^ 1])
        self.assertEqual(
            self.receiver.receive_auth(pair.auth_can_id, corrupted, 1.001).reason,
            "invalid_authentication",
        )
        self.assertEqual(
            self.receiver.receive_auth(pair.auth_can_id, b"short", 1.002).reason,
            "incomplete_authentication",
        )

    def test_duplicate_pending_data_is_ambiguous(self):
        pair = self.protect()
        self.receiver.receive_data(CAN_ID, pair.data_payload, 1.0)
        self.receiver.receive_data(CAN_ID, pair.data_payload, 1.0001)
        decision = self.receiver.receive_auth(pair.auth_can_id, pair.auth_payload, 1.001)
        self.assertEqual(decision.reason, "ambiguous_pending_data")

    def test_out_of_order_and_delayed_messages_are_rejected(self):
        pair = self.protect()
        self.receiver.receive_data(CAN_ID, pair.data_payload, 2.0)
        self.assertEqual(
            self.receiver.receive_auth(pair.auth_can_id, pair.auth_payload, 1.9).reason,
            "out_of_order_time",
        )
        receiver = FreshnessReceiver(KEY, 7, pending_timeout_seconds=0.05)
        receiver.receive_data(CAN_ID, pair.data_payload, 1.0)
        self.assertEqual(receiver.expire(1.1)[0].reason, "authentication_timeout")

    def test_session_reset_rejects_old_session_and_accepts_new(self):
        old_pair = self.protect()
        self.receiver.reset_session(KEY, session_id=8)
        self.receiver.receive_data(CAN_ID, old_pair.data_payload, 1.0)
        self.assertEqual(
            self.receiver.receive_auth(old_pair.auth_can_id, old_pair.auth_payload, 1.001).reason,
            "session_mismatch",
        )
        new_pair = MessageAuthenticator(KEY, 8).protect(CAN_ID, PAYLOAD, 1)
        fresh = FreshnessReceiver(KEY, 8)
        self.assertTrue(self.receive_with(fresh, new_pair).accepted)

    @staticmethod
    def receive_with(receiver, pair):
        receiver.receive_data(pair.data_can_id, pair.data_payload, 1.0)
        return receiver.receive_auth(pair.auth_can_id, pair.auth_payload, 1.001)

    def test_counter_limit_never_wraps(self):
        counters = SequenceCounters()
        counters._values[CAN_ID] = MAX_COUNTER - 1
        self.assertEqual(counters.next(CAN_ID), MAX_COUNTER)
        with self.assertRaises(OverflowError):
            counters.next(CAN_ID)

    def test_stray_frames_are_rejected_not_raised(self):
        self.assertEqual(
            self.receiver.receive_data(0x123, PAYLOAD, 1.0).reason,
            "unprotected_can_id",
        )
        self.assertEqual(
            self.receiver.receive_data(CAN_ID, b"", 1.0).reason,
            "invalid_payload_length",
        )
        self.assertEqual(
            self.receiver.receive_auth(0x123, PAYLOAD, 1.0).reason,
            "unrecognized_authentication_id",
        )


class ReplayTests(unittest.TestCase):
    def test_s03_and_disabled_replay_configuration_load(self):
        root = Path(__file__).resolve().parents[1]
        scenario = load_config(root / "configs/experiments/S03.json")
        plan = load_replay_plan(root / "configs/experiments/S03_replay.json")
        self.assertEqual(scenario.scenario_id, "S03")
        self.assertFalse(plan.enabled)
        plan.validate(scenario.duration_seconds)

    def test_replay_is_disabled_by_default_and_bounded(self):
        disabled = ReplayPlan().validate(8.0)
        self.assertIsNone(disabled.due(4.5))
        plan = ReplayPlan(enabled=True).validate(8.0)
        self.assertEqual([plan.due(4.5 + index * 0.2) for index in range(6)], list(range(6)))
        self.assertIsNone(plan.due(5.7))
        with self.assertRaises(ValueError):
            ReplayPlan(enabled=True, event_count=21).validate(8.0)

    def test_fixture_is_captured_once_from_target(self):
        capture = FixtureCapture(ReplayPlan(enabled=True))
        self.assertIsNone(capture.consider(0x600, b"\x01", 2.5, "other"))
        fixture = capture.consider(CAN_ID, PAYLOAD, 2.5, "original")
        self.assertEqual(fixture.original_emission_id, "original")
        self.assertIs(capture.consider(CAN_ID, b"new", 3.0, "later"), fixture)

    def test_virtual_interface_guard_accepts_only_virtual_vcan(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            class_net = root / "class/net"
            virtual = root / "devices/virtual/net/vcan0"
            physical = root / "devices/pci0000:00/can0"
            class_net.mkdir(parents=True)
            virtual.mkdir(parents=True)
            physical.mkdir(parents=True)
            (virtual / "type").write_text("280\n")
            (physical / "type").write_text("280\n")
            (class_net / "vcan0").symlink_to(virtual)
            (class_net / "vcan1").symlink_to(physical)
            self.assertEqual(require_virtual_can("vcan0", class_net), virtual)
            with self.assertRaisesRegex(RuntimeError, "non-virtual"):
                require_virtual_can("vcan1", class_net)
            with self.assertRaisesRegex(RuntimeError, "vcanN"):
                require_virtual_can("can0", class_net)

    def test_ground_truth_stays_out_of_operational_and_ids_views(self):
        with tempfile.TemporaryDirectory() as directory:
            logger = RunLogger(Path(directory) / "run", {"run_id": "R"})
            operational = event("can_rx", "R", "S03", can_id=CAN_ID, payload=PAYLOAD.hex())
            truth = event(
                "replay_truth", "R", "S03",
                experimental_label="replay", original_emission_id="source",
            )
            logger.append_event(operational)
            logger.append_ground_truth(truth)
            logger.close({"status": "complete"})
            self.assertNotIn("experimental_label", ids_view(operational))
            self.assertNotIn("replay", (Path(directory) / "run/events.jsonl").read_text())
            self.assertIn("replay", (Path(directory) / "run/ground_truth.jsonl").read_text())


class ControlGateTests(unittest.TestCase):
    def test_only_validated_frame_changes_control_snapshot(self):
        import carla

        database, _ = load_and_validate("data/carla.dbc")
        initial = carla.VehicleControl(steer=-0.2)
        payload = database.get_message_by_name("STEER").encode({"STEER_signal": 200})
        updated, name, decoded = decode_control_frame(database, initial, CAN_ID, payload)
        self.assertEqual(name, "STEER")
        self.assertEqual(decoded["STEER_signal"], 200)
        self.assertAlmostEqual(updated.steer, (200 / 255.0) * 2.0 - 1.0)
        self.assertAlmostEqual(initial.steer, -0.2)

    def test_unknown_and_malformed_frames_are_rejected_without_mutation(self):
        import carla

        database, _ = load_and_validate("data/carla.dbc")
        initial = carla.VehicleControl(steer=-0.2)
        with self.assertRaisesRegex(ControlFrameRejected, "unknown_can_id"):
            decode_control_frame(database, initial, 0x123, PAYLOAD)
        with self.assertRaisesRegex(ControlFrameRejected, "invalid_payload_length"):
            decode_control_frame(database, initial, CAN_ID, PAYLOAD[:-1])
        self.assertAlmostEqual(initial.steer, -0.2)

    def test_non_control_message_preserves_snapshot(self):
        import carla

        database, _ = load_and_validate("data/carla.dbc")
        initial = carla.VehicleControl(throttle=0.4, steer=0.1)
        message = database.get_message_by_name("DOORS")
        payload = message.encode({"DOORS_signal": 1})
        updated, name, _ = decode_control_frame(
            database, initial, message.frame_id, payload
        )
        self.assertEqual(name, "DOORS")
        self.assertAlmostEqual(updated.throttle, 0.4)
        self.assertAlmostEqual(updated.steer, 0.1)

    def test_communication_failsafe_releases_command_and_brakes(self):
        failsafe = communication_failsafe()
        self.assertEqual(failsafe.throttle, 0.0)
        self.assertEqual(failsafe.steer, 0.0)
        self.assertEqual(failsafe.brake, 0.5)


if __name__ == "__main__":
    unittest.main()
