param([switch]$WithLocalImages)
$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot
$Python = $null
foreach ($Candidate in @("python", "python3", "python3.14", "python3.13", "python3.12", "python3.11")) {
    $Found = Get-Command $Candidate -ErrorAction SilentlyContinue
    if ($Found) {
        & $Found.Source -c "import sys; sys.exit(sys.version_info < (3, 11))"
        if ($LASTEXITCODE -eq 0) { $Python = $Found; break }
    }
}
if (-not $Python) { Write-Host "winget install Python.Python.3.11"; exit 1 }
$Missing = $false
$Node = Get-Command node -ErrorAction SilentlyContinue
if ($Node) { & $Node.Source -e 'process.exit(Number(process.versions.node.split(".")[0]) < 20 ? 1 : 0)' }
if ((-not $Node) -or $LASTEXITCODE -ne 0) { Write-Host "winget install OpenJS.NodeJS.LTS"; $Missing = $true }
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) { Write-Host "winget install Gyan.FFmpeg"; $Missing = $true }
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { Write-Host "winget install Git.Git"; $Missing = $true }
if ($Missing) { exit 1 }
& $Python.Source -m venv .venv
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$VenvPython = & $Python.Source -c 'from guideforge.paths import venv_python; print(venv_python())'
& $VenvPython -m pip install -r requirements-dev.txt
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $VenvPython -m pip install torch torchvision
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $VenvPython -m pip install -r requirements-depth.txt
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if ($WithLocalImages) {
    $Nvidia = Get-Command nvidia-smi -ErrorAction SilentlyContinue
    if ($Nvidia) {
        $CudaInfo = & $Nvidia.Source
        $Index = "https://download.pytorch.org/whl/cu124"
        if (($CudaInfo -join " ") -match 'CUDA Version:\s*(\d+\.\d+)') {
            if ([version]$Matches[1] -lt [version]"12.4") { $Index = "https://download.pytorch.org/whl/cu121" }
        }
        & $VenvPython -m pip install --upgrade torch torchvision --index-url $Index
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        Add-Content -Path docs/GPU.md -Value "`nOptional local-image CUDA wheel index selected: $Index" -Encoding utf8
    }
    & $VenvPython -m pip install -r requirements-image.txt
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} else {
    Write-Host "Codex image generation is the default. Optional local images: scripts/setup_windows.ps1 -WithLocalImages"
}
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
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
if (-not (Test-Path config/local.json)) { Copy-Item config/local.example.json config/local.json }
& $VenvPython run.py db migrate
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $VenvPython run.py doctor
exit $LASTEXITCODE
