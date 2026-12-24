"""Common entity base."""

from __future__ import annotations

from typing import Any

from homeassistant.const import EntityCategory
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DEVICE_MODEL, DEVICE_NAME, DOMAIN, MANUFACTURER
from .coordinator import IgluCoordinator


def device_info(entry_id: str, host: str, sw: Any = None) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, entry_id)},
        name=DEVICE_NAME,
        manufacturer=MANUFACTURER,
        model=DEVICE_MODEL,
        sw_version=str(sw) if sw is not None else None,
        configuration_url=f"http://{host}",
    )


class IgluRegisterEntity(CoordinatorEntity[IgluCoordinator]):
    """Entity backed by one register definition."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: IgluCoordinator, entry_id: str, host: str, reg: dict[str, Any], domain: str) -> None:
        super().__init__(coordinator)
        self.reg = reg
        self.entity_id = f"{domain}.{reg['key']}"
        self._attr_unique_id = f"{entry_id}_{reg['key']}"
        self._attr_translation_key = reg["key"]
        self._attr_device_info = device_info(entry_id, host)
        self._attr_entity_registry_enabled_default = reg["enabled"]
        if reg["diagnostic"]:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def available(self) -> bool:
        return super().available and self.reg["key"] not in self.coordinator.reader.failed_keys

    @property
    def _raw(self) -> Any:
        return (self.coordinator.data or {}).get(self.reg["key"])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        attrs: dict[str, Any] = {"register": self.reg["addr"], "iglu_name": self.reg["src"]}
        if self.reg["bit"] is not None:
            attrs["bit"] = self.reg["bit"]
        if self.reg["alarm"]:
            attrs["type"] = self.reg["alarm"]
        return attrs
