from __future__ import annotations
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from typing import Any, Dict

from .config import load_config, save_config, DEFAULT_CONFIG_PATH
from .profiles import list_profiles
from .models import Command
from .audit import AuditLog

UI_DIR = Path(__file__).resolve().parent.parent / "ui"


class ApiState:
    def __init__(self, config_path: Path = DEFAULT_CONFIG_PATH):
        self.config_path = config_path
        self.cfg = load_config(config_path)
        self.lock = threading.Lock()
        self.simulator = None  # set by runner
        self.mapper = None
        self.audit = AuditLog(Path(__file__).resolve().parent.parent / "logs" / "audit.jsonl")
        self.runtime_status: Dict[str, Any] = {"gamepad_connected": False, "gamepad_name": None, "last_heartbeat": 0.0, "shadow_mode": True}

    def get_cfg(self):
        with self.lock:
            return json.loads(json.dumps(self.cfg))

    def update_cfg(self, new_cfg: Dict[str, Any]):
        with self.lock:
            self.cfg.update(new_cfg)
            save_config(self.cfg, self.config_path)
            # apply to mapper if present
            if self.mapper:
                from .config import bindings_from_config
                self.mapper.bindings = bindings_from_config(self.cfg)
                if "manufacturer" in new_cfg:
                    self.mapper.set_manufacturer(self.cfg["manufacturer"])
                if "mode" in new_cfg:
                    self.mapper.set_mode(self.cfg["mode"])
                if "xray_requires_deadman" in new_cfg:
                    self.mapper.xray_requires_deadman = bool(self.cfg.get("xray_requires_deadman", False))
            return json.loads(json.dumps(self.cfg))


def make_handler(state: ApiState):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, code: int, payload: Any, content_type="application/json"):
            body = payload if isinstance(payload, (bytes, bytearray)) else json.dumps(payload).encode()
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()
            self.wfile.write(body)

        def _json_body(self):
            length = int(self.headers.get("Content-Length", 0))
            if length > 2_000_000:
                raise ValueError("body too large")
            raw = self.rfile.read(length) if length else b"{}"
            return json.loads(raw.decode() or "{}")

        def _authed(self) -> bool:
            cfg = state.get_cfg()
            if not cfg.get("require_auth_token"):
                return True
            token = self.headers.get("X-Cathlab-Token") or ""
            if not token:
                # allow query token for simple local clients
                from urllib.parse import parse_qs
                token = (parse_qs(urlparse(self.path).query).get("token") or [""])[0]
            return token == str(cfg.get("auth_token"))

        def do_OPTIONS(self):
            self._send(200, {})

        def do_GET(self):
            parsed = urlparse(self.path)
            path = parsed.path
            if path == "/api/config":
                return self._send(200, state.get_cfg())
            if path == "/api/profiles":
                return self._send(200, [p.to_dict() for p in list_profiles()])
            if path == "/api/commands":
                return self._send(200, [{"id": c.value, "name": c.name} for c in Command])
            if path == "/api/events":
                sim = state.simulator
                return self._send(200, sim.recent(100) if sim else [])
            if path == "/api/status":
                sim = state.simulator
                cfg = state.get_cfg()
                return self._send(200, {
                    "runtime": state.runtime_status,
                    "config": {k: cfg.get(k) for k in ("manufacturer", "mode", "poll_hz", "shadow_mode", "xray_requires_deadman", "watchdog_timeout_s", "command_ttl_ms")},
                    "simulator": sim.status() if sim else None,
                })
            if path == "/api/audit":
                return self._send(200, state.audit.tail(200))

            # static files
            if path == "/":
                path = "/index.html"
            fs_path = (UI_DIR / path.lstrip("/")).resolve()
            if UI_DIR.resolve() not in fs_path.parents and fs_path != UI_DIR.resolve():
                return self._send(403, {"error": "forbidden"})
            if fs_path.exists() and fs_path.is_file():
                ctype = "text/plain"
                if fs_path.suffix == ".html": ctype = "text/html; charset=utf-8"
                elif fs_path.suffix == ".css": ctype = "text/css"
                elif fs_path.suffix == ".js": ctype = "application/javascript"
                elif fs_path.suffix == ".json": ctype = "application/json"
                return self._send(200, fs_path.read_bytes(), ctype)
            return self._send(404, {"error": "not found"})

        def do_POST(self):
            parsed = urlparse(self.path)
            path = parsed.path
            if not self._authed():
                return self._send(401, {"error": "unauthorized: missing/invalid X-Cathlab-Token"})
            try:
                body = self._json_body()
            except Exception as e:
                return self._send(400, {"error": f"invalid json: {e}"})

            if path == "/api/config":
                cfg = state.update_cfg(body)
                return self._send(200, cfg)
            if path == "/api/manufacturer":
                mid = body.get("manufacturer")
                if not mid:
                    return self._send(400, {"error": "manufacturer required"})
                try:
                    cfg = state.update_cfg({"manufacturer": mid})
                    return self._send(200, cfg)
                except Exception as e:
                    return self._send(400, {"error": str(e)})
            if path == "/api/mode":
                mode = body.get("mode")
                if mode not in ("carm", "table"):
                    return self._send(400, {"error": "mode must be carm or table"})
                cfg = state.update_cfg({"mode": mode})
                return self._send(200, cfg)
            if path == "/api/bindings":
                # replace bindings list
                bindings = body.get("bindings")
                if not isinstance(bindings, list):
                    return self._send(400, {"error": "bindings list required"})
                cfg = state.update_cfg({"bindings": bindings})
                return self._send(200, cfg)
            if path == "/api/shadow":
                shadow = bool(body.get("shadow_mode", True))
                cfg = state.update_cfg({"shadow_mode": shadow})
                state.runtime_status["shadow_mode"] = shadow
                state.audit.log({"type":"shadow_mode","shadow_mode":shadow})
                return self._send(200, cfg)
            if path == "/api/heartbeat":
                import time
                state.runtime_status["last_heartbeat"] = time.time()
                state.runtime_status["heartbeat_ok"] = True
                return self._send(200, {"ok": True, "ts": state.runtime_status["last_heartbeat"]})
            return self._send(404, {"error": "not found"})

        def log_message(self, fmt, *args):
            # quieter
            return

    return Handler


def serve(state: ApiState, host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((host, port), make_handler(state))
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    return server
