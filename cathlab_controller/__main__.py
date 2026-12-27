from __future__ import annotations
import argparse
import time
import signal
import sys

from .config import load_config, save_config, bindings_from_config, DEFAULT_CONFIG_PATH
from .mapper import Mapper
from .simulator import Simulator
from .server import ApiState, serve
from .gamepad import GamepadReader
from .adapters import make_adapter


def main():
    parser = argparse.ArgumentParser(description="CathLab Gamepad Controller (prototype/simulator)")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG_PATH), help="Path to mapping config JSON")
    parser.add_argument("--host", default="127.0.0.1", help="UI server host")
    parser.add_argument("--port", type=int, default=8765, help="UI server port")
    parser.add_argument("--manufacturer", default=None, help="Manufacturer profile id (philips, siemens, ge, toshiba_canon, shimadzu, skanray, kiran)")
    parser.add_argument("--mode", default=None, choices=["carm", "table"], help="Initial mode")
    parser.add_argument("--no-gamepad", action="store_true", help="Run UI/simulator only (no gamepad polling)")
    parser.add_argument("--poll-hz", type=float, default=None, help="Polling rate")
    parser.add_argument("--adapter", default="mock", choices=["mock","tcp","udp","serial"], help="Hardware adapter")
    parser.add_argument("--adapter-host", default="127.0.0.1", help="TCP/UDP adapter host")
    parser.add_argument("--adapter-port", type=int, default=9009, help="TCP/UDP adapter port")
    parser.add_argument("--adapter-serial", default="/dev/tty.usbmodem0001", help="Serial port for serial adapter")
    parser.add_argument("--adapter-baud", type=int, default=115200, help="Serial baud")
    parser.add_argument("--shadow-mode", action="store_true", help="Force shadow mode (no hardware dispatch)")
    parser.add_argument("--live", action="store_true", help="Disable shadow mode (DANGEROUS: sends to adapter)")
    parser.add_argument("--auth-token", default=None, help="Require API auth token for POST endpoints")
    parser.add_argument("--allow-non-loopback", action="store_true", help="Allow binding UI server to non-loopback address (unsafe)")
    args = parser.parse_args()

    cfg_path = DEFAULT_CONFIG_PATH.__class__(args.config)
    cfg = load_config(cfg_path)
    if args.manufacturer:
        cfg["manufacturer"] = args.manufacturer
    if args.mode:
        cfg["mode"] = args.mode
    if args.poll_hz:
        cfg["poll_hz"] = args.poll_hz
    if args.shadow_mode:
        cfg["shadow_mode"] = True
    if args.live:
        cfg["shadow_mode"] = False
    if args.auth_token:
        cfg["require_auth_token"] = True
        cfg["auth_token"] = args.auth_token
    if args.allow_non_loopback:
        cfg["allow_non_loopback"] = True
    # Hardening: refuse non-loopback unless explicitly allowed
    if args.host not in ("127.0.0.1", "localhost", "::1") and not cfg.get("allow_non_loopback"):
        raise SystemExit("Refusing to bind non-loopback host without --allow-non-loopback (unsafe).")
    save_config(cfg, cfg_path)

    bindings = bindings_from_config(cfg)
    mapper = Mapper(bindings, manufacturer_id=cfg.get("manufacturer", "philips"), mode=cfg.get("mode", "carm"))
    mapper.xray_requires_deadman = bool(cfg.get("xray_requires_deadman", False))
    adapter_kwargs = {}
    if args.adapter in ("tcp","udp"):
        adapter_kwargs = {"host": args.adapter_host, "port": args.adapter_port}
    elif args.adapter == "serial":
        adapter_kwargs = {"port": args.adapter_serial, "baud": args.adapter_baud}
    adapter = make_adapter(args.adapter, **adapter_kwargs)
    try:
        adapter.connect()
        print(f"Adapter: {args.adapter} connected")
    except Exception as e:
        print(f"Adapter: {args.adapter} not connected ({e}) - running mock/log mode")
        adapter = make_adapter("mock")
    sim = Simulator(adapter=adapter)

    state = ApiState(config_path=cfg_path)
    state.cfg = cfg
    state.mapper = mapper
    state.simulator = sim

    server = serve(state, host=args.host, port=args.port)
    print("=" * 72)
    print("CathLab Gamepad Controller (PROTOTYPE / SIMULATION ONLY)")
    print("NOT FOR CLINICAL USE. Do not connect to real medical equipment without")
    print("vendor-qualified integration, risk assessment, and regulatory clearance.")
    print("=" * 72)
    print(f"UI: http://{args.host}:{args.port}")
    print(f"Manufacturer: {mapper.manufacturer_id}   Mode: {mapper.mode}")
    print(f"Config: {cfg_path}")
    print("Press Ctrl+C to exit.")

    reader = GamepadReader()
    if not args.no_gamepad:
        ok, msg = reader.connect()
        state.runtime_status["gamepad_connected"] = ok
        state.runtime_status["gamepad_name"] = reader.name
        print(msg)
        if not ok and not reader.available():
            print("Continuing in UI-only mode. You can still edit mappings/manufacturer.")
            args.no_gamepad = True
        elif not ok:
            print("Continuing in UI-only mode; will retry gamepad connection periodically.")
    else:
        print("Running in UI-only mode (--no-gamepad).")

    running = True

    def handle_sigint(sig, frame):
        nonlocal running
        running = False
    signal.signal(signal.SIGINT, handle_sigint)
    signal.signal(signal.SIGTERM, handle_sigint)

    last_retry = 0.0
    poll_hz = float(cfg.get("poll_hz", 30))
    period = 1.0 / max(1.0, poll_hz)
    last_good_snapshot = time.time()
    last_disconnect_stop = 0.0

    def emit_stop_all(reason: str):
        # Emit safe stop commands for all motion/xray channels.
        from .models import ControllerEvent
        ts = time.time()
        for cmd_name in ["fluoro","dsa","acquire","carm_lao","carm_rao","carm_cra","carm_cau","table_up","table_down","table_north","table_south","table_east","table_west"]:
            ev = ControllerEvent(command=cmd_name, value=0.0, raw_input="watchdog", mode=mapper.mode,
                                 manufacturer=mapper.manufacturer_id, vendor_command=mapper._vendor_command(cmd_name),
                                 timestamp=ts, blocked_reason=None)
            sim.dispatch(ev, shadow_mode=False, audit=state.audit, reason=reason)
        state.audit.log({"type":"stop_all","reason":reason})

    try:
        while running:
            # reload cfg-driven settings that may have changed via UI
            mapper.manufacturer_id = state.cfg.get("manufacturer", mapper.manufacturer_id)
            mapper.mode = state.cfg.get("mode", mapper.mode)
            mapper.xray_requires_deadman = bool(state.cfg.get("xray_requires_deadman", False))
            poll_hz = float(state.cfg.get("poll_hz", poll_hz))
            period = 1.0 / max(1.0, poll_hz)
            shadow_mode = bool(state.cfg.get("shadow_mode", True))
            state.runtime_status["shadow_mode"] = shadow_mode
            watchdog_timeout = float(state.cfg.get("watchdog_timeout_s", 1.0))

            if not args.no_gamepad:
                if not reader.joystick and (time.time() - last_retry) > 2.0:
                    ok, msg = reader.connect()
                    state.runtime_status["gamepad_connected"] = ok
                    state.runtime_status["gamepad_name"] = reader.name
                    if ok:
                        print(msg)
                    last_retry = time.time()

                if reader.joystick:
                    snap = reader.read_snapshot()
                    if snap:
                        last_good_snapshot = time.time()
                    # watchdog: stale/disconnected snapshot
                    if (time.time() - last_good_snapshot) > watchdog_timeout and (time.time() - last_disconnect_stop) > watchdog_timeout:
                        state.runtime_status["watchdog_tripped"] = True
                        emit_stop_all("watchdog_timeout_or_disconnect")
                        last_disconnect_stop = time.time()
                    else:
                        state.runtime_status["watchdog_tripped"] = False

                    state.runtime_status["last_snapshot_axes"] = {k: round(v, 2) for k, v in snap.items() if k.startswith("axis:")}
                    events = mapper.process(snap)
                    for ev in events:
                        rec = sim.dispatch(ev, shadow_mode=shadow_mode, audit=state.audit)
                        status = rec.get("status","ok").upper()
                        reason = f" | {ev.blocked_reason}" if ev.blocked_reason else ""
                        shadow = " SHADOW" if shadow_mode and not ev.blocked_reason else ""
                        print(f"[{status}{shadow}] {ev.command} val={ev.value:.2f} vendor={ev.vendor_command} mode={ev.mode} mfr={ev.manufacturer}{reason}")
            time.sleep(period)
    finally:
        try:
            emit_stop_all("process_exit")
        except Exception:
            pass
        server.shutdown()
        print("\nStopped.")


if __name__ == "__main__":
    main()
