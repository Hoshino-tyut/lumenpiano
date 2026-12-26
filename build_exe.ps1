param([string]$Python = "python")

$ErrorActionPreference = "Stop"
Push-Location -LiteralPath $PSScriptRoot
try {
    & $Python -c "import PyInstaller; assert int(PyInstaller.__version__.split('.')[0]) >= 6"
    if ($LASTEXITCODE -ne 0) {
        throw "Install PyInstaller first with $Python -m pip install 'pyinstaller>=6'"
    }
    & $Python -c "import webview, tinysoundfont, sounddevice, mido, hid, rtmidi, PIL"
    if ($LASTEXITCODE -ne 0) {
        throw "Run $Python -m pip install -r requirements.txt pywebview tinysoundfont sounddevice python-rtmidi"
    }
    & $Python -m PyInstaller --noconfirm --clean LumenPiano.spec
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed." }

    $bundle = Join-Path $PSScriptRoot "dist\LumenPiano"
    New-Item -ItemType Directory -Force -Path "$bundle\soundfonts" | Out-Null
    Copy-Item -LiteralPath "packaging\README.txt" -Destination $bundle
    Write-Host "Portable folder ready at $bundle"
}
finally {
    Pop-Location
}
