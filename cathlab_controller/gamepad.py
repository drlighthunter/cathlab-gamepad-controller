from __future__ import annotations
import time
from typing import Dict, Any, Optional, Tuple


def _try_import_pygame():
    try:
        import pygame  # type: ignore
        return pygame
    except Exception:
        return None


class GamepadReader:
    def __init__(self):
        self.pg = _try_import_pygame()
        self.joystick = None
        self.name = None

    def available(self) -> bool:
        return self.pg is not None

    def connect(self) -> Tuple[bool, str]:
        pg = self.pg
        if pg is None:
            return False, "pygame not installed. Install with: pip install pygame"
        if not pg.get_init():
            pg.init()
        if not pg.joystick.get_init():
            pg.joystick.init()
        count = pg.joystick.get_count()
        if count == 0:
            self.joystick = None
            self.name = None
            return False, "No gamepad detected. Connect a controller and restart."
        self.joystick = pg.joystick.Joystick(0)
        self.joystick.init()
        self.name = self.joystick.get_name()
        return True, f"Connected: {self.name}"

    def read_snapshot(self) -> Dict[str, float]:
        """Return normalized snapshot. Must be called after pygame.event.pump()."""
        pg = self.pg
        snap: Dict[str, float] = {}
        if not pg or not self.joystick:
            return snap
        pg.event.pump()
        js = self.joystick
        for i in range(js.get_numbuttons()):
            snap[f"button:{i}"] = 1.0 if js.get_button(i) else 0.0
        for i in range(js.get_numaxes()):
            val = float(js.get_axis(i))
            # clamp noise
            if abs(val) < 0.01:
                val = 0.0
            snap[f"axis:{i}"] = val
        for i in range(js.get_numhats()):
            hx, hy = js.get_hat(i)
            snap[f"hat:{i}:up"] = 1.0 if hy > 0 else 0.0
            snap[f"hat:{i}:down"] = 1.0 if hy < 0 else 0.0
            snap[f"hat:{i}:left"] = 1.0 if hx < 0 else 0.0
            snap[f"hat:{i}:right"] = 1.0 if hx > 0 else 0.0
        return snap
