"""Whitelist of registers the integration may write (v0.2). Ranges are from IGLU-Modbus-registers-8 (Min/Max).

"addr" is the documented address (the integration adds the address offset). Only single 16-bit
word registers with a scale are supported; bit registers (e.g. 300 ON/Comfort/ECO) are not written yet.
"""

from __future__ import annotations

CURVE_KEYS = [
    "iglu_heating_curve_m20", "iglu_heating_curve_m15", "iglu_heating_curve_m10", "iglu_heating_curve_m5",
    "iglu_heating_curve_0", "iglu_heating_curve_p5", "iglu_heating_curve_p10", "iglu_heating_curve_p15",
    "iglu_heating_curve_p20",
]

WRITABLE: dict[str, dict] = {
    **{k: {"addr": 330 + i, "scale": 0.1, "min": 20.0, "max": 50.0, "signed": True} for i, k in enumerate(CURVE_KEYS)},
    "iglu_hot_water_sp": {"addr": 307, "scale": 0.1, "min": 35.0, "max": 65.0, "signed": True},
    "iglu_indoor_sp": {"addr": 308, "scale": 0.1, "min": 14.0, "max": 28.0, "signed": True},
    "iglu_curve_offset": {"addr": 327, "scale": 0.1, "min": -10.0, "max": 10.0, "signed": True},
    "iglu_disinfection_hour": {"addr": 304, "scale": 1, "min": 0, "max": 23, "signed": False, "step": 1},
    "iglu_comfort_t": {"addr": 305, "scale": 0.1, "min": 55.0, "max": 65.0, "signed": True},
    "iglu_eco_t": {"addr": 306, "scale": 0.1, "min": 12.0, "max": 20.0, "signed": True},
    "iglu_summer_t_on": {"addr": 311, "scale": 0.1, "min": 10.0, "max": 25.0, "signed": True},
    "iglu_winter_t_on": {"addr": 312, "scale": 0.1, "min": 5.0, "max": 15.0, "signed": True},
    "iglu_max_boiler_t": {"addr": 364, "scale": 0.1, "min": 40.0, "max": 60.0, "signed": True},
    "iglu_max_water_t": {"addr": 366, "scale": 0.1, "min": 45.0, "max": 75.0, "signed": True},
    "iglu_hot_water_hist": {"addr": 530, "scale": 0.1, "min": 1.0, "max": 6.0, "signed": True, "step": 0.1},
    "iglu_indoor_t_hist": {"addr": 386, "scale": 0.1, "min": 0.5, "max": 1.5, "signed": True, "step": 0.1},
    "iglu_min_pump_speed_winter": {"addr": 363, "scale": 0.1, "min": 20.0, "max": 100.0, "signed": True, "step": 1},
}

# dropdown registers: documented address (options come from registers.py "enum")
SELECTABLE: dict[str, int] = {"iglu_mode": 302, "iglu_disinfection_day": 303}

# dropdown stored in a bit field of a shared word (read-modify-write): key -> (documented address, lowest bit, width)
BITFIELDS: dict[str, tuple[int, int, int]] = {"iglu_heat_type_mode": (317, 0, 4)}

# single bits in register 300 (read-modify-write): key -> (documented address, bit)
BITS: dict[str, tuple[int, int]] = {
    "iglu_on": (300, 0),
    "iglu_comfort": (300, 1),
    "iglu_eco": (300, 2),
    "iglu_hot_water_en": (300, 5),
    "iglu_outdoor_unit_silent_mode_en": (300, 9),
}


def to_raw(spec: dict, value: float) -> int:
    """Validate against the documented range and convert to the unsigned 16-bit register value."""
    if not spec["min"] <= value <= spec["max"]:
        raise ValueError(f"{value} is outside {spec['min']}..{spec['max']}")
    raw = round(value / spec["scale"])
    return raw & 0xFFFF if spec["signed"] else raw


def from_raw(spec: dict, raw: int) -> float:
    if spec["signed"] and raw >= 0x8000:
        raw -= 0x10000
    return round(raw * spec["scale"], 3)
