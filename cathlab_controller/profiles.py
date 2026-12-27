from __future__ import annotations
from typing import Dict, List
from .models import ManufacturerProfile, Command

# Canonical commands all vendors are expected to support (or map to nearest equivalent).
# Vendor-specific strings are representative labels/placeholders for integration;
# real deployments must use the vendor's approved interface (e.g. Philips iXR,
# Siemens ARTIS workstation protocol, GE Innova IGS API, etc.) behind a qualified gateway.

COMMON = {
    Command.CARM_LAO: "CARM_LAO",
    Command.CARM_RAO: "CARM_RAO",
    Command.CARM_CRA: "CARM_CRA",
    Command.CARM_CAU: "CARM_CAU",
    Command.CARM_LARM_IN: "CARM_LARM_IN",
    Command.CARM_LARM_OUT: "CARM_LARM_OUT",
    Command.CARM_SID_UP: "SID_UP",
    Command.CARM_SID_DOWN: "SID_DOWN",
    Command.TABLE_UP: "TABLE_UP",
    Command.TABLE_DOWN: "TABLE_DOWN",
    Command.TABLE_NORTH: "TABLE_LONG_HEAD",
    Command.TABLE_SOUTH: "TABLE_LONG_FEET",
    Command.TABLE_EAST: "TABLE_LAT_RIGHT",
    Command.TABLE_WEST: "TABLE_LAT_LEFT",
    Command.TABLE_TILT_CRA: "TABLE_TILT_CRA",
    Command.TABLE_TILT_CAU: "TABLE_TILT_CAU",
    Command.FLUORO: "FLUORO",
    Command.ACQUIRE: "CINE_ACQUIRE",
    Command.DSA: "DSA_RUN",
    Command.ROADMAP: "ROADMAP",
    Command.STORE_IMAGE: "STORE_IMAGE",
    Command.FREEZE: "LAST_IMAGE_HOLD",
    Command.SINGLE_SHOT: "SINGLE_SHOT",
    Command.COLLIMATE_OPEN: "COLLIMATOR_OPEN",
    Command.COLLIMATE_CLOSE: "COLLIMATOR_CLOSE",
    Command.IRIS_OPEN: "IRIS_OPEN",
    Command.IRIS_CLOSE: "IRIS_CLOSE",
    Command.ZOOM_IN: "ZOOM_IN",
    Command.ZOOM_OUT: "ZOOM_OUT",
    Command.FIELD_OF_VIEW_NEXT: "FOV_NEXT",
    Command.ENABLE_MOTION: "DEADMAN_ENABLE",
    Command.MODE_TOGGLE: "MODE_TOGGLE",
    Command.PARK: "PARK_POSITION",
    Command.RECALL_POSITION: "RECALL_POSITION",
    Command.STORE_POSITION: "STORE_POSITION",
    Command.EMERGENCY_STOP: "EMERGENCY_STOP",
    Command.RESET_ERRORS: "RESET_ERRORS",
    Command.CONTRAST_INJECT: "CONTRAST_INJECT",
}

def _p(id, name, country, models, notes, overrides=None, capabilities=None, protocol="mock"):
    cmd = dict(COMMON)
    if overrides:
        cmd.update(overrides)
    caps = {
        "motorized_carm": True,
        "motorized_table": True,
        "dsa": True,
        "roadmap": True,
        "auto_positioner": True,
        "collimator_motorized": True,
        "contrast_injector_link": False,
    }
    if capabilities:
        caps.update(capabilities)
    return ManufacturerProfile(
        id=id, name=name, country=country, models=models, notes=notes,
        command_map=cmd, protocol=protocol, endpoint="", capabilities=caps,
    )


PROFILES: Dict[str, ManufacturerProfile] = {p.id: p for p in [
    _p(
        id="philips",
        name="Philips",
        country="Netherlands (widely deployed in India)",
        models=["Azurion 7", "Azurion 5", "Azurion 3", "Allura Xper FD20/FD10"],
        notes=(
            "Philips Azurion uses FlexVision/Control Module with tableside touch controls and footswitch. "
            "Integration typically via Philips iXR/IMR interface or vendor gateway; motion commands require "
            "deadman and collision interlocks. Verify with Philips service/clinical engineering."
        ),
        overrides={
            Command.FLUORO: "PHILIPS_XRAY_FLUORO",
            Command.ACQUIRE: "PHILIPS_XRAY_CINE",
            Command.DSA: "PHILIPS_XRAY_DSA",
            Command.ROADMAP: "PHILIPS_ROADMAP",
            Command.PARK: "PHILIPS_PARK",
            Command.RECALL_POSITION: "PHILIPS_AUTOPOS_RECALL",
            Command.STORE_POSITION: "PHILIPS_AUTOPOS_STORE",
            Command.CARM_LAO: "PHILIPS_GEO_LAO_RAO",
            Command.CARM_RAO: "PHILIPS_GEO_LAO_RAO",
            Command.CARM_CRA: "PHILIPS_GEO_CRA_CAU",
            Command.CARM_CAU: "PHILIPS_GEO_CRA_CAU",
        },
        capabilities={"contrast_injector_link": True},
    ),
    _p(
        id="siemens",
        name="Siemens Healthineers",
        country="Germany (widely deployed in India)",
        models=["ARTIS icono", "ARTIS pheno", "ARTIS zee", "ARTIS Q"],
        notes=(
            "Siemens ARTIS systems use tableside/footswitch controls; Artis zee/icone have robotic C-arm options. "
            "Integration via Siemens OEM interface or ARTIS workstation gateway; CARE/CLEAR dose features apply. "
            "Motion requires deadman; validate command set with Siemens service."
        ),
        overrides={
            Command.FLUORO: "SIEMENS_FLUORO",
            Command.ACQUIRE: "SIEMENS_ACQUISITION",
            Command.DSA: "SIEMENS_DSA",
            Command.ROADMAP: "SIEMENS_SYNGO_ROADMAP",
            Command.PARK: "SIEMENS_PARK",
            Command.RECALL_POSITION: "SIEMENS_POS_RECALL",
            Command.STORE_POSITION: "SIEMENS_POS_STORE",
            Command.FREEZE: "SIEMENS_LIH",
        },
        capabilities={"contrast_injector_link": True},
    ),
    _p(
        id="ge",
        name="GE HealthCare",
        country="USA (widely deployed in India)",
        models=["Innova IGS 5/6", "Innova 3100/4100", "Discovery IGS 7", "Optima IGS 330"],
        notes=(
            "GE Innova/Discovery IGS uses tableside controls, joystick, and footswitch. "
            "Integration via GE IGS/Innova gateway or vendor SDK; AutoRight/positioner features system-dependent. "
            "All motion requires deadman and collision sensing."
        ),
        overrides={
            Command.FLUORO: "GE_FLUORO",
            Command.ACQUIRE: "GE_CINE_RECORD",
            Command.DSA: "GE_DSA",
            Command.ROADMAP: "GE_INNOVA_TRACK",
            Command.PARK: "GE_PARK",
            Command.RECALL_POSITION: "GE_AUTORIGHT_RECALL",
            Command.STORE_POSITION: "GE_AUTORIGHT_STORE",
            Command.FREEZE: "GE_LIH_FREEZE",
        },
        capabilities={"contrast_injector_link": True},
    ),
    _p(
        id="toshiba_canon",
        name="Canon Medical (Toshiba)",
        country="Japan (deployed in India; legacy Toshiba branding common)",
        models=["Alphenix Core+/Biplane", "Infinix-i Core/Elite/Cascade"],
        notes=(
            "Toshiba/Canon Infinix-i and Alphenix systems common in India; tableside DoseRite controls and "
            "footswitch. Integration via Canon/Toshiba vendor interface. Some legacy Infinix systems have "
            "limited third-party automation interfaces."
        ),
        overrides={
            Command.FLUORO: "CANON_FLUORO",
            Command.ACQUIRE: "CANON_DA",
            Command.DSA: "CANON_DSA",
            Command.ROADMAP: "CANON_ROADMAP",
            Command.PARK: "CANON_PARK",
            Command.RECALL_POSITION: "CANON_POSITION_RECALL",
            Command.STORE_POSITION: "CANON_POSITION_STORE",
        },
    ),
    _p(
        id="shimadzu",
        name="Shimadzu",
        country="Japan (deployed in India)",
        models=["Trinias unity edition", "Trinias C12/F12/B12", "Bransist Safire"],
        notes=(
            "Shimadzu Trinias series used in Indian cath labs; SCORE navigation and tableside controls. "
            "Integration requires Shimadzu-approved gateway. Confirm motorized axes per model (some C-arms are semi-manual)."
        ),
        overrides={
            Command.FLUORO: "SHIMADZU_FLUORO",
            Command.ACQUIRE: "SHIMADZU_RADIOGRAPHY",
            Command.DSA: "SHIMADZU_DSA",
            Command.ROADMAP: "SHIMADZU_SCORE_ROADMAP",
            Command.PARK: "SHIMADZU_PARK",
            Command.RECALL_POSITION: "SHIMADZU_POS_RECALL",
            Command.STORE_POSITION: "SHIMADZU_POS_STORE",
        },
    ),
    _p(
        id="skanray",
        name="Skanray",
        country="India",
        models=["Skan-C", "Skanray Comet/Fluoroscopy C-arm series (model-dependent)"],
        notes=(
            "Skanray is an Indian medical equipment manufacturer. Many Skanray C-arms are mobile surgical C-arms; "
            "fixed cath-lab configurations may vary. Motorized table/C-arm axes and digital interfaces are model-dependent. "
            "Integration typically via OEM service interface; confirm available control inputs with Skanray."
        ),
        overrides={
            Command.FLUORO: "SKANRAY_FLUORO",
            Command.ACQUIRE: "SKANRAY_SNAPSHOT",
            Command.DSA: "SKANRAY_DSA_IF_AVAILABLE",
            Command.STORE_IMAGE: "SKANRAY_STORE",
        },
        capabilities={
            "motorized_carm": False,
            "motorized_table": False,
            "dsa": False,
            "roadmap": False,
            "auto_positioner": False,
            "collimator_motorized": False,
        },
    ),
    _p(
        id="kiran",
        name="Kiran Medical Systems (Trivitron/Kiran)",
        country="India",
        models=["Kiran Elite", "Kiran Infinity", "Kiran Ultisys (C-arm/fluoro range)"],
        notes=(
            "Kiran (Indian brand, associated with Trivitron group historically) makes C-arm/fluoro systems used in India. "
            "Capabilities vary widely by model (mobile C-arm vs fixed). Motorized cath-lab motions, DSA/roadmap, "
            "and external control interfaces are model-dependent and must be confirmed with Kiran/Trivitron service."
        ),
        overrides={
            Command.FLUORO: "KIRAN_FLUORO",
            Command.ACQUIRE: "KIRAN_IMAGE_CAPTURE",
            Command.DSA: "KIRAN_DSA_IF_AVAILABLE",
            Command.STORE_IMAGE: "KIRAN_STORE",
        },
        capabilities={
            "motorized_carm": False,
            "motorized_table": False,
            "dsa": False,
            "roadmap": False,
            "auto_positioner": False,
            "collimator_motorized": False,
        },
    ),
    _p(
        id="allengers",
        name="Allengers Medical Systems",
        country="India",
        models=["Allengers Cath Lab (fixed)", "Allengers C-arm HF/LF series (model-dependent)"],
        notes=(
            "Allengers is an Indian manufacturer with fixed cath lab and C-arm products. "
            "Interfaces vary by model/generation; some systems use OEM service panels or relay inputs for exposure. "
            "Motorized geometry/table control and external API availability must be confirmed with Allengers service."
        ),
        overrides={
            Command.FLUORO: "ALLENGERS_FLUORO",
            Command.ACQUIRE: "ALLENGERS_EXPOSURE",
            Command.STORE_IMAGE: "ALLENGERS_STORE",
            Command.DSA: "ALLENGERS_DSA_IF_AVAILABLE",
        },
        capabilities={"dsa": False, "roadmap": False, "auto_positioner": False, "contrast_injector_link": False},
    ),
    _p(
        id="ziehm",
        name="Ziehm Imaging",
        country="Germany (mobile C-arms used globally/India)",
        models=["Ziehm Vision RFD", "Ziehm Solo", "Ziehm Quantum"],
        notes=(
            "Ziehm makes mobile C-arms commonly used in OR/IR hybrid settings. Typically not a fixed cath-lab gantry; "
            "controls are on C-arm panel/footswitch. Integration may be limited to video capture or OEM service interfaces."
        ),
        overrides={
            Command.FLUORO: "ZIEHM_FLUORO",
            Command.ACQUIRE: "ZIEHM_SNAPSHOT",
            Command.STORE_IMAGE: "ZIEHM_STORE",
        },
        capabilities={"motorized_carm": False, "motorized_table": False, "dsa": False, "roadmap": False, "auto_positioner": False, "collimator_motorized": False},
    ),
    _p(
        id="carestream",
        name="Carestream",
        country="USA (systems used in some regions)",
        models=["Carestream DRX/fluoro systems (model-dependent)"],
        notes=(
            "Carestream fluoroscopy/DR systems vary; fixed interventional cath-lab control interfaces are model-dependent. "
            "Use only with verified OEM integration."
        ),
        overrides={Command.FLUORO: "CARESTREAM_FLUORO", Command.ACQUIRE: "CARESTREAM_EXPOSURE"},
        capabilities={"motorized_carm": False, "motorized_table": False, "dsa": False, "roadmap": False, "auto_positioner": False},
    ),
    _p(
        id="medtronic_oarm",
        name="Medtronic (O-arm / surgical imaging)",
        country="USA (surgical imaging, not a cath lab)",
        models=["O-arm O2"],
        notes=(
            "Not a cath lab. Included only for cross-mapping experiments in hybrid OR imaging workflows. "
            "Do not use as a cath-lab profile; geometry and radiation workflows differ substantially."
        ),
        overrides={Command.FLUORO: "OARM_FLUORO", Command.ACQUIRE: "OARM_SCAN"},
        capabilities={"motorized_carm": False, "motorized_table": False, "dsa": False, "roadmap": False, "auto_positioner": False, "collimator_motorized": False},
    ),
    _p(
        id="generic_fixed_cathlab",
        name="Generic Fixed Cath Lab (Gateway)",
        country="Generic",
        models=["Generic fixed cath lab via integration gateway"],
        notes=(
            "Generic profile for a site-built integration gateway (PLC/relay/serial/TCP) that exposes canonical commands. "
            "Requires site-specific mapping and hard safety interlocks."
        ),
    ),
    _p(
        id="generic_mobile_carm",
        name="Generic Mobile C-arm",
        country="Generic",
        models=["Generic mobile C-arm via relay/USB interface"],
        notes=(
            "Generic mobile C-arm profile. Most mobile C-arms only expose fluoro/exposure via footswitch/hand-switch contacts; "
            "C-arm/table motion is often manual."
        ),
        overrides={Command.FLUORO: "GENERIC_FLUORO", Command.ACQUIRE: "GENERIC_SNAPSHOT", Command.STORE_IMAGE: "GENERIC_STORE"},
        capabilities={"motorized_carm": False, "motorized_table": False, "dsa": False, "roadmap": False, "auto_positioner": False, "collimator_motorized": False},
    ),
    _p(
        id="bpl_medical",
        name="BPL Medical Technologies",
        country="India",
        models=["BPL C-arm / Fluoroscopy systems (model-dependent)"],
        notes="Indian manufacturer; many systems are mobile C-arms. External control interfaces and motorized axes are model-dependent; confirm with BPL service.",
        overrides={Command.FLUORO:"BPL_FLUORO", Command.ACQUIRE:"BPL_SNAPSHOT", Command.STORE_IMAGE:"BPL_STORE"},
        capabilities={"motorized_carm": False, "motorized_table": False, "dsa": False, "roadmap": False, "auto_positioner": False, "collimator_motorized": False},
    ),
    _p(
        id="genoray",
        name="Genoray",
        country="South Korea (distributed in India)",
        models=["Zen series C-arms (model-dependent)"],
        notes="Mobile C-arm/fluoro systems; exposure via footswitch/handswitch. Motion generally manual; integration limited to OEM/service interfaces.",
        overrides={Command.FLUORO:"GENORAY_FLUORO", Command.ACQUIRE:"GENORAY_SNAPSHOT", Command.STORE_IMAGE:"GENORAY_STORE"},
        capabilities={"motorized_carm": False, "motorized_table": False, "dsa": False, "roadmap": False, "auto_positioner": False, "collimator_motorized": False},
    ),
    _p(
        id="philips_zenition",
        name="Philips (Mobile C-arm)",
        country="Netherlands",
        models=["Zenition 70/50/30"],
        notes="Mobile C-arm profile (separate from Azurion fixed cath lab). Motion usually manual; exposure via footswitch/handswitch.",
        overrides={Command.FLUORO:"ZENITION_FLUORO", Command.ACQUIRE:"ZENITION_EXPOSURE", Command.STORE_IMAGE:"ZENITION_STORE"},
        capabilities={"motorized_carm": False, "motorized_table": False, "dsa": False, "roadmap": False, "auto_positioner": False},
    ),
    _p(
        id="siemens_cios",
        name="Siemens Healthineers (Mobile C-arm)",
        country="Germany",
        models=["Cios Spin", "Cios Alpha", "Cios Select"],
        notes="Mobile C-arm profile. Exposure via footswitch; some models have motorized movements but external control requires OEM interface.",
        overrides={Command.FLUORO:"CIOS_FLUORO", Command.ACQUIRE:"CIOS_SNAPSHOT", Command.STORE_IMAGE:"CIOS_STORE"},
        capabilities={"motorized_carm": False, "motorized_table": False, "dsa": False, "roadmap": False, "auto_positioner": False},
    ),
]}


def get_profile(profile_id: str) -> ManufacturerProfile:
    if profile_id not in PROFILES:
        raise KeyError(f"Unknown manufacturer profile '{profile_id}'. Available: {list(PROFILES)}")
    return PROFILES[profile_id]


def list_profiles() -> List[ManufacturerProfile]:
    return list(PROFILES.values())
