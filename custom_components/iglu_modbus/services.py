"""Debug service: read raw registers from the heat pump."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_call_later


from .alarms import ALARM_KEYS
from .const import DOMAIN
from .modbus import ModbusError
from .writes import BITFIELDS, BITS, CURVE_KEYS, SELECTABLE, WRITABLE, from_raw, to_raw

SERVICE_READ = "read_registers"
SERVICE_WRITE = "write_setting"
SERVICE_CURVE = "set_heating_curve"
SERVICE_ACK = "acknowledge_alarms"
SERVICE_SIM = "simulate_alarm"
SERVICE_DEL_TEST = "delete_test_alarms"

WRITE_SCHEMA = vol.Schema(
    {vol.Required("setting"): vol.In(sorted(WRITABLE)), vol.Required("value"): vol.Coerce(float)}
)
SIM_SCHEMA = vol.Schema(
    {
        vol.Required("key"): vol.In(sorted(ALARM_KEYS)),
        vol.Optional("active", default=True): cv.boolean,
        vol.Optional("minutes", default=10): vol.All(vol.Coerce(int), vol.Range(min=1, max=120)),
        vol.Optional("notify", default=False): cv.boolean,
    }
)
ACK_SCHEMA = vol.Schema({vol.Optional("key"): cv.string, vol.Optional("id"): vol.Coerce(int)})
CURVE_SCHEMA = vol.Schema(
    {vol.Required("values"): vol.All(cv.ensure_list, [vol.Coerce(float)], vol.Length(min=9, max=9))}
)

SCHEMA = vol.Schema(
    {
        vol.Required("address"): vol.All(vol.Coerce(int), vol.Range(min=0, max=65535)),
        vol.Optional("count", default=1): vol.All(vol.Coerce(int), vol.Range(min=1, max=100)),
        vol.Optional("documented_address", default=True): cv.boolean,
        vol.Optional("bit_register", default=False): cv.boolean,
    }
)


async def _write_raw(data, key: str, pdu: int, raw: int) -> None:
    echoed = await data.client.write_single(data.unit, pdu, raw)
    [back] = await data.client.read_holding(data.unit, pdu, 1)
    if echoed != raw or back != raw:
        raise HomeAssistantError(f"{key}: wrote {raw}, echo {echoed}, read back {back} - check the value on the heat pump")


async def _write_one(data, key: str, value: float) -> dict:
    spec = WRITABLE[key]
    raw = to_raw(spec, value)
    pdu = spec["addr"] + data.offset
    async with data.write_lock:
        await _write_raw(data, key, pdu, raw)
    return {"setting": key, "pdu_address": pdu, "raw": raw, "value": from_raw(spec, raw)}


async def _write_enum(data, key: str, raw: int) -> dict:
    pdu = SELECTABLE[key] + data.offset
    async with data.write_lock:
        await _write_raw(data, key, pdu, raw)
    return {"setting": key, "pdu_address": pdu, "raw": raw}


async def _write_bit(data, key: str, on: bool) -> dict:
    """Read-modify-write of one bit; only that bit may differ from what was read just before."""
    addr, bit = BITS[key]
    pdu = addr + data.bit_offset
    async with data.write_lock:
        [cur] = await data.client.read_holding(data.unit, pdu, 1)
        new = (cur | (1 << bit)) if on else (cur & ~(1 << bit) & 0xFFFF)
        if new != cur:
            await _write_raw(data, key, pdu, new)
    return {"setting": key, "pdu_address": pdu, "before": cur, "after": new}


async def _write_field(data, key: str, value: int) -> dict:
    """Read-modify-write of a multi-bit field; the other bits of the word stay exactly as they were read."""
    addr, shift, width = BITFIELDS[key]
    if not 0 <= value < (1 << width):
        raise ValueError(f"{key}: {value} does not fit in {width} bits")
    pdu = addr + data.bit_offset
    mask = ((1 << width) - 1) << shift
    async with data.write_lock:
        [cur] = await data.client.read_holding(data.unit, pdu, 1)
        new = (cur & ~mask & 0xFFFF) | (value << shift)
        if new != cur:
            await _write_raw(data, key, pdu, new)
    return {"setting": key, "pdu_address": pdu, "before": cur, "after": new}


def _loaded(hass: HomeAssistant):
    entries = list(hass.config_entries.async_loaded_entries(DOMAIN))
    if not entries:
        raise HomeAssistantError("The IGLU Modbus integration is not loaded")
    data = entries[0].runtime_data
    if not data.allow_write:
        raise HomeAssistantError("Controls are locked. Unlock 'Control access' first.")
    return data


def async_register_services(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, SERVICE_READ):
        return

    async def _write(call: ServiceCall) -> ServiceResponse:
        data = _loaded(hass)
        try:
            res = await _write_one(data, call.data["setting"], call.data["value"])
        except ValueError as err:
            raise HomeAssistantError(str(err)) from err
        except ModbusError as err:
            raise HomeAssistantError(str(err)) from err
        await data.coordinators["settings"].async_request_refresh()
        return res

    async def _curve(call: ServiceCall) -> ServiceResponse:
        data = _loaded(hass)
        values = call.data["values"]
        for key, v in zip(CURVE_KEYS, values):  # validate everything first, write nothing if one value is bad
            try:
                to_raw(WRITABLE[key], v)
            except ValueError as err:
                raise HomeAssistantError(f"{key}: {err}") from err
        results = []
        try:
            for key, v in zip(CURVE_KEYS, values):
                results.append(await _write_one(data, key, v))
        except ModbusError as err:
            raise HomeAssistantError(f"Write stopped after {len(results)} points: {err}") from err
        await data.coordinators["settings"].async_request_refresh()
        return {"written": results}

    async def _read(call: ServiceCall) -> ServiceResponse:
        entries = [e for e in hass.config_entries.async_loaded_entries(DOMAIN)]
        if not entries:
            raise HomeAssistantError("The IGLU Modbus integration is not loaded")
        data = entries[0].runtime_data
        addr = call.data["address"]
        off = data.bit_offset if call.data["bit_register"] else data.offset
        pdu = addr + off if call.data["documented_address"] else addr
        try:
            words = await data.client.read_holding(data.unit, pdu, call.data["count"])
        except ModbusError as err:
            raise HomeAssistantError(str(err)) from err
        return {
            "pdu_address": pdu,
            "values": words,
            "signed": [w - 0x10000 if w >= 0x8000 else w for w in words],
            "bits": [format(w, "016b") for w in words],
            "word_order": data.word_order.active,
        }

    async def _ack(call: ServiceCall) -> None:
        # only marks entries as checked in Home Assistant: no pump access, so no lock is needed
        entries = [e for e in hass.config_entries.async_entries(DOMAIN) if getattr(e, "runtime_data", None) is not None]
        if not entries or entries[0].runtime_data.alarms is None:
            raise HomeAssistantError("The alarm log is not available")
        entries[0].runtime_data.alarms.acknowledge(call.data.get("key"), call.data.get("id"))

    sim_timers: dict[str, object] = {}

    async def _sim(call: ServiceCall) -> None:
        """Test alarm: the value is overridden inside Home Assistant only. Nothing is read from or written to the pump."""
        entries = [e for e in hass.config_entries.async_entries(DOMAIN) if getattr(e, "runtime_data", None) is not None]
        if not entries:
            raise HomeAssistantError("The IGLU Modbus integration is not loaded")
        coord = entries[0].runtime_data.coordinators["fast"]
        key, active = call.data["key"], call.data["active"]

        @callback
        def _apply(on: bool) -> None:
            if on:
                coord.overrides[key] = True
            else:
                coord.overrides.pop(key, None)
            base = dict(coord.data or {})
            base[key] = bool(on)  # until the next real poll (at most one interval)
            base["_sim"] = frozenset(coord.overrides)
            coord.async_set_updated_data(base)

        timer = sim_timers.pop(key, None)
        if timer is not None:
            timer()  # cancel an earlier auto-clear
        notifier = entries[0].runtime_data.alarms.notifier if entries[0].runtime_data.alarms else None
        if notifier is not None:
            (notifier.sim_notify.add if (active and call.data["notify"]) else notifier.sim_notify.discard)(key)
        _apply(active)

        @callback
        def _auto_clear(_now) -> None:
            sim_timers.pop(key, None)
            _apply(False)  # runs in the event loop (a plain lambda would run in an executor thread)

        if active:
            sim_timers[key] = async_call_later(hass, call.data["minutes"] * 60, _auto_clear)

    async def _del_test(call: ServiceCall) -> None:
        """Stop every test alarm and delete only the test entries from the log (HA only, nothing on the pump)."""
        entries = [e for e in hass.config_entries.async_entries(DOMAIN) if getattr(e, "runtime_data", None) is not None]
        if not entries:
            raise HomeAssistantError("The IGLU Modbus integration is not loaded")
        data = entries[0].runtime_data
        for cancel in list(sim_timers.values()):
            cancel()
        sim_timers.clear()
        if data.alarms is not None:
            data.alarms.delete_test()  # first, so the switch-off below does not write "ended" entries
        coord = data.coordinators["fast"]
        if coord.overrides:
            base = dict(coord.data or {})
            for k in coord.overrides:
                base[k] = False  # until the next real poll (at most one interval)
            coord.overrides.clear()
            base["_sim"] = frozenset()
            coord.async_set_updated_data(base)

    hass.services.async_register(DOMAIN, SERVICE_SIM, _sim, schema=SIM_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_DEL_TEST, _del_test)
    hass.services.async_register(DOMAIN, SERVICE_ACK, _ack, schema=ACK_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_READ, _read, schema=SCHEMA, supports_response=SupportsResponse.ONLY)
    hass.services.async_register(DOMAIN, SERVICE_WRITE, _write, schema=WRITE_SCHEMA, supports_response=SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, SERVICE_CURVE, _curve, schema=CURVE_SCHEMA, supports_response=SupportsResponse.OPTIONAL)
