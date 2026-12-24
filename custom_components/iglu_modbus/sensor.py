"""Sensors for IGLU Modbus."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import CONF_HOST, UnitOfEnergy, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import IgluConfigEntry
from .coordinator import IgluCoordinator
from .entity import IgluRegisterEntity, device_info
from .registers import REGISTERS

UNKNOWN = "unknown"


async def async_setup_entry(
    hass: HomeAssistant, entry: IgluConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    # services are registered here (not in __init__.py) so a re-deploy of platform files is enough
    from .services import async_register_services

    async_register_services(hass)
    coords = entry.runtime_data.coordinators
    host = entry.data[CONF_HOST]
    entities: list[SensorEntity] = [
        IgluRegisterSensor(coords[r["group"]], entry.entry_id, host, r) for r in REGISTERS if r["kind"] == "sensor"
    ]
    entities += [IgluCalcSensor(coords, entry.entry_id, host, d) for d in CALC_SENSORS]
    async_add_entities(entities)


class IgluRegisterSensor(IgluRegisterEntity, SensorEntity):
    def __init__(self, coordinator: IgluCoordinator, entry_id: str, host: str, reg: dict[str, Any]) -> None:
        super().__init__(coordinator, entry_id, host, reg, "sensor")
        if reg["enum"]:
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = list(dict.fromkeys([*reg["enum"].values(), UNKNOWN]))
            return
        self._attr_native_unit_of_measurement = reg["unit"]
        if reg["device_class"]:
            self._attr_device_class = SensorDeviceClass(reg["device_class"])
        if reg["state_class"]:
            self._attr_state_class = SensorStateClass(reg["state_class"])
        if reg["precision"] is not None:
            self._attr_suggested_display_precision = reg["precision"]
        if reg["unit"] == "h" and reg["device_class"] == "duration":
            self._attr_suggested_unit_of_measurement = "h"

    @property
    def native_value(self) -> Any:
        value = self._raw
        if value is None:
            return None
        if self.reg["enum"]:
            return self.reg["enum"].get(value, UNKNOWN)
        return value

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        attrs = super().extra_state_attributes
        if self.reg["enum"]:
            attrs["raw_value"] = self._raw
        return attrs


# ---------------------------------------------------------------------------
# calculated sensors


def _d(coords: dict[str, IgluCoordinator], group: str) -> dict[str, Any]:
    return coords[group].data or {}


STATUS_OPTIONS = ["alarm", "defrost", "hot_water", "heating", "cooling", "electric_heater", "standby", "off"]


def _status(c: dict[str, IgluCoordinator]) -> Any:
    f, s = _d(c, "fast"), _d(c, "settings")
    if not f:
        return None
    if f.get("iglu_alarm"):
        return "alarm"
    if s.get("iglu_on") is False:
        return "off"
    if f.get("iglu_defrost"):
        return "defrost"
    if f.get("iglu_compressor_on"):
        if f.get("iglu_hot_water_valve_start"):
            return "hot_water"
        if f.get("iglu_cooling_mode_on") or f.get("iglu_active_cooling_rq"):
            return "cooling"
        return "heating"
    if f.get("iglu_heater_3kw_start") or f.get("iglu_heater_6kw_start"):
        return "electric_heater"
    return "standby"


ALARM_REGS = [r for r in REGISTERS if r["kind"] == "binary" and r["alarm"]]


def _active(level: str) -> Callable[[dict[str, IgluCoordinator]], Any]:
    def f(c: dict[str, IgluCoordinator]) -> Any:
        d = _d(c, "fast")
        if not d:
            return None
        names = [r["name"] for r in ALARM_REGS if r["alarm"].startswith(level) and d.get(r["key"])]
        if not names:
            return "None"
        text = ", ".join(names)
        return text if len(text) <= 255 else text[:250].rsplit(", ", 1)[0] + " …"

    return f


def _sum(keys: list[str]) -> Callable[[dict[str, IgluCoordinator]], Any]:
    def f(c: dict[str, IgluCoordinator]) -> Any:
        d = _d(c, "counters")
        vals = [d.get(k) for k in keys]
        if any(v is None for v in vals):
            return None
        return round(sum(vals), 1)

    return f


HEAT_KEYS = ["iglu_energy_heating", "iglu_energy_hot_water"]
ELEC_KEYS = ["iglu_electricity_heating", "iglu_electricity_hot_water", "iglu_electricity_heater"]


def _scop(c: dict[str, IgluCoordinator]) -> Any:
    heat, elec = _sum(HEAT_KEYS)(c), _sum(ELEC_KEYS)(c)
    if heat is None or not elec:
        return None
    return round(heat / elec, 2)


def _delta_t(c: dict[str, IgluCoordinator]) -> Any:
    d = _d(c, "fast")
    out, inn = d.get("iglu_water_out_t"), d.get("iglu_water_in_t")
    if out is None or inn is None:
        return None
    return round(out - inn, 1)


@dataclass(frozen=True)
class CalcDescription:
    key: str
    name: str
    func: Callable[[dict[str, IgluCoordinator]], Any]
    groups: tuple[str, ...]
    unit: str | None = None
    device_class: SensorDeviceClass | None = None
    state_class: SensorStateClass | None = None
    precision: int | None = None
    options: list[str] | None = None
    icon: str | None = None


CALC_SENSORS = [
    CalcDescription("iglu_status", "Operating status", _status, ("fast", "settings"),
                    device_class=SensorDeviceClass.ENUM, options=STATUS_OPTIONS, icon="mdi:heat-pump"),
    CalcDescription("iglu_active_alarms", "Active alarms", _active("Alarm"), ("fast",), icon="mdi:alert"),
    CalcDescription("iglu_active_warnings", "Active warnings", _active("Warning"), ("fast",), icon="mdi:alert-outline"),
    CalcDescription("iglu_delta_t", "Delta T flow/return", _delta_t, ("fast",), UnitOfTemperature.CELSIUS,
                    None, SensorStateClass.MEASUREMENT, 1, icon="mdi:thermometer-lines"),
    CalcDescription("iglu_heat_produced_total", "Heat produced, total", _sum(HEAT_KEYS), ("counters",),
                    UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING, 1),
    CalcDescription("iglu_electricity_total", "Electricity used, total", _sum(ELEC_KEYS), ("counters",),
                    UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING, 1),
    CalcDescription("iglu_scop_lifetime", "SCOP since start", _scop, ("counters",), None, None,
                    SensorStateClass.MEASUREMENT, 2, icon="mdi:chart-line"),
]


class IgluCalcSensor(CoordinatorEntity[IgluCoordinator], SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coords: dict[str, IgluCoordinator], entry_id: str, host: str, desc: CalcDescription) -> None:
        super().__init__(coords[desc.groups[0]])
        self.coords = coords
        self.desc = desc
        self.entity_id = f"sensor.{desc.key}"
        self._attr_unique_id = f"{entry_id}_{desc.key}"
        self._attr_translation_key = desc.key
        self._attr_device_info = device_info(entry_id, host)
        self._attr_native_unit_of_measurement = desc.unit
        self._attr_device_class = desc.device_class
        self._attr_state_class = desc.state_class
        self._attr_suggested_display_precision = desc.precision
        self._attr_options = desc.options
        self._attr_icon = desc.icon

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        for group in self.desc.groups[1:]:
            self.async_on_remove(self.coords[group].async_add_listener(self._handle_coordinator_update))

    @callback
    def _handle_coordinator_update(self) -> None:
        self.async_write_ha_state()

    @property
    def native_value(self) -> Any:
        return self.desc.func(self.coords)
