<#
.SYNOPSIS
Configure Lossless Scaling Dual-GPU Frame Generation to use the secondary GPU
(default: NVIDIA GeForce RTX 3080) while the primary GPU renders games / VRChat.
#>
[CmdletBinding()]
param(
    [string]$SecondaryGpuName = 'NVIDIA GeForce RTX 3080'
)

$ErrorActionPreference = 'Stop'
$lsDir = Join-Path $env:LOCALAPPDATA 'Lossless Scaling'
$settingsPath = Join-Path $lsDir 'Settings.xml'

if (-not (Test-Path $lsDir)) {
    New-Item -Path $lsDir -ItemType Directory -Force | Out-Null
}

if (Test-Path $settingsPath) {
    $backup = "$settingsPath.bak-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
    Copy-Item -LiteralPath $settingsPath -Destination $backup -Force
    [xml]$xml = Get-Content -LiteralPath $settingsPath -Raw -Encoding UTF8
    $node = $xml.SelectSingleNode('//PreferredGPU')
    if ($null -eq $node) {
        $node = $xml.CreateElement('PreferredGPU')
        $xml.DocumentElement.AppendChild($node) | Out-Null
    }
    $node.InnerText = $SecondaryGpuName
    $xml.Save($settingsPath)
    Write-Output "Updated Lossless Scaling Settings.xml -> PreferredGPU=$SecondaryGpuName (backup: $backup)"
} else {
    $preset = @"
<?xml version="1.0" encoding="utf-8"?>
<Settings>
  <PreferredGPU>$SecondaryGpuName</PreferredGPU>
</Settings>
"@
    Set-Content -LiteralPath $settingsPath -Value $preset -Encoding UTF8
    Write-Output "Created Lossless Scaling dual-GPU preset at $settingsPath (PreferredGPU=$SecondaryGpuName)."
    Write-Output "Install Lossless Scaling from Steam (AppID 993090) and select LSFG 3.x + Preferred GPU: $SecondaryGpuName."
}
