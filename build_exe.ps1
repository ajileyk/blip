$ErrorActionPreference = "Stop"

$pyInstallerArgs = @(
    "--noconfirm"
    "--onefile"
    "--windowed"
    "--name", "BLIP"
    "--add-data", "blip/gui/web;blip/gui/web"
    "--add-data", "templates;templates"
    "--add-data", "blip/data;blip/data"
)

if (Test-Path "assets") {
    $pyInstallerArgs += @("--add-data", "assets;assets")
}

$pyInstallerArgs += "main.py"

python -m PyInstaller @pyInstallerArgs
