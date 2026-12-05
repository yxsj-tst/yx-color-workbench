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
    $cl = "$($msvc.FullName)/bin/Hostx64/x64/cl.exe"
    & $cl /nologo /EHsc /std:c++17 /MD /W3 /D_CRT_SECURE_NO_WARNINGS `
        "$PSScriptRoot/s4p_crossproc_dxgi_producer.cpp" `
        "/Fo:$Out/s4p-crossproc-dxgi-producer.obj" `
        "/Fe:$Out/s4p-crossproc-dxgi-producer.exe" `
        /link d3d11.lib dxgi.lib
    if ($LASTEXITCODE -ne 0) { throw "producer compile failed" }
    & $cl /nologo /EHsc /std:c++17 /MD /W3 /D_CRT_SECURE_NO_WARNINGS `
        "$PSScriptRoot/s4p_crossproc_dxgi_consumer.cpp" `
        "/Fo:$Out/s4p-crossproc-dxgi-consumer.obj" `
        "/Fe:$Out/s4p-crossproc-dxgi-consumer.exe" `
        /link d3d11.lib dxgi.lib
    if ($LASTEXITCODE -ne 0) { throw "consumer compile failed" }
    Get-FileHash "$Out/s4p-crossproc-dxgi-producer.exe","$Out/s4p-crossproc-dxgi-consumer.exe" -Algorithm SHA256
} finally {
    $env:INCLUDE, $env:LIB = $oldInclude, $oldLib
}
