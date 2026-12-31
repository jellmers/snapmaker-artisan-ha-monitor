## 0.2.2-beta
- Optional iOS print notification blueprint (configured in HA Automations, not automatically installed).
- Configurable quiet hours, separate weekday/weekend morning cutoffs, optional daytime Critical Alerts.
- Optional existing notification and print-active helpers, plus individual event toggles.
- Grouped settings and adjustable daytime Critical Alert volumes.
- Improved OrcaSlicer process preset instructions; existing metadata script remains required.
- Monitoring engine, dashboard installer and MQTT setup unchanged. Live blueprint testing pending.

## 0.2.1-beta
- Automatic MQTT credential discovery via Supervisor, with optional manual broker settings.
- Optional creation of a native HA dashboard; uses actual MQTT entity IDs; never replaces existing dashboards.
- Administrative Core API permission for dashboard setup; no direct storage edits.
- Updated setup and upgrade instructions. Offline tests passed; live upgrade pending.

## 0.2.0-beta
- First HA OS App packaging, with MQTT discovery and private runtime settings.
- Configurable printer name, automatic door lighting and brightness.
- Native dashboard template generated from configuration.
- Shared monitor engine with the Windows release.
- Experimental: offline tests only, live installation pending.
