"""Alarm log: events open/close on transitions, survive a restart (storage), Check marks entries."""
import asyncio, importlib, sys, tempfile
from pathlib import Path
pkg_dir = Path(sys.argv[1]); sys.path.insert(0, str(pkg_dir.parent))
from homeassistant.core import HomeAssistant
importlib.import_module("iglu_modbus")
al = importlib.import_module("iglu_modbus.alarms")

async def main():
    with tempfile.TemporaryDirectory() as d:
        hass = HomeAssistant(d); hass.config.config_dir = d
        fired = []
        from types import SimpleNamespace
        hass.bus = SimpleNamespace(async_listen_once=lambda *a, **k: (lambda: None), async_listen=lambda *a, **k: (lambda: None), async_fire=lambda t, data=None, **k: fired.append((t, data)))
        keys = list(al.ALARM_KEYS)
        assert len(keys) >= 30 and al.ALARM_KEYS["iglu_external_trip"] == "Alarm"
        a, b = keys[0], keys[1]
        log = al.AlarmLog(hass); await log.async_load()
        log.update({a: False, b: False}); assert log.events() == []
        log.update({a: True, b: None}); ev = log.events(); assert len(ev) == 1 and ev[0]["key"] == a and ev[0]["off"] is None, ev
        log.update({a: True}); assert len(log.events()) == 1          # still on: no new entry
        log.update({a: None}); assert log.events()[0]["off"] is None   # unread: unchanged
        await log.async_flush()
        log2 = al.AlarmLog(hass); await log2.async_load()              # restart: open entry is still open
        assert log2.events()[0]["off"] is None
        log2.update({a: False}); e = log2.events()[0]; assert e["off"] is not None and e["ack"] is None
        log2.update({b: True}); assert len(log2.events()) == 2
        assert log2.acknowledge(key=a) == 1 and log2.acknowledge(key=a) == 0
        assert log2.acknowledge() == 1                                  # all: only the unchecked one
        assert all(x["ack"] is not None for x in log2.events())
        assert [t for t, _ in fired] == [al.EVENT_ALARM] * 3, fired
        for i in range(600):                                            # trim keeps the newest, never open ones
            log2.update({a: True}); log2.update({a: False})
        assert len(log2.events()) <= al.MAX_EVENTS and any(x["off"] is None for x in log2.events())
        log3 = al.AlarmLog(hass); await log3.async_load()
        log3.update({b: True, "_sim": frozenset({b})}); sim_ev = [x for x in log3.events() if x["key"] == b][0]
        assert sim_ev.get("sim") is True and fired[-1][1]["test"] is True, (sim_ev, fired[-1])
        print("alarms ok")
asyncio.run(main())
