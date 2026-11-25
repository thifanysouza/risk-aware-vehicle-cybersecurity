"""In-memory session manager for the Phase 5 A2 experiment.

Capacity is explicit and bounded. Each session has an abstract identity, a
creation time, a last-activity time and a validity policy. The manager never
sees ground truth: admission depends only on authenticated identity, request,
capacity, quota and time.
"""

import json
import math
import time
from dataclasses import dataclass, replace
from pathlib import Path

FREE = "FREE"
ACTIVE = "ACTIVE"
EXPIRED = "EXPIRED"
CLOSED = "CLOSED"
STATES = (FREE, ACTIVE, EXPIRED, CLOSED)

ACTION_OPEN = 1
ACTION_CLOSE = 2
ACTIONS = {ACTION_OPEN: "OPEN", ACTION_CLOSE: "CLOSE"}

SESSION_CAN_ID = 0x611
SESSION_DLC = 8
MAX_REQUEST_ID = 0xFF
MAX_CLIENT_ID = 0xFF
MAX_SEEN_REQUESTS = 256


class SessionRequestRejected(ValueError):
    def __init__(self, reason, detail=None):
        self.reason = reason
        self.detail = detail
        super().__init__(f"{reason}: {detail}" if detail else reason)


@dataclass(frozen=True)
class SessionRequest:
    client_id: int
    action: int
    request_id: int

    @property
    def action_name(self):
        return ACTIONS[self.action]

    def encode(self):
        payload = bytes([self.client_id, self.action, self.request_id]) + b"\x00" * 5
        if len(payload) != SESSION_DLC:
            raise SessionRequestRejected("invalid_length", len(payload))
        return payload


def decode_request(payload):
    payload = bytes(payload)
    if len(payload) != SESSION_DLC:
        raise SessionRequestRejected("invalid_length", len(payload))
    client_id, action, request_id = payload[0], payload[1], payload[2]
    if not 1 <= client_id <= MAX_CLIENT_ID:
        raise SessionRequestRejected("invalid_client_id", client_id)
    if action not in ACTIONS:
        raise SessionRequestRejected("invalid_action", action)
    if not 0 <= request_id <= MAX_REQUEST_ID:
        raise SessionRequestRejected("invalid_request_id", request_id)
    return SessionRequest(client_id, action, request_id)


@dataclass(frozen=True)
class SessionDecision:
    status: str
    reason: str
    client_id: int = None
    request_id: int = None
    action: str = None
    session_ids: tuple = ()
    occupied: int = None
    free: int = None
    authenticated: bool = False
    latency_seconds: float = None

    @property
    def session_id(self):
        return self.session_ids[0] if self.session_ids else None

    def record(self):
        return {
            "decision_status": self.status,
            "reason": self.reason,
            "client_id": self.client_id,
            "request_id": self.request_id,
            "action": self.action,
            "session_ids": list(self.session_ids),
            "occupied": self.occupied,
            "free": self.free,
            "authenticated": self.authenticated,
            "latency_seconds": self.latency_seconds,
        }


@dataclass
class Session:
    session_id: int
    client_id: int
    state: str
    created_monotonic: float
    last_activity_monotonic: float
    expires_monotonic: float

    def record(self):
        return {
            "session_id": self.session_id,
            "client_id": self.client_id,
            "state": self.state,
            "created_monotonic": self.created_monotonic,
            "last_activity_monotonic": self.last_activity_monotonic,
            "expires_monotonic": self.expires_monotonic,
        }


@dataclass(frozen=True)
class SessionConfig:
    capacity: int = 6
    quota_per_client: int = 2
    session_ttl_seconds: float = 1.0
    touch_interval_seconds: float = 0.5
    sybil_start_seconds: float = 1.0
    sybil_interval_seconds: float = 0.05
    sybil_clients: int = 6
    legit_open_seconds: float = 1.5
    legit_retry_seconds: float = 2.3
    legit_close_seconds: float = 6.0
    high_demand_seconds: float = 1.0
    high_demand_retry_seconds: float = 6.2

    def validate(self, duration_seconds=None):
        if not isinstance(self.capacity, int) or self.capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        if not isinstance(self.quota_per_client, int) or self.quota_per_client <= 0:
            raise ValueError("quota_per_client must be a positive integer")
        for name in (
            "session_ttl_seconds", "touch_interval_seconds", "sybil_start_seconds",
            "sybil_interval_seconds", "legit_open_seconds", "legit_retry_seconds",
            "legit_close_seconds", "high_demand_seconds", "high_demand_retry_seconds",
        ):
            value = float(getattr(self, name))
            if not math.isfinite(value) or value < 0:
                raise ValueError(f"{name} must be finite and non-negative")
        if self.session_ttl_seconds <= 0 or self.sybil_interval_seconds <= 0:
            raise ValueError("TTL and sybil interval must be positive")
        if self.sybil_clients <= 0:
            raise ValueError("sybil clients must be positive")
        if self.legit_open_seconds >= self.legit_close_seconds:
            raise ValueError("legit window is invalid")
        if duration_seconds is not None:
            limit = float(duration_seconds)
            if self.high_demand_retry_seconds >= limit or self.legit_close_seconds >= limit:
                raise ValueError("session schedule exceeds scenario duration")
        return self


def load_session_config(path, duration_seconds=None):
    return SessionConfig(**json.loads(Path(path).read_text())).validate(duration_seconds)


class SessionManager:
    def __init__(
        self,
        capacity=6,
        quota_per_client=2,
        session_ttl_seconds=1.0,
        require_authentication=True,
        enforce_quota=True,
    ):
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        if quota_per_client <= 0:
            raise ValueError("quota must be positive")
        if not 0 < session_ttl_seconds:
            raise ValueError("TTL must be positive")
        self.capacity = int(capacity)
        self.quota_per_client = int(quota_per_client)
        self.session_ttl_seconds = float(session_ttl_seconds)
        self.require_authentication = bool(require_authentication)
        self.enforce_quota = bool(enforce_quota)
        self.sessions = {}
        self._next_session = 1
        self._seen = {}
        self.history = []
        self.expired_total = 0
        self.closed_total = 0
        self.rejected_total = 0

    # ------------------------------------------------------------------
    def active(self):
        return [s for s in self.sessions.values() if s.state == ACTIVE]

    def occupied(self):
        return len(self.active())

    def free(self):
        return self.capacity - self.occupied()

    def occupancy_rate(self):
        return self.occupied() / self.capacity

    def active_for_client(self, client_id):
        return [s for s in self.active() if s.client_id == int(client_id)]

    # ------------------------------------------------------------------
    def admit(self, client_id, request_id, monotonic_time, authenticated=True):
        started = time.perf_counter_ns()
        decision = self._admit(client_id, request_id, float(monotonic_time), authenticated)
        latency = (time.perf_counter_ns() - started) / 1e9
        if decision.status == "rejected":
            self.rejected_total += 1
        return replace(decision, latency_seconds=latency)

    def _admit(self, client_id, request_id, now, authenticated):
        client_id = int(client_id)
        request_id = int(request_id)
        if self.require_authentication and not authenticated:
            return SessionDecision("rejected", "unauthenticated", client_id, request_id)
        seen = self._seen.setdefault(client_id, set())
        if request_id in seen:
            return SessionDecision(
                "duplicate", "duplicate_request", client_id, request_id,
                occupied=self.occupied(), free=self.free(),
            )
        if self.enforce_quota and len(self.active_for_client(client_id)) >= self.quota_per_client:
            return SessionDecision(
                "rejected", "quota_exceeded", client_id, request_id,
                occupied=self.occupied(), free=self.free(),
            )
        if self.free() <= 0:
            return SessionDecision(
                "rejected", "no_capacity", client_id, request_id,
                occupied=self.occupied(), free=self.free(),
            )
        session = Session(
            session_id=self._next_session,
            client_id=client_id,
            state=ACTIVE,
            created_monotonic=now,
            last_activity_monotonic=now,
            expires_monotonic=now + self.session_ttl_seconds,
        )
        self._next_session += 1
        self.sessions[session.session_id] = session
        if len(seen) >= MAX_SEEN_REQUESTS:
            seen.clear()
        seen.add(request_id)
        self.history.append({
            "event": "created", "session_id": session.session_id,
            "client_id": client_id, "monotonic_time": now,
        })
        return SessionDecision(
            "admitted", "admitted", client_id, request_id,
            session_ids=(session.session_id,),
            occupied=self.occupied(), free=self.free(),
        )

    # ------------------------------------------------------------------
    def close_client(self, client_id, monotonic_time):
        started = time.perf_counter_ns()
        now = float(monotonic_time)
        closed = []
        for session in self.active_for_client(client_id):
            session.state = CLOSED
            session.last_activity_monotonic = now
            closed.append(session.session_id)
            self.history.append({
                "event": "closed", "session_id": session.session_id,
                "client_id": session.client_id, "monotonic_time": now,
            })
        self.closed_total += len(closed)
        latency = (time.perf_counter_ns() - started) / 1e9
        return SessionDecision(
            "closed" if closed else "rejected",
            "closed" if closed else "no_active_session",
            int(client_id), session_ids=tuple(closed),
            occupied=self.occupied(), free=self.free(),
            latency_seconds=latency,
        )

    def touch_client(self, client_id, monotonic_time):
        now = float(monotonic_time)
        for session in self.active_for_client(client_id):
            session.last_activity_monotonic = now
            session.expires_monotonic = now + self.session_ttl_seconds
        return len(self.active_for_client(client_id))

    def tick(self, monotonic_time):
        now = float(monotonic_time)
        expired = []
        for session in self.active():
            if now >= session.expires_monotonic:
                session.state = EXPIRED
                self.expired_total += 1
                expired.append(session.session_id)
                self.history.append({
                    "event": "expired", "session_id": session.session_id,
                    "client_id": session.client_id, "monotonic_time": now,
                })
        return expired

    def snapshot(self, monotonic_time):
        now = float(monotonic_time)
        active = self.active()
        return {
            "capacity": self.capacity,
            "occupied": len(active),
            "free": self.capacity - len(active),
            "occupancy_rate": len(active) / self.capacity,
            "active_clients": len({s.client_id for s in active}),
            "active_sessions": [s.session_id for s in active],
            "expired_total": self.expired_total,
            "closed_total": self.closed_total,
            "rejected_total": self.rejected_total,
            "monotonic_time": now,
        }

    def reset(self):
        self.sessions.clear()
        self._next_session = 1
        self._seen.clear()
        self.history = []
        self.expired_total = 0
        self.closed_total = 0
        self.rejected_total = 0
