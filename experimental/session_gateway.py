"""Admission gateway binding fleet authentication to session management."""

from dataclasses import replace

from experimental.authentication import FreshnessReceiver
from experimental.sessions import (
    ACTION_CLOSE,
    ACTION_OPEN,
    SESSION_CAN_ID,
    SessionDecision,
    SessionRequestRejected,
    decode_request,
)

AUTH_BASE = 0x740
AUTH_WINDOW = 0x20


def is_session_auth_id(can_id):
    return AUTH_BASE <= int(can_id) < AUTH_BASE + AUTH_WINDOW


class SessionGateway:
    """Authenticate first, then admit; authentication alone grants no capacity."""

    def __init__(self, fleet_key, session_id, manager, pending_timeout_seconds=0.04):
        self.manager = manager
        self.receiver = FreshnessReceiver(
            fleet_key, session_id, pending_timeout_seconds, auth_base_id=AUTH_BASE
        )

    def receive_data(self, payload, monotonic_time):
        try:
            request = decode_request(payload)
        except SessionRequestRejected as exc:
            return SessionDecision("rejected", exc.reason)
        self.receiver.receive_data(SESSION_CAN_ID, payload, monotonic_time)
        return SessionDecision(
            "pending", "awaiting_authentication",
            request.client_id, request.request_id, request.action_name,
        )

    def receive_auth(self, auth_can_id, payload, monotonic_time):
        if not is_session_auth_id(auth_can_id):
            return SessionDecision("rejected", "unrecognized_authentication_id")
        decision = self.receiver.receive_auth(auth_can_id, payload, monotonic_time)
        if not decision.accepted:
            return replace(
                SessionDecision("rejected", decision.reason),
                latency_seconds=decision.validation_latency_seconds,
            )
        try:
            request = decode_request(decision.data_payload)
        except SessionRequestRejected as exc:
            return SessionDecision("rejected", exc.reason, authenticated=True)
        if request.action == ACTION_OPEN:
            outcome = self.manager.admit(
                request.client_id, request.request_id, monotonic_time,
                authenticated=True,
            )
        elif request.action == ACTION_CLOSE:
            outcome = self.manager.close_client(request.client_id, monotonic_time)
        else:
            return SessionDecision(
                "rejected", "invalid_action", request.client_id,
                request.request_id, request.action_name, authenticated=True,
            )
        return replace(outcome, action=request.action_name, authenticated=True)

    def expire(self, monotonic_time):
        return self.receiver.expire(monotonic_time)
