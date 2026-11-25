import contextlib
import io
import json
import re
import unittest
from pathlib import Path
from unittest import mock

import can
import carla

from can_network.dbc import REQUIRED_SIGNALS, load_and_validate
from can_network.network import CAN_Network
from attacks.reverse_engineering import FEATURE_CAN_ID_PAYLOAD_MAPPER
from cyberattacks_module import denial_of_service_func, spoofing_attacks_func
from defense.id_time_intrusion_detection import (
    IdTimeIntrusionDetection,
    QueueStats,
    normalize_can_id,
)
from vehicle_controls_module import KeyboardSenderControl


ROOT = Path(__file__).resolve().parents[1]
DBC_PATH = ROOT / "data" / "carla.dbc"
STATS_PATH = ROOT / "data" / "candump-2026-04-17_225932_parsed_statistics.json"
LOG_PATH = ROOT / "data" / "candump-2026-04-17_225932.log"


class FakeBus:
    def __init__(self, messages=()):
        self.messages = list(messages)
        self.sent = []

    def recv(self, timeout=0):
        return self.messages.pop(0) if self.messages else None

    def send(self, message):
        self.sent.append(message)


class StopAfterFirstSendBus(FakeBus):
    def send(self, message):
        self.sent.append(message)
        raise RuntimeError("stop after first send")


def network_without_socket(messages=()):
    network = CAN_Network.__new__(CAN_Network)
    network.db, network.cycle_times = load_and_validate(DBC_PATH)
    network.recvd_controls = carla.VehicleControl()
    network.bus = FakeBus(messages)
    network.door_change_state = False
    network.current_lights = carla.VehicleLightState.NONE
    return network


class DbcCharacterizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db, cls.cycle_times = load_and_validate(DBC_PATH)

    def test_required_dbc_loads_and_has_expected_cycle_times(self):
        self.assertEqual(self.cycle_times["THROTTLE"], 0.1)
        self.assertEqual(self.cycle_times["HAND_BRAKE"], 0.2)
        self.assertEqual(self.cycle_times["GEAR"], 0.2)
        self.assertNotIn("DOORS", self.cycle_times)

    def test_supported_signals_round_trip_and_match_payload_size(self):
        for message_name, signal_name in REQUIRED_SIGNALS.items():
            with self.subTest(message=message_name):
                dbc_message = self.db.get_message_by_name(message_name)
                raw = dbc_message.encode({signal_name: 1})
                decoded = dbc_message.decode(raw)
                self.assertEqual(len(raw), dbc_message.length)
                self.assertEqual(decoded[signal_name], 1)

    def test_build_msg_uses_dbc_frame_and_payload_length(self):
        network = network_without_socket()
        message = network._build_msg("THROTTLE", 128)
        dbc_message = network.db.get_message_by_name("THROTTLE")
        self.assertEqual(message.arbitration_id, dbc_message.frame_id)
        self.assertEqual(len(message.data), dbc_message.length)
        self.assertEqual(
            network.db.decode_message(message.arbitration_id, message.data)[
                REQUIRED_SIGNALS["THROTTLE"]
            ],
            128,
        )


class ReceiverCharacterizationTests(unittest.TestCase):
    def test_known_message_updates_control(self):
        network = network_without_socket()
        message = network._build_msg("THROTTLE", 128)
        network.bus.messages.append(message)
        controls = network.recv_msg()
        self.assertAlmostEqual(controls.throttle, 128 / 255.0)

    def test_unknown_id_is_rejected_and_next_known_message_is_processed(self):
        unknown = can.Message(arbitration_id=0x123, data=[0], is_extended_id=False)
        network = network_without_socket()
        known = network._build_msg("THROTTLE", 128)
        network.bus.messages.extend([unknown, known])
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            controls = network.recv_msg()
        self.assertIn("unknown arbitration_id 0x123", output.getvalue())
        self.assertAlmostEqual(controls.throttle, 128 / 255.0)

    def test_invalid_payload_length_is_rejected_and_reception_continues(self):
        invalid = can.Message(arbitration_id=0x600, data=[1], is_extended_id=False)
        network = network_without_socket()
        known = network._build_msg("BRAKE", 64)
        network.bus.messages.extend([invalid, known])
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            controls = network.recv_msg()
        self.assertIn("invalid payload length", output.getvalue())
        self.assertEqual(controls.throttle, 0.0)
        self.assertAlmostEqual(controls.brake, 64 / 255.0)


class PeriodicScheduleCharacterizationTests(unittest.TestCase):
    def test_each_due_message_uses_its_own_timer(self):
        class ScheduledNetwork:
            cycle_times = {"THROTTLE": 0.1, "BRAKE": 0.2}

            def __init__(self):
                self.calls = []

            def send_throttle_msg(self, control):
                self.calls.append("THROTTLE")

            def send_brake_msg(self, control):
                self.calls.append("BRAKE")

        network = ScheduledNetwork()
        with mock.patch("vehicle_controls_module.time.time", return_value=10.0):
            controller = KeyboardSenderControl(network)
        with mock.patch("vehicle_controls_module.time.time", return_value=10.11):
            controller._send_periodic_messages()
        self.assertEqual(network.calls, ["THROTTLE"])
        with mock.patch("vehicle_controls_module.time.time", return_value=10.21):
            controller._send_periodic_messages()
        self.assertEqual(network.calls, ["THROTTLE", "THROTTLE", "BRAKE"])


class DetectorCharacterizationTests(unittest.TestCase):
    @staticmethod
    def periodic_detector(*can_ids, mean=0.1, std=0.003):
        detector = IdTimeIntrusionDetection()
        detector.known_ids = set(can_ids)
        detector.can_ids_statistics = {
            can_id: {
                "msg_type": "periodic",
                "mean_timestamp_diff": mean,
                "std_timestamp_diff": std,
            }
            for can_id in can_ids
        }
        detector.reset()
        return detector

    def test_queue_stats_window(self):
        stats = QueueStats(maxlen=3)
        for value in (1.0, 2.0, 3.0, 4.0):
            stats.add(value)
        self.assertEqual(stats.get_values(), [2.0, 3.0, 4.0])
        self.assertAlmostEqual(stats.mean(), 3.0)

    def test_detector_loads_baseline(self):
        detector = IdTimeIntrusionDetection()
        with contextlib.redirect_stdout(io.StringIO()):
            detector.load(STATS_PATH)
        self.assertIn(0x600, detector.known_ids)

    def test_can_id_normalization_accepts_configuration_forms(self):
        self.assertEqual(normalize_can_id("600"), 0x600)
        self.assertEqual(normalize_can_id("0x600"), 0x600)
        self.assertEqual(normalize_can_id("60D"), 0x60D)
        self.assertEqual(normalize_can_id("0x60d"), 0x60D)
        self.assertEqual(normalize_can_id(0x600), 0x600)
        self.assertNotEqual(normalize_can_id("600"), normalize_can_id("601"))

    def test_can_id_normalization_rejects_invalid_representations(self):
        for value in ("", "0x", "0xGG", "-1", True, 1.5, 0x20000000):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    normalize_can_id(value)

    def test_recorded_legitimate_id_is_recognized(self):
        detector = IdTimeIntrusionDetection()
        with contextlib.redirect_stdout(io.StringIO()):
            detector.load(STATS_PATH)
            detector.run(can.Message(arbitration_id=0x600, data=[0] * 4, timestamp=1.0))
        self.assertNotIn(0x600, detector.intrusion_counter)
        self.assertEqual(detector.regular_counter, 1)

    def test_regular_timestamps_do_not_trigger_temporal_alert(self):
        detector = self.periodic_detector(0x600)
        with contextlib.redirect_stdout(io.StringIO()):
            for index in range(12):
                detector.run(
                    can.Message(
                        arbitration_id=0x600,
                        data=[0] * 4,
                        timestamp=index * 0.1,
                    )
                )
        self.assertNotIn(0x600, detector.intrusion_counter)
        self.assertEqual(detector.regular_counter, 12)

    def test_small_legitimate_jitter_does_not_trigger_alert(self):
        detector = self.periodic_detector(0x600, std=0.002)
        timestamp = 0.0
        with contextlib.redirect_stdout(io.StringIO()):
            detector.run(can.Message(arbitration_id=0x600, timestamp=timestamp))
            for interval in [0.098, 0.102] * 6:
                timestamp += interval
                detector.run(can.Message(arbitration_id=0x600, timestamp=timestamp))
        self.assertNotIn(0x600, detector.intrusion_counter)

    def test_incompatible_period_triggers_alert_after_warmup(self):
        detector = self.periodic_detector(0x600)
        with contextlib.redirect_stdout(io.StringIO()):
            for index in range(11):
                detector.run(
                    can.Message(arbitration_id=0x600, timestamp=index * 0.2)
                )
        self.assertEqual(detector.intrusion_counter.get(0x600), 1)

    def test_interleaved_ids_keep_independent_timing_state(self):
        detector = self.periodic_detector(0x600, 0x601)
        with contextlib.redirect_stdout(io.StringIO()):
            for index in range(12):
                detector.run(
                    can.Message(arbitration_id=0x600, timestamp=index * 0.1)
                )
                detector.run(
                    can.Message(arbitration_id=0x601, timestamp=index * 0.1 + 0.05)
                )
        self.assertEqual(detector.intrusion_counter, {})

    def test_first_periodic_message_only_initializes_state(self):
        detector = self.periodic_detector(0x600)
        with contextlib.redirect_stdout(io.StringIO()):
            detector.run(can.Message(arbitration_id=0x600, timestamp=10.0))
        self.assertEqual(detector.regular_counter, 1)
        self.assertEqual(detector.intrusion_counter, {})
        self.assertEqual(detector.running_statistics[0x600]["last_timestamp"], 10.0)
        self.assertEqual(len(detector.running_statistics[0x600]["intervals"]), 0)

    def test_reset_clears_runtime_state_and_preserves_calibration(self):
        detector = self.periodic_detector(0x600)
        with contextlib.redirect_stdout(io.StringIO()):
            detector.run(can.Message(arbitration_id=0x600, timestamp=1.0))
        detector.reset()
        self.assertEqual(detector.regular_counter, 0)
        self.assertEqual(detector.intrusion_counter, {})
        self.assertEqual(detector.running_statistics, {})
        self.assertIn(0x600, detector.known_ids)

    def test_invalid_and_out_of_order_timestamps_are_alerts(self):
        detector = self.periodic_detector(0x600)
        with contextlib.redirect_stdout(io.StringIO()):
            detector.run(can.Message(arbitration_id=0x600, timestamp=1.0))
            detector.run(can.Message(arbitration_id=0x600, timestamp=0.9))
            detector.run(can.Message(arbitration_id=0x600, timestamp=float("nan")))
        self.assertEqual(detector.intrusion_counter.get(0x600), 2)

    def test_event_driven_message_does_not_use_temporal_window(self):
        detector = IdTimeIntrusionDetection()
        detector.known_ids = {0x60C}
        detector.can_ids_statistics = {0x60C: {"msg_type": "sporadic"}}
        detector.reset()
        with contextlib.redirect_stdout(io.StringIO()):
            detector.run(
                can.Message(arbitration_id=0x60C, timestamp=float("nan"))
            )
        self.assertEqual(detector.regular_counter, 1)
        self.assertEqual(detector.running_statistics, {})


class ExistingAttackCharacterizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db, _ = load_and_validate(DBC_PATH)

    def test_spoof_payload_lengths_match_dbc(self):
        for feature, attack in FEATURE_CAN_ID_PAYLOAD_MAPPER.items():
            with self.subTest(feature=feature):
                message = self.db.get_message_by_frame_id(attack["id"])
                self.assertEqual(len(attack["payload"]), message.length)

    def test_light_spoof_payloads_decode_to_documented_carla_states(self):
        light_message = self.db.get_message_by_name("GENERAL_LIGHTS")
        signal = REQUIRED_SIGNALS["GENERAL_LIGHTS"]
        expected_states = {
            "high_beam": int(carla.VehicleLightState.HighBeam),
            "internal_lights": int(carla.VehicleLightState.Interior),
            "low_beam": int(carla.VehicleLightState.LowBeam),
            "fog_lights": int(carla.VehicleLightState.Fog),
            "lights_off": int(carla.VehicleLightState.NONE),
            "position_lights": int(carla.VehicleLightState.Position),
            "left_blink": int(carla.VehicleLightState.LeftBlinker),
            "right_blink": int(carla.VehicleLightState.RightBlinker),
        }
        for feature, expected_state in expected_states.items():
            with self.subTest(feature=feature):
                attack = FEATURE_CAN_ID_PAYLOAD_MAPPER[feature]
                decoded = light_message.decode(bytes(attack["payload"]))
                self.assertEqual(decoded[signal], expected_state)

    def test_light_sender_preserves_interior_light_bit(self):
        network = network_without_socket()
        network.send_current_lights_msg(carla.VehicleLightState.Interior)
        sent = network.bus.sent[0]
        decoded = network.db.decode_message(sent.arbitration_id, sent.data)
        self.assertEqual(
            decoded[REQUIRED_SIGNALS["GENERAL_LIGHTS"]],
            int(carla.VehicleLightState.Interior),
        )

    def test_dos_generator_first_frame(self):
        bus = StopAfterFirstSendBus()
        with contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(RuntimeError, "stop after first send"):
                denial_of_service_func(bus, 0.1)
        self.assertEqual(bus.sent[0].arbitration_id, 0x000)
        self.assertEqual(bytes(bus.sent[0].data), bytes([0] * 6))

    def test_spoof_generator_first_frame(self):
        bus = StopAfterFirstSendBus()
        with contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(RuntimeError, "stop after first send"):
                spoofing_attacks_func(bus, "hand_brake", 0.1)
        self.assertEqual(bus.sent[0].arbitration_id, 0x604)
        self.assertEqual(bytes(bus.sent[0].data), b"\x01")


class ExistingLogCharacterizationTests(unittest.TestCase):
    LINE = re.compile(
        r"^\((?P<timestamp>\d+\.\d+)\) (?P<bus>\S+) "
        r"(?P<can_id>[0-9A-Fa-f]+)#(?P<payload>[0-9A-Fa-f]*)$"
    )

    def test_existing_candump_log_format_and_payload_lengths(self):
        db, _ = load_and_validate(DBC_PATH)
        checked = 0
        for line in LOG_PATH.read_text().splitlines():
            match = self.LINE.fullmatch(line)
            self.assertIsNotNone(match, line)
            self.assertEqual(match.group("bus"), "vcan0")
            frame_id = int(match.group("can_id"), 16)
            payload = bytes.fromhex(match.group("payload"))
            self.assertEqual(len(payload), db.get_message_by_frame_id(frame_id).length)
            checked += 1
        self.assertGreater(checked, 0)

    def test_statistics_keys_do_not_match_detector_runtime_key_format(self):
        statistics = json.loads(STATS_PATH.read_text())
        self.assertIn("600", statistics)
        self.assertNotIn(hex(0x600), statistics)


if __name__ == "__main__":
    unittest.main()
