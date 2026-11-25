import socket
import statistics
import time
import unittest
from pathlib import Path

import can

from can_network.network import CAN_Network


def vcan0_available():
    try:
        socket.if_nametoindex("vcan0")
    except OSError:
        return False
    try:
        return Path("/sys/class/net/vcan0/type").read_text().strip() == "280"
    except OSError:
        return False


@unittest.skipUnless(vcan0_available(), "vcan0 virtual SocketCAN interface required")
class SocketCanIntegrationTests(unittest.TestCase):
    def open_bus(self, frame_id):
        bus = can.Bus(
            interface="socketcan",
            channel="vcan0",
            receive_own_messages=False,
            can_filters=[{"can_id": frame_id, "can_mask": 0x1FFFFFFF}],
        )
        self.addCleanup(bus.shutdown)
        return bus

    def test_interface_is_virtual_can(self):
        self.assertEqual(
            Path("/sys/class/net/vcan0/type").read_text().strip(),
            "280",
        )

    def test_frame_is_transmitted_between_independent_sockets(self):
        frame_id = 0x5AA
        receiver = self.open_bus(frame_id)
        sender = self.open_bus(frame_id)
        sent = can.Message(
            arbitration_id=frame_id,
            data=[0x10, 0x20, 0x30, 0x40],
            is_extended_id=False,
        )
        sender.send(sent, timeout=1.0)
        received = receiver.recv(timeout=1.0)
        self.assertIsNotNone(received)
        self.assertEqual(received.arbitration_id, sent.arbitration_id)
        self.assertEqual(bytes(received.data), bytes(sent.data))

    def test_unknown_frame_does_not_block_following_dbc_frame(self):
        network = CAN_Network()
        self.addCleanup(network.bus.shutdown)
        sender = can.Bus(interface="socketcan", channel="vcan0")
        self.addCleanup(sender.shutdown)

        sender.send(
            can.Message(arbitration_id=0x123, data=[0x00], is_extended_id=False)
        )
        valid = network._build_msg("THROTTLE", 128)
        sender.send(valid)
        time.sleep(0.02)
        controls = network.recv_msg()
        self.assertAlmostEqual(controls.throttle, 128 / 255.0)

    def test_kernel_timestamps_follow_wall_clock_schedule(self):
        frame_id = 0x5AB
        receiver = self.open_bus(frame_id)
        sender = self.open_bus(frame_id)
        received_timestamps = []
        deadline = time.monotonic()
        for sequence in range(12):
            deadline += 0.02
            sender.send(
                can.Message(
                    arbitration_id=frame_id,
                    data=[sequence],
                    is_extended_id=False,
                )
            )
            message = receiver.recv(timeout=1.0)
            self.assertIsNotNone(message)
            received_timestamps.append(message.timestamp)
            time.sleep(max(0.0, deadline - time.monotonic()))

        intervals = [
            right - left
            for left, right in zip(received_timestamps, received_timestamps[1:])
        ]
        self.assertTrue(all(interval > 0 for interval in intervals))
        self.assertAlmostEqual(statistics.mean(intervals), 0.02, delta=0.01)


if __name__ == "__main__":
    unittest.main()
