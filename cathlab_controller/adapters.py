from __future__ import annotations
import json
import socket
import time
from dataclasses import dataclass, asdict
from typing import Any, Dict, Optional, Protocol

from .models import ControllerEvent


class Adapter(Protocol):
    name: str
    def connect(self) -> None: ...
    def send(self, event: ControllerEvent) -> Dict[str, Any]: ...
    def close(self) -> None: ...


class MockAdapter:
    name = "mock"
    def connect(self) -> None: return None
    def close(self) -> None: return None
    def send(self, event: ControllerEvent) -> Dict[str, Any]:
        return {"adapter": self.name, "sent": True, "vendor_command": event.vendor_command, "value": event.value}


class TCPAdapter:
    """Send JSON lines to a vendor/site gateway over TCP.
    The gateway is responsible for hard safety interlocks.
    """
    name = "tcp"
    def __init__(self, host: str = "127.0.0.1", port: int = 9009, timeout: float = 1.0):
        self.host, self.port, self.timeout = host, port, timeout
        self.sock: Optional[socket.socket] = None

    def connect(self) -> None:
        self.sock = socket.create_connection((self.host, self.port), timeout=self.timeout)

    def close(self) -> None:
        if self.sock:
            try: self.sock.close()
            finally: self.sock = None

    def send(self, event: ControllerEvent) -> Dict[str, Any]:
        if not self.sock:
            self.connect()
        payload = json.dumps({"type": "command", **event.to_dict()}, separators=(",", ":")) + "\n"
        assert self.sock
        self.sock.sendall(payload.encode())
        return {"adapter": self.name, "sent": True, "endpoint": f"{self.host}:{self.port}"}


class UDPAdapter:
    name = "udp"
    def __init__(self, host: str = "127.0.0.1", port: int = 9010):
        self.host, self.port = host, port
        self.sock: Optional[socket.socket] = None

    def connect(self) -> None:
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def close(self) -> None:
        if self.sock:
            try: self.sock.close()
            finally: self.sock = None

    def send(self, event: ControllerEvent) -> Dict[str, Any]:
        if not self.sock:
            self.connect()
        payload = json.dumps({"type": "command", **event.to_dict()}, separators=(",", ":")).encode()
        assert self.sock
        self.sock.sendto(payload, (self.host, self.port))
        return {"adapter": self.name, "sent": True, "endpoint": f"{self.host}:{self.port}"}


class SerialAdapter:
    """Send JSON lines to an Arduino/PLC serial gateway.
    Requires pyserial. Gateway must enforce deadman/estop hardware-side.
    """
    name = "serial"
    def __init__(self, port: str = "/dev/tty.usbmodem0001", baud: int = 115200, timeout: float = 1.0):
        self.port, self.baud, self.timeout = port, baud, timeout
        self.ser = None

    def connect(self) -> None:
        try:
            import serial  # type: ignore
        except Exception as e:
            raise RuntimeError("pyserial required for SerialAdapter: pip install pyserial") from e
        self.ser = serial.Serial(self.port, self.baud, timeout=self.timeout)

    def close(self) -> None:
        if self.ser:
            try: self.ser.close()
            finally: self.ser = None

    def send(self, event: ControllerEvent) -> Dict[str, Any]:
        if not self.ser:
            self.connect()
        payload = (json.dumps({"cmd": event.vendor_command, "v": round(event.value, 3), "mode": event.mode}) + "\n").encode()
        self.ser.write(payload)
        return {"adapter": self.name, "sent": True, "port": self.port}


def make_adapter(name: str, **kwargs) -> Adapter:
    name = (name or "mock").lower()
    if name == "mock": return MockAdapter()
    if name == "tcp": return TCPAdapter(**kwargs)
    if name == "udp": return UDPAdapter(**kwargs)
    if name == "serial": return SerialAdapter(**kwargs)
    raise ValueError(f"Unknown adapter '{name}'. Use mock|tcp|udp|serial")


# ---- Hardware interface planning (documentation-as-code) ----
HARDWARE_INTERFACES = [
    {
        "id": "vendor_sdk_gateway",
        "name": "Vendor SDK / OEM Gateway (preferred)",
        "risk": "medium",
        "summary": "Use vendor-approved SDK/gateway (Philips/Siemens/GE/Canon/Shimadzu service integration). Our controller speaks TCP/JSON to the gateway; gateway translates to proprietary control bus.",
        "pros": ["Vendor-supported", "Can include interlocks/certification path", "Auditability"],
        "cons": ["Access restricted", "Cost/licensing", "Model-specific"],
    },
    {
        "id": "plc_relay_dry_contact",
        "name": "PLC / Relay dry-contact emulation",
        "risk": "high",
        "summary": "Map commands to relay outputs that emulate footswitch/hand-switch contacts (fluoro/acquire) or table joystick contacts. Use Arduino/RPi + relay board + optoisolation. Hardware deadman must remain in series.",
        "pros": ["Works with many systems that accept contact closures", "Simple for fluoro/acquire"],
        "cons": ["No position feedback", "Easy to miswire", "Electrical safety/regulatory risk"],
    },
    {
        "id": "serial_microcontroller",
        "name": "Serial microcontroller bridge (Arduino/ESP32)",
        "risk": "high",
        "summary": "USB serial JSON to microcontroller driving relays/servos/analog outputs. For simulation rigs or vendor-approved test benches only.",
        "pros": ["Cheap and flexible", "Good for lab mockups"],
        "cons": ["Not medical-grade", "Needs watchdog/failsafe outputs"],
    },
    {
        "id": "tcp_ip_gateway",
        "name": "TCP/IP command gateway",
        "risk": "medium-high",
        "summary": "Controller sends JSONL commands to a site gateway over TCP/UDP. Gateway handles auth, rate limit, mapping to vendor bus (Modbus/serial/SDK).",
        "pros": ["Networked/remote capable", "Clean separation"],
        "cons": ["Network attacks/latency", "Requires hard network isolation"],
    },
    {
        "id": "usb_hid_footswitch",
        "name": "USB HID footswitch emulation",
        "risk": "medium",
        "summary": "Emulate a USB footswitch/keyboard for systems that accept HID input. Limited to discrete actions; not for geometry motion.",
        "pros": ["Simple for supported systems", "No analog wiring"],
        "cons": ["Limited scope", "OS focus/driver quirks"],
    },
    {
        "id": "video_overlay_remote",
        "name": "Remote telesupport (video+commands) gateway",
        "risk": "very high",
        "summary": "For remote procedures: stream fluoro/video + telemetry to remote operator; send commands through authenticated gateway with local deadman/override. Requires deterministic latency budget and local clinician takeover.",
        "pros": ["Enables remote expertise", "Scales specialist access"],
        "cons": ["Latency/loss can injure", "Complex regulation/liability", "Cybersecurity critical"],
    },
]


@dataclass
class SafetyGate:
    armed: bool = False
    arm_token: str = ""
    last_heartbeat: float = 0.0
    heartbeat_timeout_s: float = 2.0
    max_commands_per_sec: float = 20.0
    _window_start: float = 0.0
    _window_count: int = 0

    def arm(self, token: str) -> None:
        self.armed = True
        self.arm_token = token
        self.last_heartbeat = time.time()

    def disarm(self) -> None:
        self.armed = False
        self.arm_token = ""

    def heartbeat(self) -> None:
        self.last_heartbeat = time.time()

    def check(self, token: str = "") -> Optional[str]:
        now = time.time()
        if not self.armed:
            return "System disarmed (explicit ARM required)"
        if token != self.arm_token:
            return "Invalid arm token"
        if now - self.last_heartbeat > self.heartbeat_timeout_s:
            self.armed = False
            return "Heartbeat timeout - auto disarmed"
        # rate limit
        if now - self._window_start >= 1.0:
            self._window_start = now
            self._window_count = 0
        self._window_count += 1
        if self._window_count > self.max_commands_per_sec:
            return "Rate limit exceeded"
        return None

    def to_dict(self):
        return {"armed": self.armed, "last_heartbeat": self.last_heartbeat, "heartbeat_timeout_s": self.heartbeat_timeout_s, "max_commands_per_sec": self.max_commands_per_sec}
