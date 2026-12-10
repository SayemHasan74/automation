$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"
if (Get-ScheduledTask -TaskName "GuideForge Bot" -ErrorAction SilentlyContinue) {
    Stop-ScheduledTask -TaskName "GuideForge Bot" -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName "GuideForge Bot" -Confirm:$false
}
Write-Host "Removed GuideForge Bot autostart."
