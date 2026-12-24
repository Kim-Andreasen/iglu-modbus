"""Check that entities of the old iglu_heatpump entry move to iglu_modbus and keep their entity ids."""
import asyncio, importlib, sys, tempfile
from pathlib import Path
pkg_dir = Path(sys.argv[1]); sys.path.insert(0, str(pkg_dir.parent))
from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry, ConfigEntries
from homeassistant.helpers import entity_registry as er, device_registry as dr

for m in ("sensor", "binary_sensor", "number", "select", "switch", "lock", "services", "frontend", "config_flow", "__init__"):
    importlib.import_module(f"iglu_modbus.{m}" if m != "__init__" else "iglu_modbus")
mig = importlib.import_module("iglu_modbus.migrate")

async def main():
    with tempfile.TemporaryDirectory() as d:
        hass = HomeAssistant(d)
        hass.config.config_dir = d
        hass.config_entries = ConfigEntries(hass, {})
        await dr.async_load(hass); await er.async_load(hass)
        old = ConfigEntry(data={}, disabled_by=None, discovery_keys={}, domain="iglu_heatpump", minor_version=1, options={}, pref_disable_new_entities=False, pref_disable_polling=False, source="user", subentries_data=None, title="old", unique_id="x", version=1, entry_id="OLD")
        new = ConfigEntry(data={}, disabled_by=None, discovery_keys={}, domain="iglu_modbus", minor_version=1, options={}, pref_disable_new_entities=False, pref_disable_polling=False, source="user", subentries_data=None, title="new", unique_id="y", version=1, entry_id="NEW")
        hass.config_entries._entries[old.entry_id] = old
        hass.config_entries._entries[new.entry_id] = new
        reg = er.async_get(hass)
        reg.async_get_or_create("sensor", "iglu_heatpump", "OLD_iglu_outdoor_t", config_entry=old, suggested_object_id="iglu_outdoor_t")
        reg.async_get_or_create("lock", "iglu_heatpump", "OLD_iglu_control", config_entry=old, suggested_object_id="iglu_control")
        dev = mig.ensure_device(hass, new, "IGLU Modbus", "IGLU", "Mono 8")
        n = mig.adopt_legacy_entities(hass, new, dev)
        assert n == 2, n
        e = reg.async_get("sensor.iglu_outdoor_t")
        assert e.platform == "iglu_modbus" and e.unique_id == "NEW_iglu_outdoor_t" and e.config_entry_id == "NEW" and e.device_id == dev, e
        assert reg.async_get("lock.iglu_control").platform == "iglu_modbus"
        assert mig.adopt_legacy_entities(hass, new, dev) == 0
        print("migrate ok")
asyncio.run(main())
