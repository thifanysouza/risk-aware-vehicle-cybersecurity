"""Risk configuration for the Phase 6 RAIL-inspired assessment."""

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path


DEFAULT_EVIDENCE_WEIGHTS = (
    ("ids", 0.5),
    ("structural", 0.7),
    ("authentication", 0.8),
    ("policy", 0.6),
)

DEFAULT_WEIGHTS = (("can", 1.0), ("deadline", 1.0), ("curv", 1.0), ("ttc", 1.0))

PRESETS = {
    "unit": {"can": 1.0, "deadline": 1.0, "curv": 1.0, "ttc": 1.0},
    "half": {"can": 0.5, "deadline": 0.5, "curv": 0.5, "ttc": 0.5},
    "rail_like": {"can": 0.3, "deadline": 0.3, "curv": 0.3, "ttc": 0.4},
    "cyber_emphasis": {"can": 1.0, "deadline": 1.0, "curv": 0.5, "ttc": 0.5},
}


@dataclass(frozen=True)
class RiskWeights:
    can: float = 1.0
    deadline: float = 1.0
    curv: float = 1.0
    ttc: float = 1.0

    def validate(self):
        for name in ("can", "deadline", "curv", "ttc"):
            value = float(getattr(self, name))
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"weight {name} must be in [0,1]")
        return self


@dataclass(frozen=True)
class RiskConfig:
    version: str = "phase6-v1"
    can_window_seconds: float = 1.0
    can_scale: float = 2.0
    evidence_weights: tuple = DEFAULT_EVIDENCE_WEIGHTS
    deadline_factor: float = 3.0
    curvature_min_speed: float = 0.5
    curvature_stable_seconds: float = 0.3
    curvature_k: float = 0.3358
    curvature_kappa_max: float = 0.5485
    ttc_tau: float = 2.0
    ttc_azimuth_limit: float = 0.35
    ttc_lateral_limit_m: float = 1.5
    ttc_min_closing_mps: float = 0.5
    ttc_min_depth_m: float = 0.5
    ttc_altitude_limit: float = None
    weights: RiskWeights = field(default_factory=RiskWeights)
    reference_privileged: bool = True
    service_can_ids: tuple = (0x610, 0x611)
    filter_service_unknown_ids: bool = True

    def validate(self):
        if not self.version:
            raise ValueError("version is required")
        for name in (
            "can_window_seconds", "can_scale", "deadline_factor",
            "curvature_min_speed", "curvature_stable_seconds",
            "curvature_kappa_max", "ttc_tau",
            "ttc_azimuth_limit", "ttc_lateral_limit_m", "ttc_min_closing_mps",
            "ttc_min_depth_m",
        ):
            value = float(getattr(self, name))
            if not value > 0:
                raise ValueError(f"{name} must be positive")
        if self.deadline_factor <= 1.0:
            raise ValueError("deadline_factor must be greater than one")
        if self.ttc_altitude_limit is not None and not 0.0 < self.ttc_altitude_limit < 1.57:
            raise ValueError("ttc_altitude_limit must be in (0, pi/2)")
        if not 0.0 <= self.curvature_k <= 5.0:
            raise ValueError("curvature_k is out of range")
        for family, weight in self.evidence_weights:
            if family not in {"ids", "structural", "authentication", "policy"}:
                raise ValueError(f"unknown evidence family: {family}")
            if not 0.0 <= float(weight) <= 1.0:
                raise ValueError(f"evidence weight for {family} must be in [0,1]")
        self.weights.validate()
        if self.filter_service_unknown_ids:
            for can_id in self.service_can_ids:
                if not 0 <= int(can_id) <= 0x7FF:
                    raise ValueError("service CAN ID must be standard 11-bit")
        return self

    def evidence_weight(self, family):
        return {name: float(weight) for name, weight in self.evidence_weights}.get(family, 0.0)

    def to_dict(self):
        value = asdict(self)
        value["weights"] = asdict(self.weights)
        value["evidence_weights"] = {name: float(weight) for name, weight in self.evidence_weights}
        return value

    @classmethod
    def from_dict(cls, raw):
        raw = dict(raw)
        weights = RiskWeights(**raw.pop("weights", {}))
        evidence = raw.pop("evidence_weights", dict(DEFAULT_EVIDENCE_WEIGHTS))
        if isinstance(evidence, dict):
            evidence = tuple(sorted(evidence.items()))
        return cls(weights=weights, evidence_weights=tuple(evidence), **raw).validate()

    def with_preset(self, preset):
        if preset not in PRESETS:
            raise ValueError(f"unknown weights preset: {preset}")
        values = PRESETS[preset]
        return RiskConfig(
            **{
                **{
                    key: value for key, value in asdict(self).items()
                    if key not in ("weights", "evidence_weights")
                },
                "weights": RiskWeights(**values),
                "evidence_weights": self.evidence_weights,
            }
        ).validate()


def load_config(path):
    return RiskConfig.from_dict(json.loads(Path(path).read_text()))


def save_config(config, path):
    Path(path).write_text(json.dumps(config.to_dict(), indent=2, sort_keys=True) + "\n")
