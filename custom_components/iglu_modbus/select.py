"""Select entities for dropdown settings (operating mode, disinfection day, heat source)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import IgluConfigEntry
from .coordinator import IgluCoordinator
from .entity import IgluRegisterEntity
from .modbus import ModbusError
from .registers import REGISTERS
from .writes import BITFIELDS, SELECTABLE


async def async_setup_entry(
    hass: HomeAssistant, entry: IgluConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coords = entry.runtime_data.coordinators
    host = entry.data[CONF_HOST]
    by_key = {r["key"]: r for r in REGISTERS}
    async_add_entities(
        IgluSelect(coords[by_key[k]["group"]], entry, host, by_key[k]) for k in [*SELECTABLE, *BITFIELDS] if k in by_key
    )


class IgluSelect(IgluRegisterEntity, SelectEntity):
    def __init__(self, coordinator: IgluCoordinator, entry: IgluConfigEntry, host: str, reg: dict[str, Any]) -> None:
        super().__init__(coordinator, entry.entry_id, host, reg, "select")
        self._entry = entry
        self._attr_entity_category = None
        self._attr_entity_registry_enabled_default = True
        self._by_text = {t: k for k, t in reg["enum"].items()}
        self._attr_options = list(self._by_text)

    @property
    def current_option(self) -> str | None:
        return self.reg["enum"].get(self._raw) if self._raw is not None else None

    async def async_select_option(self, option: str) -> None:
        from .services import _write_enum, _write_field

        data = self._entry.runtime_data
        if not data.allow_write:
            raise HomeAssistantError("Controls are locked. Unlock 'Control access' first.")
        try:
            if self.reg["key"] in BITFIELDS:
                await _write_field(data, self.reg["key"], self._by_text[option])
            else:
                await _write_enum(data, self.reg["key"], self._by_text[option])
        except ModbusError as err:
            raise HomeAssistantError(str(err)) from err
        await self.coordinator.async_request_refresh()
