# Snapmaker Artisan Monitor — beta

## Installation
1. Configure the MQTT integration and a dedicated MQTT broker user. The official Mosquitto App is reachable at `core-mosquitto` from other Apps.
2. Enter the Artisan LAN IP or hostname, chosen printer display name, and MQTT credentials on the Configuration tab. Keep the default port and MQTT topic/device ID unless customising an existing deployment.
3. Save. Leave automatic door lighting disabled until manual enclosure light control has been verified. The brightness option is a percentage.
4. Stop all other monitors connected to this Artisan (including any Windows scheduled task) and wait until the printer is idle.
5. Start the App. Check its Log tab for successful discovery and an active printer connection. The new MQTT device appears under Settings > Devices & services > MQTT.
6. After testing, enable Start on boot if desired. The App does not start automatically by default.

## Options
- **Printer IP**: LAN address, TCP 8888. Reserve the address on your router.
- **Printer name**: friendly name for HA and the generated dashboard.
- **Device ID / base topic**: stable unique identifiers. Keep them unchanged once installed. Use the same values as your old monitor if intentionally migrating its MQTT identities, and check the retained discovery topics and actual entity IDs.
- **MQTT broker / port / credentials**: dedicated broker account; connection uses plaintext MQTT and is for trusted networks only. Never forward printer or MQTT ports to the internet. Never publish credentials or config backups.
- **Automatic Door Light**: off by default. When enabled, opening the door turns on the light if it was off; closing it turns off lighting owned by this feature. Manually enabled lights are not deliberately extinguished. Dashboard switch changes last during the current run; the App's saved option is reapplied on restart.
- **Brightness**: automatic lighting brightness from 1–100%.

## Dashboard
The App writes `artisan_dashboard.generated.yaml` into its own App configuration folder (available via the HA Samba app's app configuration share). It is regenerated at each start; place your own edits in the HA dashboard, not this generated file. Create a new dashboard, use the raw YAML configuration editor and paste the generated YAML. If HA retained older entity IDs or you renamed entities manually, adjust those IDs in the YAML. Your existing dashboard does not need replacing if its entity IDs still match. Printer details appear when active; remaining time requires metadata.

## OrcaSlicer (optional)
The repository's `orcaslicer/` folder must be installed on the slicing computer. Follow `docs/OrcaSlicer.md` in the full release. The existing metadata automation can be reused when its MQTT topic matches. This App does not install that automation or dashboard automatically. Do not share the generated webhook URL or config.

## Rollback / troubleshooting
If the App fails, stop it before starting the previous Windows task. Do not run both monitors at once, or keep boot startup enabled for both. Check MQTT credentials, network connectivity, broker access to discovery and monitor topics, and the App log. An estimate can be unavailable if metadata cannot be matched. Existing configurations are not automatically migrated. This beta has not been live-tested inside HA OS; test on an idle printer first.
