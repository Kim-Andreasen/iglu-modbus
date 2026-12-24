"""Number entities for the writable settings (writing must be enabled in the integration options)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import IgluConfigEntry
from .coordinator import IgluCoordinator
from .entity import IgluRegisterEntity
from .modbus import ModbusError
from .registers import REGISTERS
from .writes import CURVE_KEYS, WRITABLE

# heating curve points are edited on the curve card, so they get no number entities
NUMBER_KEYS = [k for k in WRITABLE if k not in CURVE_KEYS]


async def async_setup_entry(
    hass: HomeAssistant, entry: IgluConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coords = entry.runtime_data.coordinators
    host = entry.data[CONF_HOST]
    by_key = {r["key"]: r for r in REGISTERS}
    async_add_entities(
        IgluNumber(coords[by_key[k]["group"]], entry, host, by_key[k]) for k in NUMBER_KEYS if k in by_key
    )


class IgluNumber(IgluRegisterEntity, NumberEntity):
    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator: IgluCoordinator, entry: IgluConfigEntry, host: str, reg: dict[str, Any]) -> None:
        super().__init__(coordinator, entry.entry_id, host, reg, "number")
        self._entry = entry
        spec = WRITABLE[reg["key"]]
        self._attr_native_min_value = spec["min"]
        self._attr_native_max_value = spec["max"]
        self._attr_native_step = spec.get("step", 0.5)
        self._attr_native_unit_of_measurement = reg["unit"]
        self._attr_entity_category = None
        self._attr_entity_registry_enabled_default = True

    @property
    def native_value(self) -> float | None:
        return self._raw

    async def async_set_native_value(self, value: float) -> None:
        from .services import _write_one

        data = self._entry.runtime_data
        if not data.allow_write:
            raise HomeAssistantError("Controls are locked. Unlock 'Control access' first.")
        try:
            await _write_one(data, self.reg["key"], value)
        except (ValueError, ModbusError) as err:
            raise HomeAssistantError(str(err)) from err
        await self.coordinator.async_request_refresh()
