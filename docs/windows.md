# Muse Gadget on the Waveshare ESP32-S3-Touch-AMOLED-1.8

Run these commands in PowerShell 7.4+ from the project root. Close any serial terminal and disconnect browser flashers before using USB. Leave the device connected and stationary through writing and verification.

## Installed environment

- [Muse SDK](https://github.com/facebookincubator/muse-gadget-sdk/tree/6a1630e38ee1444b648beea70b02a2ef10bc9ac1/esp32) is a pinned Git submodule in `sdk`. Baseline commit `6a1630e38ee1444b648beea70b02a2ef10bc9ac1` dated 11 December 2026.
- ESP-IDF v6.0.3 lives in `$HOME\esp\idf603`. Espressif installed its ESP32-S3 tools under `$HOME\.espressif`. Build output goes to `$HOME\esp\b18` to keep Windows paths short.
- Python 3.13 and local `.venv` with esptool 5.7.0 and pyserial 3.5 handle USB independently of ESP-IDF.
- The board enumerated as 303A:1001. The USB helpers match the original serial number even if the COM port changes. Espressif reported ESP32-S3 v0.2, dual core 240 MHz, 40 MHz crystal, 8 MiB embedded PSRAM and 16 MiB quad flash. The 368 × 448 capacitive AMOLED has two [Waveshare revisions](https://docs.waveshare.com/ESP32-S3-Touch-AMOLED-1.8). The SDK uses one profile for both.

## Verified installation on 12 December 2026

The first boot identified **MuseGadget-XXXXXX** and firmware **1.0.0+g6a1630e3**. The serial log reported the CO5300, the V2 touch controller through Waveshare's CST816S driver, 368 × 448 display geometry, AXP2101 and ES8311. The firmware reported Ready to pair and BLE advertising. The manufacturer calls the V2 touch part CST820.

The application was 2,363,392 bytes with 44% free in a 4 MiB slot. Its SHA-256 was `1D0ECDD4B9A8DB6C34A6F7E8B95DBA41065693529ABB1D8E66A40AA060230A9C`. esptool verified the bootloader at 0x0, partition table at 0x10000, OTA data at 0x1D000 and application at 0x20000 before reset. The original dump showed blank bytes throughout the new NVS range. There was no full flash erase.

USB setup acknowledged the token and the subsequent boot reported it present. After an initial Wi-Fi error the device completed pairing and restarted. It then reported paired, Wi-Fi connected and Link Online. Both Muse connections were up from 7 seconds through 62 seconds of uptime. BLE switching off after setup was expected. The audio self-test measured 16,133 Hz capture and 16,161 Hz playback against a 16,000 Hz target.

The GPIO log saying the interrupt service is already installed comes from a second registration. The touch driver accepts ESP_ERR_INVALID_STATE in this case and continues. The I2S receive channel switching to slave is the ESP-IDF full-duplex configuration. Neither prevented startup. No changes to the firmware were necessary.

## Live voice and avatar profiles

All profiles use ESP-IDF v6.0.3 and share an upstream Muse base. They keep the stock partition layout and use the SDK token already on the gadget. The archived builds shared a version string. A fresh build may show the SDK fork commit instead.

| Profile | Build | Verify without USB | Install when connected |
| --- | --- | --- | --- |
| Stock | `.\Build-Muse.ps1` | `& $py flash_muse.py --check` | `& $py flash_muse.py` |
| Calls and greeting | `.\Build-Muse.ps1 -LiveVoice` | `& $py flash_muse.py --live-voice --check` | `& $py flash_muse.py --live-voice` |
| Calls, greeting and all four avatar features | `.\Build-Muse.ps1 -Experimental` | `& $py flash_muse.py --experimental --check` | `& $py flash_muse.py --experimental` |

Each column is independent once the build exists. To use the shorthand above first set `$py = ".\.venv\Scripts\python.exe"` at the workspace root. Choose one profile. Close other serial tools before installing. The helper matches the USB serial number and verifies all four regions before restarting. The original factory dump and saved stock Muse image remain separate.

### Interrupting a live reply

The S3-18 call profiles from SDK revision `6823c8d2` include tap to interrupt. The standard firmware has no live calls. The personal SDK adapts [upstream #792](https://github.com/facebookincubator/muse-gadget-sdk/pull/792) and retains the ten-second “Call ended” timeout.

1. Start a hands-free Wi-Fi call with a short BOOT press. Ask for a long reply.
2. When **Tap to interrupt** appears between the top controls, tap the avatar once. Playback should stop and the call should stay connected. Wait for listening to resume, then speak. Half duplex allows up to 300 ms for the speaker echo to fade after the flush.
3. Check that the old reply stays silent and its captions clear. A second tap during the same speaking state should have no additional effect. Repeat during a later reply.
4. A hold or volume swipe should leave the reply playing. BOOT still ends the call. Outside a call an avatar tap still triggers the normal reaction.

The implementation uses the session task to flush playback and cancel an open reply. It leaves the speaker, microphone and Wi-Fi settings alone. The standard live and experimental profiles keep the microphone uplink closed during playback. Automatic wake-word calling and recovery across reboot are not enabled.

### Measuring and testing spoken interruptions

The test profiles include the experimental avatar and Wi-Fi setup options and tap to interrupt. Each has its own build directory. They require the same verified board and original backup as normal installation.

**Measure first.** The probe runs during hands-free calls and keeps the existing half-duplex behaviour. It compares 4 ms speaker and microphone volume measurements locally over 2.2 s windows. Only the timing estimate and correlation are logged. It saves no microphone audio. A call still communicates with Muse as usual. The correlation score measures how closely the sound levels match.

```powershell
$py = ".\.venv\Scripts\python.exe"
.\Build-Muse.ps1 -MeasureEcho
& $py flash_muse.py --measure-echo --check
& $py flash_muse.py --measure-echo
& $py muse_usb.py monitor --seconds 120
```

In a quiet room, ask Muse for a long answer at normal volume and stay quiet during playback. The probe needs variation in the sound. It rejects silence, competing peaks and out-of-range estimates. The monitor suggests a reference only after at least three readings agree within 4 ms of the median and account for at least 75% of the accepted readings. Repeat on a second call. Keep half duplex if readings disagree or you hear dropouts. The probe lives in `$HOME/esp/b18probe`.

**Test full duplex separately.** The example below assumes a measured result near 52 ms. Two 20 ms chunks give a slightly early reference. The board still needs its own measurement. Set the number to the repeated suggestion from your own measurements. The SDK accepts 1–10 chunks. The build and flasher must use the same value.

```powershell
$chunks = 2
.\Build-Muse.ps1 -AecDelayChunks $chunks
& $py flash_muse.py --aec-delay-chunks $chunks --check
& $py flash_muse.py --aec-delay-chunks $chunks
& $py muse_usb.py monitor --seconds 120
```

This profile **can transmit your microphone while Muse speaks**. The hardware echo-cancellation flag stays unset. The call uses software acoustic echo cancellation when it starts successfully and falls back to half duplex on initialisation failure. Verify the mode in the monitor. The echo probe stays off. Output goes to `$HOME/esp/b18aecN` where N is the delay in chunks.

Let several replies finish uninterrupted to check for self-interruptions. Then speak over early and mid-reply audio, with animation on. Watch for repeated old audio, lost first syllables, dropped frames, low memory and false interruptions at different volumes. End the call with BOOT. Restore the regular experimental firmware with `& $py flash_muse.py --experimental` if needed. The probe and full-duplex profiles have separate build logs and do not overwrite the regular experimental binary.

### Local voice build checks

SDK `6823c8d2` passed 255 targeted voice and audio tests and 78 simulator cases. All 15 project tests passed on a Linux host. ESP-IDF 6.0.3 compiled all four profiles in the main Windows checkout with the normal compiler settings. Each passed the four-region preflight check with the original backup and partition layout. The test images share an SDK version, so use the profile-specific flags and directories to distinguish them.

| Build directory under `$HOME/esp` | Tap interruption | Delay probe | Software AEC | Application bytes |
| --- | --- | --- | --- | ---: |
| `b18live` | Yes | Off | Off | 2,428,928 |
| `b18exp` | Yes | Off | Off | 2,691,072 |
| `b18probe` | Yes | On | Off | 2,691,072 |
| `b18aec2` | Yes | Off | 40 ms trial | 2,756,608 |

These are build and simulator results. The 40 ms trial is uncalibrated. Physical call quality, microphone behaviour and power use still need validation on this board.

### Combined experimental image

**Home screen and calls.** On the S3 1.8 the battery percentage appears in a 64 px circle opposite the speaker button. A small bolt indicates charging. With no percentage available the badge shows USB when powered over USB, or two dashes otherwise. A normal local hang-up shows “Call ended” for 10 seconds. A new message replaces it immediately and cancels the old timer. Call errors keep their previous behaviour.

To check the layout, compare the top and side margins of the two circles at rest. To check the timeout, tap BOOT to start a call, tap again to hang up and wait 10 seconds. The SDK regression test is `python3 tests/test_muse_caption_hint.py` from `sdk/esp32` with a host C compiler.

The battery build was compiled from a working tree before commit `4e18c7e9cd`, so the version on the device includes a dirty suffix. The application SHA-256 is `FF5B88404ED4D220541F42DECA473147E399C46BB1458FB222BA7215FD4DEFC0`. All four regions verified. USB reported 79% battery, the device reconnected and the animation advanced without decoder errors. All 11 host caption tests passed with GCC. The host checks cover timing and replacement, while visual confirmation requires the physical screen.

#### Earlier ring build

Installed on 12 December 2026. All four regions verified. Wi-Fi and pairing survived. The 2,625,536-byte app leaves 37% free. Its SHA-256 is `D456CC7227325B1DCCE23FE8F705E8D5AB7F3FAABD262A5E38668A9CB7ACEEB1`. The device restored a transparent 224 × 224 personal still and played the 118,069-byte idle pack with zero decoder errors. The previous build also verified the 96 × 96 pixel pack. Original style is selected for animation.

The SDK submodule includes the S3 1.8 memory, animation and progress ring changes. The combined build uses `$HOME\esp\b18exp` and `build-experimental.log`. The avatar overlay moves buffers and stacks to PSRAM. With both live voice and motion enabled, a local decode limit of 224 px leaves room for the animation decoder. Your account image remains unchanged. The `firmware/` archives and saved baseline are local. Never write the application image alone at address zero.

After installing, open **Settings → Avatar → Source → My Muse** while online. The SDK keeps Built-in selected until you choose My Muse. You can switch back at any time. The account needs to allow reading its avatar. Wait until the first refresh completes. If the still has a plain white background, the firmware can mask the border-connected white pixels locally.

The pixel renderer and phone animation decoder are enabled by the firmware. Both need separate avatar assets. No personal image or clip is embedded. Pixel art uses a local pack compiled from the current avatar. Animation uses a converted clip pack, including a looping idle clip. Live listening and speaking use up to 8 fps on the experimental S3-18. Voice notes still pause playback. Use the [pixel pack guide](../sdk/esp32/docs/pixel-avatars.md) and [animation guide](../sdk/esp32/docs/avatar-sources.md) with the existing USB console. Store exported personal files outside this repository. If storage is unavailable, leave the files partition intact and diagnose it before considering repairs.

The original on-device test used **idle only** at 192 px and 16 fps. The SDK's [white removal](../sdk/esp32/docs/avatar-background.md) handles stills and pixel art. The [S3-18 motion renderer](../sdk/esp32/components/muse/muse_avatar_motion.c) also processes animation frames. If all four corners and at least 75% of the perimeter are near-white, it fills connected near-white pixels with black before showing or retaining a frame. This includes retained frames. Enclosed whites are preserved. A white garment touching white background may blend into it. Three checksummed frames read over USB had four black corners and zero near-white perimeter pixels.

**Progress ring.** On the S3-18 with avatar sync and white matting, the purple progress arc sits behind the avatar. The [UI renderer](../sdk/esp32/components/muse/muse_ui.c) uses RGB565 with an alpha mask where the arc can overlap the avatar. This lets the arc show through near-black background pixels. Very dark clothing at the rim may also reveal the arc. The microphone overlay is separate. A geometry check against the 80 idle frames found foreground pixels over the arc in every frame. USB frame exports contain the avatar alone, so confirm the final layering on the panel.

**Automatic updates.** See the [private animation service](../services/animation-creator/README.md) for one-time provisioning, Wi-Fi refresh behaviour and recovery. You can still install an animation over USB.

**Smoother animation edges.** The tested 118,069-byte idle pack uses `-SoftBlack` at 480 px on Windows before downscaling and encoding. The previous filter cut into pale clothing. The converter now checks a 5 × 5 area for nearly pure white connected to the border, then softens the outline using a 7 × 7 neighbourhood. The device skips its hard threshold on frames with black corners. All 80 decoded frames were visually reviewed for the cream hood and moving scarf. After USB installation the gadget decoded another 199 frames with no errors during a 12-second check.

Use PowerShell 7.4+ and FFmpeg with FFV1 support. The temporary lossless video stays in the private export directory during conversion. For clips without a consistent white surround, omit `-SoftBlack`. For future outfits inspect the decoded clip, especially pale fabric and highlights. Black corners alone do not demonstrate that the foreground survived.

**Outfit changes.** My Muse checks for a new still on connection, when waking with a stale image and every 15 minutes while awake and online. Use Settings → Avatar → Refresh now for a manual check. A changed identity can invalidate the animation pack, leaving the new still visible. If cloud updates are enabled, leave the board awake and idle. The service can install all six available clips. See [clip coverage](../services/animation-creator/README.md#clip-coverage) for playback and preview commands. For a manual idle-only pack, disable cloud updates and run the Clips command below once the new clip is available. Recreate the Pixel pack if you use pixel art. Neither requires flashing. See [avatar refresh and clip binding](../sdk/esp32/docs/avatar-sources.md).

To recreate the packs, use the workspace virtual environment with Pillow and put FFmpeg on PATH. Stay online and avoid calls while transferring. The helper stores private files under `%LOCALAPPDATA%\MuseGadget\Avatars`. No token is needed on the command line. Skip both pack installation commands if the matching packs are already on the gadget.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py avatar_status.py --source personal --assets
.\Install-AvatarPack.ps1 -Kind Clips -Clips idle -Edge 192 -Quality 18 -SoftBlack
.\Install-AvatarPack.ps1 -Kind Pixel
& $py avatar_status.py --style pixel
& $py avatar_status.py --style original
Start-Sleep -Seconds 5
& $py avatar_status.py --assets
```

Check for increasing `ui_frames` and zero errors. The assets coverage lists available clips, while motion coverage lists installed clips. A disabled pixel style may show “No matching pixel pack” until selected. For voice, use `.\.venv\Scripts\python.exe muse_usb.py monitor --seconds 90` and tap BOOT briefly. The 817-frame call below was on the voice-only image.

### Add Wi-Fi from a phone

The experimental S3-18 profile includes phone setup. Use SDK revision `060d3298` or later for the full three-minute timeout. Build it with `.\Build-Muse.ps1 -Experimental`. The build script enables the LVGL QR widget in an older experimental build cache too. The standard and voice-only profiles are unchanged.

1. Finish any call. On the gadget, turn on **Settings → Wi-Fi** and tap **Set up with phone**. This pauses the Muse connection.
2. Scan the code with the phone camera. If needed, join the `Muse-` network using the temporary password printed under the code. Choose to stay connected even though the hotspot has no internet.
3. If the setup page doesn't open automatically, visit [http://192.168.4.1](http://192.168.4.1/) while connected. Choose a 2.4 GHz network or **Other network** for a hidden name. Enter the network password and tap **Send to gadget**.
4. Check the network name on the gadget. If it matches, tap **Join network** on the gadget within 60 seconds. Use **Back** to reject it. Earlier builds with a **Connect gadget** button on the phone skip this confirmation.
5. Watch the gadget for the result. The setup hotspot closes as the gadget switches back to Wi-Fi. **Connected and saved** means the router accepted the connection and assigned an IP address. Check Muse shows **Online** separately. A bad password leaves the previous details intact. To retry, go back and start a fresh session.

The QR code contains only the temporary hotspot credentials. A single phone can connect. Anyone who can see the current code could join, so keep the screen private. The page uses local HTTP over a WPA2-protected hotspot. The gadget saves successful joins in the existing Wi-Fi store. No Cloudflare service, app or additional Muse token is involved. Back cancels setup. The hotspot expires three minutes after the code appears. Phone setup keeps the page open while you type, then gives you 30 seconds to read the result. The original touchscreen keyboard remains available.

For local checks, run `node --test tests/wifi_portal_page.test.mjs` and, on Linux with GCC, `python3 tests/test_wifi_portal.py` from the repository root. The second test uses loopback, dummy credentials and a simulated clock. It checks that the usual 30-second menu timeout does not end an active session. The wired console command `>wifi.portal.test` briefly disconnects Wi-Fi, checks WPA2 mode, DHCP and socket binding, then closes the hotspot after ten seconds. It accepts no credentials. Poll `>wifi.portal.status` for `ready` and `test-ok`. Verify Muse comes back online when a saved network is nearby. Use the on-screen flow to test with a real phone.

On 14 December 2026, the initial `2f85bb4a` firmware passed the ten-second radio self-test but the settings menu closed after 30 seconds without a touch. The regression test reproduced this at 30.4 seconds. The corrected `1.0.0+g060d3298` build reached 180 seconds in the same test and booted on COM8 after all four flash regions verified. On the gadget, a submission reached the join step about 34 seconds after setup opened. That join timed out without replacing the saved network. A retry succeeded, the device returned online with its pairing intact and the animation was running with all six clips available and zero decoder errors. The local firmware archive is `firmware/muse-s3-18-060d3298-phone-setup.zip`.

### Away from Wi-Fi

The [voice code](../sdk/esp32/components/muse/muse_voice.c) in this configuration supports up to four queued notes in volatile PSRAM, subject to memory availability. Hold BOOT to record, release and look for “Saved, sends when online”. Keep the gadget powered until delivery. Live calls, new replies and avatar refresh need internet over Wi-Fi. Bluetooth audio is disabled. A phone's 2.4 GHz hotspot can provide Wi-Fi. The paired still and installed clips are stored on the gadget. These offline behaviors were checked in the code without disconnecting the board.

### Voice-only build tested on 12 December 2026

The live build passed verification on all four regions. The gadget kept its token, Wi-Fi and pairing, and connected to Muse. The test call returned HTTP 200 and went live in 1.057 seconds. The board reported 817 audio frames played over a 34-second call, with zero dropped or bad frames. The live application's SHA-256 is `556BE5E380407070CDAB26B71EFEB490C097818A63E603D2ED5651138555138E`.

**Tap and release BOOT quickly** to start a live call. Use the physical button with the display awake. A press lasting 250 ms or more starts a voice note instead. Wait for the greeting to finish, then speak normally. Tap BOOT again to hang up. The speaker can be loud at 100%. Use the gadget's sound settings to adjust it.

This Wi-Fi profile asks Muse to greet you, ends the call after 45 quiet seconds and limits calls to 15 minutes. The microphone pauses while Muse speaks. Software echo cancellation is off. Calls require acceptance by the Muse server. The live and standard profiles share the SDK version string. The live image has its own build directory and enables the settings in `sdkconfig.live-voice`.

Run these commands in PowerShell from this workspace to rebuild and install the live profile. Leave USB connected until verification and reboot finish.

```powershell
.\Build-Muse.ps1 -LiveVoice
# After the build succeeds
.\.venv\Scripts\python.exe .\flash_muse.py --live-voice --check
.\.venv\Scripts\python.exe .\flash_muse.py --live-voice
```

The build lives in `$HOME\esp\b18live` and the build log is `build-live.log`. The live flasher checks its configuration and compares the partition table byte for byte with the saved standard image. Use a fresh live build directory if you edit the overlay. The serial monitor below reports call admission, response events, audio frame counts and dropped frames without exposing call IDs or transcripts.

### Return to the standard Muse firmware

To reinstall the known working Muse image while retaining NVS, run the following commands. This is separate from restoring the original Waveshare demo.

```powershell
.\.venv\Scripts\python.exe .\flash_muse.py --baseline --check
.\.venv\Scripts\python.exe .\flash_muse.py --baseline
```

## Voice notes

On Wi-Fi test builds from 1.1.3, swipe right from Home for the [long recorder](voice-notes.md). Recording, playing and deleting are local. Sending requires a second tap. The short button interaction below describes the original 1.8 baseline.

### Original 1.8 behaviour

Hold BOOT to send a voice note. Read the reply on the display. Beeps are normal. Two test notes reached the reply stage, with caption durations of 4.12 and 4.75 seconds. The stock firmware fills its playback buffer with silence to time the text. A serial line reporting seconds of reply audio therefore measures caption timing. See [start_tts in this build](https://github.com/facebookincubator/muse-gadget-sdk/blob/6a1630e38ee1444b648beea70b02a2ef10bc9ac1/esp32/components/muse/muse_chat_session.cpp#L2629-L2659).

Live calls are disabled in the saved baseline. Reading ordinary text replies aloud would require a separate text-to-speech integration.

## Protected USB trial backups

The 1.1.3 through 1.1.5 trials kept the full pre-install images under `%LOCALAPPDATA%\MuseGadget\Backups` with filenames such as `s3-18-before-114-*.bin.dpapi` and `s3-175c-before-114-*.bin.dpapi`. The number after `before` identifies the incoming build. They require the original Windows user profile. The browser's ordinary raw backups are different. Never write a DPAPI file directly to flash or upload a backup to an issue.

To verify one in memory, run the following from the repository root in PowerShell. Change the exact filename and the expected size for the device. The 1.8 uses 16 MiB and the 1.75C uses 32 MiB.

```powershell
$file = Join-Path $env:LOCALAPPDATA 'MuseGadget\Backups\YOUR-FILE.bin.dpapi'
.\.venv\Scripts\python.exe -B -c "from flasher.signing import protect; import pathlib,sys; data=protect(pathlib.Path(sys.argv[1]).read_bytes(),decrypt=True); assert len(data)==int(sys.argv[2])*1024*1024; print('Backup readable')" $file 16
```

For recovery, use the decrypted bytes only on the device they came from. Confirm the original board identity and capacity, back up its current state first and verify the complete restored image before restart. A full restore replaces pairing, settings, boot selection and recordings. The trial tested decryption and byte comparison, without overwriting a working gadget to test recovery.

## Saved baseline

`baseline-6a1630e3` contains the original Muse build outputs, flash_args, sdkconfig, dependencies.lock and SHA256SUMS.txt. These came from the build directory before any on-device settings were read back. The token was supplied to the device only. To repeat the dependency selection in a new checkout, copy the saved dependencies.lock to sdk/esp32 before the first build. Keep the factory recovery backup separate.

## Set up the toolchain again if needed

Use Git, Python 3.13 and PowerShell 7.4+ for a fresh setup. The build activates ESP-IDF and resolves components automatically. Use a short build path on Windows. The pinned SDK source contains the release defaults. Its component manager also resolves version ranges, so keep a copy of the dependency lock if you need to recreate the same versions.

```powershell
git submodule update --init sdk
if (!(Test-Path sdk/esp32/dependencies.lock)) { Copy-Item config/dependencies.lock sdk/esp32/dependencies.lock }
git -c core.longpaths=true -c core.autocrlf=false clone -b v6.0.3 --depth 1 --recurse-submodules --shallow-submodules -j 6 https://github.com/espressif/esp-idf.git "$HOME\esp\idf603"
& "$HOME\esp\idf603\install.ps1" esp32s3
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Configure the board and verify the original firmware dump as described in the [project setup](../README.md) before deploying. The baseline rollback requires a locally saved verified baseline.

## Repeat a standard build and deploy

```powershell
.\Build-Muse.ps1
# Continue only after Project build complete
.\.venv\Scripts\python.exe .\flash_muse.py
```

The build is the Windows equivalent of `tools/muse/board.sh build s3-18`. It runs idf.py for esp32s3 with `sdkconfig.defaults`, `devices/sdkconfig.muse` and `devices/sdkconfig.muse-waveshare-s3-18` in that order. The SDK's Bash flash helper uses Unix terminal APIs, so the local Python helper does the verification and monitoring on Windows.

Read `build.log` for compiler output. Inspect `$HOME\esp\b18\flash_args` for the generated layout. The helper checks the original backup, profile, security settings and flash offsets. It writes the bootloader, partition table, initial OTA selection and application, leaving Muse's NVS at 0x11000 intact. It requires verification of every region before a watchdog reset. See `$HOME\esp\b18\muse_flash.log` on failure. If verification fails leave USB connected and retry after diagnosing it. If connection fails, hold BOOT, tap RESET if fitted, then release BOOT. On a board without RESET, reconnect USB with BOOT held, then release it.

## Token and pairing

```powershell
.\.venv\Scripts\python.exe .\muse_usb.py token
```

Use the **local masked dialog** only. It sends the token over USB after confirming the board profile, checks the acknowledgement and watches the reboot. Keep it out of shell commands, configuration, chat and logs. The helper does not save it on the PC. If using paste, consider Windows clipboard history and synchronisation. The device stores it in NVS and flash encryption is off. Protect physical access and treat all flash dumps as sensitive. Ordinary firmware updates retain the token. A replacement token requires pairing again.

1. Use a phone signed into Muse with Bluetooth enabled. Under Settings → Devices → Developer mode enable **Allow community devices**.
2. Tap **+** under Settings → Devices, select **MuseGadget-XXXXXX** and follow the display. Enter any pairing code only in the app. If asked for a button press, briefly press BOOT. A five-second hold can reset pairing.
3. Choose trusted 2.4 GHz Wi-Fi in the app. Keep the phone nearby. Verify touch and settings on the display, then hold BOOT to talk, release and check the reply. PWR is the power key.
4. Run the monitor below to check pairing and connectivity. A heartbeat with setup=done, wifi=up, ws=up and raw=up shows setup, network, control and tunnel connectivity. The monitor requests status and prints selected fields only. It suppresses raw logs, credentials, network names and addresses.

```powershell
.\.venv\Scripts\python.exe .\muse_usb.py monitor --seconds 60
```

See [Muse setup and token guidance](https://github.com/facebookincubator/muse-gadget-sdk/blob/6a1630e38ee1444b648beea70b02a2ef10bc9ac1/esp32/README.md).
