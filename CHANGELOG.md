# Changelog
## v0.2.2-beta
- Added an optional iOS print status notification blueprint with configurable quiet hours and daytime Critical Alerts.
- Added optional existing notification and print-active helpers plus per-event switches.
- Grouped blueprint settings into sections and added adjustable daytime Critical Alert volume sliders.
- Documented persistent OrcaSlicer user process presets and experimental plugin status.
- Existing monitoring engine, MQTT and dashboard installer unchanged.
- 25 offline tests passed; live blueprint and App upgrade validation pending.

## v0.2.1-beta
- Automatic MQTT service discovery and optional manual settings.
- Optional non-overwriting native dashboard creation using the HA Core proxy and actual registry IDs.
- Added one-click repository installation link and upgrade instructions.
- Shared monitoring engine and Windows version unchanged.
- New functionality tested offline, live upgrade pending.

## v0.2.0-beta
- Added HA OS App, local repository metadata, deployment instructions and translated option names.
- Configurable printer display name and automatic door lighting for both installers; generated dashboard names and stable entity IDs.
- Corrected missing MQTT discovery client initialisation in the portable beta.
- Offline tests only; actual HA OS container build and live testing pending.

## v0.1.0-beta (release candidate)
- Consolidated the working Windows monitoring modules and Orca metadata script.
- Centralised host, MQTT identity and discovery configuration; eliminated installation-specific addresses and hardcoded webhook.
- Added local matching webhook generator, native dashboard and setup documentation.
- Preserved modified upstream TCP framing with original MIT notice; disabled demonstration entry point.
- Automatic enclosure lighting defaults disabled on fresh installs.
- Added offline regression tests. Clean Windows startup and live Orca job matching still require user testing.
