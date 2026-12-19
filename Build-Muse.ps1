# Run from PowerShell 7. Live voice gets its own config and binaries.
[CmdletBinding()]
param(
    [switch]$LiveVoice,
    [switch]$Experimental,
    [switch]$Hybrid,
    [switch]$MeasureEcho,
    [ValidateRange(1,10)][int]$AecDelayChunks
)
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
if ($Hybrid) {
    if ($LiveVoice -or $MeasureEcho -or $AecDelayChunks) { throw 'Use -Hybrid on its own.' }
    Write-Warning 'Build only. Booting this image without a BLE proof key can unpair the device and clear saved Wi-Fi. See docs/ble-investigation.md.'
    $Experimental = $true
}
if (($MeasureEcho -and $AecDelayChunks) -or ($LiveVoice -and ($MeasureEcho -or $AecDelayChunks))) {
    throw 'Choose just one voice test profile.'
}
if ($MeasureEcho -or $AecDelayChunks) { $Experimental = $true }
$idf = "$HOME\esp\idf603"
$build = "$HOME/esp/b18" -replace '\\','/'
$defaults = 'sdkconfig.defaults;devices/sdkconfig.muse;devices/sdkconfig.muse-waveshare-s3-18'
$log = Join-Path $PSScriptRoot 'build.log'
if ($LiveVoice -or $Experimental) {
    $profile = if ($Hybrid) { 'dual' } elseif ($MeasureEcho) { 'probe' } elseif ($AecDelayChunks) { "aec$AecDelayChunks" } elseif ($Experimental) { 'exp' } else { 'live' }
    $build += $profile
    $voiceFile = Join-Path $PSScriptRoot 'sdkconfig.live-voice'
    $settings = Get-Content $voiceFile
    if ($Hybrid) {
        # The tap-to-interrupt handler belongs to the Wi-Fi-only UI.
        New-Item -ItemType Directory -Path $build -Force | Out-Null
        $voiceFile = "$build/voice.defaults"
        $settings = $settings | Where-Object { $_ -notmatch '^CONFIG_MUSE_TAP_TO_INTERRUPT=' }
        Set-Content -LiteralPath $voiceFile -Value $settings -Encoding ascii
        $settings += Get-Content "$PSScriptRoot/sdkconfig.hybrid" | Where-Object { $_ -match '^CONFIG_' }
    }
    if ($MeasureEcho -or $AecDelayChunks) {
        # Never change the primary overlay or reuse a different calibration.
        New-Item -ItemType Directory -Path $build -Force | Out-Null
        $voiceFile = "$build/voice.defaults"
        if ($MeasureEcho) {
            $settings += 'CONFIG_MUSE_VOICE_ECHO_PROBE=y'
        } else {
            $settings = $settings -replace '^# CONFIG_MUSE_VOICE_SOFTWARE_AEC is not set$', 'CONFIG_MUSE_VOICE_SOFTWARE_AEC=y'
            $settings += "CONFIG_MUSE_VOICE_AEC_REF_DELAY_CHUNKS=$AecDelayChunks"
        }
        Set-Content -LiteralPath $voiceFile -Value $settings -Encoding ascii
    }
    $defaults += ';' + $voiceFile.Replace('\','/')
    $log = Join-Path $PSScriptRoot 'build-live.log'
    if ($Experimental) {
        $defaults += ';' + (Join-Path $PSScriptRoot 'sdkconfig.avatars').Replace('\','/')
        $log = Join-Path $PSScriptRoot 'build-experimental.log'
        if ($Hybrid) {
            $defaults += ';' + (Join-Path $PSScriptRoot 'sdkconfig.hybrid').Replace('\','/')
            $log = Join-Path $PSScriptRoot 'build-hybrid.log'
        }
        if ($MeasureEcho -or $AecDelayChunks) { $log = Join-Path $PSScriptRoot "build-$profile.log" }
    }
}
if (Test-Path "$build/sdkconfig") {
    if (Select-String -Quiet -Path "$build/sdkconfig" -Pattern '^CONFIG_GADGET_SDK_TOKEN="[^"]+') {
        throw 'Remove the embedded token from the build configuration before building.'
    }
}
# ESP-IDF keeps existing sdkconfig choices even after defaults change.
if (($LiveVoice -or $Experimental) -and (Test-Path "$build/sdkconfig")) {
    $cfgPath = "$build/sdkconfig"
    $cfgText = [IO.File]::ReadAllText($cfgPath)
    $updated = $cfgText
    if (!$Hybrid) { $updated = $cfgText.Replace('# CONFIG_MUSE_TAP_TO_INTERRUPT is not set', 'CONFIG_MUSE_TAP_TO_INTERRUPT=y') }
    if ($Experimental) { $updated = $updated.Replace('# CONFIG_LV_USE_QRCODE is not set', 'CONFIG_LV_USE_QRCODE=y') }
    if ($updated -ne $cfgText) { [IO.File]::WriteAllText($cfgPath, $updated) }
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
        if ($Hybrid -and $cfg -match '^CONFIG_MUSE_(GADGET_BLE_STANDALONE|TAP_TO_INTERRUPT)=y$') { throw 'Unexpected hybrid configuration' }
        if ($Experimental -and !$Hybrid -and ($cfg -notcontains 'CONFIG_MUSE_S3_CONVERSATION=y' -or $cfg -contains 'CONFIG_MUSE_GADGET_BLE_AUDIO=y')) { throw 'Expected Wi-Fi conversation firmware' }
        if ($Experimental) { $settings += Get-Content "$PSScriptRoot/sdkconfig.avatars" }
        if (($cfg -contains 'CONFIG_MUSE_VOICE_ECHO_PROBE=y') -ne [bool]$MeasureEcho) { throw 'Unexpected echo probe config' }
        if ($cfg -match '^CONFIG_GADGET_SDK_TOKEN="[^"]+') { throw 'Unexpected embedded token' }
        foreach ($item in $settings) {
            if ($item -and $cfg -notcontains $item) { throw "Missing setting: $item" }
        }
    }
} finally { Pop-Location }
