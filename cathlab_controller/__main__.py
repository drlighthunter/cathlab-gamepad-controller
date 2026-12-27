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
    args = parser.parse_args()

    cfg_path = DEFAULT_CONFIG_PATH.__class__(args.config)
    cfg = load_config(cfg_path)
    if args.manufacturer:
        cfg["manufacturer"] = args.manufacturer
    if args.mode:
        cfg["mode"] = args.mode
    if args.poll_hz:
        cfg["poll_hz"] = args.poll_hz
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

    try:
        while running:
            # reload cfg-driven settings that may have changed via UI
            mapper.manufacturer_id = state.cfg.get("manufacturer", mapper.manufacturer_id)
            mapper.mode = state.cfg.get("mode", mapper.mode)
            mapper.xray_requires_deadman = bool(state.cfg.get("xray_requires_deadman", False))
            poll_hz = float(state.cfg.get("poll_hz", poll_hz))
            period = 1.0 / max(1.0, poll_hz)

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
                    # expose snapshot summary for debugging
                    state.runtime_status["last_snapshot_axes"] = {k: round(v, 2) for k, v in snap.items() if k.startswith("axis:")}
                    events = mapper.process(snap)
                    for ev in events:
                        rec = sim.dispatch(ev)
                        status = "BLOCKED" if ev.blocked_reason else "OK"
                        reason = f" | {ev.blocked_reason}" if ev.blocked_reason else ""
                        print(f"[{status}] {ev.command} val={ev.value:.2f} vendor={ev.vendor_command} mode={ev.mode} mfr={ev.manufacturer}{reason}")
            time.sleep(period)
    finally:
        server.shutdown()
        print("\nStopped.")


if __name__ == "__main__":
    main()
