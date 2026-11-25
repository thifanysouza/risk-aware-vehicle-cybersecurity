import hashlib
import json
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List


@dataclass(frozen=True)
class SensorConfig:
    gnss: bool = True
    imu: bool = True
    radar: bool = True
    rgb: bool = False
    collision: bool = True
    lane_invasion: bool = True
    rgb_width: int = 320
    rgb_height: int = 180
    save_rgb: bool = False


@dataclass(frozen=True)
class ExperimentConfig:
    scenario_id: str
    map_name: str = "Town10HD_Opt"
    vehicle_filter: str = "vehicle.tesla.model3"
    spawn_point_index: int = 0
    duration_seconds: float = 6.0
    fixed_delta_seconds: float = 0.05
    seed: int = 20261124
    weather: str = "ClearNoon"
    pace_realtime: bool = True
    sensors: SensorConfig = field(default_factory=SensorConfig)
    logging_root: str = "/mnt/yes-carla/risk-aware-cybersecurity/results/phase2"
    ids_enabled: bool = False
    ids_config: str = ""
    control_segments: List[Dict[str, float]] = field(default_factory=list)

    def validate(self):
        if self.scenario_id not in {"S01", "S02", "S03", "S04", "S05", "S06"}:
            raise ValueError(f"unsupported scenario_id: {self.scenario_id}")
        for name, value in (
            ("duration_seconds", self.duration_seconds),
            ("fixed_delta_seconds", self.fixed_delta_seconds),
        ):
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be finite and positive")
        if abs(self.fixed_delta_seconds - 0.05) > 1e-12:
            raise ValueError("Phase 2 requires fixed_delta_seconds=0.05")
        if self.spawn_point_index < 0:
            raise ValueError("spawn_point_index must be non-negative")
        if self.sensors.rgb_width <= 0 or self.sensors.rgb_height <= 0:
            raise ValueError("RGB dimensions must be positive")
        previous_end = 0.0
        for segment in self.control_segments:
            start = float(segment["start"])
            end = float(segment["end"])
            if start < previous_end or end <= start or end > self.duration_seconds:
                raise ValueError("control segments must be ordered, non-overlapping and bounded")
            for field_name in ("throttle", "brake", "steer"):
                value = float(segment.get(field_name, 0.0))
                low = -1.0 if field_name == "steer" else 0.0
                if not low <= value <= 1.0:
                    raise ValueError(f"invalid {field_name}: {value}")
            previous_end = end
        return self

    def canonical_dict(self):
        return asdict(self)

    def config_hash(self):
        encoded = json.dumps(
            self.canonical_dict(), sort_keys=True, separators=(",", ":")
        ).encode()
        return hashlib.sha256(encoded).hexdigest()


def load_config(path):
    raw = json.loads(Path(path).read_text())
    sensors = SensorConfig(**raw.pop("sensors", {}))
    return ExperimentConfig(sensors=sensors, **raw).validate()
