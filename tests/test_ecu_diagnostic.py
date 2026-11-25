import json
import unittest

from experimental.access_control import DiagnosticAccessPolicy
from experimental.authentication import MessageAuthenticator
from experimental.diagnostic import (
    DATA_CAN_ID,
    DiagnosticRequest,
    DiagnosticRequestRejected,
    PHASE_EXECUTE,
    PHASE_REQUEST,
    decode_request,
)
from experimental.diagnostic_gateway import (
    AUTH_BASES,
    DiagnosticGateway,
    credential_for_auth_id,
)
from experimental.ecu import (
    AssistanceECU,
    ECUTransitionRejected,
    MAINTENANCE,
    OPERATIONAL,
    RECOVERING,
    UNAVAILABLE,
)

KEY_CONTROL = b"phase4-control-key-material-0001"
KEY_MAINTENANCE = b"phase4-maintenance-key-material-01"
SESSION = 11


def request(credential="maintenance", operation="DISABLE_ASSIST", phase=PHASE_REQUEST,
            request_id=1, grant_id=0):
    return DiagnosticRequest(credential, operation, phase, request_id, grant_id)


def pair(key, payload, counter, auth_base):
    return MessageAuthenticator(key, SESSION).protect(
        DATA_CAN_ID, payload, counter, auth_base_id=auth_base
    )


class ECUTests(unittest.TestCase):
    def test_initial_state_is_operational(self):
        ecu = AssistanceECU()
        self.assertEqual(ecu.state, OPERATIONAL)
        self.assertTrue(ecu.assist_available)

    def test_authorized_maintenance_transitions_and_recovers(self):
        ecu = AssistanceECU(recovery_seconds=0.5)
        ecu.apply("enter_maintenance", 1.0, authorized=True, credential="maintenance")
        self.assertEqual(ecu.state, MAINTENANCE)
        self.assertFalse(ecu.assist_available)
        ecu.apply("exit_maintenance", 2.0, authorized=True, credential="maintenance")
        self.assertEqual(ecu.state, RECOVERING)
        self.assertFalse(ecu.assist_available)
        produced = ecu.tick(2.5)
        self.assertEqual(ecu.state, OPERATIONAL)
        self.assertTrue(ecu.assist_available)
        self.assertEqual([item.operation for item in produced], ["complete_recovery"])

    def test_forced_disable_recovers_automatically(self):
        ecu = AssistanceECU(unavailable_timeout_seconds=1.5, recovery_seconds=0.5)
        ecu.apply("force_disable", 2.0)
        self.assertEqual(ecu.state, UNAVAILABLE)
        ecu.tick(3.4)
        self.assertEqual(ecu.state, UNAVAILABLE)
        ecu.tick(3.5)
        self.assertEqual(ecu.state, RECOVERING)
        ecu.tick(4.0)
        self.assertEqual(ecu.state, OPERATIONAL)

    def test_invalid_transition_is_rejected_and_state_preserved(self):
        ecu = AssistanceECU()
        with self.assertRaises(ECUTransitionRejected):
            ecu.apply("exit_maintenance", 1.0)
        self.assertEqual(ecu.state, OPERATIONAL)
        self.assertTrue(ecu.assist_available)

    def test_reset_restores_operational_state(self):
        ecu = AssistanceECU()
        ecu.apply("force_disable", 2.0)
        ecu.reset()
        self.assertEqual(ecu.state, OPERATIONAL)
        self.assertEqual(ecu.history, [])


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.policy = DiagnosticAccessPolicy(grant_ttl_seconds=0.5)

    def test_control_role_cannot_request_maintenance_operation(self):
        decision = self.policy.decide(request(), "control", OPERATIONAL, 1.0)
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.reason, "operation_not_permitted")

    def test_maintenance_request_issues_grant(self):
        decision = self.policy.decide(request(), "maintenance", OPERATIONAL, 1.0)
        self.assertTrue(decision.allowed)
        self.assertEqual(decision.status, "granted")
        self.assertIsNotNone(decision.grant_id)

    def test_state_rules_block_invalid_requests(self):
        decision = self.policy.decide(
            request(operation="ENABLE_ASSIST"), "maintenance", OPERATIONAL, 1.0
        )
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.reason, "state_not_allowed")
        decision = self.policy.decide(
            request(operation="DISABLE_ASSIST"), "maintenance", MAINTENANCE, 1.0
        )
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.reason, "state_not_allowed")

    def test_grant_expires(self):
        grant = self.policy.decide(request(), "maintenance", OPERATIONAL, 1.0).grant_id
        decision = self.policy.decide(
            request(phase=PHASE_EXECUTE, grant_id=grant), "maintenance",
            OPERATIONAL, 1.6,
        )
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.reason, "authorization_expired")

    def test_grant_is_single_use(self):
        grant = self.policy.decide(request(), "maintenance", OPERATIONAL, 1.0).grant_id
        execute = request(phase=PHASE_EXECUTE, grant_id=grant)
        self.assertTrue(self.policy.decide(execute, "maintenance", OPERATIONAL, 1.1).allowed)
        decision = self.policy.decide(execute, "maintenance", OPERATIONAL, 1.2)
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.reason, "grant_already_used")

    def test_unknown_grant_and_duplicate_request(self):
        decision = self.policy.decide(
            request(phase=PHASE_EXECUTE, grant_id=999), "maintenance",
            OPERATIONAL, 1.0,
        )
        self.assertEqual(decision.reason, "unknown_grant")
        self.policy.decide(request(request_id=4), "maintenance", OPERATIONAL, 1.0)
        decision = self.policy.decide(request(request_id=4), "maintenance", OPERATIONAL, 1.1)
        self.assertEqual(decision.reason, "duplicate_request")

    def test_grant_invalidated_by_state_change(self):
        grant = self.policy.decide(request(), "maintenance", OPERATIONAL, 1.0).grant_id
        decision = self.policy.decide(
            request(phase=PHASE_EXECUTE, grant_id=grant), "maintenance",
            MAINTENANCE, 1.1,
        )
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.reason, "state_not_allowed")

    def test_reset_clears_state(self):
        grant = self.policy.decide(request(), "maintenance", OPERATIONAL, 1.0).grant_id
        self.policy.reset()
        decision = self.policy.decide(
            request(phase=PHASE_EXECUTE, grant_id=grant), "maintenance",
            OPERATIONAL, 1.1,
        )
        self.assertEqual(decision.reason, "unknown_grant")


class ProtocolTests(unittest.TestCase):
    def test_roundtrip(self):
        original = request(phase=PHASE_EXECUTE, grant_id=0x010203)
        self.assertEqual(decode_request(original.encode()), original)

    def test_invalid_payloads_are_rejected(self):
        with self.assertRaises(DiagnosticRequestRejected):
            decode_request(b"\x00")
        with self.assertRaises(DiagnosticRequestRejected):
            decode_request(bytes([9, 1, 0, 0, 1, 0, 0, 0]))
        with self.assertRaises(DiagnosticRequestRejected):
            decode_request(bytes([2, 9, 0, 0, 1, 0, 0, 0]))
        with self.assertRaises(DiagnosticRequestRejected):
            decode_request(bytes([2, 1, 5, 0, 1, 0, 0, 0]))
        with self.assertRaises(DiagnosticRequestRejected):
            decode_request(bytes([2, 1, PHASE_EXECUTE, 0, 1, 0, 0, 0]))


class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.ecu = AssistanceECU(unavailable_timeout_seconds=1.5, recovery_seconds=0.5)
        self.gateway = DiagnosticGateway(
            {"control": KEY_CONTROL, "maintenance": KEY_MAINTENANCE},
            SESSION, self.ecu,
        )

    def send(self, request_object, key, auth_base, counter, data_time=1.0):
        payload = request_object.encode()
        auth = pair(key, payload, counter, auth_base)
        pending = self.gateway.receive_data(payload, data_time)
        decision = self.gateway.receive_auth(
            auth.auth_can_id, auth.auth_payload, data_time + 0.001
        )
        return pending, decision

    def test_full_authorized_flow_changes_state(self):
        pending, granted = self.send(
            request(), KEY_MAINTENANCE, AUTH_BASES["maintenance"], 1
        )
        self.assertEqual(pending.status, "pending")
        self.assertTrue(granted.allowed)
        _, accepted = self.send(
            request(phase=PHASE_EXECUTE, grant_id=granted.grant_id),
            KEY_MAINTENANCE, AUTH_BASES["maintenance"], 2, data_time=1.2,
        )
        self.assertTrue(accepted.allowed)
        self.assertEqual(self.ecu.state, MAINTENANCE)

    def test_forged_authentication_does_not_change_state(self):
        payload = request().encode()
        forged = MessageAuthenticator(KEY_CONTROL, SESSION).protect(
            DATA_CAN_ID, payload, 1, auth_base_id=AUTH_BASES["maintenance"]
        )
        self.gateway.receive_data(payload, 1.0)
        decision = self.gateway.receive_auth(
            forged.auth_can_id, forged.auth_payload, 1.001
        )
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.reason, "invalid_authentication")
        self.assertEqual(self.ecu.state, OPERATIONAL)

    def test_authenticated_but_unauthorized_is_rejected(self):
        _, decision = self.send(
            request(credential="control"), KEY_CONTROL, AUTH_BASES["control"], 1
        )
        self.assertTrue(decision.allowed is False)
        self.assertEqual(decision.reason, "operation_not_permitted")
        self.assertEqual(self.ecu.state, OPERATIONAL)

    def test_data_without_authentication_expires(self):
        payload = request().encode()
        self.gateway.receive_data(payload, 1.0)
        result = self.gateway.expire(1.1)
        self.assertEqual(len(result["pending_timeouts"]), 1)
        self.assertEqual(
            result["pending_timeouts"][0][1].reason, "authentication_timeout"
        )
        self.assertEqual(self.ecu.state, OPERATIONAL)

    def test_credentials_are_not_interchangeable(self):
        self.assertEqual(credential_for_auth_id(0x700), "control")
        self.assertEqual(credential_for_auth_id(0x730), "maintenance")
        self.assertIsNone(credential_for_auth_id(0x600))
        payload = request().encode()
        control_pair = pair(KEY_CONTROL, payload, 1, AUTH_BASES["control"])
        self.gateway.receive_data(payload, 1.0)
        decision = self.gateway.receive_auth(
            control_pair.auth_can_id, control_pair.auth_payload, 1.001
        )
        self.assertFalse(decision.allowed)
        self.assertEqual(self.ecu.state, OPERATIONAL)

    def test_decision_records_never_contain_keys(self):
        _, decision = self.send(
            request(credential="control"), KEY_CONTROL, AUTH_BASES["control"], 1
        )
        encoded = json.dumps(decision.record())
        self.assertNotIn(KEY_CONTROL.decode(), encoded)
        self.assertNotIn("key", encoded.lower())

    def test_counters_are_independent_per_credential(self):
        first = self.send(request(credential="control"), KEY_CONTROL,
                          AUTH_BASES["control"], 5)
        self.assertFalse(first[1].allowed)
        second = self.send(request(), KEY_MAINTENANCE,
                           AUTH_BASES["maintenance"], 5, data_time=2.0)
        self.assertTrue(second[1].allowed)


class EnvironmentTests(unittest.TestCase):
    def test_diagnostic_channel_is_inside_synthetic_range(self):
        self.assertTrue(0x600 <= DATA_CAN_ID <= 0x6FF)
        self.assertNotEqual(DATA_CAN_ID, 0x600)

    def test_authentication_ranges_are_disjoint(self):
        bases = sorted(AUTH_BASES.values())
        self.assertEqual(len(bases), len(set(bases)))
        for first, second in zip(bases, bases[1:]):
            self.assertLessEqual(first + 0x20, second)


if __name__ == "__main__":
    unittest.main()
