# Removes the optional startup task only; keeps user files and credentials for review.
$ErrorActionPreference = "Stop"
$taskName = "Snapmaker Artisan HA Monitor"
if (Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue) {
    Stop-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$true
}
Write-Host "Review remaining configuration, credential files and HA MQTT entities before deleting the extracted directory."
