"""Take over the entities of the first draft (domain ``iglu_heatpump``) so entity ids, history and statistics continue.

The old integration must not be loaded: the pump allows only one Modbus client, and a loaded entry owns its entities.
Disable or delete the old entry first; this module then moves its registry entries to this integration.
"""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .const import DOMAIN, LEGACY_DOMAIN

_LOGGER = logging.getLogger(__name__)


def legacy_entries(hass: HomeAssistant) -> list[ConfigEntry]:
    """Config entries of the old integration (also disabled ones)."""
    return list(hass.config_entries.async_entries(LEGACY_DOMAIN, include_disabled=True))


def legacy_loaded(hass: HomeAssistant) -> bool:
    return any(e.state is ConfigEntryState.LOADED for e in legacy_entries(hass))


def adopt_legacy_entities(hass: HomeAssistant, entry: ConfigEntry, device_id: str) -> int:
    """Move every registry entry of the old entries to this entry. Returns how many were moved.

    Keeps entity_id, name overrides, area and disabled/hidden flags (a "disabled by config entry" flag is cleared,
    because that only meant that the old entry was disabled). Entities that already exist here are left alone.
    """
    registry = er.async_get(hass)
    moved = 0
    for old in legacy_entries(hass):
        old_prefix = f"{old.entry_id}_"
        for reg_entry in list(er.async_entries_for_config_entry(registry, old.entry_id)):
            if reg_entry.platform != LEGACY_DOMAIN or not reg_entry.unique_id.startswith(old_prefix):
                continue
            new_unique = f"{entry.entry_id}_{reg_entry.unique_id[len(old_prefix):]}"
            if registry.async_get_entity_id(reg_entry.domain, DOMAIN, new_unique):
                continue
            registry.async_update_entity_platform(
                reg_entry.entity_id,
                DOMAIN,
                new_config_entry_id=entry.entry_id,
                new_unique_id=new_unique,
                new_device_id=device_id,
            )
            if reg_entry.disabled_by is er.RegistryEntryDisabler.CONFIG_ENTRY:
                registry.async_update_entity(reg_entry.entity_id, disabled_by=None)
            moved += 1
    if moved:
        _LOGGER.info("Took over %d entities from the old %s integration", moved, LEGACY_DOMAIN)
    return moved


def ensure_device(hass: HomeAssistant, entry: ConfigEntry, name: str, manufacturer: str, model: str) -> str:
    """Create (or get) the device of this entry and return its id."""
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.entry_id)},
        name=name,
        manufacturer=manufacturer,
        model=model,
    )
    return device.id


def enable_alarm_word_entities(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Entities of the alarm word at documented address 0 were created disabled by 0.5.x, which could not read it.

    Enable those that the integration itself disabled; an entity the user disabled is left alone.
    """
    from .registers import REGISTERS

    keys = {r["key"] for r in REGISTERS if r["addr"] == 0}
    registry = er.async_get(hass)
    prefix = f"{entry.entry_id}_"
    for reg_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
        if (
            reg_entry.unique_id.startswith(prefix)
            and reg_entry.unique_id[len(prefix):] in keys
            and reg_entry.disabled_by is er.RegistryEntryDisabler.INTEGRATION
        ):
            registry.async_update_entity(reg_entry.entity_id, disabled_by=None)
