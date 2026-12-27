from __future__ import annotations
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Dict, List, Optional, Any


class Command(str, Enum):
    # C-arm angulation (analog)
    CARM_LAO = "carm_lao"
    CARM_RAO = "carm_rao"
    CARM_CRA = "carm_cra"
    CARM_CAU = "carm_cau"
    CARM_LARM_IN = "carm_larm_in"      # rotate L-arm / propeller
    CARM_LARM_OUT = "carm_larm_out"
    CARM_SID_UP = "carm_sid_up"
    CARM_SID_DOWN = "carm_sid_down"

    # Table (analog/discrete)
    TABLE_UP = "table_up"
    TABLE_DOWN = "table_down"
    TABLE_NORTH = "table_north"        # longitudinal toward head
    TABLE_SOUTH = "table_south"        # longitudinal toward feet
    TABLE_EAST = "table_east"          # lateral
    TABLE_WEST = "table_west"
    TABLE_TILT_CRA = "table_tilt_cra"
    TABLE_TILT_CAU = "table_tilt_cau"

    # Imaging / acquisition
    FLUORO = "fluoro"                  # deadman fluoro
    ACQUIRE = "acquire"                # cine/run
    DSA = "dsa"
    ROADMAP = "roadmap"
    STORE_IMAGE = "store_image"
    FREEZE = "freeze"                  # last image hold / freeze
    SINGLE_SHOT = "single_shot"

    # Collimation / image control
    COLLIMATE_OPEN = "collimate_open"
    COLLIMATE_CLOSE = "collimate_close"
    IRIS_OPEN = "iris_open"
    IRIS_CLOSE = "iris_close"
    ZOOM_IN = "zoom_in"
    ZOOM_OUT = "zoom_out"
    FIELD_OF_VIEW_NEXT = "fov_next"

    # System / safety
    ENABLE_MOTION = "enable_motion"    # deadman enable for motion
    MODE_TOGGLE = "mode_toggle"        # C-arm vs Table mode
    PARK = "park"
    RECALL_POSITION = "recall_position"
    STORE_POSITION = "store_position"
    EMERGENCY_STOP = "emergency_stop"
    RESET_ERRORS = "reset_errors"
    CONTRAST_INJECT = "contrast_inject"  # optional, requires separate interlock

    # Meta
    UNMAPPED = "unmapped"


class ControlMode(str, Enum):
    CARM = "carm"
    TABLE = "table"


class InputType(str, Enum):
    BUTTON = "button"
    AXIS = "axis"
    HAT = "hat"


@dataclass
class Binding:
    """Maps a physical gamepad input to a canonical command."""
    input_type: InputType
    input_id: str          # e.g. "button:0", "axis:0:-", "axis:5:+", "hat:0:up"
    command: str           # Command value
    label: str = ""        # human-friendly label
    scale: float = 1.0     # for analog axes
    deadzone: float = 0.15
    inverted: bool = False
    requires_enable: bool = False  # must hold ENABLE_MOTION

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "Binding":
        return Binding(**d)


@dataclass
class ManufacturerProfile:
    id: str
    name: str
    country: str
    models: List[str]
    notes: str
    command_map: Dict[str, str]  # canonical command -> vendor-specific label/code
    protocol: str                # e.g. "mock", "serial", "tcp", "vendor-sdk"
    endpoint: str = ""           # host:port or serial path placeholder
    capabilities: Dict[str, bool] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ControllerEvent:
    command: str
    value: float           # 0..1 for buttons, -1..1 for axes
    raw_input: str
    mode: str
    manufacturer: str
    vendor_command: str
    timestamp: float
    blocked_reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
