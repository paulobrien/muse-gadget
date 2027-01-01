# Run from PowerShell 7. Each board and voice profile gets isolated outputs.
[CmdletBinding()]
param(
    [switch]$LiveVoice,
    [switch]$Experimental,
    [switch]$PublicPreview,
    [switch]$WakeWord,
    [switch]$RoundTermination25,
    [ValidatePattern('^(0|[1-9][0-9]{0,2})\.(0|[1-9][0-9]{0,2})\.(0|[1-9][0-9]{0,2})$')][string]$ReleaseVersion,
    [switch]$Hybrid,
    [switch]$BluetoothVoice,
    [switch]$MeasureEcho,
    [ValidateRange(1,10)][int]$AecDelayChunks,
    [ValidateSet('s3-18','s3-175','s3-175c')][string]$Board = 's3-18'
)
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$Board = $Board.ToLowerInvariant()
if ($BluetoothVoice -and ($Board -notin 's3-18','s3-175c' -or !$Experimental -or !$PublicPreview -or !$WakeWord -or $Hybrid)) {
    throw 'Use -BluetoothVoice with -Experimental -PublicPreview -WakeWord and board s3-18 or s3-175c.'
}
if ($RoundTermination25 -and ($Board -ne 's3-175c' -or !$PublicPreview -or !$WakeWord)) {
    throw 'The guarded 25 mA cutoff requires the signed 1.75C wake build.'
}
if ($Board -ne 's3-18' -and ($MeasureEcho -or $AecDelayChunks)) {
    throw 'Echo calibration profiles are specific to s3-18.'
}
if ($Hybrid) {
    if ($Board -notin 's3-18','s3-175c') { throw 'Hybrid testing requires the 1.8 V2 or the 32 MiB 1.75C.' }
    if ($LiveVoice -or $MeasureEcho -or $AecDelayChunks -or $WakeWord -or $PublicPreview -or $ReleaseVersion) {
        throw 'Hybrid is an isolated build-only profile. Use -Hybrid with -Board only.'
    }
    Write-Warning 'Build only. Completing phone setup replaces the owner and erases local data, including saved notes. See docs/ble-investigation.md.'
    $Experimental = $true
}
if (($MeasureEcho -and $AecDelayChunks) -or ($LiveVoice -and ($MeasureEcho -or $AecDelayChunks))) {
    throw 'Choose just one voice test profile.'
}
if ($MeasureEcho -or $AecDelayChunks) { $Experimental = $true }
$idf = "$HOME\esp\idf603"
$suffix = $Board.Substring(3)
$build = "$HOME/esp/b$suffix" -replace '\\','/'
$defaults = "sdkconfig.defaults;devices/sdkconfig.muse;devices/sdkconfig.muse-waveshare-$Board"
$model = 'CONFIG_MUSE_DEVICE_MODEL_ID="muse-gadget-waveshare-' + $Board + '"'
$flash = if ($Board -eq 's3-175c') { '32MB' } else { '16MB' }
$log = Join-Path $PSScriptRoot 'build.log'
if ($LiveVoice -or $Experimental) {
    $profile = if ($Hybrid) { 'blelab' } elseif ($MeasureEcho) { 'probe' } elseif ($AecDelayChunks) { "aec$AecDelayChunks" } elseif ($Experimental) { 'exp' } else { 'live' }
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
if ($WakeWord -and (!$PublicPreview -or !$Experimental)) { throw 'Use -WakeWord with -Experimental -PublicPreview.' }
$versionArg = @()
if ($ReleaseVersion -and !$PublicPreview) { throw 'Use -ReleaseVersion only with -PublicPreview.' }
if ($PublicPreview) {
    if (!$ReleaseVersion) { throw 'Supply the reviewed numeric -ReleaseVersion X.Y.Z for OTA.' }
    if (git -C "$PSScriptRoot/sdk" status --porcelain) { throw 'Commit SDK changes before a release.' }
    $sha = git -C "$PSScriptRoot/sdk" rev-parse --short=8 HEAD
    if ($LASTEXITCODE -ne 0 -or $sha -notmatch '^[0-9a-f]{8}$') { throw 'Invalid SDK revision.' }
    $versionArg = @("-DPROJECT_VER=$ReleaseVersion+g$sha")
    if ($BluetoothVoice) {
        $defaults += ';' + (Join-Path $PSScriptRoot 'sdkconfig.hybrid').Replace('\','/')
        $defaults += ';' + (Join-Path $PSScriptRoot 'sdkconfig.amoled-fallback').Replace('\','/')
    }
    $defaults += ';' + (Join-Path $PSScriptRoot 'sdkconfig.community').Replace('\','/')
    if (!$Experimental -or $Board -notin 's3-18','s3-175c' -or $Hybrid -or $MeasureEcho -or $AecDelayChunks -or $LiveVoice) {
        throw 'Use -PublicPreview with -Experimental and board s3-18 or s3-175c.'
    }
    if ($WakeWord) {
        $defaults += ';devices/sdkconfig.muse-wakeword;' + (Join-Path $PSScriptRoot 'sdkconfig.hey-muse').Replace('\','/')
    }
    # IDF remaps __FILE__ under the source root, including generated dependencies.
    # Keep this separate from the local build used for identical-app reinstalls.
    $folder = if ($Board -eq 's3-175c') { 'build-pc' } else { 'build-pub' }
    if ($BluetoothVoice) { $folder = if ($Board -eq 's3-175c') { 'build-bt175c' } else { 'build-bt18' } }
    if ($RoundTermination25) {
        if (!$BluetoothVoice) { $folder = 'build-iterm' }
        $defaults += ';' + (Join-Path $PSScriptRoot 'sdkconfig.round-iterm').Replace('\','/')
    }
    $build = "$PSScriptRoot/sdk/esp32/$folder".Replace('\','/')
    $log = Join-Path $PSScriptRoot $(if ($BluetoothVoice) { "$folder.log" } else { 'build-public.log' })
}
if (Test-Path "$build/sdkconfig") {
    if ((Get-Content "$build/sdkconfig") -notcontains $model) { throw "Build directory belongs to a different board: $build" }
    if (Select-String -Quiet -Path "$build/sdkconfig" -Pattern '^CONFIG_GADGET_SDK_TOKEN="[^"]+') {
        throw 'Remove the embedded token from the build configuration before building.'
    }
}
if ($Board -ne 's3-18') {
    $log = [IO.Path]::ChangeExtension($log, "$Board.log")
}
# ESP-IDF keeps existing sdkconfig choices even after defaults change.
if (($LiveVoice -or $Experimental) -and (Test-Path "$build/sdkconfig")) {
    $cfgPath = "$build/sdkconfig"
    $cfgText = [IO.File]::ReadAllText($cfgPath)
    $updated = $cfgText
    if ($Hybrid -or $BluetoothVoice) {
        # Reusing an earlier lab directory must also update the Kconfig choice.
        $updated = $updated -replace '(?m)^(?:# )?CONFIG_MUSE_GADGET_BLE_ROUTE_(?:AUTO|BLE_ONLY|WIFI_ONLY|WIFI_FIRST)(?:=| ).*\n?', ''
        $updated = $updated.TrimEnd() + "`nCONFIG_MUSE_GADGET_BLE_ROUTE_WIFI_FIRST=y`n"
    }
    if ($BluetoothVoice) {
        $updated = $updated.Replace('CONFIG_MUSE_SQUARE_BT_VOICE=', 'CONFIG_MUSE_AMOLED_BT_VOICE=')
        $updated = $updated.Replace('# CONFIG_MUSE_HATCH_COMPACT_BUFFERS is not set', 'CONFIG_MUSE_HATCH_COMPACT_BUFFERS=y')
    }
    if ($PublicPreview) {
        # IDF retains explicit choices from the previous build across overlays.
        $updated = $updated -replace '(?m)^(?:# )?CONFIG_(MUSE_WAKEWORD_ENABLE|MUSE_WAKEWORD_STARTS_CALL|MUSE_WAKEWORD_EXECUTORCH|SPIRAM_MALLOC_ALWAYSINTERNAL|ET_OPTIMIZE_SIZE|ET_ENABLE_LOGGING|ESPNN_DELEGATE_CONSTANTS_TO_PSRAM)(?:=| ).*\n?', ''
        if ($WakeWord) {
            $updated += "`nCONFIG_MUSE_WAKEWORD_ENABLE=y`nCONFIG_MUSE_WAKEWORD_STARTS_CALL=y`nCONFIG_SPIRAM_MALLOC_ALWAYSINTERNAL=64`n"
        } else {
            $updated += "`n# CONFIG_MUSE_WAKEWORD_ENABLE is not set`nCONFIG_SPIRAM_MALLOC_ALWAYSINTERNAL=1024`n"
        }
        $updated = $updated -replace '(?m)^(?:# )?CONFIG_(MUSE_COMMUNITY_OTA|SECURE_BOOT_BUILD_SIGNED_BINARIES|SECURE_BOOT_SIGNING_KEY)(?:=| ).*\n?', ''
        $updated += "`nCONFIG_MUSE_COMMUNITY_OTA=y`n# CONFIG_SECURE_BOOT_BUILD_SIGNED_BINARIES is not set`n"
    }
    $updated = $updated.Replace('# CONFIG_MUSE_ENHANCED_UI is not set', 'CONFIG_MUSE_ENHANCED_UI=y')
    if (!$Hybrid) { $updated = $updated.Replace('# CONFIG_MUSE_TAP_TO_INTERRUPT is not set', 'CONFIG_MUSE_TAP_TO_INTERRUPT=y') }
    if ($Experimental) {
        foreach ($key in 'LV_USE_QRCODE','MUSE_UI_THEME','MUSE_OUTFIT_COLORS') {
            $updated = $updated.Replace("# CONFIG_$key is not set", "CONFIG_$key=y")
        }
    }
    if ($updated -ne $cfgText) { [IO.File]::WriteAllText($cfgPath, $updated) }
}
Push-Location "$PSScriptRoot\sdk\esp32"
try {
    # ESP-IDF maintains a single component tree per project, even with -B.
    # On a model change restore the matching BSP before Ninja sees stale paths.
    $bsp = 'waveshare/esp32_s3_touch_amoled_1_' + $suffix.Substring(1)
    $actions = @('build')
    if (Test-Path "$build/build.ninja") {
        # A commit made during CMake configuration can predate build.ninja.
        # Ninja alone won't notice that the embedded revision is stale.
        $revision = git rev-parse --short=8 HEAD
        if ($LASTEXITCODE) { throw 'Cannot determine SDK revision.' }
        $description = "$build/project_description.json"
        $current = (Test-Path $description) -and
            ((Get-Content $description -Raw | ConvertFrom-Json).project_version -like "*+g$revision")
        if (!$current -or !(Test-Path 'dependencies.lock') -or (Get-Content 'dependencies.lock') -notcontains "- $bsp") {
            $actions = @('reconfigure', 'build')
        }
    }
    . "$idf\export.ps1"
    if (!$env:IDF_PATH) { throw 'ESP-IDF activation failed' }
    python "$idf\tools\idf.py" -B $build -DIDF_TARGET=esp32s3 "-DSDKCONFIG=$build/sdkconfig" "-DSDKCONFIG_DEFAULTS=$defaults" @versionArg @actions *> $log
    $rc = $LASTEXITCODE
    Get-Content $log -Tail 15
    if ($rc) { throw "Build failed ($rc). See $log" }
    if ((Get-Content 'dependencies.lock') -notcontains "- $bsp") { throw "Missing board support package for $Board" }
    $cfg = Get-Content "$build/sdkconfig"
    if (($cfg -contains 'CONFIG_MUSE_ROUND_TERMINATION_25MA=y') -ne [bool]$RoundTermination25) {
        throw 'Unexpected charger configuration. Use the matching 1.75C build directory.'
    }
    if ($PublicPreview -and ($cfg -notcontains 'CONFIG_MUSE_COMMUNITY_OTA=y' -or
        $cfg -contains 'CONFIG_SECURE_BOOT_BUILD_SIGNED_BINARIES=y' -or
        (Get-Content "$build/project_description.json" -Raw | ConvertFrom-Json).project_version -ne "$ReleaseVersion+g$sha")) {
        throw 'Unexpected release configuration or version. Do not sign.'
    }
    if ($cfg -notcontains $model -or $cfg -notcontains "CONFIG_ESPTOOLPY_FLASHSIZE=`"$flash`"" -or
        $cfg -notcontains "CONFIG_MUSE_BOARD_WAVESHARE_S3_$($suffix.ToUpperInvariant())=y") {
        throw "Unexpected model or flash size for $Board."
    }
    if ($cfg -match '^CONFIG_GADGET_SDK_TOKEN="[^"]+') { throw 'Unexpected embedded token' }
    if ($LiveVoice -or $Experimental) {
        if ($Hybrid) {
            # The BLE offline queue occupies the same partition as saved Wi-Fi Voice Notes.
            if ($cfg -notcontains 'CONFIG_MUSE_GADGET_BLE_ROUTE_WIFI_FIRST=y' -or
                $cfg -notcontains 'CONFIG_MUSE_REALTIME_VOICE=y' -or
                $cfg -notcontains 'CONFIG_MUSE_GADGET_KEEP_WIFI_OWNER=y' -or
                $cfg -notcontains '# CONFIG_MUSE_GADGET_BLE_QUEUE is not set' -or
                $cfg -match '^CONFIG_MUSE_(GADGET_BLE_QUEUE|GADGET_BLE_STANDALONE|GADGET_AUTOMATION|TAP_TO_INTERRUPT|COMMUNITY_OTA|LONG_NOTES)=y$') {
                throw 'Unexpected hybrid configuration. Do not install this image.'
            }
        }
        if ($Experimental -and !$Hybrid -and ($cfg -notcontains 'CONFIG_MUSE_S3_CONVERSATION=y' -or
            ($cfg -contains 'CONFIG_MUSE_GADGET_BLE_AUDIO=y') -ne [bool]$BluetoothVoice)) { throw 'Unexpected conversation or Bluetooth profile' }
        if ($BluetoothVoice) {
            $settings += 'CONFIG_MUSE_AMOLED_BT_VOICE=y', 'CONFIG_MUSE_GADGET_BLE_LIVE_CALL=y', 'CONFIG_MUSE_GADGET_BLE_ROUTE_WIFI_FIRST=y',
                'CONFIG_MUSE_GADGET_KEEP_WIFI_OWNER=y', 'CONFIG_MUSE_GADGET_BLE_LC3=y', 'CONFIG_MUSE_HATCH_COMPACT_BUFFERS=y',
                '# CONFIG_MUSE_GADGET_BLE_QUEUE is not set', '# CONFIG_MUSE_GADGET_BLE_SMP is not set'
            if ($cfg -match '^CONFIG_MUSE_(GADGET_BLE_STANDALONE|GADGET_AUTOMATION|GADGET_TEST_BUILD)=y$') {
                throw 'Unexpected Bluetooth configuration.'
            }
        }
        if ($Experimental -and !$Hybrid -and ($cfg -notcontains 'CONFIG_MUSE_SCREEN_ROTATION=y' -or $cfg -notcontains 'CONFIG_MUSE_MOTION_GESTURES=y')) { throw 'Expected rotation and motion controls' }
        if ($Experimental -and !$Hybrid -and $Board -in 's3-18','s3-175c' -and $cfg -notcontains 'CONFIG_MUSE_LATEST_REPLY=y') {
            throw 'Expected the Latest Reply screen in the Wi-Fi build'
        }
        if ($Experimental) { $settings += Get-Content "$PSScriptRoot/sdkconfig.avatars" }
        if (($cfg -contains 'CONFIG_MUSE_VOICE_ECHO_PROBE=y') -ne [bool]$MeasureEcho) { throw 'Unexpected echo probe config' }
        if ($PublicPreview -and (($cfg -contains 'CONFIG_MUSE_WAKEWORD_ENABLE=y') -ne [bool]$WakeWord)) { throw 'Unexpected wake word configuration' }
        if ($WakeWord) {
            $settings = $settings -replace '^CONFIG_SPIRAM_MALLOC_ALWAYSINTERNAL=1024$', 'CONFIG_SPIRAM_MALLOC_ALWAYSINTERNAL=64'
            $settings += 'CONFIG_MUSE_LONG_NOTES=y', 'CONFIG_MUSE_WAKEWORD_STARTS_CALL=y'
        }
        foreach ($item in $settings) {
            if ($item -and $cfg -notcontains $item) { throw "Missing setting: $item" }
        }
    }
} finally { Pop-Location }
