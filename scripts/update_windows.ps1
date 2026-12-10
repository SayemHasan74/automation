$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot
& git pull --ff-only
if ($LASTEXITCODE -ne 0) { Write-Host "Update stopped. Resolve local changes or branch divergence, then retry. No stash, reset or force was used."; exit 1 }
$BootstrapPython = Join-Path $RepoRoot ".venv/Scripts/python.exe"
if (-not (Test-Path $BootstrapPython)) { Write-Host "Run scripts/setup_windows.ps1 first."; exit 1 }
$VenvPython = & $BootstrapPython -c 'from guideforge.paths import venv_python; print(venv_python())'
if (-not (Test-Path $VenvPython)) { Write-Host "Run scripts/setup_windows.ps1 first."; exit 1 }
& $VenvPython -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $VenvPython -m pip install -U yt-dlp
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if (Test-Path remotion/package.json) {
    Push-Location remotion
    try {
        if (Test-Path package-lock.json) { & npm ci } else { & npm install }
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        $RemotionCli = & $VenvPython -c 'from guideforge.render import cli_path; print(cli_path())'
        & node $RemotionCli browser ensure
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    } finally { Pop-Location }
}
& $VenvPython run.py db migrate
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $VenvPython run.py doctor
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& git log -5 --oneline
exit $LASTEXITCODE
