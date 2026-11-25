"""Diagnostic gateway binding authentication, authorization and ECU state.

Identity comes from the credential whose key verifies the companion frame,
never from ground truth. A request is only applied after authentication,
authorization and a valid state transition.
"""

from dataclasses import replace

from experimental.access_control import DiagnosticAccessPolicy
from experimental.authentication import FreshnessReceiver
from experimental.diagnostic import (
    AccessDecision,
    DATA_CAN_ID,
    DiagnosticRequestRejected,
    decode_request,
)
from experimental.ecu import ECUTransitionRejected

AUTH_BASES = {
    "control": 0x700,
    "maintenance": 0x720,
}
AUTH_WINDOW = 0x20


def credential_for_auth_id(can_id):
    can_id = int(can_id)
    for credential, base in AUTH_BASES.items():
        if base <= can_id < base + AUTH_WINDOW:
            return credential
    return None


class DiagnosticGateway:
    def __init__(self, keys, session_id, ecu, policy=None, pending_timeout_seconds=0.04):
        missing = set(AUTH_BASES) - set(keys)
        if missing:
            raise ValueError(f"missing credential keys: {sorted(missing)}")
        self.ecu = ecu
        self.policy = policy or DiagnosticAccessPolicy()
        self.receivers = {
            credential: FreshnessReceiver(
                keys[credential], session_id, pending_timeout_seconds,
                auth_base_id=base,
            )
            for credential, base in AUTH_BASES.items()
        }
        self.last_transition = None

    def receive_data(self, payload, monotonic_time):
        try:
            request = decode_request(payload)
        except DiagnosticRequestRejected as exc:
            return AccessDecision(
                "rejected", exc.reason, operation=None, allowed=False,
            )
        receiver = self.receivers[request.credential]
        receiver.receive_data(DATA_CAN_ID, payload, monotonic_time)
        return AccessDecision(
            "pending", "awaiting_authentication", request.credential,
            request.operation, request.request_id, request.grant_id, False,
        )

    def receive_auth(self, auth_can_id, payload, monotonic_time):
        credential = credential_for_auth_id(auth_can_id)
        if credential is None:
            return AccessDecision(
                "rejected", "unrecognized_authentication_id", allowed=False,
            )
        receiver = self.receivers[credential]
        decision = receiver.receive_auth(auth_can_id, payload, monotonic_time)
        if not decision.accepted:
            return AccessDecision(
                "rejected", decision.reason, credential=credential, allowed=False,
                latency_seconds=decision.validation_latency_seconds,
            )
        try:
            request = decode_request(decision.data_payload)
        except DiagnosticRequestRejected as exc:
            return AccessDecision(
                "rejected", exc.reason, credential, allowed=False,
            )
        if request.credential != credential:
            return AccessDecision(
                "rejected", "credential_mismatch", credential,
                request.operation, request.request_id, request.grant_id, False,
                authenticated=True,
            )
        outcome = self.policy.decide(
            request, credential, self.ecu.state, monotonic_time
        )
        outcome = replace(outcome, authenticated=True)
        if outcome.allowed and outcome.transition and outcome.transition != "status":
            try:
                transition = self.ecu.apply(
                    outcome.transition,
                    monotonic_time,
                    authorized=True,
                    credential=credential,
                    role=credential,
                )
            except ECUTransitionRejected as exc:
                return AccessDecision(
                    "rejected", exc.reason, credential, request.operation,
                    request.request_id, request.grant_id, False,
                )
            self.last_transition = transition
            outcome = replace(outcome, transition=outcome.transition)
        return outcome

    def expire(self, monotonic_time):
        expired = self.policy.expire(monotonic_time)
        timeouts = []
        for credential, receiver in self.receivers.items():
            for decision in receiver.expire(monotonic_time):
                timeouts.append((credential, decision))
        return {"expired_grants": expired, "pending_timeouts": timeouts}
