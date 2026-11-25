"""Synthetic longitudinal-assistance ECU with an explicit state machine.

The ECU is experimental and shadow-only: its availability output is logged and
compared with the scenario demand, never applied to CARLA actuators.
"""

from dataclasses import dataclass
import json
import math
from pathlib import Path


OPERATIONAL = "OPERATIONAL"
MAINTENANCE = "MAINTENANCE"
UNAVAILABLE = "UNAVAILABLE"
RECOVERING = "RECOVERING"
STATES = (OPERATIONAL, MAINTENANCE, UNAVAILABLE, RECOVERING)

ENTER_MAINTENANCE = "enter_maintenance"
FORCE_DISABLE = "force_disable"
EXIT_MAINTENANCE = "exit_maintenance"
BEGIN_RECOVERY = "begin_recovery"
COMPLETE_RECOVERY = "complete_recovery"
STATUS = "status"

TRANSITIONS = {
    (OPERATIONAL, ENTER_MAINTENANCE): MAINTENANCE,
    (OPERATIONAL, FORCE_DISABLE): UNAVAILABLE,
    (MAINTENANCE, EXIT_MAINTENANCE): RECOVERING,
    (UNAVAILABLE, BEGIN_RECOVERY): RECOVERING,
    (RECOVERING, COMPLETE_RECOVERY): OPERATIONAL,
}


class ECUTransitionRejected(ValueError):
    def __init__(self, reason, detail=None):
        self.reason = reason
        self.detail = detail
        super().__init__(f"{reason}: {detail}" if detail else reason)


@dataclass(frozen=True)
class DiagnosticConfig:
    event_seconds: float = 2.0
    execute_offset_seconds: float = 0.1
    maintenance_exit_seconds: float = 4.0
    grant_ttl_seconds: float = 0.5
    unavailable_timeout_seconds: float = 1.5
    recovery_seconds: float = 0.5
    assist_demand_start: float = 1.0
    assist_demand_end: float = 7.5

    def validate(self, duration_seconds=None):
        for name in (
            "event_seconds", "execute_offset_seconds", "maintenance_exit_seconds",
            "grant_ttl_seconds", "unavailable_timeout_seconds", "recovery_seconds",
            "assist_demand_start", "assist_demand_end",
        ):
            value = float(getattr(self, name))
            if not math.isfinite(value):
                raise ValueError(f"{name} must be finite")
        if self.event_seconds < 0:
            raise ValueError("event_seconds must be non-negative")
        if self.execute_offset_seconds <= 0:
            raise ValueError("execute offset must be positive")
        if self.maintenance_exit_seconds <= self.event_seconds:
            raise ValueError("maintenance exit must follow the event")
        if not 0 < self.grant_ttl_seconds <= 5.0:
            raise ValueError("grant TTL must be in (0, 5]")
        if self.unavailable_timeout_seconds <= 0 or self.recovery_seconds <= 0:
            raise ValueError("recovery timings must be positive")
        if self.assist_demand_end <= self.assist_demand_start:
            raise ValueError("assist demand window is invalid")
        if duration_seconds is not None:
            limit = float(duration_seconds)
            last = self.maintenance_exit_seconds + self.execute_offset_seconds
            if last >= limit or self.assist_demand_end > limit:
                raise ValueError("diagnostic schedule exceeds scenario duration")
        return self


def load_diagnostic_config(path, duration_seconds=None):
    return DiagnosticConfig(**json.loads(Path(path).read_text())).validate(duration_seconds)


@dataclass(frozen=True)
class Transition:
    monotonic_time: float
    previous_state: str
    new_state: str
    operation: str
    authorized: bool
    credential: str = None
    role: str = None
    reason: str = "requested"
    previous_state_seconds: float = None

    def record(self):
        return {
            "monotonic_time": self.monotonic_time,
            "previous_state": self.previous_state,
            "new_state": self.new_state,
            "operation": self.operation,
            "authorized": self.authorized,
            "credential": self.credential,
            "role": self.role,
            "reason": self.reason,
            "previous_state_seconds": self.previous_state_seconds,
        }


class AssistanceECU:
    """Four-state synthetic assistance ECU.

    ``enter_maintenance`` models a legitimate authorized session; ``force_disable``
    models the effect of an A1 request accepted by a resource without access
    control. Both remove the assistance, but only the second is an unauthorized
    availability change.
    """

    def __init__(self, unavailable_timeout_seconds=1.5, recovery_seconds=0.5):
        self.unavailable_timeout_seconds = float(unavailable_timeout_seconds)
        self.recovery_seconds = float(recovery_seconds)
        if not 0 < self.unavailable_timeout_seconds:
            raise ValueError("unavailable timeout must be positive")
        if not 0 < self.recovery_seconds:
            raise ValueError("recovery duration must be positive")
        self.state = OPERATIONAL
        self.state_since = 0.0
        self._unavailable_deadline = None
        self._operational_deadline = None
        self.history = []

    @property
    def assist_available(self):
        return self.state == OPERATIONAL

    def apply(self, operation, monotonic_time, authorized=False, credential=None, role=None):
        now = float(monotonic_time)
        if operation == STATUS:
            return Transition(
                now, self.state, self.state, STATUS, authorized,
                credential, role, "status_read", now - self.state_since,
            )
        target = TRANSITIONS.get((self.state, operation))
        if target is None:
            raise ECUTransitionRejected(
                "invalid_transition", f"{self.state} --{operation}-->"
            )
        previous = self.state
        elapsed = now - self.state_since
        self.state = target
        self.state_since = now
        if operation == FORCE_DISABLE:
            self._unavailable_deadline = now + self.unavailable_timeout_seconds
            self._operational_deadline = None
        elif operation in (ENTER_MAINTENANCE,):
            self._unavailable_deadline = None
            self._operational_deadline = None
        elif operation in (EXIT_MAINTENANCE, BEGIN_RECOVERY):
            self._unavailable_deadline = None
            self._operational_deadline = now + self.recovery_seconds
        elif operation == COMPLETE_RECOVERY:
            self._unavailable_deadline = None
            self._operational_deadline = None
        transition = Transition(
            now, previous, target, operation, authorized,
            credential, role, "requested", elapsed,
        )
        self.history.append(transition)
        return transition

    def tick(self, monotonic_time):
        """Apply time-driven transitions and return them."""
        now = float(monotonic_time)
        produced = []
        if (
            self.state == UNAVAILABLE
            and self._unavailable_deadline is not None
            and now >= self._unavailable_deadline
        ):
            produced.append(self._auto(BEGIN_RECOVERY, now, "unavailable_timeout"))
        if (
            self.state == RECOVERING
            and self._operational_deadline is not None
            and now >= self._operational_deadline
        ):
            produced.append(self._auto(COMPLETE_RECOVERY, now, "recovery_complete"))
        return produced

    def _auto(self, operation, now, reason):
        target = TRANSITIONS[(self.state, operation)]
        previous = self.state
        elapsed = now - self.state_since
        self.state = target
        self.state_since = now
        self._unavailable_deadline = None
        self._operational_deadline = None
        if operation == BEGIN_RECOVERY:
            self._operational_deadline = now + self.recovery_seconds
        transition = Transition(
            now, previous, target, operation, False, None, None, reason, elapsed,
        )
        self.history.append(transition)
        return transition

    def snapshot(self, monotonic_time):
        now = float(monotonic_time)
        return {
            "state": self.state,
            "state_seconds": now - self.state_since,
            "assist_available": self.assist_available,
            "unavailable_deadline": self._unavailable_deadline,
            "operational_deadline": self._operational_deadline,
        }

    def reset(self):
        self.state = OPERATIONAL
        self.state_since = 0.0
        self._unavailable_deadline = None
        self._operational_deadline = None
        self.history = []
