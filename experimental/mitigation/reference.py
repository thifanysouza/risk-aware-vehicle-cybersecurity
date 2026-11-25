"""Operational nominal reference for curvature assessment."""

from dataclasses import dataclass

OPERATIONAL = "operational"
PRIVILEGED_ANALYSIS = "privileged_analysis"
UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class ReferenceSnapshot:
    steer: float
    status: str
    source: str
    age_seconds: float


class NominalReferenceProvider:
    """Reference produced by the nominal planner before CAN encoding.

    The provider never reads logs or ground truth. In the integrated runner it
    receives the planner output directly; in offline analysis it is constructed
    with the explicit PRIVILEGED_ANALYSIS status, which forbids automatic
    actuation.
    """

    def __init__(self, source, max_age_seconds=0.15, status=OPERATIONAL):
        if source not in ("nominal_controller_pre_can", "experimental_log"):
            raise ValueError("unsupported reference source")
        if not max_age_seconds > 0:
            raise ValueError("max_age_seconds must be positive")
        self.source = source
        self.max_age_seconds = float(max_age_seconds)
        self.status = status
        self._steer = None
        self._updated_at = None

    def update(self, steer, monotonic_time):
        steer = float(steer)
        if not -1.0 <= steer <= 1.0:
            raise ValueError("reference steer must be in [-1,1]")
        self._steer = steer
        self._updated_at = float(monotonic_time)

    def snapshot(self, monotonic_time):
        if self._steer is None or self._updated_at is None:
            return ReferenceSnapshot(0.0, UNAVAILABLE, self.source, None)
        age = float(monotonic_time) - self._updated_at
        if age < 0:
            raise ValueError("reference time cannot be in the future")
        if age > self.max_age_seconds:
            return ReferenceSnapshot(self._steer, UNAVAILABLE, self.source, age)
        return ReferenceSnapshot(self._steer, self.status, self.source, age)

    def reset(self):
        self._steer = None
        self._updated_at = None
