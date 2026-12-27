from __future__ import annotations
import time
from collections import deque
from dataclasses import asdict
from typing import Deque, Dict, Any, List, Optional
from .models import ControllerEvent

class Simulator:
    """Mock cathlab sink. Replace/extend with vendor adapters behind a qualified gateway."""

    def __init__(self, max_events: int = 500):
        self.events: Deque[Dict[str, Any]] = deque(maxlen=max_events)
        self.last_by_command: Dict[str, Dict[str, Any]] = {}

    def dispatch(self, event: ControllerEvent) -> Dict[str, Any]:
        record = event.to_dict()
        record["dispatched_at"] = time.time()
        if event.blocked_reason:
            record["status"] = "blocked"
        else:
            record["status"] = "ok"
            # Here is where a real vendor adapter would be called.
            # e.g. adapters[vendor].send(event.vendor_command, event.value)
        self.events.appendleft(record)
        self.last_by_command[event.command] = record
        return record

    def recent(self, n: int = 50) -> List[Dict[str, Any]]:
        return list(self.events)[:n]

    def status(self) -> Dict[str, Any]:
        return {
            "events_buffered": len(self.events),
            "last_command": self.events[0] if self.events else None,
        }
