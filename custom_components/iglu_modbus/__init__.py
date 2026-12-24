"""IGLU Modbus - local Modbus TCP integration for IGLU Mono heat pumps (Carel PLC)."""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.event import async_track_time_interval

from .const import (
    CONF_ADDRESS_OFFSET,
    CONF_BIT_OFFSET,
    CONF_FAST_INTERVAL,
    CONF_UNIT_ID,
    CONF_WORD_ORDER,
    DEFAULT_ADDRESS_OFFSET,
    DEFAULT_BIT_OFFSET,
    DEFAULT_FAST_INTERVAL,
    DEFAULT_PORT,
    DEFAULT_UNIT_ID,
    DEFAULT_WORD_ORDER,
    DEVICE_MODEL,
    DEVICE_NAME,
    GROUP_INTERVALS,
    MANUFACTURER,
)
from .alarms import AlarmLog
from .coordinator import IgluCoordinator
from .frontend import async_register_frontend
from .migrate import adopt_legacy_entities, enable_alarm_word_entities, ensure_device, legacy_loaded
from .modbus import ModbusTcpClient
from .notifier import AlarmNotifier
from .reader import GroupReader, WordOrderState
from .registers import REGISTERS

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.NUMBER, Platform.SELECT, Platform.SWITCH, Platform.LOCK]


@dataclass
class IgluData:
    client: ModbusTcpClient
    unit: int
    offset: int
    bit_offset: int
    word_order: WordOrderState
    coordinators: dict[str, IgluCoordinator]
    allow_write: bool = False
    write_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    alarms: AlarmLog | None = None


type IgluConfigEntry = ConfigEntry[IgluData]


async def async_setup_entry(hass: HomeAssistant, entry: IgluConfigEntry) -> bool:
    t0 = time.monotonic()
    marks: list[tuple[str, float]] = []

    def mark(name: str) -> None:
        marks.append((name, time.monotonic() - t0))

    if legacy_loaded(hass):
        # only one Modbus client may talk to the pump, and a loaded entry owns its entities
        raise ConfigEntryNotReady("The old IGLU integration (iglu_heatpump) is still loaded. Disable it first.")
    mark("start")
    adopt_legacy_entities(hass, entry, ensure_device(hass, entry, DEVICE_NAME, MANUFACTURER, DEVICE_MODEL))
    enable_alarm_word_entities(hass, entry)
    conf = {**entry.data, **entry.options}
    client = ModbusTcpClient(conf[CONF_HOST], conf.get(CONF_PORT, DEFAULT_PORT))
    unit = conf.get(CONF_UNIT_ID, DEFAULT_UNIT_ID)
    offset = conf.get(CONF_ADDRESS_OFFSET, DEFAULT_ADDRESS_OFFSET)
    bit_offset = conf.get(CONF_BIT_OFFSET, DEFAULT_BIT_OFFSET)
    word_order = WordOrderState(conf.get(CONF_WORD_ORDER, DEFAULT_WORD_ORDER))

    coordinators: dict[str, IgluCoordinator] = {}
    for group, interval in GROUP_INTERVALS.items():
        if interval is None:
            interval = timedelta(seconds=conf.get(CONF_FAST_INTERVAL, DEFAULT_FAST_INTERVAL))
        regs = [r for r in REGISTERS if r["group"] == group]
        reader = GroupReader(client, unit, offset, word_order, regs, bit_offset)
        coordinators[group] = IgluCoordinator(hass, entry, group, interval, reader)

    # sequential first refresh: one TCP connection, no burst at startup
    mark("entities adopted")
    # only the fast group is awaited; counters and settings are read right after in the background,
    # so the (slow) heat pump does not hold up the Home Assistant start (entities show "unknown" until then)
    await coordinators["fast"].async_config_entry_first_refresh()
    mark("first read fast")

    async def _first_reads() -> None:
        for group, coordinator in coordinators.items():
            if group != "fast":
                await coordinator.async_refresh()

    entry.async_create_background_task(hass, _first_reads(), "iglu_modbus first reads")

    try:
        await async_register_frontend(hass)
    except Exception:  # noqa: BLE001 - the card is optional, the integration must still load
        _LOGGER.exception("Could not register the IGLU dashboard card")

    mark("card registered")
    entry.runtime_data = IgluData(
        client, unit, offset, bit_offset, word_order, coordinators, False
    )
    await _async_start_alarms(hass, entry, coordinators)
    mark("alarm log")
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    mark("entities created")
    if marks[-1][1] > 3:  # only when slow: where did the time go (seconds since the start of setup)
        _LOGGER.warning("IGLU Modbus setup took %.1f s: %s", marks[-1][1], ", ".join(f"{n} {t:.1f}" for n, t in marks))
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def _async_start_alarms(hass: HomeAssistant, entry: IgluConfigEntry, coordinators: dict[str, IgluCoordinator]) -> None:
    """Alarm log in HA storage. Never blocks setup if it fails."""
    try:
        log = AlarmLog(hass)
        await log.async_load()
    except Exception:  # noqa: BLE001 - the log is optional
        _LOGGER.exception("Could not open the alarm log; it is switched off")
        return
    entry.runtime_data.alarms = log
    notifier = AlarmNotifier(hass, entry)
    notifier.log = log
    notifier.notified = dict(log._saved_notified)
    log.notifier = notifier
    entry.async_on_unload(async_track_time_interval(hass, notifier.async_remind, timedelta(minutes=10)))
    fast = coordinators["fast"]

    def _on_fast() -> None:
        if fast.last_update_success and fast.data:
            log.update(fast.data)

    _on_fast()
    entry.async_on_unload(fast.async_add_listener(_on_fast))


async def _async_reload(hass: HomeAssistant, entry: IgluConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: IgluConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.client.close()
        if entry.runtime_data.alarms is not None:
            await entry.runtime_data.alarms.async_flush()
    return unloaded
