Set-Location $PSScriptRoot

@'
import sys, types
if "backports" not in sys.modules:
    pkg = types.ModuleType("backports")
    pkg.__path__ = []
    sys.modules["backports"] = pkg
'@ | Set-Content -Path "hook_backports_rth.py" -Encoding utf8

$iconArgs = @()
if (Test-Path "assets\logo.ico") {
    $iconArgs = @("--icon", "assets\logo.ico")
}

python -m PyInstaller `
  --noconfirm `
  --clean `
  --onefile `
  --noconsole `
  --paths "src" `
  --name "StudyProgressIdentifier" `
  @iconArgs `
  --add-data "ui;ui" `
  --add-data "assets;assets" `
  --collect-data mediapipe `
  --runtime-hook "hook_backports_rth.py" `
  --hidden-import pyttsx3.drivers `
  --hidden-import pyttsx3.drivers.sapi5 `
  --exclude-module tensorflow `
  src\main.py

$buildExit = $LASTEXITCODE
if ($buildExit -ne 0) {
    throw "PyInstaller build failed with exit code $buildExit"
}

$exePath = Join-Path $PSScriptRoot "dist\StudyProgressIdentifier.exe"
if (-not (Test-Path $exePath)) {
    throw "Build finished, but $exePath was not created."
}

$desktop = [Environment]::GetFolderPath("Desktop")
if (-not (Test-Path $desktop)) {
    $desktop = if (Test-Path "$env:USERPROFILE\OneDrive\Desktop") { "$env:USERPROFILE\OneDrive\Desktop" } else { "$env:USERPROFILE\Desktop" }
}
$destination = Join-Path $desktop "StudyProgressIdentifier.exe"
Copy-Item -Path $exePath -Destination $destination -Force -ErrorAction Stop
Write-Host "Built & exported to: $destination" -ForegroundColor Green
