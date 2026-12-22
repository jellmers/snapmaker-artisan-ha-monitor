# Changelog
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
