# Use the paired device's current avatar. No token arguments, account URLs or firmware changes.
[CmdletBinding()]
param([Parameter(Mandatory)][ValidateSet('Pixel','Clips')][string]$Kind,
      [ValidateSet(160,192,224,240)][int]$Edge = 192,
      [ValidateRange(16,32)][int]$Quality = 20,
      [switch]$SoftBlack,
      [ValidateSet('idle','working','waking','making_something','waiting_for_subagents','milestone_level_up')]
      [string[]]$Clips = @('idle','waking','working'))
$ErrorActionPreference = 'Stop'
$py = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$tool = Join-Path $PSScriptRoot 'avatar_tool.py'
Push-Location $PSScriptRoot
try {
    $port = & $py -c 'from muse_usb import port_name; print(port_name())'
    if ($LASTEXITCODE -or $port -notmatch '^COM\d+$') { throw 'Connect the paired board' }
    $run = Join-Path "$env:LOCALAPPDATA\MuseGadget\Avatars" ("{0}-{1}" -f $Kind,(Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
    $private = New-Item -ItemType Directory -Path $run
    $me = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
    icacls.exe $private.FullName /inheritance:r /grant:r ("{0}:(OI)(CI)F" -f $me) | Out-Null
    if ($LASTEXITCODE) { throw 'Could not protect avatar folder' }
    Write-Output "Private local assets in $run"
    if ($Kind -eq 'Pixel') {
        $pack = Join-Path $run 'avatar.mspix'
        & $py $tool pixel compile-current --port $port --output $pack --profile 96 --colors 32 --remove-white-background
        if ($LASTEXITCODE) { throw 'Pixel conversion failed' }
        & $py $tool pixel install --port $port --no-enable $pack
    } else {
        if ($Clips -notcontains 'idle') { throw 'The SDK requires an idle clip' }
        $pack = Join-Path $run 'avatar.mav'
        & $py $tool clips export --port $port --directory $run --clips @Clips
        if ($LASTEXITCODE) { throw 'Clip export failed' }
        $options = @()
        if ($SoftBlack) { $options += '--soft-black' }
        & $py $tool clips convert @options --directory $run --output $pack --edge $Edge --fps 16 --crf $Quality --clips @Clips
        if ($LASTEXITCODE) { throw 'Clip conversion failed' }
        & $py $tool clips install --port $port $pack
    }
    if ($LASTEXITCODE) { throw 'Pack installation failed' }
} finally { Pop-Location }
