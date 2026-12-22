# Run from an elevated PowerShell in an extracted release directory.
param([switch]$RegisterStartupTask)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$monitor = Join-Path $root "monitor"
$configPath = Join-Path $monitor "monitor_config.json"
if (Test-Path $configPath) { throw "Existing configuration found. Use a fresh release folder or follow the manual instructions." }
$printerHost = Read-Host "Artisan LAN address"
$mqttHost = Read-Host "MQTT broker LAN address"
$mqttUser = Read-Host "MQTT username"
if (-not $printerHost -or -not $mqttHost -or -not $mqttUser) { throw "All three fields are required" }
$deviceName = Read-Host "Printer display name [Snapmaker Artisan]"
if (-not $deviceName) { $deviceName = "Snapmaker Artisan" }
$autoLight = Read-Host "Enable automatic door lighting? [y/N]"
if ($autoLight -and $autoLight -notmatch '^(y|yes|n|no)$') { throw "Answer yes or no" }
$credential = Get-Credential -UserName $mqttUser -Message "Dedicated MQTT broker account"
$config = @{printer_host=$printerHost; mqtt_host=$mqttHost; mqtt_port=1883; mqtt_username=$credential.UserName; device_name=$deviceName; auto_light_enabled=($autoLight -match "^(y|yes)$"); auto_light_brightness=100; device_id="snapmaker_artisan"; base_topic="snapmaker/artisan"}
$config | ConvertTo-Json | Set-Content -Encoding UTF8 $configPath
$credential | Export-Clixml (Join-Path $monitor "mqtt_credentials.xml")
python -m venv "$root\.venv"
if ($LASTEXITCODE -ne 0) { throw "Python venv creation failed" }
$python = "$root\.venv\Scripts\python.exe"
& $python -m pip install -r "$root\requirements.txt"
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed" }
& $python "$monitor\generate_dashboard.py" --output "$root\homeassistant\dashboard.generated.yaml"
if ($LASTEXITCODE -ne 0) { throw "Dashboard generation failed" }
$env:SNAPMAKER_MQTT_PASSWORD = $credential.GetNetworkCredential().Password
try {
    & $python "$monitor\artisan_discovery.py"
    if ($LASTEXITCODE -ne 0) { throw "MQTT discovery failed" }
} finally {
    Remove-Item Env:\SNAPMAKER_MQTT_PASSWORD -ErrorAction SilentlyContinue
}
if ($RegisterStartupTask) {
    $taskName = "Snapmaker Artisan HA Monitor"
    if (Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue) { throw "Task already exists; not overwritten" }
    $account = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
    $windows = Get-Credential -UserName $account -Message "Windows account password (same account as installer; needed for boot task)"
    if ($windows.UserName -ne $account) { throw "Use the same Windows account; encrypted MQTT credentials are user-bound." }
    $action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -NonInteractive -ExecutionPolicy RemoteSigned -File `"$PSScriptRoot\Start-Monitor.ps1`"" -WorkingDirectory $monitor
    $trigger = New-ScheduledTaskTrigger -AtStartup
    $settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings -User $account -Password $windows.GetNetworkCredential().Password | Out-Null
    Write-Host "Startup task registered, not started. Stop any other Artisan monitor before starting it."
} else {
    Write-Host "Setup finished. Stop any other Artisan monitor before running installation\Start-Monitor.ps1."
}
