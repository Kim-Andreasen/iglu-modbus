"""Alarm log: when each alarm / warning came and went, and whether somebody has checked it.

Kept in Home Assistant's own storage (.storage/iglu_modbus.alarms), so it survives restarts and the
recorder purge. "Check" only marks an entry as seen in Home Assistant - nothing is written to the pump.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .registers import REGISTERS

_LOGGER = logging.getLogger(__name__)

STORAGE_KEY = f"{DOMAIN}.alarms"
STORAGE_VERSION = 1
MAX_EVENTS = 500
EVENT_ALARM = f"{DOMAIN}_alarm"

# register key -> "Alarm" / "Warning" (the "(Auto)" suffix of the spec is dropped here)
ALARM_KEYS: dict[str, str] = {
    r["key"]: ("Alarm" if str(r["alarm"]).startswith("Alarm") else "Warning")
    for r in REGISTERS
    if r["kind"] == "binary" and r["alarm"] and str(r["alarm"]).startswith(("Alarm", "Warning"))
}


class AlarmLog:
    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self._events: list[dict[str, Any]] = []  # oldest first
        self._open: dict[str, dict[str, Any]] = {}
        self._next_id = 1
        self.notifier: Any = None  # AlarmNotifier (messages), set by __init__

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self._events = [e for e in data.get("events", []) if isinstance(e, dict) and "key" in e and "on" in e]
        self._next_id = max((e.get("id", 0) for e in self._events), default=0) + 1
        self._open = {e["key"]: e for e in self._events if e.get("off") is None}
        self._saved_notified = {k: float(v) for k, v in (data.get("notified") or {}).items()}

    @callback
    def update(self, values: dict[str, Any]) -> None:
        """Compare the newest poll with the open events. values['_sim'] lists simulated keys (test alarms)."""
        sim = values.get("_sim") or ()
        now = int(time.time())
        changed = False
        for key, kind in ALARM_KEYS.items():
            v = values.get(key)
            if v is None:
                continue  # not read (disabled or failed): keep the state we have
            ev = self._open.get(key)
            if v and ev is None:
                ev = {"id": self._next_id, "key": key, "type": kind, "on": now, "off": None, "ack": None}
                if key in sim:
                    ev["sim"] = True
                self._next_id += 1
                self._events.append(ev)
                self._open[key] = ev
                changed = True
                self._hass.bus.async_fire(EVENT_ALARM, {"key": key, "type": kind, "state": "on", "test": key in sim})
                if self.notifier is not None:
                    self._hass.async_create_task(self.notifier.async_started(ev))
            elif not v and ev is not None:
                ev["off"] = now
                del self._open[key]
                changed = True
                self._hass.bus.async_fire(EVENT_ALARM, {"key": key, "type": kind, "state": "off", "test": bool(ev.get("sim"))})
        if changed:
            self._trim()
            self._save()

    def _trim(self) -> None:
        extra = len(self._events) - MAX_EVENTS
        if extra <= 0:
            return
        # drop the oldest finished entries first (checked ones before unchecked ones)
        done = [e for e in self._events if e.get("off") is not None]
        done.sort(key=lambda e: (e.get("ack") is None, e["on"]))
        drop = {e["id"] for e in done[:extra]}
        self._events = [e for e in self._events if e["id"] not in drop]

    @callback
    def acknowledge(self, key: str | None = None, event_id: int | None = None) -> int:
        """Mark entries as checked. No argument = all of them. Returns how many were marked."""
        now = int(time.time())
        n = 0
        keys: set[str] = set()
        for e in self._events:
            if e.get("ack") is not None:
                continue
            if (key is not None and e["key"] != key) or (event_id is not None and e["id"] != event_id):
                continue
            e["ack"] = now
            keys.add(e["key"])
            n += 1
        if n:
            self._save()
            if self.notifier is not None:
                # a key is released only when no unchecked entry of it is left
                left = {e["key"] for e in self._events if e.get("ack") is None}
                self._hass.async_create_task(self.notifier.async_checked(keys - left))
        return n

    @callback
    def delete_test(self) -> int:
        """Delete only the test (simulated) entries from the log. Real alarms are kept."""
        keep = [e for e in self._events if not e.get("sim")]
        gone = {e["key"] for e in self._events if e.get("sim")} - {e["key"] for e in keep if e.get("ack") is None}
        n = len(self._events) - len(keep)
        if self.notifier is not None and gone:
            self._hass.async_create_task(self.notifier.async_checked(gone))
        if n:
            self._events = keep
            self._open = {k: e for k, e in self._open.items() if not e.get("sim")}
            self._save()
        return n

    def events(self) -> list[dict[str, Any]]:
        """Newest first."""
        return [dict(e) for e in reversed(self._events)]

    def _data(self) -> dict[str, Any]:
        return {"events": self._events, "notified": self.notifier.notified if self.notifier is not None else {}}

    def _save(self) -> None:
        self._store.async_delay_save(self._data, 2)

    def save(self) -> None:
        self._save()

    def open_events(self) -> dict[str, dict[str, Any]]:
        return dict(self._open)

    async def async_flush(self) -> None:
        await self._store.async_save(self._data())
