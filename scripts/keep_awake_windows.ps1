$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"
function Read-AcSeconds([string]$Setting) {
    $Output = & powercfg /query SCHEME_CURRENT SUB_SLEEP $Setting
    if ($LASTEXITCODE -ne 0) { throw "Could not read the current sleep settings. Nothing was changed." }
    $HexValues = [regex]::Matches(($Output -join "`n"), '0x[0-9a-fA-F]+')
    if ($HexValues.Count -lt 2) { throw "Could not identify the plugged-in timeout. Nothing was changed." }
    return [Convert]::ToInt64($HexValues[$HexValues.Count - 2].Value.Substring(2), 16)
}
$SleepBefore = Read-AcSeconds "STANDBYIDLE"
$HibernateBefore = Read-AcSeconds "HIBERNATEIDLE"
Write-Host "This sets plugged-in sleep and hibernation timeouts to never. Battery settings are unchanged."
$Answer = Read-Host "Type YES to apply"
if ($Answer -cne "YES") { Write-Host "No settings changed."; exit 0 }
try {
    powercfg /change standby-timeout-ac 0
    if ($LASTEXITCODE -ne 0) { throw "Could not change the sleep timeout." }
    powercfg /change hibernate-timeout-ac 0
    if ($LASTEXITCODE -ne 0) { throw "Sleep changed, but the hibernation change failed. Use the undo commands below." }
    Write-Host "Changed: standby-timeout-ac 0 and hibernate-timeout-ac 0. Plugged-in sleep and hibernation are now never."
} finally {
    Write-Host "Undo: powercfg /setacvalueindex SCHEME_CURRENT SUB_SLEEP STANDBYIDLE $SleepBefore"
    Write-Host "Undo: powercfg /setacvalueindex SCHEME_CURRENT SUB_SLEEP HIBERNATEIDLE $HibernateBefore"
    Write-Host "Then run: powercfg /setactive SCHEME_CURRENT"
}
