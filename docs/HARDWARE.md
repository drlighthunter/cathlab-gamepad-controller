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

### 2) Dry-contact relay emulation (footswitch/handswitch)
- **Use when:** system exposes or accepts contact-closure inputs for fluoro/acquire (or can be interfaced via approved accessory port).
- **How:** microcontroller -> opto-isolated relay board -> footswitch-equivalent contacts.
- **Commands suited:** `fluoro`, `acquire`, `dsa` (hold), `single_shot`.
- **Not suited:** precise C-arm/table geometry without vendor motion interface.
- **Safety:** deadman must be physical and in series; use NC fail-safe wiring; verify voltage/current ratings.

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
