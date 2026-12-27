# Research Notes: Gamepad Control for Cath Lab / C-Arm Systems

## Scope

Goal: prototype a gamepad-driven control interface for interventional cath lab workflows, with remappable inputs and manufacturer-selectable profiles (India-relevant: Philips, Siemens, GE, Skanray, Toshiba/Canon, Kiran, Shimadzu).

This is **not** a clinical integration. It is a simulation/prototyping artifact.

## 1. How cath labs are actually controlled (IR perspective)

In interventional radiology/cardiology, operators control imaging and geometry through a combination of:

- **Footswitch (deadman)**: fluoro, acquisition/cine, DSA; sometimes roadmap. Deadman design prevents unintended radiation.
- **Tableside controls / touch panel**: mode selection (fluoro/cine/DSA/roadmap), frame rate, collimation, FOV/zoom, image store, replay.
- **Joystick / motorized controls**: C-arm angulation (LAO/RAO, cranial/caudal), table height/longitudinal/lateral movement, sometimes L-arm/SID.
- **Hands switch**: exposure on some systems.

Key workflow actions (canonicalized in this project):
- C-arm geometry: LAO/RAO, CRA/CAU, L-arm rotation, SID up/down, park/recall positions.
- Table: up/down, longitudinal (head/feet), lateral (left/right), tilt/cradle.
- Imaging: fluoro, cine/acquire, DSA, roadmap, single shot, store, freeze/LIH.
- Collimation/image: collimator open/close, iris, zoom/FOV.

Safety constraints observed in practice:
- Motion requires deliberate intent (deadman/interlock).
- Radiation requires deliberate intent (footswitch).
- Emergency stop must be immediate and hardware-backed.
- Collision avoidance and system interlocks are vendor/hardware responsibilities.

## 2. Relevant prior art / evidence

- **Robotic endovascular control interfaces**: Comparative studies show device-mimicking controllers can outperform joystick-only control for endovascular navigation tasks (e.g., Jackson et al., *Int J Comput Assist Radiol Surg*, 2023, PMC10589154). This supports careful mapping design and suggests "joystick/gamepad" mappings need usability validation.
- **Touchless/alternative input in IR**: Prior work explored gesture/touchless interfaces for intraoperative image control (e.g., Iannessi et al., RSNA RadioGraphics 2013) and joystick-vs-gesture comparisons for interventional neuroradiology tasks (e.g., Fydrychowicz et al., IJCARS 2017). These indicate alternative input modalities are feasible for image/control tasks but require workflow-specific validation.
- **Simulation/VR cath lab training**: VR/robotic cath lab simulators exist (e.g., Mentice, Simbionix) and use physical/virtual controls for C-arm/table/fluoro workflows, reinforcing the value of a safe simulation layer.
- **Vendor control paradigms**:
  - Philips Azurion: tableside module/touchscreen, FlexVision, integrated controls; footswitch for fluoro/exposure.
  - Siemens ARTIS (zee/icono/pheno): tableside controls, footswitch, CARE dose features; robotic movement options on some models.
  - GE Innova/Discovery IGS: tableside joystick/controls, AutoRight/positioner, footswitch.
  - Canon/Toshiba Infinix-i/Alphenix: tableside DoseRite controls, footswitch; legacy Toshiba branding common.
  - Shimadzu Trinias: SCORE navigation, tableside controls.
  - Skanray/Kiran: Indian manufacturers with C-arm/fluoroscopy systems; model capabilities vary (many mobile C-arms lack motorized cath-lab table/C-arm axes or external control interfaces).

Sources consulted (web):
- https://pmc.ncbi.nlm.nih.gov/articles/PMC10589154/ (comparative control methodology for robotic interventional neuroradiology)
- https://pubs.rsna.org/doi/10.1148/rg.332125101 (touchless interventional radiology interface concept)
- https://link.springer.com/10.1007/s11548-017-1523-7 (gesture vs conventional interaction in INR)
- https://dicardiology.com/article/advances-cath-lab-imaging-systems (cath lab imaging system controls/dose features overview)
- https://www.usa.philips.com/healthcare/brand/azurion-image-guided-therapy-system (Azurion overview)
- https://xrayn.com/systems/siemens/artis-zee/ (Artis zee system overview)
- Manufacturer sites/brochures for GE/Canon/Shimadzu/Skanray/Kiran (general product capability context)

## 3. Design decisions

### Canonical command layer
Vendor-neutral commands decouple gamepad mapping from manufacturer-specific naming. Profiles map canonical -> vendor label.

### Safety-first mapping
- `ENABLE_MOTION` (deadman) required for any motion/collimation command.
- `EMERGENCY_STOP` is always available as a discrete button.
- Mode toggle separates C-arm and table motion domains.
- Fluoro/DSA are hold-to-activate.

### Manufacturer profiles
Profiles include capability flags (`motorized_carm`, `motorized_table`, `dsa`, `roadmap`, etc.) so unsupported actions are blocked in simulation and clearly reported. This is important for Indian-market mobile C-arms (Skanray/Kiran and some others) where motorized axes/interfaces differ.

### Simulator-first
The default sink only logs commands. A real adapter would sit behind a vendor-qualified gateway and must implement allowlisting, rate limiting, watchdogs, authentication, audit logs, and hardware interlocks.

## 4. Risks / limitations

- **Patient/staff safety risk**: unintended motion or radiation exposure. Mitigation: deadman, e-stop, mode separation, capability gating, hardware interlocks, no direct clinical connection.
- **Vendor interface variability**: no standard public control API across vendors/models. Mitigation: profile abstraction + site-specific adapter.
- **Latency/jitter**: gamepad polling and network dispatch can be unsafe for real control. Mitigation: local-only, watchdog, bounded rates, hardware failsafes.
- **Usability**: gamepad mental model differs from cath lab controls. Mitigation: remapping UI, training, simulation validation.
- **Regulatory**: clinical use would require medical device lifecycle controls.

## 5. Recommended next steps (if moving beyond prototype)

1. Run usability tests with IRs/cath lab techs in a simulator (no live equipment).
2. Validate mapping against each site's actual system model and controls.
3. Add formal logging, config versioning, and per-user profiles.
4. Implement a hardware "deadman" input (USB footswitch) separate from gamepad.
5. For any real integration: vendor gateway, ISO 14971 risk file, IEC 62304 software lifecycle, cybersecurity review, and hospital biomedical engineering approval.
