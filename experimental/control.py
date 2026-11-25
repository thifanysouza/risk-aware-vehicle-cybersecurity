import carla
from cantools.database.errors import DecodeError

from can_network.dbc import REQUIRED_SIGNALS


CONTROL_MESSAGES = {
    "THROTTLE",
    "BRAKE",
    "STEER",
    "REVERSE",
    "HAND_BRAKE",
    "MANUAL_TRANSMISSION",
    "GEAR",
}


class ControlFrameRejected(ValueError):
    """A received frame cannot be turned into a control snapshot.

    Mirrors the baseline receiver, which logs and skips unknown or malformed
    frames instead of aborting. The exception carries a stable reason so the
    runner can record the rejection without applying anything.
    """

    def __init__(self, reason, detail=None):
        self.reason = reason
        self.detail = detail
        super().__init__(f"{reason}: {detail}" if detail else reason)


def copy_control(value):
    return carla.VehicleControl(
        throttle=float(value.throttle),
        steer=float(value.steer),
        brake=float(value.brake),
        hand_brake=bool(value.hand_brake),
        reverse=bool(value.reverse),
        manual_gear_shift=bool(value.manual_gear_shift),
        gear=int(value.gear),
    )


def decode_control_frame(database, current, can_id, payload):
    """Decode one validated DBC frame into a new control snapshot.

    The caller is responsible for authentication and freshness: this function
    never decides whether a frame is trusted, it only maps a frame that already
    passed the gate. Unknown or malformed frames raise ControlFrameRejected and
    leave ``current`` untouched.
    """
    try:
        message = database.get_message_by_frame_id(int(can_id))
    except KeyError:
        raise ControlFrameRejected("unknown_can_id", f"0x{int(can_id):X}") from None
    if len(payload) != message.length:
        raise ControlFrameRejected(
            "invalid_payload_length",
            f"{message.name}: {len(payload)} != {message.length}",
        )
    try:
        decoded = message.decode(bytes(payload))
    except DecodeError as exc:
        raise ControlFrameRejected("decode_error", f"{message.name}: {exc}") from None
    if message.name not in CONTROL_MESSAGES:
        return copy_control(current), message.name, decoded
    signal = decoded[REQUIRED_SIGNALS[message.name]]
    updated = copy_control(current)
    if message.name == "THROTTLE":
        updated.throttle = signal / 255.0
    elif message.name == "BRAKE":
        updated.brake = signal / 255.0
    elif message.name == "STEER":
        updated.steer = (signal / 255.0) * 2.0 - 1.0
    elif message.name == "REVERSE":
        updated.reverse = bool(signal)
    elif message.name == "HAND_BRAKE":
        updated.hand_brake = bool(signal)
    elif message.name == "MANUAL_TRANSMISSION":
        updated.manual_gear_shift = bool(signal)
    elif message.name == "GEAR":
        updated.gear = int(signal)
    return updated, message.name, decoded


def communication_failsafe(brake=0.5):
    return carla.VehicleControl(throttle=0.0, steer=0.0, brake=float(brake))
