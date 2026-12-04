param([string]$Out = "")
$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent
if (-not $Out) { $Out = Join-Path $repo 'review/runtime-private' }
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$vs = & 'C:/Program Files (x86)/Microsoft Visual Studio/Installer/vswhere.exe' -latest -products '*' -property installationPath
if (-not $vs) { throw 'Visual Studio not found' }
$msvc = Get-ChildItem "$vs/VC/Tools/MSVC" -Directory | Sort-Object Name -Descending | Select-Object -First 1
$kit = 'C:/Program Files (x86)/Windows Kits/10'
$sdk = Get-ChildItem "$kit/Lib" -Directory | Sort-Object Name -Descending | Select-Object -First 1
$oldInclude, $oldLib = $env:INCLUDE, $env:LIB
try {
    $env:INCLUDE = "$($msvc.FullName)/include;$kit/Include/$($sdk.Name)/ucrt;$kit/Include/$($sdk.Name)/shared;$kit/Include/$($sdk.Name)/um"
    $env:LIB = "$($msvc.FullName)/lib/x64;$kit/Lib/$($sdk.Name)/ucrt/x64;$kit/Lib/$($sdk.Name)/um/x64"
    & "$($msvc.FullName)/bin/Hostx64/x64/cl.exe" /nologo /EHsc /std:c++17 /MD /W3 /D_CRT_SECURE_NO_WARNINGS `
        "$PSScriptRoot/s4t_dxgi_shared_roundtrip.cpp" `
        "/Fo:$Out/s4t-dxgi-shared-roundtrip.obj" `
        "/Fe:$Out/s4t-dxgi-shared-roundtrip.exe" `
        /link d3d11.lib dxgi.lib
    if ($LASTEXITCODE -ne 0) { throw "Compiler exit $LASTEXITCODE" }
    Get-FileHash "$Out/s4t-dxgi-shared-roundtrip.exe" -Algorithm SHA256 | Format-List
} finally {
    $env:INCLUDE, $env:LIB = $oldInclude, $oldLib
}
