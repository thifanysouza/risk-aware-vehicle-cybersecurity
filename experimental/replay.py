import re
import json
from dataclasses import dataclass
from pathlib import Path


VCAN_NAME = re.compile(r"^vcan[0-9]+$")
ARPHRD_CAN = 280


def require_virtual_can(interface, sysfs_root="/sys/class/net"):
    """Reject anything that is not an explicitly named Linux virtual CAN device."""
    if not VCAN_NAME.fullmatch(str(interface)):
        raise RuntimeError(f"experimental replay requires a vcanN interface, got {interface!r}")
    entry = Path(sysfs_root) / interface
    if not entry.exists():
        raise RuntimeError(f"CAN interface does not exist: {interface}")
    resolved = entry.resolve()
    if "/virtual/net/" not in str(resolved):
        raise RuntimeError(f"refusing non-virtual CAN interface: {interface}")
    try:
        link_type = int((entry / "type").read_text().strip())
    except (OSError, ValueError) as exc:
        raise RuntimeError(f"cannot verify interface type for {interface}") from exc
    if link_type != ARPHRD_CAN:
        raise RuntimeError(f"interface {interface} is not CAN (type={link_type})")
    return resolved


@dataclass(frozen=True)
class ReplayPlan:
    enabled: bool = False
    target_can_id: int = 0x602
    capture_at_seconds: float = 2.5
    replay_start_seconds: float = 4.5
    replay_interval_seconds: float = 0.2
    event_count: int = 6
    maximum_events: int = 20

    def validate(self, duration_seconds):
        if not 0 <= int(self.target_can_id) <= 0x7FF:
            raise ValueError("replay target must be an 11-bit synthetic CAN ID")
        if not 0 <= self.capture_at_seconds < self.replay_start_seconds:
            raise ValueError("capture must precede replay")
        if self.replay_interval_seconds <= 0:
            raise ValueError("replay interval must be positive")
        if not 0 <= self.event_count <= self.maximum_events <= 100:
            raise ValueError("replay event bounds are invalid")
        if self.event_count:
            final = self.replay_start_seconds + (self.event_count - 1) * self.replay_interval_seconds
            if final >= float(duration_seconds):
                raise ValueError("replay schedule exceeds scenario duration")
        return self

    def due(self, simulation_time, tolerance=1e-9):
        if not self.enabled:
            return None
        elapsed = float(simulation_time) - self.replay_start_seconds
        if elapsed < -tolerance:
            return None
        index = round(elapsed / self.replay_interval_seconds)
        if not 0 <= index < self.event_count:
            return None
        scheduled = self.replay_start_seconds + index * self.replay_interval_seconds
        return index if abs(float(simulation_time) - scheduled) <= tolerance else None


@dataclass(frozen=True)
class ReplayFixture:
    can_id: int
    payload: bytes
    original_simulation_time: float
    original_emission_id: str
    auth_id: int = None
    auth_payload: bytes = None

    def __post_init__(self):
        if not 0 <= int(self.can_id) <= 0x7FF:
            raise ValueError("fixture CAN ID must be standard 11-bit")
        if not 0 < len(bytes(self.payload)) <= 8:
            raise ValueError("fixture payload must fit classic CAN")
        if (self.auth_id is None) != (self.auth_payload is None):
            raise ValueError("auth ID and payload must be both present or both absent")


class FixtureCapture:
    """Capture exactly one bounded fixture from executor-owned legitimate traffic."""

    def __init__(self, plan):
        self.plan = plan
        self.fixture = None

    def consider(self, can_id, payload, simulation_time, emission_id, auth=None):
        if self.fixture is not None:
            return self.fixture
        if int(can_id) != self.plan.target_can_id:
            return None
        if float(simulation_time) + 1e-9 < self.plan.capture_at_seconds:
            return None
        auth_id, auth_payload = auth if auth is not None else (None, None)
        self.fixture = ReplayFixture(
            can_id=int(can_id),
            payload=bytes(payload),
            original_simulation_time=float(simulation_time),
            original_emission_id=str(emission_id),
            auth_id=auth_id,
            auth_payload=bytes(auth_payload) if auth_payload is not None else None,
        )
        return self.fixture


def load_replay_plan(path, *, enabled=None):
    raw = json.loads(Path(path).read_text())
    if enabled is not None:
        raw["enabled"] = bool(enabled)
    return ReplayPlan(**raw)
