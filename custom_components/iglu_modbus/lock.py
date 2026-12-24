"""Lock that guards all writes to the heat pump ("Control access").

Locked  -> every write (services, number/select/switch entities, curve card) is refused.
Unlocked -> writes are allowed; with a code configured the code is required to unlock.
The lock is always locked after a restart and re-locks itself after a configurable time.
"""

from __future__ import annotations

import time
from typing import Any

from homeassistant.components.lock import LockEntity
from homeassistant.const import ATTR_CODE, CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_call_later

from . import IgluConfigEntry
from .const import CONF_AUTO_LOCK, CONF_CODE, DEFAULT_AUTO_LOCK
from .entity import device_info

MAX_FAILS = 5
BLOCK_SECONDS = 60


async def async_setup_entry(
    hass: HomeAssistant, entry: IgluConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([IgluControlLock(entry, entry.data[CONF_HOST])])


class IgluControlLock(LockEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "iglu_control"
    _attr_should_poll = False

    def __init__(self, entry: IgluConfigEntry, host: str) -> None:
        self._entry = entry
        self.entity_id = "lock.iglu_control"
        self._attr_unique_id = f"{entry.entry_id}_control_lock"
        self._attr_device_info = device_info(entry.entry_id, host)
        self._fails = 0
        self._blocked_until = 0.0
        self._cancel_auto = None

    def _code(self) -> str:
        return str(self._entry.options.get(CONF_CODE, "") or "")

    @property
    def code_format(self) -> str | None:
        return r"^\d+$" if self._code() else None

    @property
    def is_locked(self) -> bool:
        return not self._entry.runtime_data.allow_write

    def _check(self, given: Any) -> None:
        code = self._code()
        if not code:
            return
        now = time.monotonic()
        if now < self._blocked_until:
            raise ServiceValidationError("Too many wrong codes. Wait a minute.")
        if str(given or "") != code:
            self._fails += 1
            if self._fails >= MAX_FAILS:
                self._fails = 0
                self._blocked_until = now + BLOCK_SECONDS
            raise ServiceValidationError("Forkert kode.")
        self._fails = 0

    def _cancel_timer(self) -> None:
        if self._cancel_auto is not None:
            self._cancel_auto()
            self._cancel_auto = None

    async def async_unlock(self, **kwargs: Any) -> None:
        self._check(kwargs.get(ATTR_CODE))
        self._entry.runtime_data.allow_write = True
        self._cancel_timer()
        minutes = int(self._entry.options.get(CONF_AUTO_LOCK, DEFAULT_AUTO_LOCK))
        if minutes > 0:
            self._cancel_auto = async_call_later(self.hass, minutes * 60, self._auto_lock)
        self.async_write_ha_state()

    async def async_lock(self, **kwargs: Any) -> None:
        self._entry.runtime_data.allow_write = False
        self._cancel_timer()
        self.async_write_ha_state()

    async def _auto_lock(self, _now: Any) -> None:
        self._cancel_auto = None
        self._entry.runtime_data.allow_write = False
        self.async_write_ha_state()

    async def async_will_remove_from_hass(self) -> None:
        self._cancel_timer()
        self._entry.runtime_data.allow_write = False
