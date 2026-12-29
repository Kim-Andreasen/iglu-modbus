# Install and set up

## 1. Enable Modbus on the pump

See [enable-modbus.md](enable-modbus.md). Only one Modbus client may be connected to the pump at a time.

## 2. Install

### Manual
1. Copy the folder `custom_components/iglu_modbus` into the `custom_components` folder of your Home Assistant configuration.
2. Restart Home Assistant.

### Marketplace (Home Assistant 2026.11 and newer)
Since Home Assistant 2026.11 the former HACS is built in and is called the *Marketplace*.
1. Go to **Settings** > **Marketplace**.
2. Select **Add from link** in the upper-right corner.
3. Under **GitHub link**, enter `Kim-Andreasen/iglu-modbus` and select **Add**. If asked, connect the Marketplace to your GitHub account first (device sign-in, no password is entered in Home Assistant).
4. Open *IGLU Modbus* in the Marketplace and download it.
5. Restart Home Assistant (a repair under **Settings** > **System** > **Repairs** reminds you and can restart it).

The Marketplace can only read public repositories. If the repository is not public, use the manual install above.

### HACS (older Home Assistant versions)
Open HACS, choose *Integrations*, open the menu (top right) > *Custom repositories*, add `https://github.com/Kim-Andreasen/iglu-modbus` with the category *Integration*, then download it and restart Home Assistant.

## 3. Add the integration

Go to **Settings** > **Devices & services**, add the integration *IGLU Modbus* and enter the pump's IP address, port (default 11502) and Modbus id (default 3).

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
