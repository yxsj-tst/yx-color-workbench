param([string]$SdkRoot = "$PSScriptRoot/../review/runtime-private/sdk-30")
$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent
$out = Join-Path $repo 'review/runtime-private'
$vs = & 'C:/Program Files (x86)/Microsoft Visual Studio/Installer/vswhere.exe' -latest -products '*' -property installationPath
$msvc = Get-ChildItem "$vs/VC/Tools/MSVC" -Directory | Sort-Object Name -Descending | Select-Object -First 1
$kit = 'C:/Program Files (x86)/Windows Kits/10'
$sdk = Get-ChildItem "$kit/Lib" -Directory | Sort-Object Name -Descending | Select-Object -First 1
$oldInclude, $oldLib = $env:INCLUDE, $env:LIB
try {
    $env:INCLUDE = "$($msvc.FullName)/include;$kit/Include/$($sdk.Name)/ucrt;$kit/Include/$($sdk.Name)/shared;$kit/Include/$($sdk.Name)/um"
    $env:LIB = "$($msvc.FullName)/lib/x64;$kit/Lib/$($sdk.Name)/ucrt/x64;$kit/Lib/$($sdk.Name)/um/x64"
    & "$($msvc.FullName)/bin/Hostx64/x64/cl.exe" /nologo /LD /EHsc /std:c++17 /MD /W3 /D_CRT_SECURE_NO_WARNINGS /I "$SdkRoot/libobs" /I "$SdkRoot/UI/obs-frontend-api" "$PSScriptRoot/c02_versioned_response_gpu_probe.cpp" "/Fo:$out/c02-versioned-response-gpu.obj" "/Fe:$out/c02-versioned-response-gpu.dll" /link rpcrt4.lib user32.lib bcrypt.lib advapi32.lib
    if ($LASTEXITCODE -ne 0) { throw "Compiler exit $LASTEXITCODE" }
    Get-FileHash "$out/c02-versioned-response-gpu.dll" -Algorithm SHA256
} finally {
    $env:INCLUDE, $env:LIB = $oldInclude, $oldLib
}
