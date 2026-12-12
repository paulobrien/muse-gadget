# Composite before scaling and H.264 quantisation. Only the SDK's temporary
# conversion input changes. Keep the export, manifest and account untouched.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Source,
      [Parameter(Mandatory)][string]$Destination,
      [ValidateRange(1,24)][int]$Fps = 16)
$ErrorActionPreference = 'Stop'
$ffmpeg = (Get-Command ffmpeg.exe -CommandType Application).Source
Add-Type -Path (Join-Path $PSScriptRoot "services/animation-creator/converter/AvatarEdges.cs")
[AvatarEdges]::Convert($ffmpeg,$Source,$Destination,$Fps)
