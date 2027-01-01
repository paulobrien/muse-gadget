# Bluetooth voice on the Waveshare 1.8 V2 and 1.75C

## Can I take the gadget out today?

Yes, with a 2.4 GHz phone hotspot. Save it as [another network](boards.md#personal-settings-in-144) before leaving home. With no connection you can still record [Voice Notes](voice-notes.md) and send them manually later. **Bluetooth → Phone setup** on the public 1.4.4 build handles provisioning. It cannot carry voice.

## Local 1.5.5 candidate

The 1.8 V2 and 32 MiB 1.75C now share the Wi-Fi-first phone voice profile. The square has passed spoken fallback and locked-phone tests on earlier builds. On the round board, verify both routes on hardware before relying on it away from home. The public installer remains on 1.4.4. The 16 MiB round model is excluded.

### Avatar checks for 1.5.5

Both targets incorporate the animation memory changes from [SDK #1019](https://github.com/meta/muse-gadget-sdk/pull/1019). The player keeps the full validated pack when it fits. When it can free enough space by retaining only the current clip, it reloads the pack on the next change of pose. If a previous frame prevents that load, the player releases cached frames and retries once. A frame already in use by the display remains valid until its reader finishes.

After the first boot, try a personal avatar with several poses. Switch between idle, talking and working while the phone is connected. Swipe to another page and back, then sleep and wake the gadget. Check that animation resumes without sticking on the previous pose. Repeat once over Bluetooth with Wi-Fi off after confirming the update slot. The model and gateway settings should survive the update.

### First round installation

1. Leave the paired round gadget idle with Wi-Fi enabled. Read its board identity, active slot and partition table over USB. Save and verify a private flash backup. Record the saved note count and check the animation gateway status without copying its key into logs.
2. Use the signed **1.75C** app in the inactive slot only after checking its manifest, board ID, capacity and partition layout. Preserve the current bootable image, NVS, model and notes. Do not use the fresh installer for this upgrade.
3. After the slot confirms, check the route label, avatar animation, rotation, Talk button and note count. Test a short question on Wi-Fi, then on Bluetooth with the phone locked, then on Wi-Fi again. Check Live Call separately. Stop if phone setup requests replacement until saved data is protected.

**First boot after a slot update** · Keep a saved Wi-Fi network in range and turn Wi-Fi on before installing. A pending image must reach the Muse control service within five minutes to confirm the slot. If you started with Wi-Fi off, enable it in Settings straight away. A working Bluetooth connection alone does not confirm the slot. Wait for `>update.status` to report `valid: true` before testing offline or restarting.

1. Keep an existing pairing. Go to **Settings → Bluetooth → Bluetooth voice**. This switch defaults on and is separate from **Phone setup**. Turning voice off blocks phone microphone requests, talk-button audio and phone reply playback. Setup remains available.
2. Check the top of the home screen. **Wi-Fi** means the gadget will talk to Muse directly, opening the connection when needed. **BT** means the paired phone will take the next turn or is handling the current one. A phone connection alone is insufficient. Open Muse and check the pairing if neither route appears. Start a new phone setup only if necessary. Completing a replacement setup can erase notes and settings. Send saved notes first.
3. For the spoken test, turn on **Settings → Sound → Conversation**. Hold Talk and speak, then release. End a direct call before changing networks. The next press prefers a ready Wi-Fi session. An active call does not move between transports.
4. Switch off the gadget's Wi-Fi without forgetting the network. Check for **BT**, then repeat with Muse in the background and the phone locked. Switch Bluetooth voice off and verify no phone turn starts. Turn it back on. Re-enable Wi-Fi and confirm the next turn returns to Wi-Fi.
5. Record and play saved Voice Notes offline. Sending notes, getting new avatars, wake-triggered calls and community updates still use Wi-Fi. Check touch interruption, rotation, lift to wake, personal wake phrases and restart persistence separately.

### Try the same question on both routes

On the awake home screen, **hold Talk**, speak straight away and release to send. Try asking Muse to count to ten. Look for the listening and speaking animations, then swipe vertically during playback to change the volume. Tap the face to interrupt an ordinary spoken reply. On Bluetooth this drops the current audio stream. It cannot cancel a task already running on the phone.

For a follow-up, hold Talk again. Wi-Fi keeps its push-to-talk session open until you tap the face or the session ends. End it before switching networks. Ordinary Bluetooth questions are individual turns. The route indicator shows which connection handles the turn.

### Try a Bluetooth Live Call

1. Enable Conversation and Bluetooth voice. Turn off Wi-Fi on the gadget, open Muse on the paired phone and wait for **BT**.
2. With the display awake and the gadget idle, **press and release the physical Talk button briefly**. A tap that wakes the screen only wakes it. The phone has to accept the request. **No answer** after 30 seconds means it never acknowledged the request. If prompted to finish setup, open Muse on the phone and complete its voice setup. Tap the screen and choose End to cancel a pending request.
3. Look for **Live** and an elapsed time. Hold Talk to speak, release, then try another hold in the same session. Swipe vertically for volume. Tap to reveal the call controls and choose End. A short Talk press also ends the session when the button is available.
4. Repeat with the phone locked. End the call, re-enable Wi-Fi and wait for **Wi-Fi**. A short Talk press there starts the direct hands-free call.

The [SDK Live Call implementation](../sdk/esp32/components/muse_gadget_ble/README.md#live-call) asks the Muse app to host the session. The SDK reference apps cannot host it. Its Live Call microphone uses push-to-talk. The two useful tests are whether this phone accepts Live and whether it stays connected while locked. Voice Notes, wake words and ordinary Bluetooth holds never initiate a Live Call.

### What works away from Wi-Fi

| Feature | Expected with BT showing on 1.5.5 |
| --- | --- |
| Ask a question | Hold Talk and release to send. Keep the phone nearby, online and running Muse. The answer plays on the gadget. Try locking the phone after connecting. |
| Live Call | A short Talk press requests a phone session with a compatible client. Hands-free calls and wake-word calls still need Wi-Fi. |
| Voice Notes | Record, browse and play locally. Send manually once Wi-Fi is back. A disconnected Talk press does not create a saved Voice Note. |
| Personal avatar | A previously saved avatar can load locally. New pictures and animations need Wi-Fi. “Working” can show Molly’s activity from another device or a scheduled task. It does not report avatar download progress. |
| Latest Reply | This page reads the gadget’s own chat history. Bluetooth voice playback alone does not add an entry. |
| Firmware updates | Connect USB power and Wi-Fi. Bluetooth voice does not provide a general internet connection to the gadget. |

### Check Wi-Fi priority

Leave Wi-Fi and Bluetooth voice enabled with Muse connected on the phone. After ten minutes without activity the direct voice session can close to save resources. Wake the screen. It should still show **Wi-Fi** and **Ready**, even when the session status says **Saved**. Hold Talk and speak straight away. The gadget buffers the start of your question while it reconnects.

If Wi-Fi is unavailable or the direct connection fails, a ready phone can take the next question. Look for **BT** before trying again. The square never automatically resends a failed question. After a successful direct reconnect the next new turn prefers Wi-Fi. A turn already using the phone stays on the phone.

### What changed in 1.5.2

The square now reserves both five-second reply buffers when starting Wi-Fi push-to-talk. It releases them after the call and its final audio have drained. The microphone backlog, Bluetooth playback buffer and wake-word pre-roll durations are unchanged. The wake detector writes its one-second snapshot directly into voice storage.

Latest Reply allocates 32 KiB per message slot as needed, up to eight. It keeps those slots until reboot so a reader can finish using them. Voice Notes caches the page index when browsing sealed recordings. Each selection still verifies the chosen audio. Recording, playback, sending and deletion rebuild the index from flash.

The display reuses a decoded frame only after its last reader lets go. It releases the spare when animation stops. The smaller square edge cache uses the existing pixels and timing. Scan results and call history use external RAM, and setup and maintenance code builds with size optimisation.

For a quick check, open Voice Notes and switch between recordings. Play one, then return home and check that the avatar resumes. Try a Wi-Fi question, read Latest Reply after a chat message, then repeat the locked-phone Bluetooth test. Turn Wi-Fi back on afterwards.

### Build and verify

After replacing a pairing, check **Auto updates** in the avatar settings. If it shows **USB setup**, the device needs the [animation gateway configured again](../flasher/README.md#optional-automatic-outfit-updates). Enhanced mode can still show a portrait while the gateway is absent.

Build from a clean SDK checkout with the signing setup configured locally. These commands create local files only.

```powershell
.\Build-Muse.ps1 -Board s3-18 -Experimental -PublicPreview -WakeWord -BluetoothVoice -ReleaseVersion 1.5.5
python flasher/release.py s3-18 1.5.5 --wake-word --bluetooth-voice

.\Build-Muse.ps1 -Board s3-175c -Experimental -PublicPreview -WakeWord -BluetoothVoice -RoundTermination25 -ReleaseVersion 1.5.5
python flasher/release.py s3-175c 1.5.5 --wake-word --bluetooth-voice --round-termination-25
```

The signed app and manifest are `community.bin` and `community.ota` under `sdk/esp32/build-bt18` or `sdk/esp32/build-bt175c`. The round build retains the [guarded termination setting](battery.md). The image declares the model and gadget audio (flags 5). The BLE queue and BLE updater are disabled. The 1.4.4 community updater requires model-only flags (4) and rejects this image. Use USB for the trial. A public rollout needs a migration plan before changing the feed. The candidate accepts subsequent signed community updates with the matching board and profile.

Each profile enables the SDK’s compact legacy chat buffers. This saves 617,216 bytes of PSRAM for image decoding without changing the 16 KiB Bluetooth player, the realtime Wi-Fi call buffers or the 1 MiB avatar allocation reserve. Check `>avatar` for a completed refresh and `>avatar.motion` for advancing frame counts on the home screen.

Send `>voice.route` on the USB console to check the displayed route, voice setting, phone link, push-to-talk readiness, conversation setting and busy flag. The command does not simulate a press or open the microphone.

For Live Call testing, `live_ready` shows that the authenticated phone link can receive a request. `live_phase` is the current state. `live_peak` keeps the highest state reached in the last session until another starts or the gadget restarts. A value of 0 means idle, 1 means requested, 2 means the phone reported connecting and 3 means the phone reported Live. Only a spoken test can verify audio in both directions.

On the same square with Wi-Fi connected and the phone ready for push-to-talk, `1.5.2+gd79ec1a7` reported **BT** while the direct session was **Saved**. After installing `1.5.3+g51552d30`, two USB samples four seconds apart showed **Wi-Fi** after the session changed from **Connected** to **Saved**. The update slot was valid and the 16 MiB readback verified that settings, notes and recovery firmware were unchanged. The [routing test](../tests/test_ble_route.py) also simulated a failed reconnect, a retry and recovery. This check did not place a voice call.

The signed `1.5.2+gd79ec1a7` square confirmed its slot, reconnected to Wi-Fi and reported a paired phone ready for push-to-talk. The 16 MiB readback preserved settings, note storage and the 1.4.4 fallback. Live calls still need a listening test.

| Square USB measurements | 1.5.1 | 1.5.2 |
| --- | ---: | ---: |
| Free PSRAM with display asleep | 1,669–1,670 KiB | 1,960–1,961 KiB |
| Free internal RAM asleep | 56 KiB | 61 KiB |
| Largest free internal block asleep | 44 KiB | 40 KiB |
| Free DMA-capable memory asleep | 49 KiB | 53 KiB |
| Edge and lens buffers | 262,088 bytes | 214,552 bytes |
| Signed USB app | 3,346,432 bytes | 3,346,432 bytes |

These are snapshots from one square at different uptimes. The avatar pack also changed during the second run. Total free memory improved, while the largest individual internal allocation available was smaller. After the refresh, the decoder produced about 16 frames per second and the UI showed about 11 distinct frames per second over a 15-second interval. The edge cache had zero misses. Host checks matched all pixels in 96 generated square frames. The simulated two-page note took two page reads on a repeat selection and 466 on a cold scan.

The signed `1.5.1+gdf959621` square USB test booted online and confirmed the slot. The install preserved pairing, settings, note storage and the 1.4.4 recovery slot. The enhanced avatar loaded from cache and advanced at about 16 frames per second while idle. The Bluetooth Live Call test still requires the paired phone and a user-initiated call.

On the square, the signed `1.5.0+gc4c32d99` USB install preserved the existing phone pairing, saved settings and note partition. With Wi-Fi off, the phone reconnected and the gadget reported **BT** with push-to-talk ready. Enabling Wi-Fi switched the idle route to **Wi-Fi**, kept the phone connected and confirmed the slot. The locked-phone speech test was on the earlier experimental firmware. Repeat it on 1.5.3. Open Voice Notes once before checking `>notes.status` because the storage scan waits for that page.

## Earlier isolated Bluetooth experiments

The [official SDK](https://github.com/meta/muse-gadget-sdk) supports a separate Bluetooth Low Energy (BLE) voice service in the Muse phone app. The square has completed spoken tests with this service. The round profile still needs testing. There is no need for the Amazfit relay or an Android headset connection.

| Action | Expected behaviour in this experiment |
| --- | --- |
| Hold the physical talk button | When the direct voice session is ready, hold to speak over Wi-Fi, release to hear the answer and press again to end the call. Otherwise a connected phone that has proved ownership, subscribed and enabled push-to-talk gets the audio. Release to finish. The phone can stream a reply to the speaker. |
| Phone still connecting | A ready Wi-Fi path can take the turn. Otherwise the firmware can hold audio briefly for a connecting client. A route decision alone does not confirm delivery. |
| No ready phone | The hybrid tries the existing Wi-Fi path. With neither connection, do not expect an answer or a saved recording. |
| Start a Live call | The [separate Live call request](../sdk/esp32/components/muse/muse_call.c) needs a compatible client to answer. Test it separately from push-to-talk. |
| Move out of Wi-Fi during a call | No supported handover of an active call was found. Start another turn after the phone connects. |
| Send a long note, update firmware or fetch an outfit | The phone does not provide general internet access in this profile. Use 1.4.4 and Wi-Fi for these tasks. |

The [router](../sdk/esp32/components/muse_gadget_ble/mg_route.c) decides per press. Both hybrid profiles select Wi-Fi first. The [voice session](../sdk/esp32/components/muse/muse_chat_session.cpp) can queue a request before its connection is ready. On both 1.5.5 builds, the [talk button and home screen](../sdk/esp32/components/muse/muse_voice.c) share a readiness check. A clean idle close allows direct voice. A failed connection keeps the phone preferred during retries until direct voice recovers. The earlier experimental profile requires an open direct session to prefer Wi-Fi. Without a ready phone, Wi-Fi can still reconnect on demand. A lost connection during a turn will not automatically resend your speech. The SDK also offers a [phone-backed device session](../sdk/esp32/components/muse_gadget_ble/README.md#device-session) on BLE-only builds. Those turn off the existing Wi-Fi service, including its updater. A phone-backed session is a separate project if we later need more than voice.

## Why this stays separate

Compared our SDK at [8d55bb4a](https://github.com/paulobrien/muse-gadget-sdk/tree/8d55bb4a) with [upstream 85de4517](https://github.com/meta/muse-gadget-sdk/tree/85de4517). Both still check for a BLE proof key on boot. The current release pairs without creating that key. Its absence can trigger an owner reset in a hybrid build, clearing saved Wi-Fi, pairing and owner data. [Boot checks](../sdk/esp32/main/app.c) run even on an app-only install. Switching firmware slots does not undo erasure.

The hybrid lab overlay now opts into `MUSE_GADGET_KEEP_WIFI_OWNER`. A completed Wi-Fi setup with credentials, Wi-Fi, a stored node ID and a clean journal can keep using Wi-Fi when its Bluetooth proof key is missing. The setup marker stays in place. An unproven phone cannot use that marker to obtain audio. This does not create a Bluetooth pairing. A missing ID in this migration path withholds credentials. Existing reset recovery, unfinished setups and BLE-only profiles keep the SDK’s reset rules.

**Completing a new phone setup still replaces the owner and can erase notes and settings.** Use a spare gadget or back up before testing. Do not pair to test first boot alone.

The [Wi-Fi Voice Notes store](../sdk/esp32/components/muse/muse_journal_store.c) and the [BLE offline queue](../sdk/esp32/components/muse_gadget_ble/mg_ble.c) both use the 1,900,544-byte `mg_queue` partition. The [experiment](../sdkconfig.hybrid) disables the BLE queue. This prevents normal BLE queue writes but **does not prevent owner reset**. The SDK also [excludes](../sdk/esp32/components/muse/Kconfig) tap-to-interrupt, the custom Wi-Fi conversation mode and long Voice Notes when BLE audio is enabled. These lab images omit wake-word training and community OTA.

The [SDK's BLE notes](../sdk/esp32/README.md) distinguish verifying the client from encrypting the radio link. Treat test audio as potentially audible to others. Use a private test environment and a harmless prompt.

## Build only

Use PowerShell 7 and the [ESP-IDF 6.0.3 toolchain](windows.md#set-up-the-toolchain-again-if-needed). Run these from the repository root one at a time because ESP-IDF shares a component directory.

```powershell
.\Build-Muse.ps1 -Hybrid -Board s3-18
.\Build-Muse.ps1 -Hybrid -Board s3-175c
```

Outputs go to `$HOME/esp/b18blelab` and `$HOME/esp/b175cblelab`. Both use the respective Wi-Fi base profile, Wi-Fi-first routing, SBC and LC3. The build rejects public release options, an enabled BLE queue and bench automation. Leave the normal USB installer and OTA channels on the Wi-Fi profile.

## Offline results

The initial local builds at SDK `8d55bb4a` produced different 3,215,360-byte images, leaving 978,944 bytes in each 4 MiB slot. Each matched its Wi-Fi partition table, board identifier and flash capacity. The linked applications contain the BLE voice router, playback, Live call and Wi-Fi call entry points. Neither linked `mg_queue_mount`. These are build checks only. No board was flashed.

The Linux test run passed 146 SDK checks covering BLE, push-to-talk, playback, link policy, codecs and UI. The project checks include [all 256 combinations of routing inputs](../tests/ble-route.c), all 16 combinations of direct-session readiness with a ready phone, a phone joining and leaving without queue storage, and [filtered monitor output](../tests/test_ble_route.py). Use an LF checkout for the SDK’s vendored byte comparisons.

## Square first boot on 31 December 2026

The 16 MiB 1.8 V2 ran the Wi-Fi-first trial built from SDK `8d55bb4a` with local changes. Its lab version string is `1.0.0+g8d55bb4a.dirty`. A verified full backup preceded the install into slot 0. The full flash checksum matched the expected application and boot selection changes before restart. Slot 1 still held 1.4.4.

The square started the Bluetooth audio service, kept the existing Wi-Fi pairing, validated the image and returned online. Speaker, volume, microphone gain, brightness and sleep settings matched. There were no stored notes to test. This first boot did not exercise phone pairing or a Bluetooth voice turn. The 1.75C remains untested on this build.

### Square fallback test

The Muse app warned that setup would replace an existing device. The square paired again and returned online. Volume changed from 96 to 70 and the screen timeout from 30 to 120 seconds. Firmware status cannot identify which account entry the phone replaced.

The initial trial selected Wi-Fi, then Bluetooth with the gadget's Wi-Fi switched off. A three-second Bluetooth turn sent 13,040 bytes with none held at the end. Reply playback lasted 8.5 seconds and logged 16 buffer underruns. The counter alone does not measure the audible duration of gaps.

After Wi-Fi was switched back on, the square acquired an address within about one second and reported online at about 5.5 seconds. A hold selected Wi-Fi and showed a reply, but the user heard silence at 100% volume. A local speech sample was audible. The 5.62 seconds in the log counted samples supplied for caption timing. The [SDK text path](../sdk/esp32/components/muse/muse_chat_session.cpp) explicitly fills these with silence in `pace_silently()`.

The updated trial uses the [live push-to-talk client](../sdk/esp32/components/muse/muse_voice.c) for a Wi-Fi hold. The first six seconds can buffer while connecting. A short press on an awake gadget with Wi-Fi selected still starts a hands-free call. Press again to hang up before changing networks. Each new turn checks that the direct session is reachable and that the voice client is ready.

Three live Wi-Fi holds connected in 4.54, 1.10 and 0.91 seconds. All ended with zero peak, zero muted chunks and zero write errors. The USB monitor also observed 4.51 seconds of Bluetooth playback after the first call. The firmware was still announcing Wi-Fi holds to the phone. This could cause competing calls, though the trace cannot establish what the phone did. The follow-up trial suppresses both phone gestures for direct holds. It distinguishes a server stop, a closed media stream and a local hang-up, and reports the audio counters without call identifiers. Only a listening test confirms sound at the speaker.

With button isolation enabled on the square and the phone paired, the direct session connected in 3.14 seconds. The tester heard the full count to ten. The call reported 172 audio frames, zero dropped, a peak of 11,089, no muted chunks and no speaker write errors. This supports keeping the button events isolated. It does not establish the cause of each earlier disconnect.

The same square then completed a Wi-Fi → Bluetooth → Wi-Fi test with audible replies on both subsequent turns. With Wi-Fi disabled, the phone route captured 2.7 seconds (11,600 bytes, zero pending) and played a 5.15-second reply with two buffer underruns. After reconnection, USB confirmed another direct Wi-Fi push-to-talk turn with 163 frames, zero dropped, no muted chunks and no write errors. These were separate presses with the previous turn finished each time. This test did not cover a network change during speech, a sleeping phone or the round board.

### Bluetooth reply buffering

The Wi-Fi-first trial starts ordinary phone replies with 120 ms of audio, or at least 150 ms while the link is slow. A completed reply with gaps raises the next target by 20–80 ms, up to 240 ms. Each clean reply lasting at least a second reduces it by 10 ms. Reconnecting resets this history. Short clips drain on the sender's finish signal or after 100 ms without more data. Playback resumes immediately after a gap. Live calls and streams with an explicit depth limit use a separate target of at most 40 ms and keep the client's flow control.

In the [playback harness](../sdk/esp32/tests/mg_play_harness.c), two simulated 40 ms delivery delays in six seconds of PCM caused two gaps totalling 80 ms with the previous policy. The new policy waited 80 ms longer at the beginning and played every sample in order without a gap. This measures the player with synthetic input. A phone can still suspend Muse or stop delivering audio altogether.

The first test with the phone locked and Muse in the background used **live pacing**. The square sent 2.3 seconds over Bluetooth (10,320 bytes, zero pending). It began playback with 40 ms already available, with no extra wait. The 8.87-second reply had four underruns totalling 80 ms. The tester heard a small glitch near seven or eight.

After a live underrun the follow-up build waits for at least 70 ms of queued audio before speeding up to recover the last 40 ms of delay. Larger delays still trigger the original catch-up behaviour, and reply boundaries and flushes clear the delay history. The start threshold and live credit limits are unchanged. In nine synthetic 8.8-second PCM runs with two early delays and two later delays of 0–80 ms, total gap time fell from 660 to 510 ms. The number of gaps fell from 24 to 23. This mainly reduced gap length.

On the second locked-phone count to ten, the tester heard a smooth reply throughout. The square sent 2.6 seconds over Bluetooth (11,360 bytes, zero pending). Live playback again started with 40 ms buffered and no extra wait. The 9.05-second reply had 12 underruns totalling 180 ms, four early. The decoder tries to cover these gaps with audio concealment, so the counter cannot measure audible silence. One run per build with different delivery timing is too little to establish whether the change consistently improves playback.

To test background playback, connect Muse on the phone, switch off Wi-Fi on the square and leave Muse running in the background. Lock the phone. Hold the physical talk button, ask a short question and release. Repeat after a few minutes with the screen locked. Check for `Talk route ble`, pending bytes and the final Bluetooth buffer summary in the USB monitor. The summary measures audio held at first playback, time spent waiting after the first packet, total short gaps and early underruns. Restore Wi-Fi afterwards and wait for Ready before testing the direct route.

## Check the route over USB

On an already provisioned lab gadget, close other serial monitors and run this from PowerShell with the [local Python environment](../README.md#develop). Replace `COM8` with the USB port for the board under test.

```powershell
.\.venv\Scripts\python.exe ble_monitor.py COM8 --seconds 90
```

The [monitor](../ble_monitor.py) sends no console commands and writes no files. It prints elapsed time, the selected route, capture counts, call phases and playback underruns when present in firmware logs. `Talk route held` is provisional. Look for a subsequent Bluetooth or discard event. `Talk route ble` means the phone path was selected. Only an audible reply with Wi-Fi unavailable confirms an end-to-end call.

## Hardware acceptance plan

1. Start with one spare or explicitly disposable gadget. Before changing an existing device, verify a fresh full backup and the restore path, send any notes you want to keep and have the owner’s pairing details ready. Get approval for the reset. Keep the other board on Wi-Fi as a control.
2. First boot the hybrid without accepting any pairing prompt. Check the existing Wi-Fi pairing, saved networks and local data. Stop on any change. Only after accepting the data loss, pair from the Muse app with community devices enabled. Confirm setup on the gadget. Check Wi-Fi alone, touch, sound and display orientation. Record the exact phone OS and Muse version.
3. Keep the phone connected to the internet with Bluetooth on and Muse in the foreground. Hold the physical talk button, ask for a count to ten and release. Check for `Talk route wifi`. Turn off **Settings → Wi-Fi → Wi-Fi** on the gadget without forgetting the network. Repeat and check for `Talk route ble` and a complete spoken answer. Turn Wi-Fi back on, wait for Muse to reconnect and check that the next press returns to `Talk route wifi` with the phone still connected. Save timings and route names only.
4. Repeat with the phone locked, then after walking out of Bluetooth range and returning. Check that one press gives one reply, that the speaker stops cleanly and that returning to Wi-Fi works after the phone disconnects. Test Live call separately. Compare idle drain before testing the second board.
5. Before any public update, preserve Wi-Fi operation for existing owners until they explicitly add Bluetooth, keep note storage separate and test recovery, voice features and battery life on both models.

## Earlier watch investigation

The notes below refer to watch app 0.5.3 and SDK `6823c8d2` on 18 December 2026. The [current watch app](https://github.com/paulobrien/muse-gadget-amazfit) uses Zepp and a private relay.

## Watch and phone

The [wire specification](https://github.com/facebookincubator/muse-gadget-sdk/blob/ble-preview/protocols/mgcommands.h#L108-L140) requires the gadget to advertise and serve Control and Data, and to support Link setup from the same peripheral. The [setup protocol](https://github.com/facebookincubator/muse-gadget-sdk/blob/ble-preview/protocols/README.md) allows Wi-Fi to be optional or absent. It still requires a real setup exchange, an owner action, credential storage and proof.

The public [Zepp BLE Central API](https://docs.zepp.com/docs/guides/framework/device/ble-central/) and [Bluetooth reference](https://docs.zepp.com/docs/reference/device-app-api/newAPI/ble/createConnect/) expose client operations and Zepp messaging. The 30 functions in [device-types 4.0.0](https://www.npmjs.com/package/@zeppos/device-types) include 24 mst functions and six messaging/connection functions. None accepts advertising data or registers a local GATT service. Building a remote service profile is a client operation. This is a public API finding. It does not rule out a future vendor extension. Verify by demonstrating a custom 128-bit service seen by a separate scanner, writes and notifications, while the normal Zepp link remains up.

Android supports [advertising](https://developer.android.com/reference/android/bluetooth/le/BluetoothLeAdvertiser) and [GATT servers](https://developer.android.com/reference/android/bluetooth/BluetoothGattServer) on compatible devices. A local bridge still needs a supported endpoint inside the Muse app or a separate radio for pairing. The [SDK test app manifest](../sdk/android/musegadgetstest/AndroidManifest.xml) exports the launcher and keeps its projection and touch services private. It is a test client. It does not establish what the production Muse app exports. No public third-party Muse binding or same-phone BLE pairing path was found. [Muse Launcher](https://github.com/Holy-Coders/muse-launcher) documents a second phone for initial pairing. [SDK issue 502](https://github.com/facebookincubator/muse-gadget-sdk/issues/502) tracks Android pairing. No Android ADB interface was detected, so the production app was not tested on a phone.

The [Zepp side service](https://docs.zepp.com/docs/reference/side-service-api/fetch/) can still reach an HTTPS relay. The existing watch relay already uses a paired Linux SDK session. The [BLE session](https://github.com/facebookincubator/muse-gadget-sdk/blob/ble-preview/protocols/mgcommands.h#L1106-L1128) expects the phone to transport an authenticated gadget session. Reimplementing its framing on Cloudflare cannot make the phone discover Zepp. Keep the current watch recordings, complete-file playback, outfit checks and private conversion cache. The BLE call video stream is distinct from the identity API's reusable outfit animations.

## Audio and routing measurements

All seven Python reference checks in [test-vectors](../sdk/protocols/test-vectors/README.md) passed. [The route test](../tests/ble-route.c) compiled the SDK C implementation and checked 256 combinations for each of four policies. Wi-Fi first selects the direct path whenever ready and uses the SDK’s automatic decisions otherwise. Automatic selection chose the Wi-Fi path 196 times, BLE 16, queue 16 and held 28. These are exhaustive flags, including artificial combinations, not usage probabilities.

[The audio check](../tests/ble_opus_probe.py) exercised the Zepp relay encoder at 10 kb/s with two seconds of synthetic PCM. The relay decoded all 100 frames. The 3,553 bytes included 800 bytes of Zepp packet headers. Zero of the 100 raw packets matched the length and TOC for [the SDK capture format](../sdk/protocols/mgcommands.h). This tests relay output, not a recording from the physical watch. The phone must negotiate a compatible codec before any direct transport experiment.

| Format | Audio payload per second | Implication |
| --- | ---: | --- |
| Current Zepp reply sample, with file framing | 1,776.5 B | Measured for this signal |
| SDK optional Opus capture | 2,000 B | 16 kHz, mono, 20 ms, CELT-only, 40 B per packet |
| SDK default LC3 capture | 4,000 B | 32 kb/s before transport overhead |
| SDK default SBC capture | 7,500 B | 60 B every 8 ms |

A previously observed Zepp speed around 3.5 KB/s would struggle with default LC3 or SBC in real time. A native BLE link has different overhead. No latency or battery improvement is claimed. [Issue 652](https://github.com/facebookincubator/muse-gadget-sdk/issues/652#issuecomment-7838841556) reports LC3 despite Opus being advertised. [Issue 545](https://github.com/facebookincubator/muse-gadget-sdk/issues/545#issuecomment-7429046360) reports an iOS background capability change after the preview. [Issue 866](https://github.com/facebookincubator/muse-gadget-sdk/issues/866) used a custom voice-note path on a different board. Neither verifies locked-phone Live calls here.

## Reproduce the offline checks

From this repo with a C compiler, Python 3 and the separate Zepp project's local relay image available, run the following in a POSIX shell.

```sh
set -e
for test in sdk/protocols/test-vectors/*_ref.py
do
    python3 -B "$test"
done
src=sdk/esp32/components/muse_gadget_ble
cc -std=c11 -Wall -Werror -I"$src/include" tests/ble-route.c "$src/mg_route.c" -o ./build-ble-route
./build-ble-route
docker run --rm --network none -i muse-watch-voice:local python -B - < tests/ble_opus_probe.py
```

## Questions for Muse

1. Is there a supported one-phone approval flow for a gadget that communicates through a vendor companion, such as an app link or short-lived device code bound to a per-installation public key? What are the revocation and distribution requirements?
2. Can a companion deliver voice clips and receive replies through an official phone interface without advertising custom GATT services? Which codecs and background behaviours are supported on each platform?
3. For public distribution, what is the approved model for a user-owned relay or an Android runtime? The [token terms](https://gadgets.muse.ai/sdk-terms) restrict token sharing, public distribution of embedded credentials and handling other users' data. Keep personal credentials and private relay access out of distributed builds.
