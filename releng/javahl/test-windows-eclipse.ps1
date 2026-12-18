# Copyright (c) 2026 udi-subclipse contributors.
# SPDX-License-Identifier: EPL-1.0
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string] $SiteZip,
    [Parameter(Mandatory)][string] $TempDir,
    [Parameter(Mandatory)][string] $LegacySiteZip,
    [Parameter(Mandatory)][string] $EclipseZip,
    [string] $LegacySvnKitRepository,
    [string] $HttpsTools,
    [string] $WindowsFeature = 'jp.updateit.subclipse.javahl.win32.feature.group',
    [string] $JavaHLVersion = '1.15.0'
)
$ErrorActionPreference = 'Stop'
if (-not $env:JAVA_HOME) { throw 'JAVA_HOME must point to a Windows x64 JDK 21.' }
if ($env:OS -ne 'Windows_NT') { throw 'Run on a Windows x64 host.' }

$pythonArgs = @(
    (Join-Path $PSScriptRoot 'test_windows_eclipse.py'),
    '--site', $SiteZip, '--work', $TempDir, '--legacy', $LegacySiteZip,
    '--eclipse', $EclipseZip, '--feature', $WindowsFeature, '--version', $JavaHLVersion
)
if ($LegacySvnKitRepository) {
    $pythonArgs += @('--legacy-svnkit', $LegacySvnKitRepository)
}
if ($HttpsTools) {
    $pythonArgs += @('--https-tools', $HttpsTools)
}
& python @pythonArgs
exit $LASTEXITCODE
