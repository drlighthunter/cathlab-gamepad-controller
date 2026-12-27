# Hardware Interface Options (Research / Integration Planning)

> **WARNING:** These are integration concepts for lab/simulation/vendor-qualified environments only. Direct connection to clinical cath lab equipment can cause patient harm and regulatory violations. Hardware deadman, e-stop, and collision interlocks must remain independent and enforced.

## Recommended architecture

```
Gamepad -> Mapper (software safety) -> SafetyGate (arm/heartbeat/rate limit)
        -> Adapter -> Site Gateway -> Vendor-approved interface -> Cath lab system
                                  \-> Audit log
```

The **site gateway** is the critical boundary. It should be a small, hardened device/service (e.g. industrial PC / Raspberry Pi / PLC) on an isolated network that:
- accepts only authenticated commands from the controller
- enforces allowlist + rate limits + watchdog
- maps canonical/vendor commands to physical outputs
- requires hardware deadman in series for motion/radiation outputs
- provides E-stop passthrough and safe-state on fault
- logs every command with timestamp/operator/session

## Interface options

### 1) Vendor SDK / OEM gateway (preferred)
- **Use when:** vendor provides an integration SDK/service interface (common for high-end systems; access may be restricted).
- **How:** TCP/JSON from this controller to gateway; gateway calls vendor API.
- **Examples/targets:** Philips/Siemens/GE/Canon/Shimadzu fixed cath labs via OEM integration projects.
- **Pros:** cleanest path; may preserve interlocks.
- **Cons:** contracts, access control, model-specific.
- **Telemetry (standard):** DICOM Modality Worklist/MPPS, RDSR (Radiation Dose Structured Report), and vendor dose logs are useful for read-only telemetry/overlay/audit - not for motion/radiation control.

### 2) Dry-contact relay emulation (footswitch/handswitch)
- **What legacy manuals show (Frank's Hospital Workshop / vendor manuals):** footswitches/handswitches are typically wired as momentary switch contacts into a dedicated connector on the C-arm stand/interface panel (e.g., GE OEC series footswitch/handswitch connectors on C-arm interface panel; Philips BV-series footswitch connector on C-arm stand; electrosurgical units show similar pin-based footswitch receptacles). Pedals are commonly 2-stage/2-pedal (fluoro + record/save/snapshot) or 3-function depending on model.
- **Electrical model (generic):** each function is usually a dry contact closure (NO) that the system senses; some systems use multi-pin connectors with common + function pins, sometimes with presence/detect lines. **Pinouts are model-specific and must be verified from the exact service manual/schematic before any bench work.**
- **How:** microcontroller -> opto-isolated relay board -> footswitch-equivalent contacts. Put a physical deadman and hardware e-stop in series. Use fail-open relays so loss of power = no activation.
- **Commands suited:** `fluoro`, `acquire`, `dsa` (hold), `single_shot`, store/print triggers where exposed.
- **Not suited:** precise C-arm/table geometry without vendor motion interface.
- **Lab wiring pattern (concept):**
  - `Gamepad -> Python mapper -> serial JSON -> Arduino -> opto-relay -> contact closure`
  - `Physical NC e-stop` breaks relay coil supply.
  - `Physical deadman` in series with X-ray enable relay output.
- **Safety:** verify connector pinout, voltage/current, isolation, and that you are using an approved accessory/test port. Never parallel into unknown circuits on clinical equipment.

### 3) Serial microcontroller bridge (Arduino/ESP32)
- **Protocol:** JSON lines over USB serial at 115200 (`{"cmd":"PHILIPS_XRAY_FLUORO","v":1.0,"mode":"carm"}`).
- **Use when:** lab mockup, training rig, or approved test bench.
- **Watchdog:** microcontroller drops all outputs if heartbeat missing > 500 ms.

### 4) TCP/UDP network gateway
- **Protocol:** JSON line per command (see `adapters.TCPAdapter`).
- **Use when:** remote/telesupport experiments on isolated network.
- **Needs:** mTLS/VPN, token auth, sequence numbers, replay protection, jitter buffer, local takeover.

### 5) USB HID emulation
- **Use when:** target software accepts keyboard/footswitch HID events.
- **Scope:** discrete UI actions only.

### 6) Remote procedure (telerobotic) concept
For future remote procedures, split into three planes:
- **Video/telemetry plane:** low-latency fluoro/video stream, C-arm angles, table position, dose, vitals (read-only).
- **Command plane:** authenticated, sequenced, rate-limited commands; local gateway enforces safety.
- **Safety plane (local, authoritative):** local clinician deadman + e-stop + collision sensors + ability to instantly take over.

Minimum remote guards:
- RTT/latency budget displayed; auto-freeze motion above threshold.
- Heartbeat loss => disarm outputs.
- No remote contrast injection without local confirmation.
- Dual-control arbitration (local overrides remote).
- Full audit log and session recording.

## Suggested lab prototype BOM (non-clinical)
- Raspberry Pi / mini PC (gateway)
- Arduino/ESP32 (I/O)
- Opto-isolated relay board
- USB gamepad
- Hardware e-stop button (NC)
- Hardware footswitch/deadman (NC)
- Isolated test rig / lamps instead of medical equipment

## Adapter config (this project)

```bash
# TCP gateway
python -m cathlab_controller --adapter tcp --adapter-host 192.168.1.50 --adapter-port 9009

# UDP gateway
python -m cathlab_controller --adapter udp --adapter-host 192.168.1.50 --adapter-port 9010

# Serial Arduino bridge
python -m cathlab_controller --adapter serial --adapter-serial /dev/tty.usbmodem1101 --adapter-baud 115200
```

(Requires wiring the CLI args in `__main__.py` to `adapters.make_adapter()`; mock is default.)

## Arduino/Teensy examples (lab only)

- `hardware/arduino_gateway.ino` - serial JSON gateway with watchdog, e-stop input, deadman input, and relay outputs for fluoro/acquire/DSA/motion-enable. Test with lamps/buzzer only.
- For USB HID gamepad/footswitch emulation (PC-side), community references:
  - Arduino Joystick Library (MHeironimus) - turns Leonardo/Micro/Pro Micro into USB HID joystick/gamepad.
  - Arduino MIDI/USB footswitch projects (e.g. Hecsall/arduino-midi-footswitch, joshuadavila/footswitch) - show momentary pedal switch wiring/debounce patterns.
  - These are useful for driving *simulation software* or HID-accepted interfaces, not for direct clinical C-arm motion control.

## Legacy/community sources consulted (for hardware patterns)

- Frank's Hospital Workshop X-ray service/user manuals (legacy community archive): GE OEC Brivo 850 / OEC 8800 / OEC 2800 block diagrams show footswitch/handswitch connectors on C-arm interface panel and footswitch X-ray switch wiring concepts; Philips BV300/BV29 manuals show footswitch connector on C-arm stand; Siemens Arcadis/Lithostar docs show C-arm cable/connector architecture.
- Open-source control patterns: Arduino HID joystick/footswitch repos (USB HID device emulation, momentary switch debounce, pedal mapping).
- Academic/robotics context: C-arm control/teleoperation and VR cath-lab simulator literature (see `docs/RESEARCH.md`) confirms command-plane vs safety-plane separation.

## Practical pinout/connector checklist (before any bench integration)

1. Get the exact model/service manual and revision.
2. Identify footswitch connector type (Amphenol/MS-type, D-sub, circular, proprietary).
3. Confirm pin function with continuity on an unplugged connector (common, fluoro NO, acquire NO, detect).
4. Confirm contact rating and whether system uses dry contact or voltage-sense.
5. Use opto-isolation and fail-open relays.
6. Keep hardware deadman/e-stop independent from software.
7. Log every command and validate with a test lamp before any equipment-adjacent test.
