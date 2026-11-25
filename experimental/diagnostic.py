"""Synthetic diagnostic protocol for the Phase 4 A1 experiment.

The service is fictional and uses no commercial ECU identifier or command.
Payload (8 bytes):

    credential:8 | operation:8 | phase:8 | request_id:16 | grant_id:24
"""

import struct
from dataclasses import dataclass


DATA_CAN_ID = 0x610
DLC = 8

OP_DISABLE_ASSIST = 0x01
OP_ENABLE_ASSIST = 0x02
OP_STATUS = 0x03

PHASE_REQUEST = 0x00
PHASE_EXECUTE = 0x01

OPERATIONS = {
    OP_DISABLE_ASSIST: "DISABLE_ASSIST",
    OP_ENABLE_ASSIST: "ENABLE_ASSIST",
    OP_STATUS: "STATUS",
}

CREDENTIALS = {
    1: "control",
    2: "maintenance",
}
CREDENTIAL_IDS = {name: value for value, name in CREDENTIALS.items()}

MAX_REQUEST_ID = 0xFFFF
MAX_GRANT_ID = 0xFFFFFF


class DiagnosticRequestRejected(ValueError):
    """A diagnostic frame cannot be decoded into a valid request."""

    def __init__(self, reason, detail=None):
        self.reason = reason
        self.detail = detail
        super().__init__(f"{reason}: {detail}" if detail else reason)


@dataclass(frozen=True)
class DiagnosticRequest:
    credential: str
    operation: str
    phase: int
    request_id: int
    grant_id: int = 0

    @property
    def credential_id(self):
        return CREDENTIAL_IDS[self.credential]

    @property
    def operation_code(self):
        return next(
            code for code, name in OPERATIONS.items() if name == self.operation
        )

    def encode(self):
        payload = (
            bytes([self.credential_id, self.operation_code, self.phase])
            + struct.pack(">H", self.request_id)
            + int(self.grant_id).to_bytes(3, "big")
        )
        if len(payload) != DLC:
            raise DiagnosticRequestRejected("invalid_length", len(payload))
        return payload


def decode_request(payload):
    payload = bytes(payload)
    if len(payload) != DLC:
        raise DiagnosticRequestRejected("invalid_length", len(payload))
    credential_id, operation_code, phase = payload[0], payload[1], payload[2]
    request_id = struct.unpack(">H", payload[3:5])[0]
    grant_id = int.from_bytes(payload[5:8], "big")
    if credential_id not in CREDENTIALS:
        raise DiagnosticRequestRejected("unknown_credential", credential_id)
    if operation_code not in OPERATIONS:
        raise DiagnosticRequestRejected("unknown_operation", operation_code)
    if phase not in (PHASE_REQUEST, PHASE_EXECUTE):
        raise DiagnosticRequestRejected("invalid_phase", phase)
    if not 0 <= request_id <= MAX_REQUEST_ID:
        raise DiagnosticRequestRejected("invalid_request_id", request_id)
    if not 0 <= grant_id <= MAX_GRANT_ID:
        raise DiagnosticRequestRejected("invalid_grant_id", grant_id)
    request = DiagnosticRequest(
        credential=CREDENTIALS[credential_id],
        operation=OPERATIONS[operation_code],
        phase=phase,
        request_id=request_id,
        grant_id=grant_id,
    )
    if request.phase == PHASE_REQUEST and grant_id != 0:
        raise DiagnosticRequestRejected("unexpected_grant_id", grant_id)
    if request.phase == PHASE_EXECUTE and grant_id == 0:
        raise DiagnosticRequestRejected("missing_grant_id")
    return request


@dataclass(frozen=True)
class AccessDecision:
    status: str
    reason: str
    credential: str = None
    operation: str = None
    request_id: int = None
    grant_id: int = None
    allowed: bool = False
    latency_seconds: float = None
    transition: str = None
    authenticated: bool = False

    def record(self):
        return {
            "decision_status": self.status,
            "allowed": self.allowed,
            "reason": self.reason,
            "credential": self.credential,
            "operation": self.operation,
            "request_id": self.request_id,
            "grant_id": self.grant_id,
            "latency_seconds": self.latency_seconds,
            "transition": self.transition,
            "authenticated": self.authenticated,
        }
