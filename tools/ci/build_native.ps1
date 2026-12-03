param(
    [Parameter(Mandatory=$true)][string]$SdkRoot,
    [Parameter(Mandatory=$true)][ValidateSet('30.0.0','33.0.3')][string]$ObsVersion
)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path "$PSScriptRoot/../..").Path
$config = Get-Content "$PSScriptRoot/checks.json" -Raw | ConvertFrom-Json
$expected = $config.sdk_references.$ObsVersion
$sdkSource = (Resolve-Path -LiteralPath $SdkRoot).Path
$sdkChanges = & git -C $sdkSource status --porcelain
if ($LASTEXITCODE -ne 0 -or $sdkChanges) { throw "SDK checkout must be clean" }
$actual = & git -C $sdkSource rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $actual -ne $expected) { throw "SDK commit mismatch for $ObsVersion" }
$frontend = @('UI/obs-frontend-api','frontend/api') | Where-Object { Test-Path -LiteralPath "$sdkSource/$_/obs-frontend-api.h" } | Select-Object -First 1
if (!$frontend) { throw 'Official frontend headers unavailable' }
$out = Join-Path $repo ".ci-output/native/$ObsVersion"
New-Item -ItemType Directory -Force -Path "$out/include" | Out-Null
& cmake "-DSDK_SOURCE=$sdkSource" "-DHEADER_OUTPUT=$out/include" -P "$PSScriptRoot/configure_obs_headers.cmake"
if ($LASTEXITCODE -ne 0) { throw "Official SDK header configuration failed" }
$vs = & 'C:/Program Files (x86)/Microsoft Visual Studio/Installer/vswhere.exe' -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (!$vs) { throw 'MSVC x64 compiler unavailable' }
$msvc = Get-ChildItem "$vs/VC/Tools/MSVC" -Directory | Sort-Object Name -Descending | Select-Object -First 1
$kit = 'C:/Program Files (x86)/Windows Kits/10'
$windowsSdk = Get-ChildItem "$kit/Lib" -Directory | Sort-Object Name -Descending | Select-Object -First 1
$oldInclude, $oldLib = $env:INCLUDE, $env:LIB
try {
    $env:INCLUDE = "$($msvc.FullName)/include;$kit/Include/$($windowsSdk.Name)/ucrt;$kit/Include/$($windowsSdk.Name)/shared;$kit/Include/$($windowsSdk.Name)/um"
    $env:LIB = "$($msvc.FullName)/lib/x64;$kit/Lib/$($windowsSdk.Name)/ucrt/x64;$kit/Lib/$($windowsSdk.Name)/um/x64"
    & "$($msvc.FullName)/bin/Hostx64/x64/cl.exe" /nologo /LD /EHsc /std:c++17 /MD /W3 /D_CRT_SECURE_NO_WARNINGS /I "$out/include" /I "$sdkSource/libobs" /I "$sdkSource/$frontend" "$repo/tools/f03_runtime_gpu_probe.cpp" "/Fo:$out/f03-runtime-gpu.obj" "/Fe:$out/f03-runtime-gpu.dll" /link rpcrt4.lib user32.lib bcrypt.lib advapi32.lib
    if ($LASTEXITCODE -ne 0) { throw "Native compile failed: $LASTEXITCODE" }
    Get-FileHash "$out/f03-runtime-gpu.dll" -Algorithm SHA256
    Write-Output "native_compile: OBS=$ObsVersion SDK=$actual; deployment/runtime=not_run"
} finally {
    $env:INCLUDE, $env:LIB = $oldInclude, $oldLib
}
