import inspect
import json
import unittest

from experimental.authentication import MessageAuthenticator
from experimental.session_gateway import AUTH_BASE, SessionGateway, is_session_auth_id
from experimental.sessions import (
    ACTION_CLOSE,
    ACTION_OPEN,
    SESSION_CAN_ID,
    SessionDecision,
    SessionManager,
    SessionRequest,
    SessionRequestRejected,
    decode_request,
    load_session_config,
)

KEY = b"phase5-fleet-key-material-000001"
OTHER_KEY = b"phase5-sybil-key-material-000001"
SESSION = 21


def pair(key, payload, counter):
    return MessageAuthenticator(key, SESSION).protect(
        SESSION_CAN_ID, payload, counter, auth_base_id=AUTH_BASE
    )


class ManagerTests(unittest.TestCase):
    def test_invalid_configuration(self):
        with self.assertRaises(ValueError):
            SessionManager(capacity=0)
        with self.assertRaises(ValueError):
            SessionManager(capacity=4, quota_per_client=0)
        with self.assertRaises(ValueError):
            SessionManager(capacity=4, session_ttl_seconds=0)

    def test_admission_until_capacity(self):
        manager = SessionManager(capacity=2, quota_per_client=2)
        self.assertEqual(manager.admit(1, 1, 1.0).status, "admitted")
        self.assertEqual(manager.admit(2, 1, 1.1).status, "admitted")
        decision = manager.admit(3, 1, 1.2)
        self.assertEqual(decision.status, "rejected")
        self.assertEqual(decision.reason, "no_capacity")
        self.assertEqual(manager.occupied(), 2)
        self.assertEqual(manager.free(), 0)

    def test_quota_per_client(self):
        manager = SessionManager(capacity=4, quota_per_client=2)
        self.assertEqual(manager.admit(1, 1, 1.0).status, "admitted")
        self.assertEqual(manager.admit(1, 2, 1.1).status, "admitted")
        decision = manager.admit(1, 3, 1.2)
        self.assertEqual(decision.reason, "quota_exceeded")
        self.assertEqual(manager.admit(2, 1, 1.3).status, "admitted")

    def test_duplicate_request_id(self):
        manager = SessionManager(capacity=4)
        self.assertEqual(manager.admit(1, 7, 1.0).status, "admitted")
        decision = manager.admit(1, 7, 1.1)
        self.assertEqual(decision.status, "duplicate")
        self.assertEqual(manager.occupied(), 1)

    def test_close_releases_capacity(self):
        manager = SessionManager(capacity=1)
        self.assertEqual(manager.admit(1, 1, 1.0).status, "admitted")
        self.assertEqual(manager.admit(2, 1, 1.1).reason, "no_capacity")
        closed = manager.close_client(1, 1.2)
        self.assertEqual(closed.status, "closed")
        self.assertEqual(manager.free(), 1)
        self.assertEqual(manager.admit(2, 1, 1.3).status, "admitted")

    def test_expiry_frees_capacity_and_recovers(self):
        manager = SessionManager(capacity=1, session_ttl_seconds=1.0)
        self.assertEqual(manager.admit(1, 1, 1.0).status, "admitted")
        self.assertEqual(manager.admit(2, 1, 1.5).reason, "no_capacity")
        manager.tick(1.9)
        self.assertEqual(manager.occupied(), 1)
        manager.tick(2.0)
        self.assertEqual(manager.occupied(), 0)
        self.assertEqual(manager.expired_total, 1)
        self.assertEqual(manager.admit(2, 1, 2.1).status, "admitted")

    def test_touch_extends_validity(self):
        manager = SessionManager(capacity=1, session_ttl_seconds=1.0)
        manager.admit(1, 1, 1.0)
        manager.touch_client(1, 1.8)
        manager.tick(2.1)
        self.assertEqual(manager.occupied(), 1)
        manager.tick(2.9)
        self.assertEqual(manager.occupied(), 0)

    def test_protected_requires_authentication(self):
        manager = SessionManager(capacity=2, require_authentication=True)
        decision = manager.admit(1, 1, 1.0, authenticated=False)
        self.assertEqual(decision.reason, "unauthenticated")
        self.assertEqual(manager.occupied(), 0)

    def test_unprotected_accepts_without_authentication(self):
        manager = SessionManager(
            capacity=2, require_authentication=False, enforce_quota=False,
        )
        self.assertEqual(manager.admit(1, 1, 1.0, authenticated=False).status, "admitted")
        self.assertEqual(manager.occupied(), 1)

    def test_high_legitimate_demand_is_bounded(self):
        manager = SessionManager(capacity=6, quota_per_client=2)
        outcomes = []
        for client, count in ((1, 4), (2, 2), (3, 2), (4, 2)):
            for index in range(count):
                outcomes.append(
                    manager.admit(client, index + 1, 1.0 + len(outcomes) * 0.01).status
                )
        self.assertEqual(outcomes.count("admitted"), 6)
        self.assertEqual(outcomes.count("rejected"), 4)
        reasons = manager.history
        self.assertEqual(len(reasons), 6)
        manager.close_client(1, 6.0)
        manager.close_client(2, 6.0)
        manager.close_client(3, 6.0)
        self.assertEqual(manager.admit(4, 1, 6.2).status, "admitted")

    def test_snapshot_and_reset(self):
        manager = SessionManager(capacity=3)
        manager.admit(1, 1, 1.0)
        snapshot = manager.snapshot(1.0)
        self.assertEqual(snapshot["capacity"], 3)
        self.assertEqual(snapshot["occupied"], 1)
        self.assertEqual(snapshot["free"], 2)
        manager.reset()
        self.assertEqual(manager.occupied(), 0)
        self.assertEqual(manager.snapshot(2.0)["expired_total"], 0)

    def test_admission_api_has_no_ground_truth_parameter(self):
        signature = inspect.signature(SessionManager.admit)
        self.assertEqual(list(signature.parameters), ["self", "client_id", "request_id", "monotonic_time", "authenticated"])

    def test_config_loader_validates_schedule(self):
        config = load_session_config("configs/experiments/S05_sessions.json", 8.0)
        self.assertEqual(config.capacity, 6)
        self.assertGreaterEqual(config.legit_close_seconds, 0)
        with self.assertRaises(ValueError):
            load_session_config("configs/experiments/S05_sessions.json", 6.0)


class ProtocolTests(unittest.TestCase):
    def test_roundtrip(self):
        request = SessionRequest(3, ACTION_OPEN, 9)
        self.assertEqual(decode_request(request.encode()), request)

    def test_invalid_requests(self):
        with self.assertRaises(SessionRequestRejected):
            decode_request(b"\x00")
        with self.assertRaises(SessionRequestRejected):
            decode_request(bytes([0, 1, 1, 0, 0, 0, 0, 0]))
        with self.assertRaises(SessionRequestRejected):
            decode_request(bytes([1, 9, 1, 0, 0, 0, 0, 0]))
        self.assertEqual(decode_request(bytes([1, ACTION_CLOSE, 1, 0, 0, 0, 0, 0])).action_name, "CLOSE")


class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.manager = SessionManager(capacity=2, quota_per_client=1)
        self.gateway = SessionGateway(KEY, SESSION, self.manager)

    def send(self, request, key=KEY, counter=1, data_time=1.0, tamper=False):
        payload = request.encode()
        auth = pair(key, payload, counter)
        self.gateway.receive_data(payload, data_time)
        auth_payload = auth.auth_payload
        if tamper:
            auth_payload = auth_payload[:-1] + bytes([auth_payload[-1] ^ 1])
        return self.gateway.receive_auth(auth.auth_can_id, auth_payload, data_time + 0.001)

    def test_valid_authentication_admits(self):
        decision = self.send(SessionRequest(1, ACTION_OPEN, 1))
        self.assertEqual(decision.status, "admitted")
        self.assertTrue(decision.authenticated)
        self.assertEqual(self.manager.occupied(), 1)

    def test_forged_authentication_does_not_consume_capacity(self):
        decision = self.send(SessionRequest(16, ACTION_OPEN, 1), key=OTHER_KEY, tamper=True)
        self.assertEqual(decision.status, "rejected")
        self.assertEqual(decision.reason, "invalid_authentication")
        self.assertFalse(decision.authenticated)
        self.assertEqual(self.manager.occupied(), 0)

    def test_data_without_authentication_expires(self):
        payload = SessionRequest(1, ACTION_OPEN, 1).encode()
        self.gateway.receive_data(payload, 1.0)
        expired = self.gateway.expire(1.1)
        self.assertEqual(len(expired), 1)
        self.assertEqual(expired[0].reason, "authentication_timeout")
        self.assertEqual(self.manager.occupied(), 0)

    def test_close_through_authentication(self):
        self.send(SessionRequest(1, ACTION_OPEN, 1), counter=1)
        decision = self.send(SessionRequest(1, ACTION_CLOSE, 2), counter=2, data_time=2.0)
        self.assertEqual(decision.status, "closed")
        self.assertEqual(self.manager.occupied(), 0)

    def test_replay_is_rejected(self):
        payload = SessionRequest(1, ACTION_OPEN, 1).encode()
        auth = pair(KEY, payload, 5)
        self.gateway.receive_data(payload, 1.0)
        first = self.gateway.receive_auth(auth.auth_can_id, auth.auth_payload, 1.001)
        self.assertTrue(first.authenticated)
        self.gateway.receive_data(payload, 2.0)
        second = self.gateway.receive_auth(auth.auth_can_id, auth.auth_payload, 2.001)
        self.assertEqual(second.status, "rejected")

    def test_identification_of_auth_channel(self):
        self.assertTrue(is_session_auth_id(0x751))
        self.assertFalse(is_session_auth_id(0x700))

    def test_decisions_have_no_secret_material(self):
        decision = self.send(SessionRequest(1, ACTION_OPEN, 1))
        encoded = json.dumps(decision.record())
        self.assertNotIn(KEY.decode(), encoded)
        self.assertNotIn("key", encoded.lower())


if __name__ == "__main__":
    unittest.main()
