# Snapmaker Artisan HA Monitor

Local Snapmaker Artisan telemetry, enclosure lighting and optional OrcaSlicer job estimates for Home Assistant.

**v0.2.2-beta — experimental HA App; Windows engine unchanged.** Third-party community project, not affiliated with Snapmaker, Home Assistant or OrcaSlicer. Based on a working Windows installation developed on one Artisan. v0.2.0-beta was installed through Home Assistant and delivered live printer telemetry. New automatic setup features in v0.2.1-beta and the optional notification blueprint in v0.2.2-beta have been tested offline only; live upgrade, notification delivery and full print metadata accuracy still need verification.

## Screenshots

### Live print monitoring and temperatures

<p align="center">
  <img src="screenshots/IMG_0829.jpeg" width="45%">
  <img src="screenshots/IMG_0830.jpeg" width="45%">
</p>

### Print and machine diagnostics

<p align="center">
  <img src="screenshots/IMG_0831.jpeg" width="45%">
  <img src="screenshots/IMG_0832.jpeg" width="45%">
</p>

## What it does

- Reads printer status, dual nozzle and bed temperatures, elapsed time, line counter, position and work speed via SACP (TCP 8888).
- Exposes a Home Assistant MQTT device, enclosure door/fan state, lighting brightness and optional automatic door lighting.
- Reports connection and subscription diagnostics; reconnects and rotates local logs.
- Optional OrcaSlicer metadata supplies filename, line count, original estimate and estimated remaining time. A local HA webhook relays metadata to MQTT.
- A native HA dashboard displays print progress while active.
- Optional iPhone print-status notifications with editable quiet hours, daytime Critical Alerts, optional existing helpers, individual event switches and adjustable critical-alert volumes.

No cloud service, printer firmware modification, additional print-control commands or automatic print restart are required. The monitor is not a safety device. Do not rely on it to supervise an unattended printer.

## Architecture

OrcaSlicer → local HA webhook → MQTT → monitor  
Artisan ↔ monitor (SACP) → MQTT → HA dashboard

## Quick start (Home Assistant OS App — recommended)

Run the monitor directly inside Home Assistant OS, including HA OS in a VM. No external monitoring computer is required. The App automatically discovers a Supervisor-provided MQTT broker, and provides settings for printer name, address, automatic door lighting and brightness. Manual MQTT settings remain optional for external brokers. Enable dashboard creation only if you want a new dashboard.

[Add the repository to your Home Assistant App store](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fjellmers%2Fsnapmaker-artisan-ha-monitor).

Follow [Home Assistant App setup](docs/Home-Assistant-App.md). Stop any existing Windows monitor before starting the App. Dashboard creation uses opt-in Core API calls; the App requests administrator-level Core API access even if the option is off. It never edits existing dashboard storage.

## Quick start (Windows)

1. Install Python 3 with pip on your Windows computer. Configure the Home Assistant MQTT integration and a dedicated broker account first.
2. Extract the release into a **new** folder, not an existing running monitor installation. Reserve a stable LAN address for the printer in your router.
3. In PowerShell, from the extracted root, run:
   ```powershell
   & .\installation\Install-Windows.ps1
   ```
   Enter the printer/broker addresses, printer display name, automatic door lighting preference and dedicated MQTT credentials. Default MQTT port 1883. For other ports or custom device IDs use the manual installation guide.
4. Stop any other monitor or slicer connection that conflicts with your printer. Start the monitor while the machine is idle:
   ```powershell
   & .\installation\Start-Monitor.ps1
   ```
5. Find the chosen printer name in HA MQTT devices, then install the optional generated dashboard. Follow [installation instructions](docs/Installation.md) for boot startup and [OrcaSlicer setup](docs/OrcaSlicer.md) for job estimates.

The Windows installer is untested on a clean Windows host. If local script policy blocks it, inspect the files and follow the manual instructions rather than disabling security globally.

## Documentation

- [Home Assistant App setup](docs/Home-Assistant-App.md)
- [Installation and configuration](docs/Installation.md)
- [OrcaSlicer metadata and persistent process preset setup](docs/OrcaSlicer.md)
- [Optional iPhone printer notifications and quiet hours](docs/Notifications.md)
- [Troubleshooting](docs/Troubleshooting.md)
- [Protocol and limitations](docs/SACP-Protocol.md)
- [Release test checklist](docs/Release-checklist.md)

## Security

Use on a trusted LAN only. MQTT on port 1883 is plaintext; this release does not implement TLS. Never expose SACP or MQTT to the internet. Restrict broker account permissions to the relevant topics and protect HA webhook IDs as credentials. Do not commit local JSON settings, encrypted credentials, generated HA package, log files or secrets. Keep automatic lighting disabled until you have verified manual control.

## Credits and licence

Original monitoring integration developed by Jason Ellmers (GitHub: jellmers). Proposed MIT licence for the integration; retain attribution if redistributed.

The vendored SACP implementation is based on [Matthias Pröll's SnapmakerSACP-Python](https://github.com/matze19999/SnapmakerSACP-Python), copyright 2025 Matthias Pröll, MIT. The original licence and README are preserved in the vendored directory. Local changes include exact-length TCP reads and disabling the standalone homing demo. See [CHANGELOG.md](CHANGELOG.md). The installed dependency is Paho MQTT; it is installed separately, not bundled.

Contributions and issue reports welcome once published. Include firmware, OS, a redacted log excerpt and reproduction steps. Never post credentials or a private webhook link.
