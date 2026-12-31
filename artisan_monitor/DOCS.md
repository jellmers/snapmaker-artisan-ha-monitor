# Snapmaker Artisan Monitor — beta

## Installation
1. Install and start the official Mosquitto App (or another reachable MQTT broker), and set up the MQTT integration in Home Assistant. With automatic mode, no dedicated login or password needs to be entered.
2. Enter the Artisan LAN IP or hostname and chosen printer display name. Leave MQTT connection mode on auto for a Supervisor-provided broker; enter manual credentials only with an external broker. Keep the default topic/device ID unless migrating an existing installation. Enable Create Home Assistant dashboard if desired.
3. Save. Leave automatic door lighting disabled until manual enclosure light control has been verified. The brightness option is a percentage.
4. Stop all other monitors connected to this Artisan (including any Windows scheduled task) and wait until the printer is idle.
5. Start the App. Check its Log tab for successful discovery and an active printer connection. The new MQTT device appears under Settings > Devices & services > MQTT.
6. After testing, enable Start on boot if desired. The App does not start automatically by default.

## Options
- **Printer IP**: LAN address, TCP 8888. Reserve the address on your router.
- **Printer name**: friendly name for HA and the generated dashboard.
- **Device ID / base topic**: stable unique identifiers. Keep them unchanged once installed. Use the same values as your old monitor if intentionally migrating its MQTT identities, and check the retained discovery topics and actual entity IDs.
- **MQTT connection mode**: auto reads registered MQTT connection details from Supervisor; manual accepts a broker address, port (default 1883), username and password. Manual fields are optional in auto mode and any old values are ignored. This beta supports plaintext MQTT on trusted networks only. Never forward printer or MQTT ports to the internet. Never publish credentials or config backups.
- **Create Home Assistant dashboard**: off by default to preserve existing installations. Enable once to create a new native dashboard. Only a missing dashboard is created; a matching name or URL prevents overwriting. The sidebar setting applies only to new dashboards.
- **Automatic Door Light**: off by default. When enabled, opening the door turns on the light if it was off; closing it turns off lighting owned by this feature. Manually enabled lights are not deliberately extinguished. Dashboard switch changes last during the current run; the App's saved option is reapplied on restart.
- **Brightness**: automatic lighting brightness from 1–100%.

## Dashboard

The optional dashboard installer uses Home Assistant Core's WebSocket API through the Supervisor proxy with the App's administrative Core API permission. It checks for an existing matching title or URL, resolves actual MQTT entity IDs (including renamed or migrated entities), then creates and populates a new dashboard. Existing dashboards are left unchanged, including on restart and update. No internal HA storage files are edited. If creation fails, the monitor continues without it. The manifest grants Core API access even when the dashboard option is off; the running monitor does not receive the token in its environment.

The App still writes `artisan_dashboard.generated.yaml` into its own App configuration share as a manual fallback. Create a dashboard, open the Raw configuration editor and paste the file. If HA retained older entity IDs or renamed entities manually, adjust them. If automatic creation created an empty dashboard but failed to save the cards, inspect it and import the YAML or remove it manually before retrying. Remaining print time requires Orca metadata.

## Upgrade from 0.2.0-beta

Update the App while the printer is idle. Preserve device ID and MQTT base topic. Automatic MQTT mode is the new default; previously saved manual credentials are ignored unless manual mode is selected. If automatic MQTT discovery is unavailable, select manual and reuse your previous broker settings. Dashboard creation is disabled by default on upgrade: turn it on only if you want a second or new dashboard. The Windows release is unchanged. Keep it stopped while the App runs.

## Optional printer notifications (iPhone)

Import the optional automation blueprint from the repository and configure it under Settings > Automations & scenes. Choose your printer status entity and phone notification action, quiet hours and optional daytime Critical Alerts. Defaults are 22:00–08:00 weekdays and 22:00–09:30 weekend mornings; all events are silent during quiet hours. Optional existing notification/print-active helpers and individual notification event toggles support migration. Daytime Critical Alert volume sliders and collapsible settings sections make the automation configurable without YAML. Existing automations are not changed by the App. Disable duplicate print-status alerts before enabling the blueprint. See the [notification setup guide](https://github.com/jellmers/snapmaker-artisan-ha-monitor/blob/main/docs/Notifications.md) once this release is published.

## OrcaSlicer (optional)
The repository's `orcaslicer/` folder must be installed on the slicing computer. Follow `docs/OrcaSlicer.md` in the full release. The existing metadata automation can be reused when its MQTT topic matches. Save the post-processing command in the Artisan process preset (not just the open project), and check it when opening older projects or after an Orca upgrade. An experimental Orca plugin is not yet a replacement for this script. The App does not install the metadata automation automatically. Do not share the generated webhook URL or config.

## Rollback / troubleshooting
If the App fails, stop it before starting the previous Windows task. Do not run both monitors at once, or keep boot startup enabled for both. Check MQTT credentials, network connectivity, broker access to discovery and monitor topics, and the App log. An estimate can be unavailable if metadata cannot be matched. The previous 0.2.0 App was live-tested on an Artisan; the new automatic MQTT and dashboard functions were tested offline only. Test the upgrade on an idle printer first.
