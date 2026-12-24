"""Binary sensors (alarm, status and setting bits) for IGLU Modbus."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import IgluConfigEntry
from .entity import IgluRegisterEntity
from .registers import REGISTERS


async def async_setup_entry(
    hass: HomeAssistant, entry: IgluConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coords = entry.runtime_data.coordinators
    host = entry.data[CONF_HOST]
    async_add_entities(
        IgluBinarySensor(coords[r["group"]], entry.entry_id, host, r) for r in REGISTERS if r["kind"] == "binary"
    )


class IgluBinarySensor(IgluRegisterEntity, BinarySensorEntity):
    def __init__(self, coordinator, entry_id, host, reg) -> None:
        super().__init__(coordinator, entry_id, host, reg, "binary_sensor")
        if reg.get("bdc"):
            self._attr_device_class = BinarySensorDeviceClass(reg["bdc"])

    @property
    def is_on(self) -> bool | None:
        return self._raw
