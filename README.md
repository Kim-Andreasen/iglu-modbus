![Andreasen Studios](docs/branding/GitHub_README_Banner_1280x320.png)
# IGLU Modbus for Home Assistant

A local custom integration for the **IGLU Mono 8** heat pump. It talks to the pump's own Modbus TCP server, so no cloud and no extra gateway are needed.

> Status: version 0.8.2. One heat pump per Home Assistant installation. Developed against one pump (software 4.0218). Not affiliated with IGLU.

![IGLU Modbus dashboard](docs/images/dashboard-overview.png)

## What it reads

- Alarm log: every alarm and warning is logged with the time it came and went, kept in Home Assistant's own storage (survives restarts). The Alarms page has **Check** per entry and **Check all**; this only marks it as seen in Home Assistant and writes nothing to the pump (service `iglu_modbus.acknowledge_alarms`, event `iglu_modbus_alarm` for automations).
- Alarm messages: alarms and warnings are sent as a Home Assistant notification (can be switched off, warnings separately in the integration options; other channels may follow). One message per signal until it is checked (a signal that comes back sends nothing new), alarms are repeated every 12 hours while active and unchecked, warnings only once, nothing is sent when an alarm ends, and **Check** removes the message. Test alarms (`iglu_modbus.simulate_alarm`) are silent unless `notify: true`; `iglu_modbus.delete_test_alarms` removes them and their log entries.
- Status (calculated: alarm, off, defrost, hot water, heating, cooling, electric heater, standby), alarms and warnings, running flags (compressor, defrost, valves, heater stages).
- Temperatures (outdoor, indoor sensor, flow, return, target flow, hot-water tank, refrigerant circuit), compressor setpoint and current.
- Power and energy counters (electricity and heat for heating, hot water and heater), running hours, calculated COP/SCOP.
- Settings (modes, setpoints, heating curve, hot water, disinfection, season limits, heat source).

All register addresses come from the manufacturer's document *IGLU-Modbus-registers-8*. The generated table is in `custom_components/iglu_modbus/registers.py` (see `tools/gen_spec.py`); the document itself is not included.

## Writing to the pump

Writing is off by default. A **lock** entity (`lock.iglu_control`) must be unlocked first; it can be protected by a digits-only code and locks itself again after a set time (default 60 minutes). Only a short whitelist of registers can be written (`writes.py`), each with the min/max from the manufacturer's document. Every write is verified by reading it back.

### Tested controls

All of these were tested by the author on one IGLU Mono 8 (software 4.0218) over Modbus TCP, with the lock unlocked: each change was made from Home Assistant, the integration read the register back and confirmed it, and the heat pump followed. The bit controls are changed with read-modify-write, so the other bits of the word stay as they were read.

| Control | Entity | Register (documented address) | Tested |
|---|---|---|---|
| Heat pump on/off | `switch.iglu_on` | 300, bit 0 | yes |
| Comfort | `switch.iglu_comfort` | 300, bit 1 | yes |
| Away | `switch.iglu_eco` | 300, bit 2 | yes |
| Hot water enabled | `switch.iglu_hot_water_en` | 300, bit 5 | yes |
| Silent outdoor unit | `switch.iglu_outdoor_unit_silent_mode_en` | 300, bit 9 | yes |
| Heat source | `select.iglu_heat_type_mode` | 317, bits 0-3 | yes |

Other models or software versions have not been tested. Please report what you see.

## Dashboard included

The integration ships its own dashboard card, so no extra download is needed. After installing, create a dashboard with one view and one card of type `custom:iglu-modbus-card` (see [docs/install-and-setup.md](docs/install-and-setup.md)). It has an overview with a live schematic of the pump, and pages for heat pump, heating, hot water, energy/COP (with statistics like the IGLU app), alarms and settings. Light and dark follow the Home Assistant theme. Texts are English; Danish is included and follows the Home Assistant language by default. In the integration's setup/options you can pick the card language (Automatic, English or Dansk) so it stays the same on every device.

## Extra features

- Service `iglu_modbus.read_registers`: read raw registers for diagnostics.

## Requirements

- IGLU Mono 8 on the local network with its Modbus TCP server enabled (see [docs/enable-modbus.md](docs/enable-modbus.md)).
- Only **one** Modbus client may be connected to the pump at a time.
- Home Assistant 2026.x (developed on 2026.12).

## Installation

Manual copy, or through the Marketplace (the former HACS, built into Home Assistant 2026.11 and newer; HACS for older versions): see [docs/install-and-setup.md](docs/install-and-setup.md). Step-by-step with screenshots for the pump side: [docs/enable-modbus.md](docs/enable-modbus.md).

## Settings

Host, port (default 11502) and Modbus unit id (default 3) are set when adding the integration. Options: fast poll interval (default 15 s, 60 s is enough for most setups), address offset (default -1), word order for 32-bit counters (automatic), bit-register offset, control code, auto-lock time.

## Notes

- Counters are estimates made by the pump from nominal power, not measurements. A separate electricity meter can give clearly different totals, so treat the pump's COP with care.
- The control code is stored in plain text in the Home Assistant configuration.
- The first alarm word is listed at address 0 in the manufacturer's document. It is read at Modbus address 0 (counting from 1 would give -1, which does not exist). Address 0 answers on the pump and reads 0 while nothing is wrong, but the bits have not been seen set yet, so the six alarms in that word (external trip, circulation pump blocked and electrical error, no water flow, low flow temperature, flow disrupted) are unverified until one occurs.
- If the pump stops answering on its Modbus port after a network outage, restarting the pump's control unit fixed it.
- Entity names and states are translated by Home Assistant (English and Danish). The log and services are English.

## Screenshots

Screenshots show sample data.

| | |
|---|---|
| ![Overview, light theme](docs/images/dashboard-overview-light.png) | ![Heating](docs/images/dashboard-heating.png) |
| ![Energy and COP](docs/images/dashboard-energy.png) | ![Alarms](docs/images/dashboard-alarms.png) |
| ![Settings](docs/images/dashboard-settings.png) | |

## Contact

Mail: [i-modbus@ka-studios.dk](mailto:i-modbus@ka-studios.dk)

## License

GPL-3.0, see [LICENSE](LICENSE).

## Coming from the first draft (`iglu_heatpump`)

The first draft of this integration used the domain `iglu_heatpump`. This version can take over its entities, so entity ids, history and statistics continue. Disable or remove the old integration first, then add *IGLU Modbus*; host, port and options are pre-filled from the old entry. Services are now called `iglu_modbus.*`.
