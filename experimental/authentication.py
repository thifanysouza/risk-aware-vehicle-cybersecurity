import hashlib
import hmac
import math
import struct
from collections import defaultdict, deque
from dataclasses import dataclass


PROTOCOL_VERSION = 1
AUTH_BASE_ID = 0x700
DATA_BASE_ID = 0x600
MAX_STANDARD_CAN_ID = 0x7FF
MAX_COUNTER = 0xFFFF
TAG_BYTES = 4


def authentication_id(data_can_id, auth_base_id=AUTH_BASE_ID):
    data_can_id = int(data_can_id)
    auth_base_id = int(auth_base_id)
    if not DATA_BASE_ID <= data_can_id <= 0x6FF:
        raise ValueError("protected data ID must be in the synthetic 0x600 range")
    if not AUTH_BASE_ID <= auth_base_id <= MAX_STANDARD_CAN_ID:
        raise ValueError("authentication base must be in the classic CAN range")
    auth_id = auth_base_id + (data_can_id - DATA_BASE_ID)
    if auth_id > MAX_STANDARD_CAN_ID:
        raise ValueError("authentication ID exceeds classic CAN range")
    return auth_id


def protected_id(auth_can_id, auth_base_id=AUTH_BASE_ID):
    auth_can_id = int(auth_can_id)
    auth_base_id = int(auth_base_id)
    if not AUTH_BASE_ID <= auth_base_id <= MAX_STANDARD_CAN_ID:
        raise ValueError("authentication base must be in the classic CAN range")
    if not auth_base_id <= auth_can_id <= MAX_STANDARD_CAN_ID:
        raise ValueError("not an experimental authentication ID")
    return DATA_BASE_ID + (auth_can_id - auth_base_id)


@dataclass(frozen=True)
class AuthenticatedPair:
    data_can_id: int
    data_payload: bytes
    auth_can_id: int
    auth_payload: bytes
    session_id: int
    counter: int


@dataclass(frozen=True)
class AuthenticationDecision:
    status: str
    accepted: bool
    data_can_id: int
    data_payload: bytes = None
    session_id: int = None
    counter: int = None
    reason: str = None
    validation_latency_seconds: float = None


@dataclass
class _Pending:
    payload: bytes
    received_monotonic: float


class SequenceCounters:
    def __init__(self):
        self._values = defaultdict(int)

    def next(self, can_id):
        can_id = int(can_id)
        if self._values[can_id] >= MAX_COUNTER:
            raise OverflowError(f"authentication counter exhausted for 0x{can_id:X}")
        self._values[can_id] += 1
        return self._values[can_id]

    def reset(self):
        self._values.clear()


class MessageAuthenticator:
    """Classic-CAN companion-frame HMAC proof of concept."""

    def __init__(self, key, session_id):
        self.key = bytes(key)
        if len(self.key) < 16:
            raise ValueError("test key must contain at least 16 bytes")
        self.session_id = int(session_id)
        if not 1 <= self.session_id <= 0xFFFF:
            raise ValueError("session_id must be in [1, 65535]")

    @staticmethod
    def _mac_input(session_id, counter, can_id, payload):
        payload = bytes(payload)
        if not 0 < len(payload) <= 8:
            raise ValueError("classic CAN payload must contain 1..8 bytes")
        if not 0 <= int(can_id) <= MAX_STANDARD_CAN_ID:
            raise ValueError("only standard synthetic CAN IDs are supported")
        if not 1 <= int(counter) <= MAX_COUNTER:
            raise ValueError("counter must be in [1, 65535]")
        return struct.pack(">BHHHB", PROTOCOL_VERSION, int(session_id), int(counter), int(can_id), len(payload)) + payload

    def tag(self, can_id, payload, counter):
        body = self._mac_input(self.session_id, counter, can_id, payload)
        return hmac.new(self.key, body, hashlib.sha256).digest()[:TAG_BYTES]

    def protect(self, can_id, payload, counter, auth_base_id=AUTH_BASE_ID):
        payload = bytes(payload)
        tag = self.tag(can_id, payload, counter)
        auth_payload = struct.pack(">HH4s", self.session_id, int(counter), tag)
        return AuthenticatedPair(
            data_can_id=int(can_id),
            data_payload=payload,
            auth_can_id=authentication_id(can_id, auth_base_id),
            auth_payload=auth_payload,
            session_id=self.session_id,
            counter=int(counter),
        )


class FreshnessReceiver:
    def __init__(self, key, session_id, pending_timeout_seconds=0.05, max_pending_per_id=8, auth_base_id=AUTH_BASE_ID):
        self.authenticator = MessageAuthenticator(key, session_id)
        self.auth_base_id = int(auth_base_id)
        authentication_id(DATA_BASE_ID, self.auth_base_id)
        self.pending_timeout_seconds = float(pending_timeout_seconds)
        if not math.isfinite(self.pending_timeout_seconds) or self.pending_timeout_seconds <= 0:
            raise ValueError("pending timeout must be finite and positive")
        self.max_pending_per_id = int(max_pending_per_id)
        if self.max_pending_per_id <= 0:
            raise ValueError("max_pending_per_id must be positive")
        self._pending = defaultdict(deque)
        self._highest_counter = {}

    def receive_data(self, can_id, payload, monotonic_time):
        can_id = int(can_id)
        payload = bytes(payload)
        try:
            authentication_id(can_id, self.auth_base_id)
        except ValueError:
            return AuthenticationDecision("rejected", False, can_id, reason="unprotected_can_id")
        if not 0 < len(payload) <= 8:
            return AuthenticationDecision("rejected", False, can_id, reason="invalid_payload_length")
        queue = self._pending[can_id]
        if len(queue) >= self.max_pending_per_id:
            queue.popleft()
        queue.append(_Pending(payload, float(monotonic_time)))
        return AuthenticationDecision("pending", False, can_id, reason="awaiting_authentication")

    def receive_auth(self, auth_can_id, auth_payload, monotonic_time):
        try:
            can_id = protected_id(auth_can_id, self.auth_base_id)
        except ValueError:
            return AuthenticationDecision(
                "rejected", False, int(auth_can_id), reason="unrecognized_authentication_id"
            )
        payload = bytes(auth_payload)
        if len(payload) != 8:
            return AuthenticationDecision("rejected", False, can_id, reason="incomplete_authentication")
        session_id, counter, received_tag = struct.unpack(">HH4s", payload)
        if session_id != self.authenticator.session_id:
            return AuthenticationDecision("rejected", False, can_id, session_id=session_id, counter=counter, reason="session_mismatch")
        queue = self._pending.get(can_id, deque())
        candidates = [
            pending for pending in queue
            if hmac.compare_digest(
                self.authenticator.tag(can_id, pending.payload, counter),
                received_tag,
            )
        ]
        if not candidates:
            return AuthenticationDecision("rejected", False, can_id, session_id=session_id, counter=counter, reason="invalid_authentication")
        if len(candidates) > 1:
            return AuthenticationDecision("rejected", False, can_id, session_id=session_id, counter=counter, reason="ambiguous_pending_data")
        pending = candidates[0]
        queue.remove(pending)
        highest = self._highest_counter.get(can_id, 0)
        latency = float(monotonic_time) - pending.received_monotonic
        if latency < 0:
            return AuthenticationDecision("rejected", False, can_id, pending.payload, session_id, counter, "out_of_order_time", latency)
        if latency > self.pending_timeout_seconds:
            return AuthenticationDecision("rejected", False, can_id, pending.payload, session_id, counter, "authentication_timeout", latency)
        if counter <= highest:
            return AuthenticationDecision("rejected", False, can_id, pending.payload, session_id, counter, "stale_counter", latency)
        self._highest_counter[can_id] = counter
        return AuthenticationDecision("authenticated", True, can_id, pending.payload, session_id, counter, validation_latency_seconds=latency)

    def expire(self, monotonic_time):
        now = float(monotonic_time)
        expired = []
        for can_id, queue in self._pending.items():
            while queue and now - queue[0].received_monotonic > self.pending_timeout_seconds:
                pending = queue.popleft()
                expired.append(AuthenticationDecision(
                    "rejected", False, can_id, pending.payload,
                    reason="authentication_timeout",
                    validation_latency_seconds=now - pending.received_monotonic,
                ))
        return expired

    def reset_session(self, key, session_id):
        self.authenticator = MessageAuthenticator(key, session_id)
        self._pending.clear()
        self._highest_counter.clear()
