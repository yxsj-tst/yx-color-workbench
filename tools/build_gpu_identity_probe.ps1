param([string]$SdkRoot = "$PSScriptRoot/../review/runtime-private/sdk-30", [switch]$FilterChain, [switch]$PersistentChain, [switch]$SettingsChain, [switch]$SettingsPersistence, [switch]$AdmissionGate, [switch]$ExecutionReconcile, [switch]$CommandSave, [switch]$HistoricalQuery, [switch]$NativeWriteGuard, [switch]$NativeBinding)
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
    $source = if ($NativeBinding) { 'c02_native_binding_probe.cpp' } elseif ($NativeWriteGuard) { 'c02_native_write_guard_probe.cpp' } elseif ($HistoricalQuery) { 'gpu_historical_query_probe.cpp' } elseif ($CommandSave) { 'gpu_command_save_probe.cpp' } elseif ($ExecutionReconcile) { 'gpu_execution_reconcile_probe.cpp' } elseif ($AdmissionGate) { 'gpu_admission_gate_probe.cpp' } elseif ($SettingsPersistence) { 'gpu_settings_persistence_probe.cpp' } elseif ($SettingsChain) { 'gpu_settings_chain_probe.cpp' } elseif ($PersistentChain) { 'gpu_persistent_chain_probe.cpp' } elseif ($FilterChain) { 'gpu_filter_chain_probe.cpp' } else { 'gpu_identity_probe.cpp' }
    $binary = if ($NativeBinding) { 'c02-native-binding-probe' } elseif ($NativeWriteGuard) { 'c02-native-write-guard-probe' } elseif ($HistoricalQuery) { 'gpu-historical-query-probe' } elseif ($CommandSave) { 'gpu-command-save-probe' } elseif ($ExecutionReconcile) { 'gpu-execution-reconcile-probe' } elseif ($AdmissionGate) { 'gpu-admission-gate-probe' } elseif ($SettingsPersistence) { 'gpu-settings-persistence-probe' } elseif ($SettingsChain) { 'gpu-settings-chain-probe' } elseif ($PersistentChain) { 'gpu-persistent-chain-probe' } elseif ($FilterChain) { 'gpu-filter-chain-probe' } else { 'gpu-identity-probe' }
    & "$($msvc.FullName)/bin/Hostx64/x64/cl.exe" /nologo /EHsc /std:c++17 /MD /W3 /D_CRT_SECURE_NO_WARNINGS /I "$SdkRoot/libobs" "$PSScriptRoot/$source" "/Fo:$out/$binary.obj" "/Fe:$out/$binary.exe"
    if ($LASTEXITCODE -ne 0) { throw "Compiler exit $LASTEXITCODE" }
    Get-FileHash "$out/$binary.exe" -Algorithm SHA256
} finally { $env:INCLUDE, $env:LIB = $oldInclude, $oldLib }
