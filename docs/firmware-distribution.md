# Installing and updating Waveshare firmware

## Chrome and Edge

The [community USB installer](https://muse-gadget-flasher.pages.dev/) offers a development-signed Wi-Fi preview for a spare S3-18 V2 or [S3-175C](https://muse-gadget-flasher.pages.dev/?board=s3-175c). The 32 MiB round build has simulated USB coverage and awaits hardware testing. It uses pinned esptool-js for backup and flashing, and the SDK's version and token helpers. The [installer guide](../flasher/README.md) explains the separate local and hosted builds. A real V2 passed the local backup and identical-app reinstall. The four-region factory install still needs physical testing.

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

**Boards installed with the community Chrome flasher still need USB for updates.** The public preview uses the SDK development key. Plan for a USB upgrade to establish the release key before the first community OTA release.

The December Wi-Fi build enables `CONFIG_HOMEHUB_OTA_ENABLED` and bootloader rollback. The two 4 MiB application slots are at `0x20000` and `0x420000`. The SDK has an HTTPS installer and a local Bluetooth setup command. It does not provide our release channel or a user-facing check for our builds. See [product integration](../sdk/esp32/docs/product-integration.md) and [ESP-IDF rollback](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/system/ota.html).

Before offering updates, establish a dedicated signing key using a reviewed USB installation. The SDK development key is public. Keep release signing material outside Git and the download service. Require the exact model, Wi-Fi profile, partition layout and an increasing release number. Older images can omit model metadata, so explicitly reject missing metadata for this channel.

Start with a manual check while plugged in and idle. Show the proposed version, require confirmation, then use the SDK update gate and write only the signed application to the inactive slot. Keep USB recovery available. Test wrong model, invalid signature, interrupted download, failed first boot, rollback and successful reboot with pairing preserved on spare hardware.
