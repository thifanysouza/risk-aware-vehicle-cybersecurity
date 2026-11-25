import unittest

from experimental.risk.monitor import RiskMonitor

PERIODS = {0x600: 0.1, 0x601: 0.2}


def config():
    from experimental.risk.configuration import RiskConfig
    return RiskConfig().validate()


def observation(time_value, frame, accepts=(), can=()):
    return {
        "frame": frame,
        "time": time_value,
        "can": list(can),
        "defense": (),
        "accepts": list(accepts),
        "imu": None,
        "reference": None,
        "radar": None,
    }


class DeadlineFixtureTests(unittest.TestCase):
    def test_periodic_sequence_keeps_zero(self):
        monitor = RiskMonitor(config(), PERIODS)
        for index in range(21):
            time_value = index * 0.05
            accepts = []
            if index % 2 == 0:
                accepts.append({"can_id": 0x600, "time": time_value})
            if index % 4 == 0:
                accepts.append({"can_id": 0x601, "time": time_value})
            snapshot = monitor.update(observation(time_value, index, accepts))
            self.assertEqual(snapshot["rdeadline"], 0.0)

    def test_legitimate_jitter_stays_small(self):
        monitor = RiskMonitor(config(), PERIODS)
        monitor.update(observation(0.0, 0, [{"can_id": 0x600, "time": 0.0}]))
        snapshot = monitor.update(observation(0.12, 2))
        self.assertGreater(snapshot["rdeadline"], 0.0)
        self.assertLess(snapshot["rdeadline"], 0.2)
        monitor.update(observation(0.14, 3, [{"can_id": 0x600, "time": 0.14}]))
        snapshot = monitor.update(observation(0.18, 4))
        self.assertEqual(snapshot["rdeadline"], 0.0)

    def test_missing_observation_grows_and_recovers(self):
        monitor = RiskMonitor(config(), PERIODS)
        monitor.update(observation(0.0, 0, [{"can_id": 0x600, "time": 0.0}]))
        snapshot = monitor.update(observation(0.40, 8))
        self.assertEqual(snapshot["rdeadline"], 1.0)
        monitor.update(observation(0.45, 9, [{"can_id": 0x600, "time": 0.45}]))
        snapshot = monitor.update(observation(0.50, 10))
        self.assertEqual(snapshot["rdeadline"], 0.0)

    def test_received_but_not_accepted_is_not_progress(self):
        monitor = RiskMonitor(config(), PERIODS)
        monitor.update(observation(0.0, 0, [{"can_id": 0x600, "time": 0.0}]))
        for index in range(1, 9):
            frame = {"can_id": 0x600, "dlc": 1, "payload": "00", "key": f"k{index}"}
            snapshot = monitor.update(observation(index * 0.05, index, can=[frame]))
        self.assertEqual(snapshot["rdeadline"], 1.0)
        snapshot = monitor.update(
            observation(0.45, 9, [{"can_id": 0x600, "time": 0.45}])
        )
        self.assertEqual(snapshot["rdeadline"], 0.0)

    def test_never_accepted_is_unavailable(self):
        monitor = RiskMonitor(config(), PERIODS)
        snapshot = monitor.update(observation(0.0, 0))
        self.assertIsNone(snapshot["rdeadline"])
        self.assertFalse(snapshot["availability"]["deadline"])

    def test_worst_flow_dominates(self):
        monitor = RiskMonitor(config(), PERIODS)
        monitor.update(observation(0.0, 0, [
            {"can_id": 0x600, "time": 0.0},
            {"can_id": 0x601, "time": 0.0},
        ]))
        snapshot = monitor.update(observation(0.30, 6))
        self.assertGreater(snapshot["rdeadline"], 0.0)
        self.assertEqual(snapshot["evidence"]["deadline_worst_can_id"], 0x600)

    def test_reset_clears_deadline_state(self):
        monitor = RiskMonitor(config(), PERIODS)
        monitor.update(observation(0.0, 0, [{"can_id": 0x600, "time": 0.0}]))
        monitor.update(observation(0.4, 8))
        monitor.reset()
        snapshot = monitor.update(observation(0.45, 9))
        self.assertIsNone(snapshot["rdeadline"])

    def test_future_acceptance_rejected(self):
        monitor = RiskMonitor(config(), PERIODS)
        with self.assertRaises(ValueError):
            monitor.update(observation(0.0, 0, [{"can_id": 0x600, "time": 0.1}]))


if __name__ == "__main__":
    unittest.main()
