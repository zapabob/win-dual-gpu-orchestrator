<#
.SYNOPSIS
Apply Windows global DirectX optimizations (Windowed Game Optimizations + VRR),
per-app GPU assignments (VRChat/SteamVR/Virtual Desktop/Blender -> Primary GPU,
OBS Studio -> Secondary GPU), and persistent CUDA/Strata user environment variables.
#>
[CmdletBinding()]
param(
    [switch]$SkipEnvVars
)

$ErrorActionPreference = 'Stop'

if (-not $SkipEnvVars) {
    $envMap = @{
        'CUDA_DEVICE_ORDER'       = 'PCI_BUS_ID'
        'STRATA_PHOTON_KV'        = '1'
        'STRATA_HP_LIGHTCONE'     = '1'
        'STRATA_HP_RESIDUAL'      = '1'
        'STRATA_GDN_STRICT_FP32'  = '1'
        'HF_XET_HIGH_PERFORMANCE' = '1'
    }
    foreach ($kv in $envMap.GetEnumerator()) {
        [Environment]::SetEnvironmentVariable($kv.Key, $kv.Value, 'User')
    }
    Write-Output 'Updated persistent User environment variables for PCI_BUS_ID & Strata v0.11.22 defaults.'
}

$regPath = 'HKCU:\Software\Microsoft\DirectX\UserGpuPreferences'
if (-not (Test-Path $regPath)) {
    New-Item -Path $regPath -Force | Out-Null
}

Set-ItemProperty -Path $regPath -Name 'DirectXUserGlobalSettings' -Value 'SwapEffectUpgradeEnable=1;VRROptimizeEnable=1;' -Type String

$primaryExes = @(
    'C:\Program Files (x86)\Steam\steamapps\common\VRChat\VRChat.exe',
    'C:\Program Files (x86)\Steam\steamapps\common\SteamVR\bin\win64\vrcompositor.exe',
    'C:\Program Files (x86)\Steam\steamapps\common\SteamVR\bin\win64\vrserver.exe',
    'C:\Program Files\Virtual Desktop Streamer\VirtualDesktop.Streamer.exe',
    'C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe'
)

$secondaryExes = @(
    'C:\Program Files (x86)\Steam\steamapps\common\OBS Studio\bin\64bit\obs64.exe',
    'C:\Program Files\obs-studio\bin\64bit\obs64.exe'
)

foreach ($exe in $primaryExes) {
    if (Test-Path -LiteralPath $exe) {
        Set-ItemProperty -Path $regPath -Name $exe -Value 'GpuPreference=2;' -Type String
        Write-Output "Assigned Primary GPU (GpuPreference=2): $exe"
    }
}

foreach ($exe in $secondaryExes) {
    if (Test-Path -LiteralPath $exe) {
        Set-ItemProperty -Path $regPath -Name $exe -Value 'GpuPreference=1;' -Type String
        Write-Output "Assigned Secondary GPU (GpuPreference=1): $exe"
    }
}
