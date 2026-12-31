# Home Assistant OS App (beta)

This is an alternative to the Windows monitor, not an additional required component. See the [App documentation](../artisan_monitor/DOCS.md) for configuration and testing.

## Local test before GitHub publication
1. Extract the release. In Home Assistant's Samba share for local Apps (traditionally named `addons`), copy the entire `artisan_monitor` directory so its `config.yaml` and Dockerfile are directly inside that directory. Do not copy the complete repository into the local Apps directory.
2. Go to Settings > Apps > App store (or Add-on store on older installations). Refresh the store and locate the local Snapmaker Artisan Monitor.
3. Install the App; Supervisor builds its container locally. Configure its options before starting. Use auto MQTT mode for the official Mosquitto App, or manual mode for an external broker.
4. Disable the live Windows monitor's startup task and stop it while idle; do not delete it. If using existing MQTT entities, check their unique IDs and MQTT base topic against the old monitor before migration.
5. Start the App manually and check logs, telemetry, manual lighting and automatic door lighting. Then try an Orca print.
6. For rollback, stop the App, re-enable the existing Windows task and start it.

## Distribution from GitHub
Add the root repository URL in the App store's custom repositories menu. The App is in the `artisan_monitor/` subdirectory. Windows users can instead download a release ZIP and use the Windows installer. No separate repository is needed. The repository is publicly available at https://github.com/jellmers/snapmaker-artisan-ha-monitor.

## Upgrade
Use the App Store update button when the new version appears. Preserve the device ID, printer address and MQTT topic; automatic MQTT is the default. Enable dashboard creation only if you wish to create a new one. See the App Documentation tab for details.

## Optional features after installation

- [iPhone print notifications and configurable quiet hours](Notifications.md): import the blueprint and select your printer and phone. Existing alerts are left alone.
- [OrcaSlicer job estimates](OrcaSlicer.md): install the matching webhook and save the post-processing command in your Artisan user process preset. This step runs on your slicing computer, even if the monitor runs entirely in HA. A plugin-only setup is not ready yet.

## Development
`monitor/` is canonical for both deployments. Run `python tools/sync_app.py` after changing the shared engine; the App directory contains only the allowlisted code, dependencies, license and template for its Docker build context. Commit both. Do not commit runtime config, credentials, webhook IDs, logs or generated dashboards. Additive tests: `python -m unittest discover -s tests -v`.
