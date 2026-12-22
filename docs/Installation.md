# Installation and configuration

## Prerequisites
- Snapmaker Artisan reachable on TCP 8888; verify the model and reserve its DHCP address. The reference machine uses firmware V2.3.4-0624; other firmware is not verified.
- Home Assistant with MQTT configured, and an MQTT broker reachable on the LAN.
- Python 3.10+ and pip. Windows is the initial target; Linux/macOS foreground instructions are experimental.
- A dedicated MQTT account authorised to publish/subscribe to the monitor's topic tree and publish retained discovery records under homeassistant. Broker ACL syntax depends on broker. No anonymous broker access required.

## Windows automated installation
Use the README instructions. To additionally register a boot-start task, use an elevated PowerShell on the initial install:
```powershell
& .\installation\Install-Windows.ps1 -RegisterStartupTask
```
The installer uses Windows DPAPI via Export-Clixml for the MQTT credential. The scheduled task must run as that same Windows account, on the same machine. It asks separately for that account's Windows password for unattended login. It registers but does not start the task. Once the old monitor is stopped and printer idle:
```powershell
Start-ScheduledTask -TaskName "Snapmaker Artisan HA Monitor"
Get-ScheduledTask -TaskName "Snapmaker Artisan HA Monitor"
Get-Content .\monitor\logs\artisan.log -Tail 10
```
Use the manual setup below if the automated installer cannot finish. An existing configuration is not overwritten. Do not run two monitors with the same device ID or against the same Artisan.

## Manual setup
Copy monitor/monitor_config.example.json to monitor/monitor_config.json and edit:
- printer_host: printer LAN address (port fixed at 8888).
- mqtt_host, mqtt_port, mqtt_username: broker connection.
- device_name, device_id, base_topic: HA identity and MQTT namespace. Default values suit one printer. Changing these on an existing installation creates new discovery entities; do not migrate your live installation without backing it up.
- auto_light_enabled, auto_light_brightness: initial automatic door lighting settings; prior saved lighting switch settings take precedence on Windows.
- MQTT password: SNAPMAKER_MQTT_PASSWORD environment variable or interactive prompt. Never put it in JSON or command-line arguments.

Windows PowerShell, from root:
```powershell
python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
& .\.venv\Scripts\python.exe monitor\artisan_discovery.py
& .\.venv\Scripts\python.exe -u monitor\artisan_mqtt.py
```
For unattended Windows use, create the encrypted credential in monitor/ (same user as startup task):
```powershell
Get-Credential | Export-Clixml .\monitor\mqtt_credentials.xml
& .\installation\Start-Monitor.ps1
```
Enter the dedicated MQTT user as configured in JSON. The startup script logs to monitor/logs/; the direct foreground script logs to console.

Experimental POSIX foreground:
```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python monitor/artisan_discovery.py
.venv/bin/python monitor/artisan_mqtt.py
```
Supply password when prompted. Linux system service and standalone Raspberry Pi packaging remain future work. HA OS App packaging is available as an experimental alternative.

## HA dashboard
After discovery, create a new dashboard in HA, open its raw configuration editor and paste homeassistant/dashboard.generated.yaml (created by the installer), or generate it manually using the command below. Check actual entity IDs in Developer Tools → States. Example IDs assume the configured device ID and fresh discovery; if HA assigned different IDs, adjust them in the YAML. No restart is needed for dashboard-only edits. Optional metadata setup is separate.

For manual installations:
```powershell
& .\.venv\Scripts\python.exe monitor\generate_dashboard.py --output homeassistant/dashboard.generated.yaml
```
Use a new output filename if it already exists.

## Remove
Stop the monitor first. For a Windows boot task, run installation/Uninstall-Windows.ps1. It removes only the new task, not user files. Remove the optional HA package and dashboard, and use your broker's administrative tools to remove only this monitor's retained discovery records if retiring it. Do not clear unrelated MQTT topics. Revoke the dedicated account and delete the exported credentials after review.
