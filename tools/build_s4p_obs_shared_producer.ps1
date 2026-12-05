param(
    [string]$SdkRoot = "$PSScriptRoot/../review/runtime-private/sdk-30",
    [string]$Out = ""
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent
if (-not $Out) { $Out = Join-Path $repo 'review/runtime-private' }
New-Item -ItemType Directory -Force -Path $Out | Out-Null
if (-not (Test-Path "$SdkRoot/libobs/obs.h")) { throw "OBS SDK headers missing at $SdkRoot" }
$vs = & 'C:/Program Files (x86)/Microsoft Visual Studio/Installer/vswhere.exe' -latest -products '*' -property installationPath
$msvc = Get-ChildItem "$vs/VC/Tools/MSVC" -Directory | Sort-Object Name -Descending | Select-Object -First 1
$kit = 'C:/Program Files (x86)/Windows Kits/10'
$sdk = Get-ChildItem "$kit/Lib" -Directory | Sort-Object Name -Descending | Select-Object -First 1
$oldInclude, $oldLib = $env:INCLUDE, $env:LIB
try {
    $env:INCLUDE = "$($msvc.FullName)/include;$kit/Include/$($sdk.Name)/ucrt;$kit/Include/$($sdk.Name)/shared;$kit/Include/$($sdk.Name)/um"
    $env:LIB = "$($msvc.FullName)/lib/x64;$kit/Lib/$($sdk.Name)/ucrt/x64;$kit/Lib/$($sdk.Name)/um/x64"
    & "$($msvc.FullName)/bin/Hostx64/x64/cl.exe" /nologo /LD /EHsc /std:c++17 /MD /W3 /D_CRT_SECURE_NO_WARNINGS `
        /I "$SdkRoot/libobs" /I "$SdkRoot/UI/obs-frontend-api" `
        "$PSScriptRoot/s4p_obs_shared_producer.cpp" `
        "/Fo:$Out/s4p-obs-shared-producer.obj" `
        "/Fe:$Out/s4p-obs-shared-producer.dll" `
        /link d3d11.lib dxgi.lib user32.lib gdi32.lib
    # OBS symbols resolve at runtime via GetProcAddress (no obs.lib).
    if ($LASTEXITCODE -ne 0) { throw "Compiler exit $LASTEXITCODE" }
    Get-FileHash "$Out/s4p-obs-shared-producer.dll" -Algorithm SHA256 | Format-List
} finally {
    $env:INCLUDE, $env:LIB = $oldInclude, $oldLib
}
