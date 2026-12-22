$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location (Join-Path $root "monitor")
$credential = Import-Clixml ".\mqtt_credentials.xml"
$env:SNAPMAKER_MQTT_PASSWORD = $credential.GetNetworkCredential().Password
try {
    & "$root\.venv\Scripts\python.exe" -u ".\Run-Monitor.py"
    $exitCode = $LASTEXITCODE
} finally {
    Remove-Item Env:\SNAPMAKER_MQTT_PASSWORD -ErrorAction SilentlyContinue
}
exit $exitCode
