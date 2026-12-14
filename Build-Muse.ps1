# Run from PowerShell 7. Live voice gets its own config and binaries.
[CmdletBinding()]
param([switch]$LiveVoice, [switch]$Experimental)
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$idf = "$HOME\esp\idf603"
$build = "$HOME/esp/b18" -replace '\\','/'
$defaults = 'sdkconfig.defaults;devices/sdkconfig.muse;devices/sdkconfig.muse-waveshare-s3-18'
$log = Join-Path $PSScriptRoot 'build.log'
if ($LiveVoice -or $Experimental) {
    $build += if ($Experimental) { 'exp' } else { 'live' }
    $defaults += ';' + (Join-Path $PSScriptRoot 'sdkconfig.live-voice').Replace('\','/')
    $log = Join-Path $PSScriptRoot 'build-live.log'
    if ($Experimental) {
        $defaults += ';' + (Join-Path $PSScriptRoot 'sdkconfig.avatars').Replace('\','/')
        $log = Join-Path $PSScriptRoot 'build-experimental.log'
    }
}
if (Test-Path "$build/sdkconfig") {
    if (Select-String -Quiet -Path "$build/sdkconfig" -Pattern '^CONFIG_GADGET_SDK_TOKEN="[^"]+') {
        throw 'Remove the embedded token from the build configuration before building.'
    }
}
# ESP-IDF keeps existing sdkconfig choices even after defaults change.
if ($Experimental -and (Test-Path "$build/sdkconfig")) {
    $cfgPath = "$build/sdkconfig"
    $cfgText = [IO.File]::ReadAllText($cfgPath)
    if ($cfgText.Contains('# CONFIG_LV_USE_QRCODE is not set')) {
        [IO.File]::WriteAllText($cfgPath, $cfgText.Replace('# CONFIG_LV_USE_QRCODE is not set', 'CONFIG_LV_USE_QRCODE=y'))
    }
}
Push-Location "$PSScriptRoot\sdk\esp32"
try {
    . "$idf\export.ps1"
    if (!$env:IDF_PATH) { throw 'ESP-IDF activation failed' }
    python "$idf\tools\idf.py" -B $build -DIDF_TARGET=esp32s3 "-DSDKCONFIG=$build/sdkconfig" "-DSDKCONFIG_DEFAULTS=$defaults" build *> $log
    $rc = $LASTEXITCODE
    Get-Content $log -Tail 15
    if ($rc) { throw "Build failed ($rc). See $log" }
    if ($LiveVoice -or $Experimental) {
        $cfg = Get-Content "$build/sdkconfig"
        $settings = Get-Content "$PSScriptRoot/sdkconfig.live-voice"
        if ($Experimental) { $settings += Get-Content "$PSScriptRoot/sdkconfig.avatars" }
        foreach ($item in $settings) {
            if ($item -and $cfg -notcontains $item) { throw "Missing setting: $item" }
        }
    }
} finally { Pop-Location }
