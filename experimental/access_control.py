"""Deny-by-default diagnostic access control for the synthetic ECU.

Authentication proves which key signed a request; it grants no authority by
itself. The policy decides whether that identity may perform the operation in
the current ECU state, and issues short-lived, single-use grants for the
two-phase request/execute flow.
"""

import time
from collections import defaultdict
from dataclasses import dataclass, replace

from experimental.diagnostic import (
    AccessDecision,
    PHASE_EXECUTE,
    PHASE_REQUEST,
)
from experimental.ecu import (
    BEGIN_RECOVERY,
    ENTER_MAINTENANCE,
    EXIT_MAINTENANCE,
    MAINTENANCE,
    OPERATIONAL,
    UNAVAILABLE,
)

ROLE_PERMISSIONS = {
    "control": frozenset({"STATUS"}),
    "maintenance": frozenset({"DISABLE_ASSIST", "ENABLE_ASSIST", "STATUS"}),
}

REQUEST_STATES = {
    ("maintenance", "DISABLE_ASSIST"): frozenset({OPERATIONAL}),
    ("maintenance", "ENABLE_ASSIST"): frozenset({MAINTENANCE, UNAVAILABLE}),
}

MAX_SEEN_REQUESTS = 256


@dataclass
class Grant:
    grant_id: int
    credential: str
    operation: str
    request_id: int
    issued_monotonic: float
    expires_monotonic: float
    used: bool = False


@dataclass
class _Seen:
    values: set

    def add(self, value):
        if len(self.values) >= MAX_SEEN_REQUESTS:
            self.values.clear()
        self.values.add(value)


class DiagnosticAccessPolicy:
    def __init__(self, grant_ttl_seconds=0.5, max_grants=32):
        self.grant_ttl_seconds = float(grant_ttl_seconds)
        if not 0 < self.grant_ttl_seconds <= 5.0:
            raise ValueError("grant TTL must be in (0, 5] seconds")
        self.max_grants = int(max_grants)
        if self.max_grants <= 0:
            raise ValueError("max_grants must be positive")
        self._grants = {}
        self._next_grant = 1
        self._seen = defaultdict(lambda: _Seen(set()))

    def decide(self, request, role, ecu_state, monotonic_time):
        started = time.perf_counter_ns()
        decision = self._decide(request, role, ecu_state, float(monotonic_time))
        latency = (time.perf_counter_ns() - started) / 1e9
        return replace(decision, latency_seconds=latency)

    def _decide(self, request, role, ecu_state, now):
        permissions = ROLE_PERMISSIONS.get(role, frozenset())
        if request.operation not in permissions:
            return AccessDecision(
                "rejected", "operation_not_permitted", role, request.operation,
                request.request_id, request.grant_id, False,
            )
        if request.operation == "STATUS":
            return AccessDecision(
                "accepted", "status_read", role, request.operation,
                request.request_id, request.grant_id, True, transition="status",
            )
        allowed_states = REQUEST_STATES.get((role, request.operation))
        if allowed_states is None:
            return AccessDecision(
                "rejected", "operation_not_permitted", role, request.operation,
                request.request_id, request.grant_id, False,
            )
        if ecu_state not in allowed_states:
            return AccessDecision(
                "rejected", "state_not_allowed", role, request.operation,
                request.request_id, request.grant_id, False,
            )
        if request.phase == PHASE_REQUEST:
            seen = self._seen[role]
            if request.request_id in seen.values:
                return AccessDecision(
                    "rejected", "duplicate_request", role, request.operation,
                    request.request_id, request.grant_id, False,
                )
            grant = self._issue(role, request, now)
            seen.add(request.request_id)
            return AccessDecision(
                "granted", "authorization_granted", role, request.operation,
                request.request_id, grant.grant_id, True,
            )
        if request.phase == PHASE_EXECUTE:
            grant = self._grants.get(request.grant_id)
            if grant is None:
                return AccessDecision(
                    "rejected", "unknown_grant", role, request.operation,
                    request.request_id, request.grant_id, False,
                )
            if grant.used:
                return AccessDecision(
                    "rejected", "grant_already_used", role, request.operation,
                    request.request_id, request.grant_id, False,
                )
            if grant.credential != role:
                return AccessDecision(
                    "rejected", "grant_credential_mismatch", role, request.operation,
                    request.request_id, request.grant_id, False,
                )
            if grant.operation != request.operation:
                return AccessDecision(
                    "rejected", "grant_operation_mismatch", role, request.operation,
                    request.request_id, request.grant_id, False,
                )
            if now > grant.expires_monotonic:
                del self._grants[grant.grant_id]
                return AccessDecision(
                    "rejected", "authorization_expired", role, request.operation,
                    request.request_id, request.grant_id, False,
                )
            grant.used = True
            transition = (
                EXIT_MAINTENANCE if ecu_state == MAINTENANCE else BEGIN_RECOVERY
            ) if request.operation == "ENABLE_ASSIST" else ENTER_MAINTENANCE
            return AccessDecision(
                "accepted", "authorized_execute", role, request.operation,
                request.request_id, request.grant_id, True, transition=transition,
            )
        return AccessDecision(
            "rejected", "invalid_phase", role, request.operation,
            request.request_id, request.grant_id, False,
        )

    def _issue(self, role, request, now):
        if len(self._grants) >= self.max_grants:
            oldest = min(self._grants, key=lambda key: self._grants[key].issued_monotonic)
            del self._grants[oldest]
        grant = Grant(
            grant_id=self._next_grant,
            credential=role,
            operation=request.operation,
            request_id=request.request_id,
            issued_monotonic=now,
            expires_monotonic=now + self.grant_ttl_seconds,
        )
        self._next_grant += 1
        self._grants[grant.grant_id] = grant
        return grant

    def expire(self, monotonic_time):
        now = float(monotonic_time)
        expired = [
            grant_id for grant_id, grant in self._grants.items()
            if now > grant.expires_monotonic
        ]
        for grant_id in expired:
            del self._grants[grant_id]
        return expired

    def grant_count(self):
        return len(self._grants)

    def reset(self):
        self._grants.clear()
        self._next_grant = 1
        self._seen.clear()
