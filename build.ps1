# Builds dist\RGB_Hub_Setup_<version>.exe. See "Build it yourself" in README.md.
param(
    # Folder that contains OpenRGB.exe (the official Windows 64-bit build, unpacked)
    [string]$OpenRGBDir = "$PSScriptRoot\openrgb\OpenRGB Windows 64-bit",
    [string]$Iscc,
    [string]$Python = 'py'
)
$ErrorActionPreference = 'Stop'

if (-not (Test-Path "$OpenRGBDir\OpenRGB.exe")) { throw "OpenRGB.exe not found in $OpenRGBDir" }
if (-not $Iscc) {
    $Iscc = "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" |
        Where-Object { Test-Path $_ } | Select-Object -First 1
}
if (-not $Iscc) { throw 'Inno Setup 6 was not found. Pass its ISCC.exe with -Iscc' }

$version = [regex]::Match((Get-Content "$PSScriptRoot\rgb_hub.pyw" -Raw -Encoding UTF8), 'APP_VERSION = "([\d.]+)"').Groups[1].Value
# A short path: PyInstaller output in a deep folder can exceed the Windows path limit
$out = Join-Path $env:TEMP 'rgbhub-build'

Push-Location $PSScriptRoot
try {
    & $Python -m unittest discover tests
    if ($LASTEXITCODE) { throw 'Tests failed' }
    & $Python -m PyInstaller --noconfirm --clean --log-level WARN --windowed --name 'RGB Hub' --icon "$PSScriptRoot\rgbhub.ico" `
        --collect-data customtkinter --exclude-module numpy `
        --distpath "$out\dist" --workpath "$out\work" --specpath $out "$PSScriptRoot\rgb_hub.pyw"
    if ($LASTEXITCODE) { throw 'PyInstaller failed' }
    & $Iscc /Q "/DAppVersion=$version" "/DDistDir=$out\dist\RGB Hub" "/DOpenRGBDir=$OpenRGBDir" installer\RGBHub.iss
    if ($LASTEXITCODE) { throw 'Inno Setup failed' }
} finally {
    Pop-Location
}
Get-Item "$PSScriptRoot\dist\RGB_Hub_Setup_$version.exe" | Select-Object Name, Length
