from pathlib import Path

import carla

from can_network.dbc import REQUIRED_SIGNALS, load_and_validate


DEFAULT_DBC_PATH = Path(__file__).resolve().parents[1] / "data" / "carla.dbc"


def build_feature_can_id_payload_mapper(dbc_path=DEFAULT_DBC_PATH):
    """Build the original spoofing feature map from the formal DBC schema."""
    db, _ = load_and_validate(dbc_path)
    definitions = {
        "hand_brake": ("HAND_BRAKE", 1),
        "doors": ("DOORS", 1),
        "reverse": ("REVERSE", 1),
        "high_beam": ("GENERAL_LIGHTS", int(carla.VehicleLightState.HighBeam)),
        "internal_lights": (
            "GENERAL_LIGHTS",
            int(carla.VehicleLightState.Interior),
        ),
        "low_beam": ("GENERAL_LIGHTS", int(carla.VehicleLightState.LowBeam)),
        "fog_lights": ("GENERAL_LIGHTS", int(carla.VehicleLightState.Fog)),
        "lights_off": ("GENERAL_LIGHTS", int(carla.VehicleLightState.NONE)),
        "position_lights": (
            "GENERAL_LIGHTS",
            int(carla.VehicleLightState.Position),
        ),
        "left_blink": ("GENERAL_LIGHTS", int(carla.VehicleLightState.LeftBlinker)),
        "right_blink": (
            "GENERAL_LIGHTS",
            int(carla.VehicleLightState.RightBlinker),
        ),
    }

    mapper = {}
    for feature, (message_name, value) in definitions.items():
        message = db.get_message_by_name(message_name)
        signal_name = REQUIRED_SIGNALS[message_name]
        mapper[feature] = {
            "id": message.frame_id,
            "payload": list(message.encode({signal_name: value})),
        }
    return mapper


FEATURE_CAN_ID_PAYLOAD_MAPPER = build_feature_can_id_payload_mapper()
