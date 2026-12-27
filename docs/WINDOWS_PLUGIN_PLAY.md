# Windows OEM Plug-and-Play Compatibility (No Backdoors)

> **Note:** This project does **not** include backdoors, bypasses, or unauthorized access to OEM software. For medical systems, use vendor-approved interfaces. The options below are legitimate plug-and-play integration paths.

## Why Windows matters
Many cath lab / C-arm systems run Windows-based OEM consoles (or Windows workstations connected to the gantry/controller). That makes input integration easier: standard USB HID devices are plug-and-play.

## Gamepad plug-and-play (wired / dongle)
- **Wired USB gamepad:** Windows detects as HID/XInput/DirectInput automatically. No driver usually needed for Xbox-compatible pads.
- **2.4GHz USB dongle:** also appears as a normal USB HID gamepad; plug dongle, power on pad. Good for cable-free operator use.
- **Bluetooth:** works but has more latency/interference risk; prefer wired or dongle for control use.

Recommended: Xbox-compatible controller (XInput) via USB cable or USB dongle.

## Legit plug-and-play integration modes

### 1) Keyboard shortcut bridge (simplest)
If the OEM software supports keyboard shortcuts/hotkeys (common), run a small bridge app on the Windows PC that reads gamepad input and emits mapped keystrokes.
- Pros: no OEM modification, easy to test
- Cons: only discrete actions, focus/window issues
- Tools: Python + pygame + `pynput`/`keyboard`; AutoHotkey

See `cathlab_controller/windows_bridge.py`.

### 2) USB HID footswitch emulation
Use Arduino Pro Micro/Leonardo/Teensy to present as a USB HID keyboard/gamepad/foot pedal. Map gamepad buttons to HID actions.
- Pros: looks like standard USB device
- Cons: needs microcontroller

### 3) Virtual joystick (vJoy / ViGEm)
Install vJoy/ViGEmBus on Windows and feed virtual joystick axes/buttons from the real gamepad mapper.
- Pros: OEM/test software that accepts joystick input can use it
- Cons: driver install/admin rights

### 4) OEM-approved API/gateway (best)
Use vendor SDK/service API, DICOM/HL7 where relevant (telemetry/worklist), or a hospital integration gateway.
- Pros: supportable/auditable
- Cons: access/vendor contract

### 5) Serial/TCP bridge service
Run local bridge service on the Windows OEM workstation (localhost only) that accepts commands from the gamepad controller and translates to the OEM-supported interface.

## Safety for Windows OEM setups
- Run bridge as a normal user app; no hidden services.
- Bind localhost only; no remote backdoor ports.
- Add visible on-screen "SHADOW/LIVE" indicator.
- Require physical deadman/e-stop for any real output.
- Use signed scripts/binaries and audit logs.
