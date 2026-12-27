from __future__ import annotations
import time
from typing import Dict, List, Optional, Tuple
from .models import Binding, InputType, Command, ControllerEvent, ControlMode
from .profiles import get_profile


MOTION_COMMANDS = {
    Command.CARM_LAO.value, Command.CARM_RAO.value, Command.CARM_CRA.value, Command.CARM_CAU.value,
    Command.CARM_LARM_IN.value, Command.CARM_LARM_OUT.value, Command.CARM_SID_UP.value, Command.CARM_SID_DOWN.value,
    Command.TABLE_UP.value, Command.TABLE_DOWN.value, Command.TABLE_NORTH.value, Command.TABLE_SOUTH.value,
    Command.TABLE_EAST.value, Command.TABLE_WEST.value, Command.TABLE_TILT_CRA.value, Command.TABLE_TILT_CAU.value,
    Command.COLLIMATE_OPEN.value, Command.COLLIMATE_CLOSE.value, Command.IRIS_OPEN.value, Command.IRIS_CLOSE.value,
    Command.ZOOM_IN.value, Command.ZOOM_OUT.value,
}

CARM_COMMANDS = {Command.CARM_LAO.value, Command.CARM_RAO.value, Command.CARM_CRA.value, Command.CARM_CAU.value,
                 Command.CARM_LARM_IN.value, Command.CARM_LARM_OUT.value, Command.CARM_SID_UP.value, Command.CARM_SID_DOWN.value}
TABLE_COMMANDS = {Command.TABLE_UP.value, Command.TABLE_DOWN.value, Command.TABLE_NORTH.value, Command.TABLE_SOUTH.value,
                  Command.TABLE_EAST.value, Command.TABLE_WEST.value, Command.TABLE_TILT_CRA.value, Command.TABLE_TILT_CAU.value}


class Mapper:
    def __init__(self, bindings: List[Binding], manufacturer_id: str = "philips", mode: str = ControlMode.CARM.value):
        self.bindings = bindings
        self.manufacturer_id = manufacturer_id
        self.mode = mode
        self.enable_held = False
        self._prev_buttons: Dict[str, bool] = {}
        self._prev_active: Dict[str, bool] = {}  # binding key -> was active
        self._last_mode_toggle = 0.0
        self.estop_latched = False
        self.xray_requires_deadman = False  # set True for stricter safety (recommended for any real gateway)

    def set_manufacturer(self, manufacturer_id: str) -> None:
        get_profile(manufacturer_id)  # validate
        self.manufacturer_id = manufacturer_id

    def set_mode(self, mode: str) -> None:
        self.mode = mode

    def toggle_mode(self) -> str:
        self.mode = ControlMode.TABLE.value if self.mode == ControlMode.CARM.value else ControlMode.CARM.value
        return self.mode

    def _vendor_command(self, command: str) -> str:
        profile = get_profile(self.manufacturer_id)
        return profile.command_map.get(command, command.upper())

    def _capability_block(self, command: str) -> Optional[str]:
        profile = get_profile(self.manufacturer_id)
        caps = profile.capabilities
        if command in CARM_COMMANDS and not caps.get("motorized_carm", True):
            return f"{profile.name} profile: motorized C-arm not available/configured for this model"
        if command in TABLE_COMMANDS and not caps.get("motorized_table", True):
            return f"{profile.name} profile: motorized table not available/configured for this model"
        if command == Command.DSA.value and not caps.get("dsa", True):
            return f"{profile.name} profile: DSA not available on selected model"
        if command == Command.ROADMAP.value and not caps.get("roadmap", True):
            return f"{profile.name} profile: roadmap not available on selected model"
        return None

    def process(self, snapshot: Dict[str, float], ts: Optional[float] = None) -> List[ControllerEvent]:
        """Process a normalized input snapshot.

        snapshot keys:
          button:<n> -> 0.0/1.0
          axis:<n>   -> -1.0..1.0
          hat:<n>    -> "up"/"down"/"left"/"right"/"center" encoded as special keys hat:<n>:up etc in snapshot as 1.0
        """
        ts = ts if ts is not None else time.time()
        events: List[ControllerEvent] = []

        # E-stop latch: only RESET_ERRORS clears it
        if self.estop_latched:
            # still allow reset button
            for b in self.bindings:
                if b.command == Command.RESET_ERRORS.value:
                    active, _ = self._read_input(snapshot, b)
                    if active and self._is_new_press(b.input_id, True, ts):
                        self.estop_latched = False
                        events.append(self._mk_event(b.command, 1.0, b.input_id, ts, None))
            # emit nothing else; system is latched
            for k, v in snapshot.items():
                if k.startswith("button:"):
                    self._prev_buttons[k] = float(v) > 0.5
                if k.startswith("hat:"):
                    self._prev_buttons[k] = float(v) > 0.5
            return events

        # Determine enable state from any binding mapped to ENABLE_MOTION
        enable = False
        for b in self.bindings:
            if b.command == Command.ENABLE_MOTION.value:
                if self._input_active(snapshot, b):
                    enable = True
                    break
        self.enable_held = enable

        for b in self.bindings:
            active, value = self._read_input(snapshot, b)
            bind_key = f"{b.input_id}|{b.command}"
            was_active = self._prev_active.get(bind_key, False)

            if not active:
                # Emit stop/release for previously active analog/hold commands (safety: explicit stop)
                if was_active and b.input_type in (InputType.AXIS, InputType.HAT, InputType.BUTTON):
                    # only emit stop for continuous/radiation/motion commands
                    if b.command in MOTION_COMMANDS or b.command in {Command.FLUORO.value, Command.DSA.value, Command.CONTRAST_INJECT.value}:
                        events.append(self._mk_event(b.command, 0.0, b.input_id, ts, None))
                self._prev_active[bind_key] = False
                continue
            self._prev_active[bind_key] = True

            cmd = b.command
            raw = b.input_id

            # Handle mode toggle as edge
            if cmd == Command.MODE_TOGGLE.value:
                if self._is_new_press(raw, True, ts):
                    self.toggle_mode()
                    events.append(self._mk_event(cmd, 1.0, raw, ts, None))
                continue

            # Handle emergency stop immediately (latches)
            if cmd == Command.EMERGENCY_STOP.value:
                if self._is_new_press(raw, True, ts):
                    self.estop_latched = True
                    events.append(self._mk_event(cmd, 1.0, raw, ts, None))
                continue

            # Handle park / store as edge
            if b.input_type == InputType.BUTTON and cmd in {Command.PARK.value, Command.STORE_IMAGE.value, Command.FREEZE.value,
                                                             Command.ACQUIRE.value, Command.ROADMAP.value,
                                                             Command.RECALL_POSITION.value, Command.STORE_POSITION.value,
                                                             Command.RESET_ERRORS.value, Command.SINGLE_SHOT.value,
                                                             Command.FIELD_OF_VIEW_NEXT.value}:
                if not self._is_new_press(raw, True, ts):
                    continue
                # imaging buttons don't require deadman; motion-adjacent do
                blocked = None
                if b.requires_enable and not self.enable_held:
                    blocked = "Deadman (ENABLE_MOTION) not held"
                cap_block = self._capability_block(cmd)
                if cap_block:
                    blocked = cap_block
                events.append(self._mk_event(cmd, 1.0, raw, ts, blocked))
                continue

            # For axes/holds: emit when active
            blocked = None
            if b.requires_enable and not self.enable_held:
                blocked = "Deadman (ENABLE_MOTION) not held"
            if cmd in MOTION_COMMANDS and not b.requires_enable:
                # safety: force motion commands to require enable unless explicitly configured
                blocked = "Motion command blocked: requires deadman enable"
            if self.xray_requires_deadman and cmd in {Command.FLUORO.value, Command.DSA.value, Command.ACQUIRE.value, Command.SINGLE_SHOT.value} and not self.enable_held:
                blocked = "X-ray command blocked: deadman enable required (xray_requires_deadman=true)"
            cap_block = self._capability_block(cmd)
            if cap_block:
                blocked = cap_block

            # Mode gating: left stick defaults to C-arm, right stick to table in our mapping
            # but we also honor explicit mode for dual-use commands.
            if cmd in CARM_COMMANDS and self.mode != ControlMode.CARM.value:
                blocked = blocked or f"Ignored: controller in TABLE mode (toggle to CARM for {cmd})"
            if cmd in TABLE_COMMANDS and self.mode != ControlMode.TABLE.value:
                blocked = blocked or f"Ignored: controller in CARM mode (toggle to TABLE for {cmd})"

            events.append(self._mk_event(cmd, value, raw, ts, blocked))

        # update previous button states for edge detection
        for k, v in snapshot.items():
            if k.startswith("button:"):
                self._prev_buttons[k] = float(v) > 0.5
            if k.startswith("hat:"):
                self._prev_buttons[k] = float(v) > 0.5
        return events

    def _mk_event(self, cmd: str, value: float, raw: str, ts: float, blocked: Optional[str]) -> ControllerEvent:
        return ControllerEvent(
            command=cmd, value=value, raw_input=raw, mode=self.mode,
            manufacturer=self.manufacturer_id, vendor_command=self._vendor_command(cmd),
            timestamp=ts, blocked_reason=blocked,
        )

    def _is_new_press(self, raw: str, active: bool, ts: float) -> bool:
        prev = self._prev_buttons.get(raw, False)
        if active and not prev:
            # debounce mode toggle a bit
            if raw == "button:5":
                if ts - self._last_mode_toggle < 0.3:
                    return False
                self._last_mode_toggle = ts
            return True
        return False

    def _input_active(self, snapshot: Dict[str, float], b: Binding) -> bool:
        active, _ = self._read_input(snapshot, b)
        return active

    def _read_input(self, snapshot: Dict[str, float], b: Binding) -> Tuple[bool, float]:
        it = b.input_id
        if b.input_type == InputType.BUTTON:
            v = float(snapshot.get(it, 0.0))
            return v > 0.5, v
        if b.input_type == InputType.HAT:
            v = float(snapshot.get(it, 0.0))
            return v > 0.5, v
        if b.input_type == InputType.AXIS:
            # input_id like "axis:0:+" or "axis:0:-" or "axis:0"
            parts = it.split(":")
            axis_key = f"axis:{parts[1]}" if len(parts) >= 2 else it
            raw = float(snapshot.get(axis_key, 0.0))
            if b.inverted:
                raw = -raw
            direction = parts[2] if len(parts) > 2 else None
            dead = b.deadzone
            if direction == "+":
                active = raw > dead
                val = max(0.0, min(1.0, (raw - dead) / (1.0 - dead))) if active else 0.0
                return active, val * b.scale
            if direction == "-":
                active = raw < -dead
                val = max(0.0, min(1.0, ((-raw) - dead) / (1.0 - dead))) if active else 0.0
                return active, val * b.scale
            # bidirectional
            active = abs(raw) > dead
            return active, raw * b.scale
        return False, 0.0
