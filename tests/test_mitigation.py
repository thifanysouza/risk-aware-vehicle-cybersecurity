import copy
import inspect
import unittest

from experimental.mitigation.authority import AuthorityController, AuthorityLimits, blend_control
from experimental.mitigation.policies import (
    AVAILABILITY_RESPONSE,
    CYBER_ALERT,
    FAIL_SAFE,
    LATERAL_PROTECTION,
    LONGITUDINAL_PROTECTION,
    NOMINAL,
    ResponseThresholds,
    choose_response,
)
from experimental.mitigation.response_manager import ResponseManager
from experimental.mitigation.safety_constraints import (
    enforce_pedal_exclusivity,
    fail_safe_command,
    rate_limit,
    validate,
)
from experimental.mitigation.shields import lateral_shield, longitudinal_shield
from experimental.mitigation.reference import (
    OPERATIONAL,
    PRIVILEGED_ANALYSIS,
    NominalReferenceProvider,
)


def control(steer=0.0, throttle=0.2, brake=0.0, **extra):
    value = {
        "steer": steer, "throttle": throttle, "brake": brake,
        "hand_brake": False, "reverse": False, "manual_gear_shift": False, "gear": 0,
    }
    value.update(extra)
    return value


def risk(time_value=0.0, rcan=0.0, rcurv=None, rttc=None, rdeadline=0.0,
         reference_status=OPERATIONAL, families=None, ttc=None, curvature=None,
         integrated=0.0):
    return {
        "simulation_time": time_value,
        "rcan_used": rcan,
        "rdeadline": rdeadline,
        "rcurv": rcurv,
        "rttc": rttc,
        "reference_status": reference_status,
        "integrated_index": integrated,
        "coverage": {"ratio": 0.9},
        "evidence": {
            "can_family_events": families or {},
            "ttc": ttc or {},
            "curvature": curvature or {},
        },
    }


class AuthorityTests(unittest.TestCase):
    def test_ramp_and_limits(self):
        authority = AuthorityController(AuthorityLimits(max_lateral=0.8, up_rate_per_second=4.0))
        alpha, _ = authority.update(1.0, 0.0, 0.05)
        self.assertAlmostEqual(alpha, 0.2)
        for _ in range(10):
            alpha, _ = authority.update(1.0, 0.0, 0.05)
        self.assertAlmostEqual(alpha, 0.8)
        for _ in range(40):
            alpha, _ = authority.update(0.0, 0.0, 0.05)
        self.assertAlmostEqual(alpha, 0.0)

    def test_blend_endpoints(self):
        nominal = control(steer=-0.2, throttle=0.3)
        shield = control(steer=0.2, throttle=0.0, brake=0.5)
        self.assertEqual(blend_control(nominal, shield, 0.0, 0.0)["steer"], -0.2)
        self.assertAlmostEqual(blend_control(nominal, shield, 1.0, 1.0)["steer"], 0.2)
        self.assertAlmostEqual(blend_control(nominal, shield, 0.5, 0.0)["steer"], 0.0)
        self.assertEqual(blend_control(nominal, None, 1.0, 1.0), nominal)


class SafetyTests(unittest.TestCase):
    def test_pedal_exclusivity_and_ranges(self):
        command = enforce_pedal_exclusivity(control(throttle=0.2, brake=0.3))
        self.assertEqual(command["throttle"], 0.0)
        self.assertTrue(validate(command)[0])
        self.assertFalse(validate(control(steer=2.0))[0])
        self.assertFalse(validate(control(throttle=float("nan")))[0])

    def test_rate_limits(self):
        previous = control(steer=0.0, throttle=0.0, brake=0.0)
        limited = rate_limit(previous, control(steer=1.0, throttle=1.0, brake=0.0))
        self.assertAlmostEqual(limited["steer"], 0.15)
        self.assertAlmostEqual(limited["throttle"], 0.3)
        self.assertTrue(validate(limited, previous)[0])
        braking = rate_limit(previous, control(steer=0.0, throttle=0.0, brake=1.0))
        self.assertAlmostEqual(braking["brake"], 0.3)
        self.assertTrue(validate(braking, previous)[0])
        self.assertFalse(validate(control(steer=0.5), previous)[0])
        self.assertFalse(validate(control(throttle=0.3, brake=0.3))[0])

    def test_brake_press_releases_throttle(self):
        previous = control(steer=0.0, throttle=0.35, brake=0.0)
        limited = rate_limit(previous, control(steer=0.0, throttle=0.0, brake=0.55))
        self.assertEqual(limited["throttle"], 0.0)
        self.assertAlmostEqual(limited["brake"], 0.3)
        self.assertTrue(validate(limited, previous)[0])

    def test_fail_safe_is_valid(self):
        previous = control(steer=0.4, throttle=0.3, brake=0.0)
        command = fail_safe_command(previous)
        self.assertEqual(command["throttle"], 0.0)
        self.assertGreater(command["brake"], 0.0)
        self.assertTrue(validate(command, previous)[0])


class PolicyTests(unittest.TestCase):
    def test_priority(self):
        self.assertEqual(choose_response(fail_safe=True, lateral_ready=True)[0], FAIL_SAFE)
        self.assertEqual(choose_response(lateral_ready=True, longitudinal_ready=True)[0], LATERAL_PROTECTION)
        self.assertEqual(choose_response(longitudinal_ready=True, availability_ready=True)[0], LONGITUDINAL_PROTECTION)
        self.assertEqual(choose_response(availability_ready=True, cyber_ready=True)[0], AVAILABILITY_RESPONSE)
        self.assertEqual(choose_response(cyber_ready=True)[0], CYBER_ALERT)
        self.assertEqual(choose_response()[0], NOMINAL)

    def test_invalid_thresholds(self):
        with self.assertRaises(ValueError):
            ResponseThresholds(cyber_alert=1.5).validate()
        with self.assertRaises(ValueError):
            ResponseThresholds(persistence_seconds=0).validate()


class ReferenceTests(unittest.TestCase):
    def test_operational_reference_age(self):
        provider = NominalReferenceProvider("nominal_controller_pre_can", max_age_seconds=0.1)
        provider.update(0.2, 1.0)
        self.assertEqual(provider.snapshot(1.05).status, OPERATIONAL)
        self.assertEqual(provider.snapshot(1.2).status, "unavailable")
        provider.reset()
        self.assertEqual(provider.snapshot(1.3).status, "unavailable")

    def test_privileged_status(self):
        provider = NominalReferenceProvider(
            "experimental_log", status=PRIVILEGED_ANALYSIS
        )
        provider.update(0.1, 0.0)
        self.assertEqual(provider.snapshot(0.05).status, PRIVILEGED_ANALYSIS)


class ResponseManagerTests(unittest.TestCase):
    def setUp(self):
        self.manager = ResponseManager()

    def feed(self, ticks, risk_factory, nominal=None, current=None, defense=None):
        outputs = []
        for index in range(ticks):
            outputs.append(self.manager.update(
                risk_factory(index),
                nominal or control(),
                current or control(),
                defense_state=defense,
                dt=0.05,
                now=index * 0.05,
            ))
        return outputs

    def test_nominal_without_evidence(self):
        outputs = self.feed(10, lambda index: risk(index * 0.05))
        self.assertTrue(all(item["response"] == NOMINAL for item in outputs))
        self.assertEqual(outputs[-1]["alpha_lateral"], 0.0)
        self.assertEqual(outputs[-1]["final_control"]["steer"], 0.0)

    def test_isolated_evidence_does_not_activate(self):
        outputs = self.feed(4, lambda index: risk(index * 0.05, rcan=0.9))
        self.assertTrue(all(item["response"] != CYBER_ALERT for item in outputs))

    def test_nominal_passes_command_through(self):
        command = control(steer=0.4, throttle=0.2, brake=0.2)
        output = self.manager.update(risk(), command, control(), dt=0.05, now=0.0)
        self.assertEqual(output["response"], NOMINAL)
        self.assertEqual(output["final_control"]["steer"], 0.4)
        self.assertEqual(output["final_control"]["throttle"], 0.2)
        self.assertEqual(output["final_control"]["brake"], 0.2)

    def test_cyber_alert_has_no_physical_authority(self):
        outputs = self.feed(10, lambda index: risk(index * 0.05, rcan=0.9))
        self.assertEqual(outputs[-1]["response"], CYBER_ALERT)
        self.assertEqual(outputs[-1]["alpha_lateral"], 0.0)
        self.assertEqual(outputs[-1]["alpha_longitudinal"], 0.0)

    def test_lateral_protection_with_operational_reference(self):
        def factory(index):
            return risk(
                index * 0.05, rcurv=0.9,
                curvature={"steer_reference": 0.2, "reference_status": OPERATIONAL},
            )
        outputs = self.feed(20, factory, nominal=control(steer=-0.2), current=control(steer=-0.2))
        self.assertEqual(outputs[-1]["response"], LATERAL_PROTECTION)
        self.assertFalse(outputs[-1]["shadow"])
        self.assertGreater(outputs[-1]["alpha_lateral"], 0.0)
        self.assertGreater(outputs[-1]["final_control"]["steer"], -0.2)

    def test_privileged_reference_stays_shadow(self):
        def factory(index):
            return risk(
                index * 0.05, rcurv=0.9, reference_status=PRIVILEGED_ANALYSIS,
                curvature={"steer_reference": 0.2, "reference_status": PRIVILEGED_ANALYSIS},
            )
        outputs = self.feed(20, factory, current=control(steer=-0.2))
        self.assertEqual(outputs[-1]["response"], LATERAL_PROTECTION)
        self.assertTrue(outputs[-1]["shadow"])
        self.assertEqual(outputs[-1]["alpha_lateral"], 0.0)
        self.assertGreater(outputs[-1]["suggested_alpha_lateral"], 0.0)

    def test_availability_response_and_authorized_maintenance(self):
        families = {"authentication": 1}
        outputs = self.feed(10, lambda index: risk(index * 0.05, rcan=0.8, families=families))
        self.assertEqual(outputs[-1]["response"], AVAILABILITY_RESPONSE)
        maintenance = ResponseManager()
        outputs = []
        for index in range(10):
            outputs.append(maintenance.update(
                risk(index * 0.05, rcan=0.8, families=families),
                control(), control(),
                defense_state={"authorized_maintenance": True},
                dt=0.05, now=index * 0.05,
            ))
        self.assertNotEqual(outputs[-1]["response"], AVAILABILITY_RESPONSE)

    def test_longitudinal_is_shadow_until_enabled(self):
        def factory(index):
            return risk(
                index * 0.05, rttc=0.8,
                ttc={"ttc_seconds": 1.2, "closing_mps": 3.0},
            )
        outputs = self.feed(20, factory)
        self.assertEqual(outputs[-1]["response"], NOMINAL)
        self.assertTrue(outputs[-1]["ttc_shadow_ready"])
        self.assertEqual(outputs[-1]["alpha_longitudinal"], 0.0)
        enabled = ResponseManager(longitudinal_enabled=True)
        outputs = []
        for index in range(20):
            outputs.append(enabled.update(
                risk(index * 0.05, rttc=0.8, ttc={"ttc_seconds": 1.2, "closing_mps": 3.0}),
                control(), control(), dt=0.05, now=index * 0.05,
            ))
        self.assertFalse(outputs[-1]["shadow"])
        self.assertGreater(outputs[-1]["alpha_longitudinal"], 0.0)
        self.assertGreater(outputs[-1]["final_control"]["brake"], 0.0)

    def test_invalid_nominal_fails_safe(self):
        output = self.manager.update(risk(), control(steer=float("nan")), control(), dt=0.05, now=0.0)
        self.assertEqual(output["response"], FAIL_SAFE)
        self.assertTrue(output["valid"])

    def test_integrated_index_does_not_trigger(self):
        outputs = self.feed(20, lambda index: risk(index * 0.05, integrated=1.0))
        self.assertEqual(outputs[-1]["response"], NOMINAL)

    def test_hysteresis_and_release(self):
        active = lambda index: risk(index * 0.05, rcurv=0.9)
        self.feed(10, active)
        outputs = self.feed(25, lambda index: risk((10 + index) * 0.05, rcurv=0.0))
        self.assertEqual(outputs[0]["response"], LATERAL_PROTECTION)
        self.assertEqual(outputs[-1]["response"], NOMINAL)

    def test_reset_and_determinism(self):
        manager = ResponseManager()
        sequence = [risk(index * 0.05, rcan=0.9) for index in range(10)]
        first = [manager.update(item, control(), control(), dt=0.05, now=item["simulation_time"]) for item in sequence]
        manager.reset()
        second = [manager.update(item, control(), control(), dt=0.05, now=item["simulation_time"]) for item in sequence]
        for left, right in zip(first, second):
            self.assertEqual(left["response"], right["response"])
            self.assertEqual(left["final_control"], right["final_control"])

    def test_no_ground_truth_in_signature(self):
        parameters = list(inspect.signature(ResponseManager.update).parameters)
        self.assertNotIn("condition", parameters)
        self.assertNotIn("label", parameters)
        self.assertNotIn("ground_truth", parameters)

    def test_shield_helpers(self):
        lateral = lateral_shield(control(steer=-0.1), 0.3)
        self.assertEqual(lateral["steer"], 0.3)
        self.assertEqual(lateral["throttle"], 0.2)
        braking = longitudinal_shield(control(throttle=0.3), 1.2, 3.0)
        self.assertEqual(braking["throttle"], 0.0)
        self.assertGreater(braking["brake"], 0.0)
        self.assertEqual(longitudinal_shield(control(), 4.0, 3.0)["brake"], 0.0)


class EnvironmentTests(unittest.TestCase):
    def test_mitigation_modules_do_not_touch_sockets_or_carla(self):
        import experimental.mitigation.authority as authority
        import experimental.mitigation.policies as policies
        import experimental.mitigation.reference as reference
        import experimental.mitigation.response_manager as manager
        import experimental.mitigation.safety_constraints as safety
        import experimental.mitigation.shields as shields
        for module in (authority, policies, reference, manager, safety, shields):
            source = inspect.getsource(module)
            self.assertNotIn("import carla", source)
            self.assertNotIn("import socket", source)
            self.assertNotIn("import can", source)


if __name__ == "__main__":
    unittest.main()
