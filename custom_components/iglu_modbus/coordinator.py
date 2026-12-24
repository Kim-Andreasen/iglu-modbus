"""Data update coordinators - one per poll group (fast / counters / settings)."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN
from .modbus import ModbusError
from .reader import GroupReader

_LOGGER = logging.getLogger(__name__)


class IgluCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        group: str,
        interval: timedelta,
        reader: GroupReader,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN} {group}",
            update_interval=interval,
            config_entry=entry,
        )
        self.group = group
        self.reader = reader
        self.overrides: dict[str, Any] = {}  # simulated values (test alarms); never written to the pump

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            data = await self.reader.read()
            return {**data, **self.overrides, "_sim": frozenset(self.overrides)} if self.overrides else data
        except ModbusError as err:
            raise UpdateFailed(f"Modbus error ({self.group}): {err}") from err
