$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$Pythonw = Join-Path $RepoRoot ".venv\Scripts\pythonw.exe"
if (-not (Test-Path $Pythonw)) { throw "Run scripts/setup_windows.ps1 first." }
$RunFile = Join-Path $RepoRoot "run.py"
$Action = New-ScheduledTaskAction -Execute $Pythonw -Argument "`"$RunFile`" bot" -WorkingDirectory $RepoRoot
$Trigger = New-ScheduledTaskTrigger -AtLogOn -User ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name)
$Settings = New-ScheduledTaskSettingsSet -Hidden -RestartCount 99 -RestartInterval (New-TimeSpan -Minutes 1) -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName "GuideForge Bot" -Action $Action -Trigger $Trigger -Settings $Settings -Description "GuideForge owner-controlled video bot" -Force | Out-Null
Write-Host "Installed GuideForge Bot. It starts hidden at your next logon; to start now use Start-ScheduledTask -TaskName 'GuideForge Bot'."
