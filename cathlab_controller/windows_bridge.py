"""Windows OEM plug-and-play bridge (LEGITIMATE, NO BACKDOOR).

Reads a gamepad (wired USB or 2.4GHz dongle - both appear as HID gamepads)
and maps buttons to keyboard shortcuts for OEM Windows software.

Default is DRY-RUN (prints only). Pass --live-keys to actually emit keystrokes.
Requires: pygame, and for live keys: pip install pynput

Example:
  python -m cathlab_controller.windows_bridge --dry-run
  python -m cathlab_controller.windows_bridge --live-keys
"""
from __future__ import annotations
import argparse
import time

# Default mapping: gamepad button -> keystroke (customize per OEM app)
# Use OEM-documented shortcuts only.
DEFAULT_KEYMAP = {
    "button:0": "f1",      # acquire/cine example
    "button:1": "f2",      # store image example
    "button:2": "f3",      # roadmap example
    "button:3": "f4",      # freeze/LIH example
    "button:6": "f8",      # park example
    "button:7": "esc",     # emergency stop / cancel
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live-keys", action="store_true", help="Actually emit keystrokes (default dry-run)")
    ap.add_argument("--poll-hz", type=float, default=20)
    args = ap.parse_args()

    try:
        import pygame
    except Exception:
        raise SystemExit("pygame required: pip install pygame")

    keyboard = None
    if args.live_keys:
        try:
            from pynput.keyboard import Controller, Key
            keyboard = Controller()
        except Exception:
            raise SystemExit("pynput required for --live-keys: pip install pynput")
    else:
        Key = None

    pygame.init()
    pygame.joystick.init()
    if pygame.joystick.get_count() == 0:
        raise SystemExit("No gamepad detected. Plug in USB/dongle gamepad first.")
    js = pygame.joystick.Joystick(0)
    js.init()
    print(f"Connected: {js.get_name()}")
    print("Mode:", "LIVE KEYS" if args.live_keys else "DRY-RUN (no keys sent)")
    print("Mapping:", DEFAULT_KEYMAP)
    print("Ctrl+C to exit")

    prev = {}
    period = 1.0 / max(1, args.poll_hz)
    while True:
        pygame.event.pump()
        for btn, key_name in DEFAULT_KEYMAP.items():
            idx = int(btn.split(":")[1])
            pressed = bool(js.get_button(idx)) if idx < js.get_numbuttons() else False
            was = prev.get(btn, False)
            if pressed and not was:
                print(f"PRESS {btn} -> {key_name}")
                if keyboard:
                    # send key
                    try:
                        from pynput.keyboard import Key
                        special = {"esc": Key.esc, "enter": Key.enter, "space": Key.space}
                        k = special.get(key_name.lower(), key_name)
                        keyboard.press(k); keyboard.release(k)
                    except Exception as e:
                        print("key send error:", e)
            prev[btn] = pressed
        time.sleep(period)


if __name__ == "__main__":
    main()
