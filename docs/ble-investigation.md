# Bluetooth voice on the Waveshare 1.8 V2 and 1.75C

## Can I take the gadget out today?

Yes, with a 2.4 GHz phone hotspot. Save it as [another network](boards.md#personal-settings-in-144) before leaving home. With no connection you can still record [Voice Notes](voice-notes.md) and send them manually later. **Bluetooth → Phone setup** on the public 1.4.4 build handles provisioning. It cannot carry voice.

## What the phone could do

The [official SDK](https://github.com/meta/muse-gadget-sdk) supports a separate Bluetooth Low Energy (BLE) voice service in the Muse phone app. The first test should use the existing app on cellular. There is no need for the Amazfit relay or an Android headset connection. Phone support for our two board profiles still needs checking on hardware.

| Action | Expected behaviour in this experiment |
| --- | --- |
| Hold the physical talk button | A connected phone that has proved ownership, subscribed and enabled push-to-talk gets the audio, even on working Wi-Fi. Release to finish. The phone can stream a reply to the speaker. |
| Phone still connecting | A ready Wi-Fi path can take the turn. Otherwise the firmware can hold audio briefly for a connecting client. A route decision alone does not confirm delivery. |
| No ready phone | The hybrid tries the existing Wi-Fi path. With neither connection, do not expect an answer or a saved recording. |
| Start a Live call | The [separate Live call request](../sdk/esp32/components/muse/muse_call.c) needs a compatible client to answer. Test it separately from push-to-talk. |
| Move out of Wi-Fi during a call | No supported handover of an active call was found. Start another turn after the phone connects. |
| Send a long note, update firmware or fetch an outfit | The phone does not provide general internet access in this profile. Use 1.4.4 and Wi-Fi for these tasks. |

The [router](../sdk/esp32/components/muse_gadget_ble/mg_route.c) decides per press. The SDK also offers a [phone-backed device session](../sdk/esp32/components/muse_gadget_ble/README.md#device-session) on BLE-only builds. Those turn off the existing Wi-Fi service, including its updater. A phone-backed session is a separate project if we later need more than voice.

## Why this stays separate

Compared our SDK at [8d55bb4a](https://github.com/paulobrien/muse-gadget-sdk/tree/8d55bb4a) with [upstream 85de4517](https://github.com/meta/muse-gadget-sdk/tree/85de4517). Both still check for a BLE proof key on boot. The current release pairs without creating that key. Its absence can trigger an owner reset in a hybrid build, clearing saved Wi-Fi, pairing and owner data. [Boot checks](../sdk/esp32/main/app.c) run even on an app-only install. Switching firmware slots does not undo erasure.

The [Wi-Fi Voice Notes store](../sdk/esp32/components/muse/muse_journal_store.c) and the [BLE offline queue](../sdk/esp32/components/muse_gadget_ble/mg_ble.c) both use the 1,900,544-byte `mg_queue` partition. The [experiment](../sdkconfig.hybrid) disables the BLE queue. This prevents normal BLE queue writes but **does not prevent owner reset**. The SDK also [excludes](../sdk/esp32/components/muse/Kconfig) tap-to-interrupt, the custom Wi-Fi conversation mode and long Voice Notes when BLE audio is enabled. These lab images omit wake-word training and community OTA.

The [SDK's BLE notes](../sdk/esp32/README.md) distinguish verifying the client from encrypting the radio link. Treat test audio as potentially audible to others. Use a private test environment and a harmless prompt.

## Build only

Use PowerShell 7 and the [ESP-IDF 6.0.3 toolchain](windows.md#set-up-the-toolchain-again-if-needed). Run these from the repository root one at a time because ESP-IDF shares a component directory.

```powershell
.\Build-Muse.ps1 -Hybrid -Board s3-18
.\Build-Muse.ps1 -Hybrid -Board s3-175c
```

Outputs go to `$HOME/esp/b18blelab` and `$HOME/esp/b175cblelab`. Both use the respective Wi-Fi base profile, automatic routing, SBC and LC3. The build rejects public release options, an enabled BLE queue and bench automation. Leave the normal USB installer and OTA channels on the Wi-Fi profile.

## Offline results

Both local builds at SDK `8d55bb4a` produced different 3,215,360-byte images, leaving 978,944 bytes in each 4 MiB slot. Each matched its Wi-Fi partition table, board identifier and flash capacity. The linked applications contain the BLE voice router, playback, Live call and Wi-Fi call entry points. Neither linked `mg_queue_mount`. These are build checks only. No board was flashed.

The Linux test run passed 146 SDK checks covering BLE, push-to-talk, playback, link policy, codecs and UI. The 76 project checks include [all 256 combinations of routing inputs](../tests/ble-route.c), a phone joining and leaving without queue storage, and [filtered monitor output](../tests/test_ble_route.py). Use an LF checkout for the SDK’s vendored byte comparisons.

## Check the route over USB

On an already provisioned lab gadget, close other serial monitors and run this from PowerShell with the [local Python environment](../README.md#develop). Replace `COM8` with the USB port for the board under test.

```powershell
.\.venv\Scripts\python.exe ble_monitor.py COM8 --seconds 90
```

The [monitor](../ble_monitor.py) sends no console commands and writes no files. It prints elapsed time, the selected route, capture counts, call phases and playback underruns when present in firmware logs. `Talk route held` is provisional. Look for a subsequent Bluetooth or discard event. `Talk route ble` means the phone path was selected. Only an audible reply with Wi-Fi unavailable confirms an end-to-end call.

## Hardware acceptance plan

1. Start with one spare or explicitly disposable gadget. Before changing an existing device, verify a fresh full backup and the restore path, send any notes you want to keep and have the owner’s pairing details ready. Get approval for the reset. Keep the other board on Wi-Fi as a control.
2. Pair from the Muse app with community devices enabled. Confirm setup on the gadget. Check Wi-Fi alone, touch, sound and display orientation. Record the exact phone OS and Muse version.
3. Keep Bluetooth and mobile data on. Switch off the phone hotspot and ensure the gadget cannot reach any saved network. Open Muse in the foreground. Hold the talk button, ask for a count to ten and release. Look for `press goes to ble` in a filtered USB trace **and** hear the full answer on the gadget. Save timings and route names only.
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

All seven Python reference checks in [test-vectors](../sdk/protocols/test-vectors/README.md) passed. [The route test](../tests/ble-route.c) compiled the SDK C implementation and checked 256 combinations for each of three policies. Automatic selection chose the Wi-Fi path 196 times, BLE 16, queue 16 and held 28. These are exhaustive flags, including artificial combinations, not usage probabilities.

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
