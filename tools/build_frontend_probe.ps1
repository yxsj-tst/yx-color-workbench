param([string]$SdkRoot = "$PSScriptRoot/../review/runtime-private/sdk-30", [switch]$TraceOnly)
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
    if ($TraceOnly) {
        & "$($msvc.FullName)/bin/Hostx64/x64/cl.exe" /nologo /MD /W3 /D_CRT_SECURE_NO_WARNINGS "$PSScriptRoot/trace_isolated_obs.c" "/Fo:$out/trace-isolated-obs.obj" "/Fe:$out/trace-isolated-obs.exe" /link dbghelp.lib
        if ($LASTEXITCODE -ne 0) { throw "Compiler exit $LASTEXITCODE" }
        Get-FileHash "$out/trace-isolated-obs.exe" -Algorithm SHA256
        return
    }
    & "$($msvc.FullName)/bin/Hostx64/x64/cl.exe" /nologo /LD /MD /W3 /D_CRT_SECURE_NO_WARNINGS /I "$SdkRoot/libobs" /I "$SdkRoot/UI/obs-frontend-api" "$PSScriptRoot/prototype_frontend_events.c" "/Fo:$out/frontend-probe.obj" "/Fe:$out/p4-context-probe.dll" /link rpcrt4.lib user32.lib bcrypt.lib
    if ($LASTEXITCODE -ne 0) { throw "Compiler exit $LASTEXITCODE" }
    Get-FileHash "$out/p4-context-probe.dll" -Algorithm SHA256
} finally {
    $env:INCLUDE, $env:LIB = $oldInclude, $oldLib
}
