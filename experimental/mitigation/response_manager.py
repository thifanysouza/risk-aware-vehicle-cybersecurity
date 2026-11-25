"""Risk-Aware Response Manager (experimental, deterministic)."""

from experimental.mitigation.authority import AuthorityController, AuthorityLimits, blend_control
from experimental.mitigation.policies import (
    AVAILABILITY_RESPONSE,
    CYBER_ALERT,
    FAIL_SAFE,
    LATERAL_PROTECTION,
    LONGITUDINAL_PROTECTION,
    NOMINAL,
    PHYSICAL,
    ResponseThresholds,
    choose_response,
)
from experimental.mitigation.safety_constraints import (
    enforce_pedal_exclusivity,
    fail_safe_command,
    normalize,
    rate_limit,
    validate,
)
from experimental.mitigation.shields import lateral_shield, longitudinal_shield


class ResponseManager:
    """Selects proportional responses; never uses the integrated index for action."""

    def __init__(
        self,
        thresholds=None,
        limits=None,
        longitudinal_enabled=False,
    ):
        self.thresholds = (thresholds or ResponseThresholds()).validate()
        self.limits = (limits or AuthorityLimits()).validate()
        self.longitudinal_enabled = bool(longitudinal_enabled)
        self.authority = AuthorityController(self.limits)
        self.reset()

    def reset(self):
        self._up = {}
        self._down = {}
        self.authority.reset()
        self.current_response = NOMINAL
        self.active_since = None
        self.last_change = None
        self.activations = 0
        self.deactivations = 0
        self.physical_activations = 0
        self.intervention_seconds = 0.0
        self.last_valid_command = None

    def _confirmed(self, name, predicate, dt):
        if predicate:
            self._up[name] = self._up.get(name, 0.0) + dt
            self._down[name] = 0.0
        else:
            self._down[name] = self._down.get(name, 0.0) + dt
            if self._down[name] >= self.thresholds.release_seconds:
                self._up[name] = 0.0
        return self._up.get(name, 0.0) >= self.thresholds.persistence_seconds

    def update(self, risk, nominal, current, defense_state=None, dt=0.05, now=None):
        dt = float(dt)
        if dt <= 0:
            raise ValueError("dt must be positive")
        defense_state = dict(defense_state or {})
        raw_nominal = normalize(nominal)
        nominal_control = enforce_pedal_exclusivity(raw_nominal)
        current_control = normalize(current)
        now = float(risk["simulation_time"] if now is None else now)

        nominal_ok, nominal_reason = validate(nominal_control)
        fail_safe = not nominal_ok

        rcan = risk.get("rcan_used")
        rcurv = risk.get("rcurv")
        rttc = risk.get("rttc")
        reference_status = risk.get("reference_status", "unavailable")
        evidence = risk.get("evidence", {})
        family_events = evidence.get("can_family_events", {}) or {}
        ttc_info = evidence.get("ttc", {}) or {}
        curvature_info = evidence.get("curvature", {}) or {}

        cyber_ready = self._confirmed(
            "cyber", rcan is not None and rcan >= self.thresholds.cyber_alert, dt
        )
        authentication_evidence = (
            family_events.get("authentication", 0) > 0 or family_events.get("policy", 0) > 0
        )
        availability_signal = authentication_evidence or (
            risk.get("rdeadline") is not None and risk["rdeadline"] >= self.thresholds.availability
        )
        if defense_state.get("authorized_maintenance"):
            availability_signal = False
        availability_ready = self._confirmed("availability", availability_signal, dt)

        lateral_ready = self._confirmed(
            "lateral",
            rcurv is not None and rcurv >= self.thresholds.curvature,
            dt,
        )
        ttc_ready = self._confirmed(
            "ttc",
            (
                rttc is not None
                and rttc >= self.thresholds.ttc
                and ttc_info.get("ttc_seconds") is not None
                and float(ttc_info.get("closing_mps", 0.0)) >= 0.5
            ),
            dt,
        )

        response, reason, indicator = choose_response(
            fail_safe=fail_safe,
            lateral_ready=lateral_ready,
            longitudinal_ready=ttc_ready and self.longitudinal_enabled,
            availability_ready=availability_ready,
            cyber_ready=cyber_ready,
        )
        shadow = False
        shield = None
        target_lateral = 0.0
        target_longitudinal = 0.0
        if response == LATERAL_PROTECTION:
            if reference_status != "operational":
                shadow = True
            target_lateral = 1.0
            shield = lateral_shield(nominal_control, curvature_info.get("steer_reference", 0.0))
        elif response == LONGITUDINAL_PROTECTION:
            if not self.longitudinal_enabled:
                shadow = True
            target_longitudinal = 1.0
            shield = longitudinal_shield(
                nominal_control,
                ttc_info.get("ttc_seconds"),
                ttc_info.get("closing_mps"),
            )
        elif response == FAIL_SAFE:
            shield = fail_safe_command(current_control)
            target_longitudinal = 1.0
            target_lateral = 1.0

        alpha_lateral, alpha_longitudinal = self.authority.update(
            target_lateral if not shadow else 0.0,
            target_longitudinal if not shadow else 0.0,
            dt,
        )
        if shadow:
            suggested_lateral, suggested_longitudinal = self.authority._ramp(
                self.authority.alpha_lateral, target_lateral, self.limits.max_lateral, dt
            ), self.authority._ramp(
                self.authority.alpha_longitudinal, target_longitudinal,
                self.limits.max_longitudinal, dt,
            )
        else:
            suggested_lateral, suggested_longitudinal = alpha_lateral, alpha_longitudinal

        mitigating = response == FAIL_SAFE or (
            response in PHYSICAL and (alpha_lateral > 0 or alpha_longitudinal > 0)
        )
        if mitigating:
            if response == FAIL_SAFE:
                alpha_lateral = 0.0
                alpha_longitudinal = 0.0
                limited = rate_limit(current_control, shield)
            else:
                blended = blend_control(
                    nominal_control,
                    shield,
                    alpha_lateral,
                    alpha_longitudinal,
                )
                limited = rate_limit(current_control, enforce_pedal_exclusivity(blended))
            valid, validation_reason = validate(limited, current_control)
            if not valid:
                response = FAIL_SAFE
                reason = f"command_validation_failed:{validation_reason}"
                limited = fail_safe_command(current_control)
                valid, validation_reason = validate(limited, current_control)
            final = limited if valid else normalize(current_control)
        else:
            valid, validation_reason = True, "not_mitigated"
            final = raw_nominal

        previous = self.current_response
        if response != previous:
            self.last_change = now
            if response in PHYSICAL:
                self.activations += 1
                if response != FAIL_SAFE:
                    self.physical_activations += 1
            if previous in PHYSICAL:
                self.deactivations += 1
            if response in PHYSICAL:
                self.active_since = now
            else:
                if self.active_since is not None:
                    self.intervention_seconds += max(0.0, now - self.active_since)
                self.active_since = None
        self.current_response = response
        self.last_valid_command = final

        return {
            "response": response,
            "reason": reason,
            "indicator": indicator,
            "shadow": shadow,
            "ttc_shadow_ready": bool(ttc_ready and not self.longitudinal_enabled),
            "alpha_lateral": alpha_lateral,
            "alpha_longitudinal": alpha_longitudinal,
            "suggested_alpha_lateral": min(suggested_lateral, self.limits.max_lateral),
            "suggested_alpha_longitudinal": min(suggested_longitudinal, self.limits.max_longitudinal),
            "protection_control": None if shield is None else normalize(shield),
            "final_control": final,
            "valid": valid,
            "validation_reason": validation_reason,
            "nominal_valid": nominal_ok,
            "nominal_reason": nominal_reason,
            "reference_status": reference_status,
            "coverage": risk.get("coverage", {}).get("ratio"),
            "defense_state": defense_state,
            "active_since": self.active_since,
            "last_change": self.last_change,
            "intervention_seconds_total": self.intervention_seconds,
        }
