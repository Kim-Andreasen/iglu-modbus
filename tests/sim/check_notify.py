"""Alarm messages: once per signal until checked, 12 h reminder for alarms only, silent test alarms, Check clears."""
import asyncio, importlib, sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace as NS
pkg_dir = Path(sys.argv[1]); sys.path.insert(0, str(pkg_dir.parent))
from homeassistant.core import HomeAssistant
importlib.import_module("iglu_modbus")
al = importlib.import_module("iglu_modbus.alarms")
nt = importlib.import_module("iglu_modbus.notifier")

async def main():
    with tempfile.TemporaryDirectory() as d:
        hass = HomeAssistant(d); hass.config.config_dir = d; hass.config.language = "en"; hass.config.time_zone = "Europe/Copenhagen"
        hass.bus = NS(async_listen_once=lambda *a, **k: (lambda: None), async_listen=lambda *a, **k: (lambda: None), async_fire=lambda *a, **k: None)
        calls = []
        async def call(domain, service, data=None, **k): calls.append((domain, service, data))
        hass.services = NS(async_call=call, has_service=lambda dm, sv: True)
        entry = NS(options={"language": "da", "notify_ha": True, "notify_warnings": True})
        log = al.AlarmLog(hass); await log.async_load()
        n = nt.AlarmNotifier(hass, entry); n.log = log; log.notifier = n
        A = "iglu_external_trip"; W = "iglu_hot_water_prep_long"; S = "iglu_no_water_flow"
        assert al.ALARM_KEYS[A] == "Alarm" and al.ALARM_KEYS[W] == "Warning"
        async def flush(): await asyncio.sleep(0.1)
        def kinds(): out = [(c[0], c[1]) for c in calls]; calls.clear(); return out

        log.update({A: True}); await flush()
        assert kinds() == [("persistent_notification", "create")]
        log.update({A: False}); log.update({A: True}); await flush()           # comes back: no new message
        assert kinds() == []
        log.update({W: True}); await flush(); c = list(calls); kinds()
        assert c[0][2]["title"] == "IGLU advarsel", c
        log.update({A: True, W: True})
        n.notified[A] = time.time() - 13 * 3600; n.notified[W] = time.time() - 40 * 3600
        await n.async_remind(); sent = kinds()
        assert len(sent) == 1 and n.notified[A] > time.time() - 5, sent          # alarm reminded, warning never
        await n.async_remind(); assert kinds() == []                            # not again within 12 h
        log.acknowledge(key=A); await flush(); cl = kinds()
        assert cl == [("persistent_notification", "dismiss")] and A not in n.notified, cl
        log.update({A: False}); log.update({A: True}); await flush()            # checked: sends again
        assert len(kinds()) == 1
        # test alarms are silent unless asked for
        log.update({S: True, "_sim": frozenset({S})}); await flush(); assert kinds() == []
        n.sim_notify.add(S); log.update({S: False}); log.update({S: True, "_sim": frozenset({S})}); await flush()
        assert len(kinds()) == 1
        log.delete_test(); await flush(); assert ("persistent_notification", "dismiss") in kinds()
        # warnings switched off
        entry.options["notify_warnings"] = False
        log.acknowledge(); await flush(); kinds()
        log.update({W: False}); log.update({W: True}); await flush(); assert kinds() == []
        # state survives a restart
        n.notified[A] = 123.0; await log.async_flush()
        log2 = al.AlarmLog(hass); await log2.async_load(); assert log2._saved_notified.get(A) == 123.0
        print("notify ok")
asyncio.run(main())
