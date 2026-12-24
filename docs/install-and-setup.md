# Install and set up

## 1. Enable Modbus on the pump

See [enable-modbus.md](enable-modbus.md). Only one Modbus client may be connected to the pump at a time.

## 2. Install

### Manual
1. Copy the folder `custom_components/iglu_modbus` into the `custom_components` folder of your Home Assistant configuration.
2. Restart Home Assistant.

### Marketplace / HACS
The repository is private for now, so use the manual install above. Installing through the Home Assistant Marketplace (or HACS on versions before 2026.11) will be described when the repository is public.

## 3. Add the integration

Add the integration *IGLU Modbus* (the entry point in the Home Assistant UI differs between versions; it is the same place as for any other integration) and enter the pump's IP address, port (default 11502) and Modbus id (default 3).

## 4. Add the dashboard

The card is loaded automatically by the integration. Create a new dashboard with a single view and, in the raw configuration editor, use:

```yaml
views:
  - title: IGLU Modbus
    panel: true
    cards:
      - type: custom:iglu-modbus-card
```

Optional card settings: `title`, `theme` (`auto`, `light`, `dark`).

## After setup

- Settings are read-only until `lock.iglu_control` is unlocked.
- Set a control code and the auto-lock time under the integration's options.
- If the card shows old texts after an update, reload the browser page with Ctrl+F5.
