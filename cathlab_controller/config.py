from __future__ import annotations
import json
from pathlib import Path
from typing import Dict, Any, List
from .models import Binding, InputType, Command

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "default_mapping.json"


def default_bindings() -> List[Binding]:
    """Sensible default for Xbox-style controller. Adjust in UI for your gamepad."""
    B = Binding
    T = InputType
    C = Command
    return [
        # Safety / modes
        B(T.BUTTON, "button:4", C.ENABLE_MOTION.value, "LB - Deadman enable (hold for motion)", requires_enable=False),
        B(T.BUTTON, "button:7", C.EMERGENCY_STOP.value, "Start - Emergency stop", requires_enable=False),
        B(T.BUTTON, "button:6", C.PARK.value, "Back - Park", requires_enable=False),
        B(T.BUTTON, "button:5", C.MODE_TOGGLE.value, "RB - Toggle C-arm/Table mode", requires_enable=False),

        # Imaging
        B(T.AXIS, "axis:5:+", C.FLUORO.value, "RT - Fluoro (hold)", deadzone=0.05, requires_enable=False),
        B(T.BUTTON, "button:0", C.ACQUIRE.value, "A - Acquire/Cine", requires_enable=False),
        B(T.BUTTON, "button:1", C.STORE_IMAGE.value, "B - Store image", requires_enable=False),
        B(T.BUTTON, "button:2", C.ROADMAP.value, "X - Roadmap", requires_enable=False),
        B(T.BUTTON, "button:3", C.FREEZE.value, "Y - Freeze/LIH", requires_enable=False),
        B(T.AXIS, "axis:4:+", C.DSA.value, "LT - DSA (hold)", deadzone=0.05, requires_enable=False),

        # Left stick: C-arm angulation (requires deadman)
        B(T.AXIS, "axis:0:-", C.CARM_LAO.value, "Left stick left - LAO", scale=1.0, deadzone=0.18, requires_enable=True),
        B(T.AXIS, "axis:0:+", C.CARM_RAO.value, "Left stick right - RAO", scale=1.0, deadzone=0.18, requires_enable=True),
        B(T.AXIS, "axis:1:-", C.CARM_CRA.value, "Left stick up - Cranial", scale=1.0, deadzone=0.18, requires_enable=True),
        B(T.AXIS, "axis:1:+", C.CARM_CAU.value, "Left stick down - Caudal", scale=1.0, deadzone=0.18, requires_enable=True),

        # Right stick: table movement (requires deadman)
        B(T.AXIS, "axis:3:-", C.TABLE_UP.value, "Right stick up - Table up", scale=1.0, deadzone=0.18, requires_enable=True),
        B(T.AXIS, "axis:3:+", C.TABLE_DOWN.value, "Right stick down - Table down", scale=1.0, deadzone=0.18, requires_enable=True),
        B(T.AXIS, "axis:2:-", C.TABLE_WEST.value, "Right stick left - Table lateral left", scale=1.0, deadzone=0.18, requires_enable=True),
        B(T.AXIS, "axis:2:+", C.TABLE_EAST.value, "Right stick right - Table lateral right", scale=1.0, deadzone=0.18, requires_enable=True),

        # D-pad: collimation / zoom
        B(T.HAT, "hat:0:up", C.COLLIMATE_CLOSE.value, "D-pad up - Collimate close", requires_enable=True),
        B(T.HAT, "hat:0:down", C.COLLIMATE_OPEN.value, "D-pad down - Collimate open", requires_enable=True),
        B(T.HAT, "hat:0:left", C.ZOOM_OUT.value, "D-pad left - Zoom out", requires_enable=True),
        B(T.HAT, "hat:0:right", C.ZOOM_IN.value, "D-pad right - Zoom in", requires_enable=True),

        # Buttons for table longitudinal (when in TABLE mode, use shoulder+stick conceptually; mapped directly here)
        B(T.BUTTON, "button:9", C.TABLE_NORTH.value, "Left stick click - Table north/head", requires_enable=True),
        B(T.BUTTON, "button:10", C.TABLE_SOUTH.value, "Right stick click - Table south/feet", requires_enable=True),
    ]


def default_config() -> Dict[str, Any]:
    return {
        "version": 1,
        "manufacturer": "philips",
        "mode": "carm",
        "deadzone": 0.15,
        "poll_hz": 30,
        "xray_requires_deadman": False,
        "shadow_mode": True,  # when True, commands are logged/visualized but NOT sent to hardware adapter
        "require_auth_token": False,
        "auth_token": "change-me-local-token",
        "allow_non_loopback": False,
        "command_ttl_ms": 250,
        "watchdog_timeout_s": 1.0,
        "deadman_input_ids": ["button:4"],  # can include USB footswitch input ids
        "bindings": [b.to_dict() for b in default_bindings()],
    }


def load_config(path: Path = DEFAULT_CONFIG_PATH) -> Dict[str, Any]:
    if path.exists():
        with open(path) as f:
            cfg = json.load(f)
        # ensure required keys
        base = default_config()
        base.update(cfg)
        return base
    return default_config()


def save_config(cfg: Dict[str, Any], path: Path = DEFAULT_CONFIG_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(cfg, f, indent=2)


def bindings_from_config(cfg: Dict[str, Any]) -> List[Binding]:
    return [Binding.from_dict(b) for b in cfg.get("bindings", [])]
