"""Generate custom_components/iglu_modbus/registers.py from the IGLU register sheet.

Usage:  python gen_spec.py <IGLU-Modbus-registers-8-English.xlsx> <output registers.py>

Do not edit registers.py by hand - change the tables below and re-run.
Addresses in the output are the DOCUMENTED addresses from the sheet; the integration
adds the address offset (default -1, verified with FC3 on 2026-12-10 for 23->22 etc.).
"""

from __future__ import annotations

import pprint
import re
import sys

import openpyxl

# ---------------------------------------------------------------------------
# Danish names (key = sheet "Name"). Anything not listed falls back to the English description.
DA = {
    # alarms / warnings
    "External_Trip": "Ekstern udkobling",
    "In_Pump_Blocked": "Cirkulationspumpe blokeret",
    "In_Pump_Electrical_Error": "Cirkulationspumpe elektrisk fejl",
    "No_Water_Flow": "Intet vandflow",
    "Water_Out_T_Low": "Fremløbstemperatur lav",
    "Water_Flow_Disruption": "Vandflow afbrudt",
    "Parameter_Error": "Konfigurationsfejl",
    "Outdoor_Unit_Error": "Udedel fejl",
    "Outdoor_Unit_Comm_Kit_Error": "Udedel kommunikationskit fejl",
    "Outdoor_Unit_Comm_Error": "Udedel kommunikationsfejl",
    "Hot_Water_Prep_Long": "Varmt vand tager for lang tid",
    "In_Pump_T_High": "Cirkulationspumpe høj temperatur",
    "In_pump_Run_error": "Cirkulationspumpe driftsfejl",
    "Heater_CB_Trip": "Elpatron sikring udløst",
    "Disinfection_Fail": "Legionellasikring mislykkedes",
    "In_Circuit_dT_High": "Delta T indekreds høj",
    "Freeze_Warning": "Frostadvarsel",
    "Water_Out_T_High": "Fremløbstemperatur høj",
    "Water_Out_T_Too_High": "Fremløbstemperatur for høj",
    "Buffer_T_Error": "Buffertank føler fejl",
    "Boiler_T_Error": "Varmtvandsbeholder føler fejl",
    "Indoor_T_Error": "Indetemperatur føler fejl",
    "In_Pump_PWM_Error": "Cirkulationspumpe PWM fejl",
    "Slave_Master_Comm_Error": "Slave/master kommunikationsfejl",
    "Floor_T_Error": "Gulvføler fejl",
    "Cooling_T_Error": "Køleføler fejl",
    # status
    "Alarm": "Alarm",
    "Warning": "Advarsel",
    "Ready_Ok": "Klar",
    "Winter": "Vintertilstand",
    "Heating_RQ": "Varmebehov",
    "Hot_Water_RQ": "Varmtvandsbehov",
    "Cooling_RQ": "Passiv køling behov",
    "Active_Cooling_RQ": "Aktiv køling behov",
    "Disinfection_On": "Legionellasikring aktiv",
    "Defrost": "Afrimning",
    "Heater_RQ": "Elpatron behov",
    "Emg_Heating_On": "Nødopvarmning elpatron",
    "Not_Enough_Power": "Ikke nok effekt",
    "Four_Way_Valve_On": "4-vejsventil",
    "Flow_Switch_Detected": "Flowafbryder registreret",
    "External_Start_On": "Ekstern start",
    "Low_T_Start": "Lavtemperaturstart",
    "Compressor_On": "Kompressor",
    "Cooling_EN": "Passiv køling aktiveret",
    "Mono_Unit_Refrigerent": "Kølemiddel",
    "Comm_Kit_On": "Kommunikationskit",
    "Heating_Mode_On": "Varmetilstand",
    "Hot_Water_Mode_On": "Varmtvandstilstand",
    "Cooling_Mode_On": "Køletilstand",
    "Outdoor_Unit_Test_Mode": "Udedel testtilstand",
    "Thermal_On": "Termisk drift",
    "Compressor_Deactivated_Due_To_Safety": "Kompressor sikkerhedsstop",
    "In_Pump_Start": "Cirkulationspumpe",
    "Hot_Water_Valve_Start": "Varmtvandsventil",
    "Heater_3kw_Start": "Elpatron 3 kW",
    "Heater_6kw_Start": "Elpatron 6 kW",
    "Buffer_Pump_Start": "Buffertankpumpe",
    "Cooling_Gear_Start": "Passiv køling",
    "Fan_Start": "Udedel ventilator",
    # info
    "SW_Version": "Softwareversion",
    "Extension_Type": "Udvidelseskort",
    "Outdoor_Unit_Comm_Kit_Error_Code": "Kommunikationskit fejlkode",
    "Outdoor_Hour_Avg": "Udetemperatur timegennemsnit",
    "Outdoor_Min_Avg": "Udetemperatur minutgennemsnit",
    "System_type": "Systemtype",
    "Controll_Mode": "Styringstilstand",
    "Outdoor_Unit_Error_Code": "Udedel fejlkode",
    # analog
    "Liquid_Line_T": "Væskeledning temperatur",
    "Refrigenerant_Compressor_T": "Kompressor afgangstemperatur",
    "Refrigenerant_Evaporator_T": "Fordamper temperatur",
    "Top_Shell_T": "Kompressor topskal temperatur",
    "Outdoor_T": "Udetemperatur",
    "Water_Out_T": "Fremløbstemperatur",
    "Water_In_T": "Returtemperatur",
    "Boiler_T": "Varmtvandstemperatur",
    "Buffer_T": "Buffertank temperatur",
    "Indoor_T": "Indetemperatur",
    "Fan1_Speed": "Ventilator 1 hastighed",
    "Cooling_T": "Køletemperatur",
    "Cooling_Mixing_Valve_SP": "Køleblandeventil",
    "EEV_PV": "Ekspansionsventil position",
    "Floor_T": "Gulvtemperatur",
    "In_Pump_SP": "Cirkulationspumpe hastighed",
    "Compressor_SP": "Kompressor modulering",
    "Target_Water_T": "Mål fremløbstemperatur",
    "Current": "Kompressor strøm",
    "Mixing_valve_SP": "Blandeventil",
    "Fan2_Speed": "Ventilator 2 hastighed",
    "Floor_Curve_SP": "Gulv PID setpunkt",
    "Curve_SP": "Varmekurve setpunkt",
    "PID_Indoor_Out": "Indetemperatur PID output",
    "Adaptive_Out": "Adaptiv kurve output",
    "Indoor_dT": "Indetemperatur delta",
    "Last_dT_Water": "Delta T forrige cyklus",
    "Control_On_T": "Styretemperatur start",
    "Control_Off_T": "Styretemperatur stop",
    "Control_PV": "Styretemperatur aktuel",
    "Tp_Min_Cycle_ET": "Min. cyklustimer forløbet",
    "Hours": "Ur timer",
    "Minute": "Ur minutter",
    "Second": "Ur sekunder",
    "Wday": "Ur ugedag",
    # counters
    "Time_In_pump": "Driftstimer cirkulationspumpe",
    "Time_Compressor1": "Driftstimer kompressor",
    "Time_Heater": "Driftstimer elpatron",
    "Time_Operation": "Driftstimer varmepumpe",
    "Energy_Heating": "Varme produceret rumvarme",
    "Electricity_Heating": "Elforbrug rumvarme",
    "Energy_Hot_Water": "Varme produceret varmt vand",
    "Electricity_Hot_Water": "Elforbrug varmt vand",
    "Energy_Cooling": "Kulde produceret",
    "Electricity_Cooling": "Elforbrug køling",
    "Electricity_Heater": "Elforbrug elpatron",
    # power
    "PID_Heater_Out": "Gulv PID output",
    "Power_Compressor": "Kompressor effekt",
    "Power_Electricity": "Eleffekt",
    "Power_Heating": "Varmeeffekt",
    "Power_Heater": "Elpatron effekt",
    "COP": "COP",
    "Slave_Status": "Slavestatus",
    # settings (read only in v0.1)
    "ON": "Varmepumpe tændt",
    "Comfort": "Komforttilstand",
    "ECO": "ECO-tilstand",
    "Hot_Water_En": "Varmt vand aktiveret",
    "External_Start_En": "Ekstern start aktiveret",
    "Active_Cooling_En": "Aktiv køling aktiveret",
    "Adaptive_Set_Curve_2": "Adaptiv korrektionskurve",
    "Outdoor_Unit_Silent_Mode_En": "Udedel lydsvag tilstand",
    "Reset_Alm": "Nulstil alarmer",
    "Mode": "Driftsform",
    "Disinfection_Day": "Legionellasikring dag",
    "Disinfection_Hour": "Legionellasikring time",
    "Comfort_T": "Komforttemperatur setpunkt",
    "Eco_T": "ECO-temperatur setpunkt",
    "Hot_Water_SP": "Varmt vand setpunkt",
    "Indoor_SP": "Indetemperatur setpunkt",
    "Summer_T_On": "Sommertilstand ved udetemp.",
    "Winter_T_On": "Vintertilstand ved udetemp.",
    "Active_Cooling_SP": "Aktiv køling setpunkt",
    "Cooling_On_T": "Køling start temperatur",
    "Cooling_Off_T": "Køling stop temperatur",
    "Heat_Type_Mode": "Varmekilde",
    "Curve_Offset": "Varmekurve forskydning",
    "Max_Boiler_T": "Varmtvandsbeholder maks.",
    "Heater_Power_Used": "Elpatron effekt brugt",
    "Max_Water_T": "Fremløb maks.",
    "Heating_Type": "Varmeanlæg",
    "Heater_Power_Max": "Elpatron effekt maks.",
    "Heating_Power_AW": "Nominel effekt",
    "Hot_Water_Hist": "Varmt vand hysterese",
    "Indoor_T_Hist": "Indetemperatur hysterese",
    "Min_Pump_Speed_Winter": "Min. pumpehastighed vinter",
    "External_Heater_Power": "Ekstern varmekilde effekt",
}
def da(name: str, desc: str | None) -> str:
    m = re.match(r"^(Heating2?|Adaptive)_?Curve_?([+-]?\d+)$", name)
    if m:
        label = {"Heating": "Varmekurve 1", "Heating2": "Varmekurve 2", "Adaptive": "Adaptiv kurve"}[m.group(1)]
        t = int(m.group(2))
        return f"{label} ved {t:+d} °C".replace("+0 ", "0 ")
    m = re.match(r"^Slave_Master_Communication_Error_(\d+)$", name)
    if m:
        return f"Slave/master kommunikationsfejl {int(m.group(1))}"
    text = DA.get(name)
    if text is None:
        text = (desc or name).replace(" --- ", " ").replace("---", "").strip()
        text = text[0].upper() + text[1:]
    return text



# English names (key = sheet "Name"). Anything not listed falls back to the sheet description.
EN = {
    "External_Trip": "External trip", "In_Pump_Blocked": "Circulation pump blocked",
    "In_Pump_Electrical_Error": "Circulation pump electrical error", "No_Water_Flow": "No water flow",
    "Water_Out_T_Low": "Flow temperature low", "Water_Flow_Disruption": "Water flow disrupted",
    "Parameter_Error": "Configuration error", "Outdoor_Unit_Error": "Outdoor unit error",
    "Outdoor_Unit_Comm_Kit_Error": "Outdoor unit comm kit error", "Outdoor_Unit_Comm_Error": "Outdoor unit communication error",
    "Hot_Water_Prep_Long": "Hot water preparation takes too long", "In_Pump_T_High": "Circulation pump temperature high",
    "In_pump_Run_error": "Circulation pump run error", "Heater_CB_Trip": "Heater breaker tripped",
    "Disinfection_Fail": "Disinfection failed", "In_Circuit_dT_High": "Heating circuit delta T high",
    "Freeze_Warning": "Freeze warning", "Water_Out_T_High": "Flow temperature high",
    "Water_Out_T_Too_High": "Flow temperature too high", "Buffer_T_Error": "Buffer tank sensor error",
    "Boiler_T_Error": "Hot water tank sensor error", "Indoor_T_Error": "Indoor temperature sensor error",
    "In_Pump_PWM_Error": "Circulation pump PWM error", "Slave_Master_Comm_Error": "Slave/master communication error",
    "Floor_T_Error": "Floor sensor error", "Cooling_T_Error": "Cooling sensor error",
    "Alarm": "Alarm", "Warning": "Warning", "Ready_Ok": "Ready", "Winter": "Winter mode",
    "Heating_RQ": "Heating demand", "Hot_Water_RQ": "Hot water demand", "Cooling_RQ": "Passive cooling demand",
    "Active_Cooling_RQ": "Active cooling demand", "Disinfection_On": "Disinfection active", "Defrost": "Defrost",
    "Heater_RQ": "Heater demand", "Emg_Heating_On": "Emergency heating (heater)", "Not_Enough_Power": "Not enough power",
    "Four_Way_Valve_On": "Four-way valve", "Flow_Switch_Detected": "Flow switch detected", "External_Start_On": "External start",
    "Low_T_Start": "Low temperature start", "Compressor_On": "Compressor", "Cooling_EN": "Passive cooling enabled",
    "Mono_Unit_Refrigerent": "Refrigerant", "Comm_Kit_On": "Communication kit", "Heating_Mode_On": "Heating mode",
    "Hot_Water_Mode_On": "Hot water mode", "Cooling_Mode_On": "Cooling mode", "Outdoor_Unit_Test_Mode": "Outdoor unit test mode",
    "Thermal_On": "Thermal operation", "Compressor_Deactivated_Due_To_Safety": "Compressor safety stop",
    "In_Pump_Start": "Circulation pump", "Hot_Water_Valve_Start": "Hot water valve", "Heater_3kw_Start": "Heater 3 kW",
    "Heater_6kw_Start": "Heater 6 kW", "Buffer_Pump_Start": "Buffer tank pump", "Cooling_Gear_Start": "Passive cooling",
    "Fan_Start": "Outdoor fan",
    "SW_Version": "Software version", "Extension_Type": "Expansion board", "Outdoor_Unit_Comm_Kit_Error_Code": "Comm kit error code",
    "Outdoor_Hour_Avg": "Outdoor temperature hourly average", "Outdoor_Min_Avg": "Outdoor temperature minute average",
    "System_type": "System type", "Controll_Mode": "Control mode", "Outdoor_Unit_Error_Code": "Outdoor unit error code",
    "Liquid_Line_T": "Liquid line temperature", "Refrigenerant_Compressor_T": "Compressor discharge temperature",
    "Refrigenerant_Evaporator_T": "Evaporator temperature", "Top_Shell_T": "Compressor top shell temperature",
    "Outdoor_T": "Outdoor temperature", "Water_Out_T": "Flow temperature", "Water_In_T": "Return temperature",
    "Boiler_T": "Hot water temperature", "Buffer_T": "Buffer tank temperature", "Indoor_T": "Indoor temperature",
    "Fan1_Speed": "Fan 1 speed", "Cooling_T": "Cooling temperature", "Cooling_Mixing_Valve_SP": "Cooling mixing valve",
    "EEV_PV": "Expansion valve position", "Floor_T": "Floor temperature", "In_Pump_SP": "Circulation pump speed",
    "Compressor_SP": "Compressor modulation", "Target_Water_T": "Target flow temperature", "Current": "Compressor current",
    "Mixing_valve_SP": "Mixing valve", "Fan2_Speed": "Fan 2 speed", "Floor_Curve_SP": "Floor PID setpoint",
    "Curve_SP": "Heating curve setpoint", "PID_Indoor_Out": "Indoor temperature PID output", "Adaptive_Out": "Adaptive curve output",
    "Indoor_dT": "Indoor temperature delta", "Last_dT_Water": "Delta T previous cycle", "Control_On_T": "Control temperature start",
    "Control_Off_T": "Control temperature stop", "Control_PV": "Control temperature actual",
    "Tp_Min_Cycle_ET": "Minimum cycle time elapsed", "Hours": "Clock hours", "Minute": "Clock minutes",
    "Second": "Clock seconds", "Wday": "Clock weekday",
    "Time_In_pump": "Circulation pump running hours", "Time_Compressor1": "Compressor running hours",
    "Time_Heater": "Heater running hours", "Time_Operation": "Heat pump operating hours",
    "Energy_Heating": "Heat produced, heating", "Electricity_Heating": "Electricity used, heating",
    "Energy_Hot_Water": "Heat produced, hot water", "Electricity_Hot_Water": "Electricity used, hot water",
    "Energy_Cooling": "Cooling produced", "Electricity_Cooling": "Electricity used, cooling",
    "Electricity_Heater": "Electricity used, heater",
    "PID_Heater_Out": "Floor PID output", "Power_Compressor": "Compressor power", "Power_Electricity": "Electric power",
    "Power_Heating": "Heat output", "Power_Heater": "Heater power", "COP": "COP", "Slave_Status": "Slave status",
    "ON": "Heat pump on", "Comfort": "Comfort mode", "ECO": "Away mode", "Hot_Water_En": "Hot water enabled",
    "External_Start_En": "External start enabled", "Active_Cooling_En": "Active cooling enabled",
    "Adaptive_Set_Curve_2": "Adaptive correction curve", "Outdoor_Unit_Silent_Mode_En": "Outdoor unit silent mode",
    "Reset_Alm": "Reset alarms", "Mode": "Operating mode", "Disinfection_Day": "Disinfection day",
    "Disinfection_Hour": "Disinfection hour", "Comfort_T": "Comfort temperature setpoint", "Eco_T": "Away flow setpoint",
    "Hot_Water_SP": "Hot water setpoint", "Indoor_SP": "Indoor temperature setpoint",
    "Summer_T_On": "Summer mode at outdoor temperature", "Winter_T_On": "Winter mode at outdoor temperature",
    "Active_Cooling_SP": "Active cooling setpoint", "Cooling_On_T": "Cooling start temperature",
    "Cooling_Off_T": "Cooling stop temperature", "Heat_Type_Mode": "Heat source", "Curve_Offset": "Heating curve offset",
    "Max_Boiler_T": "Hot water tank maximum", "Heater_Power_Used": "Heater power used", "Max_Water_T": "Maximum flow temperature",
    "Heating_Type": "Heating system", "Heater_Power_Max": "Heater power maximum", "Heating_Power_AW": "Nominal power",
    "Hot_Water_Hist": "Hot water hysteresis", "Indoor_T_Hist": "Indoor temperature hysteresis",
    "Min_Pump_Speed_Winter": "Minimum pump speed, winter", "External_Heater_Power": "External heater power",
}


def en(name: str, desc: str | None) -> str:
    m = re.match(r"^(Heating2?|Adaptive)_?Curve_?([+-]?\d+)$", name)
    if m:
        label = {"Heating": "Heating curve 1", "Heating2": "Heating curve 2", "Adaptive": "Adaptive curve"}[m.group(1)]
        t = int(m.group(2))
        return f"{label} at {t:+d} °C".replace("+0 ", "0 ")
    m = re.match(r"^Slave_Master_Communication_Error_(\d+)$", name)
    if m:
        return f"Slave/master communication error {int(m.group(1))}"
    text = EN.get(name)
    if text is None:
        text = (desc or name.replace("_", " ")).replace(" --- ", " ").replace("---", "").strip()
        text = text[0].upper() + text[1:]
    return text


# ---------------------------------------------------------------------------
# Extra per-register choices
ENABLED_BY_DEFAULT_OFF = re.compile(
    r"^(Slave_Master_Communication_Error_\d+|Service_.*|Adaptive_Curve.*|Heating2_Curve.*|Hours|Minute|Second|Wday|"
    r"Tp_Min_Cycle_ET|Slave_.*|Ton_Not_Enough_Power_PV|FC_Hist|PID_Indoor_Deadband|In_Circuit_dT_Lim|"
    r"Reset_Alm|Reset_Counters|Indoor_T_HW|No_Indoor_T|External_Trip_EN|Has_.*|Buffer_Tank|Boiler|Active_Cooling|"
    r"Outdoor_Unit_Test_Mode|Comm_Kit_On|Floor_T|Cooling_T|Buffer_T|Cooling_Mixing_Valve_SP|Fan2_Speed|"
    r"Floor_Curve_SP|PID_Heater_Out|Energy_Cooling|Electricity_Cooling|Outdoor_Unit_Comm_Kit_Error_Code|"
    r"Mixing_valve_SP|Extension_Type|Mono_Unit_Refrigerent|System_type|Heating_Power_AW|Heater_Power_Max|"
    r"Max_Boiler_T|Max_Water_T|Min_Pump_Speed_Winter|External_Heater_Power|Indoor_T_Hist|Hot_Water_Hist|"
    r"Cooling_On_T|Cooling_Off_T|Active_Cooling_SP|Summer_T_On|Winter_T_On|Comfort_T|Eco_T|Power_Compressor)$"
)
# enum fields stored as a bit field inside a word: name -> width in bits
BITFIELD_WIDTH = {"System_type": 4, "Controll_Mode": 4, "Heat_Type_Mode": 4, "Mono_Unit_Refrigerent": 1,
                  "Adaptive_Set_Curve_2": 1}
# 32-bit counters (two registers)
U32 = {"Time_In_pump", "Time_Compressor1", "Time_Heater", "Time_Operation", "Energy_Heating",
       "Electricity_Heating", "Energy_Hot_Water", "Electricity_Hot_Water", "Energy_Cooling",
       "Electricity_Cooling", "Electricity_Heater"}

UNIT_MAP = {"°C": "°C", "%": "%", "A": "A", "rpm": "rpm", "kw": "kW", "kwh": "kWh", "h": "h", "s": "s",
            "m": "min", "min": "min", "day": None}
DEVICE_CLASS = {"°C": "temperature", "A": "current", "kW": "power", "kWh": "energy", "h": "duration",
                "s": "duration", "min": "duration"}

TRANSLATE_ENUM = {
    "Water-Water": "Vand-vand", "Air-water split": "Luft-vand split", "Air-water mono": "Luft-vand mono",
    "Air-water split HT": "Luft-vand split HT", "Water Out": "Fremløb", "Water In": "Retur", "Buffer": "Buffertank",
    "Monday": "Mandag", "Tuesday": "Tirsdag", "Wednesday": "Onsdag", "Thursday": "Torsdag", "Friday": "Fredag",
    "Saturday": "Lørdag", "Sunday": "Søndag", "Auto": "Auto", "Summer": "Sommer", "Winter": "Vinter",
    "Compressor and heating elements": "Kompressor og elpatron", "Compressor only": "Kun kompressor",
    "Heating elements only": "Kun elpatron", "Floor": "Gulvvarme", "Radiator": "Radiator", "Mix": "Blandet",
    "Curve1": "Kurve 1", "Curve2": "Kurve 2", "----": "Ingen fejl", "---": "Ingen",
}


def opt_slug(label: str) -> str:
    label = label.strip()
    if set(label) == {"-"}:
        return "no_error" if len(label) == 4 else "none"
    return re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_") or "unknown"


def parse_enum(text: str) -> tuple[dict[int, str], dict[str, str], dict[str, str]]:
    """(raw value -> option key, option key -> English label, option key -> Danish label)"""
    raw_to_key, en_l, da_l = {}, {}, {}
    for part in text.split("/"):
        if ":" not in part:
            continue
        k, v = part.split(":", 1)
        v = v.strip()
        if set(v) == {"-"}:
            v_en = "No error" if len(v) == 4 else "None"
        else:
            v_en = v.replace("_", " ")
        key = opt_slug(v)
        raw_to_key[int(k)] = key
        en_l[key] = v_en
        da_l[key] = TRANSLATE_ENUM.get(v, v_en)
    return raw_to_key, en_l, da_l


def slug(name: str) -> str:
    s = name.lower().replace("+", "p").replace("-", "m")
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return "iglu_" + s


def group_for(addr: int) -> str:
    if addr < 60 or 99 <= addr < 300:
        return "fast"
    if addr < 99:
        return "counters"
    return "settings"


def main(xlsx: str, out: str) -> None:
    ws = openpyxl.load_workbook(xlsx, data_only=True)["Carel Mono"]
    regs = []
    seen = set()
    for row in ws.iter_rows(min_row=2, values_only=True):
        name, rights, addr, bit, scale, unit, _db, _mn, _mx, alarm, desc, dropdown = row[:12]
        if name is None or addr is None:
            continue
        key = slug(name)
        assert key not in seen, key
        seen.add(key)
        unit = UNIT_MAP.get(unit, unit) if unit else None
        scale = float(scale or 1)
        enum, enum_en, enum_da = parse_enum(dropdown) if dropdown else (None, None, None)
        if name in ("Wday", "Disinfection_Hour"):
            unit = None
        if bit is not None and enum is None:
            kind = "binary"
        else:
            kind = "sensor"
        r = {
            "key": key,
            "src": name,
            "name": en(name, desc),
            "addr": int(addr),
            "words": 2 if name in U32 else 1,
            "bit": int(bit) if bit is not None else None,
            "width": BITFIELD_WIDTH.get(name, 1 if bit is not None else 16),
            "scale": scale,
            "signed": unit in ("°C",) or name in ("Indoor_dT", "PID_Indoor_Out", "Curve_Offset"),
            "unit": unit,
            "device_class": DEVICE_CLASS.get(unit) if not enum else "enum",
            "state_class": None,
            "precision": None,
            "enum": enum,
            "enum_en": enum_en,
            "enum_da": enum_da,
            "kind": kind,
            "alarm": (alarm or None),
            "rw": rights == "RW",
            "group": group_for(int(addr)),
            "enabled": not ENABLED_BY_DEFAULT_OFF.match(name),  # documented address 0 is read at PDU 0
            "diagnostic": False,
        }
        if kind == "sensor" and not enum:
            if name in U32 and unit == "kWh":
                r["state_class"] = "total_increasing"
            elif name in U32:
                r["state_class"] = "total_increasing"
            elif r["group"] != "settings" and name not in ("SW_Version", "Hours", "Minute", "Second",
                                                             "Outdoor_Unit_Comm_Kit_Error_Code", "Slave_Status"):
                r["state_class"] = "measurement"
            if scale < 1:
                r["precision"] = {0.1: 1, 0.01: 2, 0.001: 3, 0.0001: 4}.get(scale, 2)
            else:
                r["precision"] = 0
        if name == "SW_Version":
            r["precision"] = 4
            r["device_class"] = None
        if name in ("Outdoor_Unit_Comm_Kit_Error_Code", "Slave_Status", "Extension_Type"):
            r["device_class"] = r["device_class"] if enum else None
        if kind == "binary":
            if alarm:
                r["bdc"] = "problem"
            elif name in ("Compressor_On", "In_Pump_Start", "Fan_Start", "Buffer_Pump_Start", "Heater_3kw_Start",
                          "Heater_6kw_Start", "Defrost", "Hot_Water_Valve_Start", "Cooling_Gear_Start",
                          "Disinfection_On", "Emg_Heating_On"):
                r["bdc"] = "running"
            elif name in ("Alarm", "Warning", "Not_Enough_Power", "Compressor_Deactivated_Due_To_Safety"):
                r["bdc"] = "problem"
            else:
                r["bdc"] = None
        if r["group"] == "settings" or name in ("SW_Version", "Extension_Type", "System_type", "Controll_Mode",
                                                   "Mono_Unit_Refrigerent", "Slave_Status", "Tp_Min_Cycle_ET",
                                                   "Hours", "Minute", "Second", "Wday") or name.startswith(
                                                       "Slave_Master_Communication_Error"):
            r["diagnostic"] = True
        # important settings shown as normal sensors
        if name in ("Hot_Water_SP", "Indoor_SP", "Mode", "ON", "Hot_Water_En", "Curve_Offset", "Heat_Type_Mode",
                    "Outdoor_Unit_Silent_Mode_En", "Comfort", "ECO"):
            r["diagnostic"] = False
        regs.append(r)

    with open(out, "w", encoding="utf-8") as f:
        f.write('"""IGLU Mono 8 (Carel) Modbus registers.\n\nGENERATED by scripts/gen_spec.py from '
                'IGLU-Modbus-registers-8-English.xlsx - do not edit by hand.\n'
                '"addr" is the DOCUMENTED address; the integration adds the address offset (default -1).\n"""\n\n')
        f.write("REGISTERS = " + pprint.pformat(regs, width=120, sort_dicts=False) + "\n")
    print(f"{len(regs)} registers -> {out}")
    by = {}
    for r in regs:
        by.setdefault((r["kind"], r["enabled"]), 0)
        by[(r["kind"], r["enabled"])] += 1
    print(by)

    write_translations(regs, out)


CALC_TR = {
    "iglu_status": ("Operating status", "Driftsstatus",
                    {"alarm": ("Alarm", "Alarm"), "defrost": ("Defrost", "Afrimning"), "hot_water": ("Hot water", "Varmt vand"),
                     "heating": ("Heating", "Opvarmning"), "cooling": ("Cooling", "Køling"),
                     "electric_heater": ("Electric heater", "Elpatron"), "standby": ("Standby", "Standby"), "off": ("Off", "Slukket")}),
    "iglu_active_alarms": ("Active alarms", "Aktive alarmer", None),
    "iglu_active_warnings": ("Active warnings", "Aktive advarsler", None),
    "iglu_delta_t": ("Delta T flow/return", "Delta T fremløb/retur", None),
    "iglu_heat_produced_total": ("Heat produced, total", "Varme produceret i alt", None),
    "iglu_electricity_total": ("Electricity used, total", "Elforbrug i alt", None),
    "iglu_scop_lifetime": ("SCOP since start", "SCOP siden start", None),
}


def write_translations(regs: list, out: str) -> None:
    """Put the entity names (and enum option names) into translations/en.json, da.json and strings.json."""
    import json
    import pathlib

    pkg = pathlib.Path(out).resolve().parent
    ns: dict = {}
    exec((pkg / "writes.py").read_text(encoding="utf-8"), ns)  # WRITABLE, SELECTABLE, BITFIELDS, BITS, CURVE_KEYS
    number_keys = [k for k in ns["WRITABLE"] if k not in ns["CURVE_KEYS"]]
    select_keys = [*ns["SELECTABLE"], *ns["BITFIELDS"]]
    ent = {"en": {}, "da": {}}

    def put(lang: str, platform: str, key: str, name: str, states: dict | None = None) -> None:
        d = {"name": name}
        if states:
            d["state"] = states
        ent[lang].setdefault(platform, {})[key] = d

    for r in regs:
        en_name = r["name"]
        da_name = da(r["src"], None) if r["src"] in DA or re.match(r"^(Heating2?|Adaptive)_?Curve|^Slave_Master_Communication_Error_", r["src"]) else en_name
        platforms = ["sensor"] if r["kind"] == "sensor" else ["binary_sensor"]
        if r["key"] in number_keys:
            platforms.append("number")
        if r["key"] in select_keys:
            platforms.append("select")
        if r["key"] in ns["BITS"]:
            platforms.append("switch")
        for p in platforms:
            st_en = r["enum_en"] if r["enum_en"] and p in ("sensor", "select") else None
            st_da = r["enum_da"] if r["enum_da"] and p in ("sensor", "select") else None
            put("en", p, r["key"], en_name, st_en)
            put("da", p, r["key"], da_name, st_da)
    for key, (n_en, n_da, states) in CALC_TR.items():
        put("en", "sensor", key, n_en, {k: v[0] for k, v in states.items()} if states else None)
        put("da", "sensor", key, n_da, {k: v[1] for k, v in states.items()} if states else None)
    ent["en"]["lock"] = {"iglu_control": {"name": "Control access"}}
    ent["da"]["lock"] = {"iglu_control": {"name": "Adgang til styring"}}
    for lang, fname in (("en", "translations/en.json"), ("da", "translations/da.json")):
        path = pkg / fname
        data = json.loads(path.read_text(encoding="utf-8"))
        data["entity"] = ent[lang]
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if lang == "en":
            (pkg / "strings.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("entity translations written")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
