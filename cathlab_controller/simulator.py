from __future__ import annotations
import time
from collections import deque
from dataclasses import asdict
from typing import Deque, Dict, Any, List, Optional
from .models import ControllerEvent

class Simulator:
    """Mock cathlab sink. Replace/extend with vendor adapters behind a qualified gateway."""

    def __init__(self, max_events: int = 500, adapter=None):
        self.events: Deque[Dict[str, Any]] = deque(maxlen=max_events)
        self.last_by_command: Dict[str, Dict[str, Any]] = {}
        self.adapter = adapter

    def dispatch(self, event: ControllerEvent, shadow_mode: bool = False, audit=None, reason: str = "") -> Dict[str, Any]:
        record = event.to_dict()
        record["dispatched_at"] = time.time()
        record["shadow_mode"] = shadow_mode
        if reason:
            record["reason"] = reason
        if event.blocked_reason:
            record["status"] = "blocked"
        elif shadow_mode:
            record["status"] = "shadow_logged"
            # Do NOT send to hardware adapter in shadow mode.
        else:
            record["status"] = "ok"
            if self.adapter:
                try:
                    record["adapter_result"] = self.adapter.send(event)
                except Exception as e:
                    record["status"] = "adapter_error"
                    record["adapter_error"] = str(e)
        self.events.appendleft(record)
        self.last_by_command[event.command] = record
        if audit:
            try:
                audit.log({"type":"dispatch","status":record["status"],"command":event.command,"value":event.value,"vendor":event.vendor_command,"manufacturer":event.manufacturer,"mode":event.mode,"blocked":event.blocked_reason,"shadow_mode":shadow_mode,"reason":reason})
            except Exception:
                pass
        return record

    def recent(self, n: int = 50) -> List[Dict[str, Any]]:
        return list(self.events)[:n]

    def status(self) -> Dict[str, Any]:
        return {
            "events_buffered": len(self.events),
            "adapter": getattr(self.adapter, "name", "mock"),
            "last_command": self.events[0] if self.events else None,
        }
