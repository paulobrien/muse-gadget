# Muse over Bluetooth on the S3-18 and Amazfit Active 3 Premium

Investigated 18 December 2026. The [BLE preview](https://github.com/facebookincubator/muse-gadget-sdk/releases/tag/ble-preview) is already an ancestor of the pinned SDK fork at `6823c8d2`. The findings below apply to that checkout and watch app 0.5.3. No production relay changes are needed to run these offline checks.

## Decision

Test the hybrid firmware first on a spare S3-18. Keep Zepp and the private relay for the watch. A documented phone-side authorisation handoff would make onboarding much easier. A separate supported media interface would be needed to replace the relay as well.

## ESP32 experiment

**Booting the hybrid build can remove pairing and saved Wi-Fi.** Existing Wi-Fi builds do not create the BLE proof key. The [startup check](../sdk/esp32/main/app.c) in `app_run` tests `mg_proof_k` when BLE audio is enabled. A missing key on an already configured device can invoke `unusable_setup_at_boot` and the owner reset flow. Even an app-only update can hit this. Restoring only the Wi-Fi firmware cannot recover erased settings.

Build in PowerShell 7 using the existing ESP-IDF 6.0.3 setup from the [Windows guide](windows.md).

```powershell
.\Build-Muse.ps1 -Hybrid
```

The verified application image was 3,149,824 bytes with 1,044,480 bytes free in its 4 MiB slot. The partition table matched the experimental Wi-Fi build byte for byte. The symbol table included `mg_ble_live_call`, `mg_voice_route`, `mg_queue_mount` and `muse_voice_call_start`. The full `mg_session_open` entry point was absent. The configuration contained no SDK token and the binary scan found no SDK token pattern. SHA-256 of this local image is `e52cec058c128684075effd34ac72bb0f1f51d3aba5229f01b1f71068e81e9eb`. A rebuild may differ.

The isolated build directory is `$HOME/esp/b18dual`. The [overlay](../sdkconfig.hybrid) uses the original S3-18 identity, flash layout and memory settings. It keeps the experimental avatar features and Wi-Fi voice, enables SBC, LC3, automatic push-to-talk routing, the BLE Live call option, watchdogs and boot guard. The existing Wi-Fi build commands and flasher are unchanged. The [1.75C gadget overlay](../sdk/esp32/devices/sdkconfig.muse-waveshare-s3-175c-gadget) uses the wrong product code for this board. Do not flash that board's image here.

- [Routing](../sdk/esp32/components/muse_gadget_ble/mg_route.c) is selected per press. A connected, subscribed, proven client that enabled push-to-talk wins even on working Wi-Fi. Otherwise a ready Wi-Fi path wins. During a connection burst a turn can be held. With no client the offline queue must be enabled and have space. A Wi-Fi path selection alone does not guarantee delivery.
- [Device session](../sdk/esp32/components/muse_gadget_ble/Kconfig) requires standalone mode. Hybrid audio does not give every Wi-Fi feature a cellular fallback. There is no documented handoff of an active call between transports. The S3-18's custom tap-to-interrupt [depends on BLE audio being off](../sdk/esp32/components/muse/Kconfig). The software AEC experiment, BLE video, HID and unbenchmarked optional Opus codec are excluded.
- Start with a spare or a fresh, verified full backup of the working device, plus access to the original SDK token and network credentials. Keep backups private. Plan for fresh setup. Use a trusted environment with synthetic or non-sensitive audio. The [preview notes](https://github.com/facebookincubator/muse-gadget-sdk/releases/tag/ble-preview) warn about unencrypted traffic. A successful token proof does not establish confidentiality for every stream.
- First verify panel, touch, battery, audio, paired name and available heap. Establish a Wi-Fi baseline with the phone disconnected. Pair through Muse, verify a short BLE turn, then disable the access point and try on cellular. Check speaker playback and Live call separately. Lock the phone, then disconnect and reconnect. Confirm whether queued clips deliver once, with the queue explicitly enabled. Finally compare power and free memory over identical screen-off intervals. These hardware checks are outstanding.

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
