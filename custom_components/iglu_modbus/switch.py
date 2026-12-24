"""Switches for single bits in the control word (ON, comfort, ECO, hot water, silent mode)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import IgluConfigEntry
from .coordinator import IgluCoordinator
from .entity import IgluRegisterEntity
from .modbus import ModbusError
from .registers import REGISTERS
from .writes import BITS


async def async_setup_entry(
    hass: HomeAssistant, entry: IgluConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coords = entry.runtime_data.coordinators
    host = entry.data[CONF_HOST]
    by_key = {r["key"]: r for r in REGISTERS}
    entities: list[SwitchEntity] = [IgluSwitch(coords[by_key[k]["group"]], entry, host, by_key[k]) for k in BITS if k in by_key]
    async_add_entities(entities)


class IgluSwitch(IgluRegisterEntity, SwitchEntity):
    def __init__(self, coordinator: IgluCoordinator, entry: IgluConfigEntry, host: str, reg: dict[str, Any]) -> None:
        super().__init__(coordinator, entry.entry_id, host, reg, "switch")
        self._entry = entry
        self._attr_entity_category = None
        self._attr_entity_registry_enabled_default = True

    @property
    def is_on(self) -> bool | None:
        return None if self._raw is None else bool(self._raw)

    async def _set(self, on: bool) -> None:
        from .services import _write_bit

        data = self._entry.runtime_data
        if not data.allow_write:
            raise HomeAssistantError("Controls are locked. Unlock 'Control access' first.")
        try:
            await _write_bit(data, self.reg["key"], on)
        except ModbusError as err:
            raise HomeAssistantError(str(err)) from err
        await self.coordinator.async_request_refresh()

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set(False)
