# Installing and updating Waveshare firmware

**Current release · 1.4.4** for the 1.8 V2 and 32 MiB 1.75C. Use [Wi-Fi updates](#wi-fi-updates) for an existing community installation. On the round board, [check the charge cutoff requirements](battery.md#round-charge-cutoff-in-144) before upgrading. A personal wake phrase needs a separate [USB settings step](../flasher/README.md#install-a-personal-wake-phrase) after the update. Leave listening off during setup.

## Chrome and Edge

The [community USB installer](https://muse-gadget-flasher.pages.dev/) offers a signed Wi-Fi preview for a spare S3-18 V2 or [S3-175C](https://muse-gadget-flasher.pages.dev/?board=s3-175c). The 32 MiB round board passed direct USB and Wi-Fi firmware tests. The Chrome installation path has been tested in simulation. It uses pinned esptool-js for backup and flashing, and the SDK's version and token helpers. The [installer guide](../flasher/README.md) explains the separate local and hosted builds. A real V2 passed the local backup and identical-app reinstall. The four-region factory install still needs physical testing.

On 19 December 2026, the [live board list](https://meta.github.io/muse-gadget-sdk/boards.json) omitted the S3-18. The [ESP32 workflow](https://github.com/meta/muse-gadget-sdk/blob/8dc5508a/.github/workflows/esp32.yml) already builds `muse-waveshare-s3-18`. The [site job](https://github.com/meta/muse-gadget-sdk/tree/8dc5508a/web-flasher#adding-a-board) packages only boards in its catalogue.

The upstream [board catalogue proposal](https://github.com/meta/muse-gadget-sdk/pull/890) uses the stock profile and this entry in `web-flasher/boards.json`.

```json
{
  "board": "muse-waveshare-s3-18",
  "name": "Waveshare ESP32-S3-Touch-AMOLED-1.8",
  "usb": ["303a:1001"]
}
```

Add a note in both supported languages in `i18n.js`. Recommend backing up the Waveshare demo and selecting the exact model printed on the board. Many S3 boards share this USB ID. The [board notes](https://github.com/meta/muse-gadget-sdk/blob/8dc5508a/esp32/devices/README.md) describe two revisions and testing on V2. Test the stock image on V2 before submitting the change. Keep the original revision listed as untested until someone verifies it.

For our build, use a separate HTTPS site with a clearly labelled community profile. The upstream workflow restricts public deployment to the official repository. A fork needs its own deploy job. Use its vendored Web Serial tools, notices, restrictive script policy and `make_manifest.py`. Publish only reviewed build outputs. Keep the SDK token local to the browser and board. Never distribute a device dump, NVS, personal clips, keys or local configuration. Test a fresh install and a settings-preserving update separately.

## Wi-Fi updates

On test builds from 1.1.3, enable **Settings → About → Daily check** to check for an update when the gadget is awake, unlocked, idle, online and USB powered. The first check is eligible one minute after boot. Further checks wait 24 hours of uptime since the last check. Restarting resets that timer. The check does not wake the gadget or install an image. Open About and confirm installation on the device. If the two-minute offer expires, check again.

The hosted installer provides the community preview channel for S3-18 V2 (16 MiB) and S3-175C (32 MiB). A 16 MiB S3-175 is a different device. Local experimental builds and older versions without **Check for updates** need a [USB installation](../flasher/README.md#install) first. Save the full backup privately. If the installer detects a saved note, review and export or send it before deciding whether to delete it. Never erase a note to troubleshoot a Wi-Fi update.

1. Connect USB power, wait for Muse to be online and finish any call or recording.
2. Open **Settings → About → Check for updates**. You can leave without installing. The offer is valid for two minutes.
3. Review the version and tap **Install and restart**. Keep USB connected. The app downloads over Wi-Fi, verifies and reboots automatically.
4. Check the FW row and confirm Muse reconnects. A second check should report **Up to date**.

If the check or download fails, the running slot stays selected. Retry after checking power and connectivity. A new image must connect to the Muse control service within five minutes of boot. If it fails, the SDK attempts rollback to the previous valid slot. If the old version reappears, check connectivity before retrying. For a boot loop, keep the backup and follow [USB recovery](windows.md). Do not run a factory install merely to check an update. The wired console's `>update.status` reports phase, progress, slot address, validity and USB power without returning credentials.

### Release design

Cloudflare Pages hosts two signed binary manifests and content-addressed applications alongside the [USB installer](../flasher/README.md#publish-the-pages-preview). Use a manual check or enable the optional daily check. Installation always requires on-device confirmation. There is no device registration, telemetry upload or scheduled Worker. Releases use one preview channel. Publish a strictly larger numeric X.Y.Z for every new build, even if only the commit suffix differs. Keep the signed installer and manifests together in a single deployment.

The signed payload is the exact policy string in [community_manifest.h](../sdk/esp32/main/community_manifest.h) followed by a zero-padded 32-byte ASCII version, unsigned little-endian file length, SHA-256 of the entire signed file and a 64-byte P-256 ECDSA signature over the preceding bytes. The policy binds the channel, board, voice profile and expected partition-table digest. The device also checks the running and target slot addresses and sizes, flash capacity and application board and model metadata. The URL comes from the verified digest on a fixed HTTPS origin. The updater rejects redirects, unsolicited URLs and forced installs.

The SDK writes the inactive 4 MiB slot at `0x20000` or `0x420000`. It verifies the downloaded file by readback and uses ESP-IDF's RSA-3072 signed-app check before switching slots. The update leaves the bootloader, partition table, pairing and note storage in place. The SDK uses its own OTA metadata and health record. This is software update verification. Hardware secure boot, flash encryption and irreversible eFuse changes are outside this workflow. Someone with physical access can still replace firmware over USB.

### Hardware test

On 27 December 2026 a Waveshare S3-18 V2 upgraded over Wi-Fi from 1.1.0 to 1.1.1. An earlier check failed for an undetermined reason. The successful check took about five seconds. From tapping **Install and restart**, it took about 29 seconds to boot the second slot at `0x420000` and 42 seconds in total to report **Online**. The new slot was marked valid. Pairing, speaker state, volume, microphone gain, brightness and sleep timeout matched the pre-update readings.

The 1.8 voice note area was empty before and after this test.

On 28 December 2026 a 32 MiB Waveshare S3-175C upgraded over Wi-Fi from `1.1.1+g6fb93c3d` to `1.1.2+g4fc6e8b1`. USB supplied power and read-only diagnostics. The board switched from slot `0x20000` to `0x420000`. From the first observed installing state, the monitor saw the new version after about 49 seconds, a valid slot after 52 seconds and **Online** after 55 seconds.

Pairing, speaker state, volume, microphone gain, brightness and sleep timeout matched. Auto rotation retained the saved upright reference of 1 and reported the same 90° panel turn. The animation service reported **current**. All six clips were available with the same pack size. Over four seconds the decoder processed 66 frames, the UI displayed 54 and the error count stayed at zero.

After the restart, a second check in **Settings → About** reported **Up to date**. The owner confirmed that the display was upright with both buttons on the right.

Neither test exercised rollback or verified an upgrade with a saved voice recording. The 1.75C already had a saved calibration, so a fresh install still needs a separate check of its default orientation.

### Local trial on both daily boards

On 28 December 2026, the 1.8 V2 and the 1.75C moved from 1.1.1 and 1.1.2 respectively to signed `1.1.3+gc43acd22` via USB. Each app was 2,822,144 bytes in a 4 MiB slot. Full flash backups were protected with Windows DPAPI and decrypted for verification under the same account. The previous app and its valid boot record stayed intact. Only the inactive slot and its selection sector changed before restart. Both devices booted slot 0, validated it, reconnected with the original pairing and retained all six animation clips. The test started with no saved notes. This was a local trial. The hosted images and feeds did not change.

The [AMOLED layout update](boards.md#amoled-layout-in-114) followed on the same day. Both units booted signed `1.1.4+g77ab2232` from slot 1 and marked it valid. Each signed app still occupied 2,822,144 bytes. We verified new [protected backups](windows.md#protected-usb-trial-backups), the complete flash contents before restart, the previous 1.1.3 slot, the settings and the empty note store. Both devices reconnected with the same pairing, rotation calibration and six animation clips. This was a local USB installation. The next local test, [Outfit colours](boards.md#outfit-colours-in-115), uses signed `1.1.5+g2fbe2199` in slot 0 with 1.1.4 retained in slot 1. To offer a subsequent OTA to these two units, use a version higher than 1.1.5.

### Hosted 1.1.5 preview

On 28 December 2026, we published version 1.1.5 for both boards through the Chrome installer and Wi-Fi feeds. The signed apps match the tested USB builds at SDK commit `2fbe2199`. Both gadgets returned online, kept their pairing and six animation clips, and passed the Appearance switch and redraw checks. The 1.1.7 preview supersedes this release.

| Board | Signed app SHA-256 |
| --- | --- |
| 1.8 V2 | `8b65ea4c10822af8705efbe8b728e579e221e2aa4359cb200a1a0591d6fd8b77` |
| 1.75C | `66f483ac6a215c4290d54424a63d3a04b1d5c829b7ae81b9d11e8a04a5a5bc23` |

### Local 1.1.6 trial

Both Wi-Fi images were built and signature-verified at SDK commit `e340c4a3` for the [four-page layout and round key hints](boards.md#local-116-trial). The Chrome installer and OTA feeds stayed on 1.1.5 during the trial.

Both boards received the trial over USB. We decrypted and verified each protected backup before writing, 32 MiB for the 1.75C and 16 MiB for the 1.8. The signed app in slot 1, selection data, settings, empty note area and complete flash checksum were verified before boot. Slot 0 keeps 1.1.5. Both boards marked the trial valid and reconnected with their original pairing, preferences and six animation clips. A simulated swipe opened Voice Notes and the return swipe from the page to its left ran the readiness check again. No note was recorded. The 1.8 motion sensor was active on the first boot. The 1.75C sensor was inactive on its first boot and reported face-up acceleration after a normal restart. Physical key alignment still needs a hands-on check.

The owner subsequently confirmed [lift to wake](boards.md#rotation-and-lift-to-wake) on the round trial unit. Its counter reached three. The initial sensor startup failure remains under investigation.

The 1.8 subsequently ran a local [Ogg Opus delivery test](voice-notes.md#could-long-notes-appear-as-one-message). After the test we restored the original signed 1.1.6 app and the remaining bytes of the slot from the verified backup. The board marked the restored image valid, reconnected and reported the same preferences, active motion sensor and six clips. At that point slot 0 still held 1.1.5.

### Hosted 1.1.7 preview

The signed Wi-Fi builds at `1.1.7+gca870ffa` introduce [single-message Voice Notes](voice-notes.md#delivery) and [lower the round idle avatar](boards.md#local-117-trial). On 28 December 2026 we published both boards together. The hosted files match the tested images byte for byte. Both test units ran this version from USB before publication. An upgrade from an earlier version over Wi-Fi still needs a physical test.

| Board | Signed app SHA-256 |
| --- | --- |
| 1.75C, 32 MiB | `9a6e4413f57dcf923dbf562ddfdbfd61a6f011a4d4a7fa3abf13e31bd16a6c0d` |
| 1.8 V2, 16 MiB | `61056c181abac25f0a86fbde0333ae0302f807f212b97189827ba2071d2fce90` |

We verified full protected backups before installing over USB. Both boards passed the full flash checksum after writing slot 0 and updating the boot selection. Slot 1 retains 1.1.6. Both marked 1.1.7 valid, reconnected with their original pairing, preferences and six clips, and reported active motion sensors. Simulated swipes opened Voice Notes from Home and again from Latest Reply. The in-memory readiness checks passed with zero recorded frames. The full-length Muse delivery test used the separate 1.8 test image described in [Voice Notes](voice-notes.md#could-long-notes-appear-as-one-message).

### Local 1.1.8 Hey Muse trial

This [opt-in build](boards.md#hey-muse-in-the-local-118-trial) includes the local wake detector and the full Voice Notes recorder on both AMOLED boards. At the time of that trial the public installer and OTA feeds remained on 1.1.7. The trial uses the same partition layout and signing keys.

On the 1.8, the first two memory profiles left about 36 and 42 KiB of DMA-capable RAM free while online. Both were below the 48 KiB required to start the animation task. The combined profile at SDK revision `6ba734e4` prefers PSRAM for model buffers, sends display bands in four-row pieces, and caps the permanent Wi-Fi pool at four transmit and six receive buffers. The decoder keeps its safety margin. Check that frames advance after boot. Compare the coverage mask with the poses actually available for this outfit.

On 28 December 2026 both boards passed protected full-flash backup and post-write verification. Slot 1 holds the signed 1.1.8 trial and slot 0 retains 1.1.7. Pairing, settings and the empty note store were preserved. Both devices marked the image valid and came online with motion active and the detector ready in Off mode.

| Board | Signed app SHA-256 |
| --- | --- |
| 1.8 | `97e499ffd1939074a1dad14256732522ea9157e6c1a8345238fa12d5ff1de741` |
| 1.75C | `9adb14cc3eff442c66f004534b08d62aa89aae3efacb34a3846e8243c15c1e58` |

The automatic check expected all six poses. It timed out while the gadgets refreshed their packs. Both subsequently showed five poses (mask 31, no celebration), advancing Home frames and zero decoder errors. The Voice Notes readiness check ran on entry from Home and again from Latest Reply. On the round unit the first simulated swipes did not trigger the check until a normal restart. Retest with physical gestures. No microphone recording or live message was made. The full-length Ogg Opus regression used synthetic audio offline.

### Hosted 1.4.4 preview

Use the [1.4.4 release source](https://github.com/paulobrien/muse-gadget/tree/v1.4.4) and its pinned SDK to reproduce this build. Subsequent host test and help text changes do not affect the published images.

Both USB and OTA use the same signed application for each board. The release
uses SDK [164e2302](https://github.com/paulobrien/muse-gadget-sdk/commit/164e2302476fc4017a8d11cd68e2ef18ffd65a07).
Enhanced speech is the default. Original stays available. Both images support
personal wake phrases. The 1.75C includes the guarded charge cutoff. See the
[power checks and hardware test results](battery.md#round-charge-cutoff-in-144).

| Board | Signed bytes | Application SHA-256 |
| --- | ---: | --- |
| 1.8 V2 | 3,084,288 | `32e24e463cecccfcf5cfd153d7b2f71c8eb72a7aa506b898c86751b302430f39` |
| 1.75C | 3,084,288 | `33aae07b4323cfd04cccf15fba5b69cedfaa44a46e9a0c90a53186770f32545b` |

Release checks used signed image verification and simulated USB hardware.
On-device installation of this build is a separate Wi-Fi test.

### Signing and recovery

The publisher keeps the app and manifest private keys encrypted using Windows DPAPI for the current user outside the checkout. Cloudflare receives only public files. The SDK pins the manifest public key and records the application signing fingerprint. The running signed app supplies the RSA trust anchor. A matching Windows identity is required for signing. Never upload the key store, unsigned IDF output, device dumps or the entire staging tree. Preserve a recoverable backup of the Windows signing identity and protected key store separately from the published site. A copy of the encrypted file alone may be insufficient on a replacement PC.

For a fork, choose a separate HTTPS origin and establish an independent signing identity in a fresh checkout. Replace the public header via the explicit initialization step in `flasher/signing.py` before the first build. Key loss, a compromise, a channel change or an incompatible layout requires a new trusted USB installation. Withdrawing a release on Pages stops new offers. To repair an already installed release wirelessly, ship a higher version with the fix.
