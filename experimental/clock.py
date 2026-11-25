import math
import time
from dataclasses import dataclass


def _finite(name, value):
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return value


@dataclass(frozen=True)
class FrameAssociation:
    policy: str
    previous_frame: int
    simulation_frame: int
    previous_simulation_time: float
    target_simulation_time: float
    monotonic_time: float
    socketcan_timestamp: float
    status: str


class TemporalAssociator:
    """Associate pre-tick CAN events with the next causal CARLA frame."""

    POLICY = "next_tick_apply"

    def __init__(self, fixed_delta_seconds=0.05, monotonic=time.monotonic):
        self.fixed_delta_seconds = _finite("fixed_delta_seconds", fixed_delta_seconds)
        if self.fixed_delta_seconds <= 0:
            raise ValueError("fixed_delta_seconds must be positive")
        self._monotonic = monotonic
        self._frame = None
        self._simulation_time = None
        self._snapshot_monotonic = None

    def update_snapshot(self, frame, simulation_time, monotonic_time=None):
        frame = int(frame)
        simulation_time = _finite("simulation_time", simulation_time)
        monotonic_time = _finite(
            "monotonic_time",
            self._monotonic() if monotonic_time is None else monotonic_time,
        )
        if frame < 0:
            raise ValueError("frame must be non-negative")
        if self._frame is not None and frame <= self._frame:
            raise ValueError("CARLA frames must be strictly increasing")
        if self._simulation_time is not None and simulation_time <= self._simulation_time:
            raise ValueError("simulation time must be strictly increasing")
        self._frame = frame
        self._simulation_time = simulation_time
        self._snapshot_monotonic = monotonic_time

    def associate_can(self, socketcan_timestamp, monotonic_time=None):
        if self._frame is None:
            raise RuntimeError("a CARLA snapshot is required before CAN association")
        monotonic_time = _finite(
            "monotonic_time",
            self._monotonic() if monotonic_time is None else monotonic_time,
        )
        socketcan_timestamp = _finite("socketcan_timestamp", socketcan_timestamp)
        status = "on_time"
        if monotonic_time < self._snapshot_monotonic:
            status = "out_of_order"
        return FrameAssociation(
            policy=self.POLICY,
            previous_frame=self._frame,
            simulation_frame=self._frame + 1,
            previous_simulation_time=self._simulation_time,
            target_simulation_time=self._simulation_time + self.fixed_delta_seconds,
            monotonic_time=monotonic_time,
            socketcan_timestamp=socketcan_timestamp,
            status=status,
        )

    @staticmethod
    def sensor_status(sensor_frame, current_frame):
        sensor_frame = int(sensor_frame)
        current_frame = int(current_frame)
        if sensor_frame < current_frame:
            return "late"
        if sensor_frame > current_frame:
            return "future"
        return "on_time"
