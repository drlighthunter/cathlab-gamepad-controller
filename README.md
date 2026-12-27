# CathLab Gamepad Controller

A prototype/research Python project that maps a USB/Bluetooth gamepad to **simulated cath lab (interventional radiology / cardiology) controls**, with:

- a **gamepad-to-command mapper** (buttons/axes/hats -> canonical cath-lab actions)
- a **web UI** for button remapping and system selection
- **manufacturer profiles** for common systems used in India
- a **mock simulator** that logs vendor-mapped commands (no real hardware control)

> **SAFETY / REGULATORY NOTICE (IMPORTANT)**
>
> This is a **research prototype only**. It is **NOT** a medical device, **NOT** validated for clinical use, and **MUST NOT** be connected to real fluoroscopy/C-arm/cath lab equipment without:
> - vendor-qualified integration and a documented interface/gateway,
> - hazard analysis and risk controls (e.g. ISO 14971),
> - verification/validation in a non-clinical environment,
> - cybersecurity hardening and access control,
> - applicable regulatory approvals/clearances and hospital biomedical engineering sign-off.
>
> Real cath labs have hardware deadman footswitches, collision sensors, dose controls, and emergency stops. This software must never replace them.

## Why this exists (IR workflow perspective)

Interventional radiologists/cardiologists routinely control multiple systems during a case: C-arm angulation (LAO/RAO/CRA/CAU), table panning/height, fluoroscopy, cine acquisition, DSA, roadmap, collimation, zoom, image store/freeze. These are usually split across foot pedals, tableside joysticks/touch panels, and handswitches. A gamepad can be a useful **training/simulation**, **ergonomics research**, or **prototyping** interface to explore unified control mappings.

This project models those real workflows with safety-minded defaults:
- **Deadman enable** (hold LB) required for motion commands.
- **Mode toggle** (RB) separates C-arm motion from table motion to reduce accidental movements.
- **Emergency stop** (Start) is a dedicated action.
- **Fluoro/DSA** are hold actions (triggers), mirroring foot-pedal behavior.
- **Acquire/store/roadmap/freeze** are discrete actions.

## Supported manufacturer profiles (India-focused)

Profiles are selectable in the UI and map canonical commands to vendor-specific labels/placeholders.

| Profile ID | Manufacturer | Typical systems (examples) | Notes |
|---|---|---|---|
| `philips` | Philips | Azurion 7/5/3, Allura Xper FD20/FD10 | Common in Indian cath labs; Azurion tableside/FlexVision workflows. |
| `siemens` | Siemens Healthineers | ARTIS icono/pheno/zee/Q | ARTIS family common in IR/cath labs; robotic C-arm options model-dependent. |
| `ge` | GE HealthCare | Innova IGS 5/6, Discovery IGS 7, Innova 3100/4100 | Innova/IGS systems widely deployed. |
| `toshiba_canon` | Canon Medical (Toshiba) | Alphenix, Infinix-i Core/Elite | Legacy Toshiba branding still common in India. |
| `shimadzu` | Shimadzu | Trinias series, Bransist | Trinias used in India; capabilities model-dependent. |
| `skanray` | Skanray (India) | Skan-C / C-arm series (model-dependent) | Indian manufacturer; many units are mobile C-arms; motorized interfaces vary. |
| `kiran` | Kiran Medical Systems (India) | Kiran Elite/Infinity/Ultisys range | Indian brand; capabilities and external control interfaces vary by model. |
| `allengers` | Allengers (India) | Cath lab / C-arm series | Indian manufacturer; interface/capabilities model-dependent. |
| `ziehm` | Ziehm Imaging | Vision RFD / Solo / Quantum | Mobile C-arms; often manual geometry. |
| `carestream` | Carestream | DRX/fluoro systems | Model-dependent. |
| `generic_fixed_cathlab` | Generic | Gateway-integrated fixed cath lab | For site gateway mapping. |
| `generic_mobile_carm` | Generic | Mobile C-arm | Fluoro/acquire/store only by default. |

> The vendor command strings in profiles are **representative placeholders**. Real integrations must use the vendor's approved interface/gateway and validated command set.

## Architecture

```
Gamepad (pygame)
   -> normalized snapshot (buttons/axes/hats)
   -> Mapper (bindings + deadman + mode + capability gating)
   -> ControllerEvent (canonical + vendor-mapped command)
   -> Simulator / adapter sink (logs; replace with vendor gateway adapter)
                        \
                         -> Web UI (remap, manufacturer selection, status/events)
```

### Canonical commands
The mapper uses vendor-neutral commands (e.g. `carm_lao`, `table_up`, `fluoro`, `dsa`, `roadmap`, `store_image`, `emergency_stop`). Manufacturer profiles translate these to vendor-specific labels.

### Default mapping (Xbox-style)
| Control | Action |
|---|---|
| LB (hold) | Deadman enable for motion |
| Left stick | C-arm LAO/RAO + CRA/CAU (C-ARM mode, deadman required) |
| Right stick | Table up/down + lateral (TABLE mode, deadman required) |
| RT | Fluoro (hold) |
| LT | DSA (hold) |
| A | Acquire / cine |
| B | Store image |
| X | Roadmap |
| Y | Freeze / Last Image Hold |
| RB | Toggle C-ARM / TABLE mode |
| D-pad | Collimation / zoom (deadman required) |
| Back | Park |
| Start | Emergency stop |
| L3 / R3 | Table north/south (deadman required) |

All mappings can be changed in the web UI.

## Install

```bash
cd cathlab-gamepad-controller
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

`pygame` is used for gamepad input. If you don't have a controller connected, you can still run the UI.

## Run

```bash
python -m cathlab_controller
```

Then open: http://127.0.0.1:8765

Useful options:

```bash
# Choose manufacturer/profile
python -m cathlab_controller --manufacturer siemens

# Start in table mode
python -m cathlab_controller --mode table

# UI only (no gamepad polling)
python -m cathlab_controller --no-gamepad

# Shadow mode (default): logs/visualizes commands but does NOT dispatch to hardware adapter
python -m cathlab_controller --shadow-mode

# Live adapter mode (DANGEROUS outside lab): dispatch to adapter
python -m cathlab_controller --live --adapter tcp --adapter-host 127.0.0.1 --adapter-port 9009

# Require API token for POST config/control endpoints
python -m cathlab_controller --auth-token "my-local-token"

# Custom port/config
python -m cathlab_controller --port 9000 --config ./config/default_mapping.json
```

## Remapping UI

The web UI lets you:
- select manufacturer/system profile (Philips/Siemens/GE/Canon-Toshiba/Shimadzu/Skanray/Kiran)
- switch C-ARM/TABLE mode
- remap any button/axis/hat to any canonical command
- set scale, deadzone, and deadman requirement per binding
- view recent command events and blocked commands

Input ID format:
- `button:0` (face button A on many layouts)
- `axis:0:+` / `axis:0:-` (axis direction)
- `hat:0:up|down|left|right`

Use the event log / raw input to discover your controller's IDs.

## Configuration

Mappings are stored in `config/default_mapping.json`. You can copy it per-site/per-operator.

## Project layout

```
cathlab_controller/   # Python package (mapper, profiles, gamepad, server, simulator)
ui/                   # Remapping web UI
config/               # Default mapping JSON
docs/                 # Research notes + hardware interface notes
hardware/             # Arduino/serial gateway sketch (lab/simulator only)
tests/                # Unit tests
```

## Tests

```bash
python -m pytest -q
```

## Windows OEM plug-and-play (legit, no backdoors)

See `docs/WINDOWS_PLUGIN_PLAY.md` and `cathlab_controller/windows_bridge.py`.
- Gamepads work plug-and-play on Windows via USB cable or 2.4GHz dongle (HID/XInput).
- For OEM Windows software, use legitimate bridges: keyboard-shortcut bridge, USB HID footswitch emulation, vJoy/ViGEm virtual joystick, or vendor-approved gateway/API.
- No hidden backdoors/bypasses; keep localhost-only, visible mode indicator, audit log, and hardware deadman/e-stop.

## Hardware interface / remote procedure concepts (adventurous, research-only)

See `docs/HARDWARE.md` for concrete interface options:
- Vendor SDK/OEM gateway (preferred) over TCP/JSON
- Dry-contact relay / footswitch emulation (fluoro/acquire) with opto-isolation and hardware deadman in series
- Serial microcontroller bridge (Arduino/ESP32, JSON lines)
- TCP/UDP command gateway for isolated-network telesupport experiments
- USB HID footswitch emulation (discrete actions)

Built-in adapters: `mock`, `tcp`, `udp`, `serial` (`--adapter ...`).

Remote procedure architecture (concept only): separate video/telemetry plane, command plane (authenticated/sequenced/rate-limited), and local safety plane (local clinician deadman + e-stop + collision sensors + immediate takeover). No remote motion/radiation without local hardware interlocks.

## Extending to a real vendor gateway (research/integration only)

To integrate with real equipment (only in a qualified environment), implement an adapter that accepts `ControllerEvent` and sends `vendor_command` over the vendor-approved interface. Required guards:
- authentication/authorization + network isolation
- command allowlisting + rate limiting + watchdog/heartbeat
- hardware deadman confirmation (independent of gamepad)
- e-stop latch + safe-state on fault/disconnect
- local override for remote sessions
- full audit logging

## Limitations

- No real vendor protocols implemented (mock simulator only).
- Gamepad axis/button numbering varies by OS/controller; remap in UI.
- Mobile C-arms (some Skanray/Kiran models) may not have motorized table/C-arm axes; profiles mark capabilities accordingly.
- This does not handle DICOM, imaging pipelines, radiation dose management, or PACS.

## License

MIT (see `LICENSE`). Not a medical device license/certification.
