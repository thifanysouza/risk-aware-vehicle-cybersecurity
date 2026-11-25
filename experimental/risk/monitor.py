"""Causal risk monitor combining CAN, deadline, curvature and TTC indicators."""

import time

from experimental.risk.aggregation import (
    coverage,
    cyber_index,
    integrated_index,
    physical_index,
)
from experimental.risk.configuration import RiskConfig
from experimental.risk.indicators import (
    CANEvidenceWindow,
    classify_reason,
    curvature_risk,
    deadline_risk,
    in_path_ttc,
    observed_curvature,
    ttc_risk,
)


class RiskMonitor:
    """Incremental monitor; the same class is usable offline and in runtime.

    ``observation`` contract:
        frame, time,
        can: [{can_id, ids_alert, structural, key}],
        defense: [{reason, frame, can_id}],
        accepts: [{can_id, time}],
        imu: {gyro_z, speed} or None,
        reference: {steer} or None,
        radar: {detections: [...]} or None.
    """

    def __init__(self, config, periods, enriched_supported=False):
        self.config = config.validate()
        self.periods = {int(key): float(value) for key, value in periods.items() if float(value) > 0}
        if not self.periods:
            raise ValueError("at least one periodic control flow is required")
        self.enriched_supported = bool(enriched_supported)
        self.evidence_weights = {
            name: self.config.evidence_weight(name)
            for name in ("ids", "structural", "authentication", "policy")
        }
        self.evidence_weights["ids_service"] = self.evidence_weights["ids"]
        self.service_ids = {int(value) for value in self.config.service_can_ids}
        self.window = CANEvidenceWindow(self.config.can_window_seconds, self.config.can_scale)
        self.last_accept = {}
        self._last_time = None
        self._last_reference_steer = None
        self._reference_changed_at = None
        self.reference_status = "unavailable"
        self.updates = 0

    def reset(self):
        self.window.reset()
        self.last_accept.clear()
        self._last_time = None
        self._last_reference_steer = None
        self._reference_changed_at = None
        self.reference_status = "unavailable"
        self.updates = 0

    def update(self, observation):
        started = time.perf_counter_ns()
        now = float(observation["time"])
        if self._last_time is not None and now < self._last_time:
            raise ValueError("risk observations must be processed in time order")
        for item in observation.get("can", ()):
            key = item.get("key") or f"{observation['frame']}:{item.get('can_id')}"
            if item.get("ids_alert"):
                is_service = item.get("ids_unknown_id") and int(item.get("can_id")) in self.service_ids
                family = "ids_service" if (is_service and self.config.filter_service_unknown_ids) else "ids"
                self.window.add(now, f"ids:{key}", family)
            if item.get("structural"):
                self.window.add(now, f"structural:{key}", "structural")
        for item in observation.get("defense", ()):
            family = classify_reason(item.get("reason"))
            if family is None:
                continue
            key = f"defense:{item.get('frame', observation['frame'])}:{item.get('can_id')}:{family}"
            self.window.add(now, key, family)
        reference = observation.get("reference")
        self.reference_status = (
            str(reference.get("status", "operational")) if reference is not None else "unavailable"
        )
        if reference is not None:
            steer = float(reference["steer"])
            if self._last_reference_steer is None or abs(steer - self._last_reference_steer) > 1e-9:
                self._reference_changed_at = now
            self._last_reference_steer = steer
        for item in observation.get("accepts", ()):
            can_id = int(item["can_id"])
            accepted_at = float(item["time"])
            if accepted_at > now:
                raise ValueError("accepted control cannot come from the future")
            self.last_accept[can_id] = max(self.last_accept.get(can_id, accepted_at), accepted_at)

        common_weight = self.window.weight(now, {"ids", "structural"}, self.evidence_weights)
        raw_weight = self.window.weight(now, {"ids", "ids_service", "structural"}, self.evidence_weights)
        enriched_weight = self.window.weight(
            now, {"ids", "structural", "authentication", "policy"}, self.evidence_weights
        )
        enriched_raw_weight = self.window.weight(
            now, {"ids", "ids_service", "structural", "authentication", "policy"}, self.evidence_weights
        )
        rcan_common = self.window.value_from_weight(common_weight)
        rcan_common_raw = self.window.value_from_weight(raw_weight)
        rcan_enriched = self.window.value_from_weight(enriched_weight)
        rcan_enriched_raw = self.window.value_from_weight(enriched_raw_weight)
        rcan_used = rcan_enriched if self.enriched_supported else rcan_common

        rdeadline, deadline_evidence = self._deadline(now)
        rcurv, curvature_evidence = self._curvature(observation, now)
        rttc, ttc_evidence = self._ttc(observation)

        cyber, cyber_dominant = cyber_index(rcan_used, rdeadline, self.config.weights)
        physical, physical_dominant = physical_index(rcurv, rttc, self.config.weights)
        integrated = integrated_index(cyber, physical)

        indicator_availability = {
            "can": True,
            "deadline": rdeadline is not None,
            "curv": rcurv is not None,
            "ttc": rttc is not None,
        }
        availability = {
            **indicator_availability,
            "enriched_supported": self.enriched_supported,
        }
        snapshot = {
            "run_id": observation.get("run_id"),
            "simulation_frame": observation["frame"],
            "simulation_time": now,
            "rcan_common": rcan_common,
            "rcan_common_raw": rcan_common_raw,
            "rcan_enriched": rcan_enriched if self.enriched_supported else None,
            "rcan_enriched_raw": rcan_enriched_raw if self.enriched_supported else None,
            "rcan_used": rcan_used,
            "rcan_used_raw": rcan_enriched_raw if self.enriched_supported else rcan_common_raw,
            "rcan_basis": "enriched" if self.enriched_supported else "common",
            "rdeadline": rdeadline,
            "rcurv": rcurv,
            "rttc": rttc,
            "cyber_index": cyber,
            "cyber_dominant": cyber_dominant,
            "physical_index": physical,
            "physical_dominant": physical_dominant,
            "integrated_index": integrated,
            "availability": availability,
            "coverage": coverage(indicator_availability),
            "evidence": {
                "can_common_weight": common_weight,
                "can_raw_weight": raw_weight,
                "can_enriched_weight": enriched_weight,
                "can_events_common": self.window.count(now, {"ids", "structural"}),
                "can_events_service": self.window.count(now, {"ids_service"}),
                "can_events_enriched": self.window.count(now),
                "can_family_events": {
                    family: self.window.count(now, {family})
                    for family in ("ids", "structural", "authentication", "policy", "ids_service")
                },
                **deadline_evidence,
                "curvature": curvature_evidence,
                "ttc": ttc_evidence,
            },
            "reference_privileged": self.config.reference_privileged or self.reference_status != "operational",
            "reference_status": self.reference_status,
            "config_version": self.config.version,
        }
        self.updates += 1
        self._last_time = now
        snapshot["processing_seconds"] = (time.perf_counter_ns() - started) / 1e9
        return snapshot

    # ------------------------------------------------------------------
    def _deadline(self, now):
        values = {}
        evidence = {}
        for can_id, period in sorted(self.periods.items()):
            if can_id not in self.last_accept:
                continue
            age = now - self.last_accept[can_id]
            values[can_id] = deadline_risk(age, period, self.config.deadline_factor)
            evidence[f"deadline_{can_id}"] = {
                "age_seconds": age,
                "period_seconds": period,
            }
        if not values:
            return None, evidence
        worst = max(values, key=values.get)
        evidence["deadline_worst_can_id"] = worst
        evidence["deadline_worst_age_seconds"] = evidence[f"deadline_{worst}"]["age_seconds"]
        return values[worst], evidence

    def _curvature(self, observation, now):
        imu = observation.get("imu")
        reference = observation.get("reference")
        if imu is None or reference is None:
            return None, {"reason": "missing_imu_or_reference"}
        status = reference.get("status", "operational")
        if status == "unavailable":
            return None, {"reason": "reference_unavailable"}
        self.reference_status = status
        speed = float(imu.get("speed", 0.0))
        if speed < self.config.curvature_min_speed:
            return None, {"reason": "low_speed", "speed_mps": speed}
        if self._reference_changed_at is None:
            return None, {"reason": "no_reference_change"}
        stable_for = now - self._reference_changed_at
        if stable_for < self.config.curvature_stable_seconds:
            return None, {"reason": "reference_transient", "stable_seconds": stable_for}
        try:
            kappa_obs = observed_curvature(float(imu["gyro_z"]), speed)
        except (KeyError, ValueError):
            return None, {"reason": "invalid_imu"}
        kappa_ref = self.config.curvature_k * float(reference["steer"])
        value = curvature_risk(kappa_ref, kappa_obs, self.config.curvature_kappa_max)
        return value, {
            "kappa_reference": kappa_ref,
            "kappa_observed": kappa_obs,
            "mismatch": abs(kappa_ref - kappa_obs),
            "speed_mps": speed,
            "steer_reference": float(reference["steer"]),
            "reference_status": status,
            "reference_source": reference.get("source", "unknown"),
            "reference_privileged": status != "operational",
        }

    def _ttc(self, observation):
        radar = observation.get("radar")
        if radar is None:
            return None, {"reason": "missing_radar"}
        detections = radar.get("detections", ())
        ttc, evidence = in_path_ttc(detections, self.config)
        if ttc is None:
            return 0.0, evidence
        return ttc_risk(ttc, self.config.ttc_tau), evidence
