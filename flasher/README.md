# Muse community USB installer

This local preview installs the Wi-Fi conversation build on a **Waveshare ESP32-S3-Touch-AMOLED-1.8 V2** with 16 MiB flash. The two round models are listed for identification only. Their buttons and wiring differ. Confirm the PCB marking yourself. The shared USB identifier and flash size cannot identify this model.

## Run on Windows

Use desktop Chrome or Edge and a USB data cable. Close other serial tools. The [Windows build guide](../docs/windows.md) covers the local Python environment and ESP-IDF. Use Node 24 for the browser build.

From the repository root, prepare the [S3-18 build](../docs/boards.md) if you do not already have it.

```powershell
git submodule update --init sdk
pwsh -NoProfile -File .\Build-Muse.ps1 -Board s3-18 -Experimental
```

Prepare and serve the installer.

```powershell
npm --prefix flasher ci --ignore-scripts
.\.venv\Scripts\python.exe flasher/prepare.py
.\.venv\Scripts\python.exe flasher/serve.py
```

Open [the local installer](http://127.0.0.1:8765/). Stop the foreground server with Ctrl+C. No background service starts at login. Repeat the preparation step after changing the web UI or firmware.

## Install

1. Review or send any voice notes first. Keep your original factory backup as well. Confirm the **1.8 V2** marking. Select **Connect via USB** and choose the gadget. This restarts the board in download mode.
2. Save the complete 16 MiB dump to a **new private file** outside Git and cloud sync folders. It may include secrets, recordings and pairing data. The installer compares the dump with the device and reopens the saved file to check it. Alternatively, use **Check an existing backup**. If the full device checksum has changed, save a new file. Keep the earlier backup.
3. Read the layout warning and confirm **Install on this board** for a normal install. Keep the cable attached until writes and checks complete. A matching table leaves the settings region untouched, but does not guarantee pairing will survive. An unfamiliar layout can lose data. A normal install resets the boot slot. For **Reinstall app only**, see below.
4. Wait for the running firmware version to match. If the USB port changed, use **Check boot again**. If already paired, check Wi-Fi and skip token entry. Otherwise enter your own [Muse SDK token](https://gadgets.muse.ai/) in the masked field. Enable community devices in Muse, add a gadget, then follow the Wi-Fi prompts.

If the board disconnects during a write, keep the verified pre-install backup. A backup taken after an interruption can already contain damaged firmware. Hold BOOT while reconnecting, release it, then use the [Windows USB instructions](../docs/windows.md). The browser does not yet restore raw backups. Do not flash a backup from another unit.

## Reinstall with a saved voice note

Open the [app-only test](http://127.0.0.1:8765/#reinstall) in a new tab and check for **App-only test**. This mode cannot fall back to a normal install. It requires a recognised voice note journal, the expected partition table and bootloader, a confirmed first application slot with no second OTA record and the identical sector-aligned application. If a check fails the installer stops after backup.

Confirm **Reinstall app only** to rewrite just the application at `0x20000`. Before restarting, the installer verifies the application, rereads settings and voice storage, compares their SHA-256 hashes with the backup and checks the whole flash checksum. If verification fails, it does not request a reset. Keep USB connected and retain the original backup for recovery. This test cannot upgrade to a different firmware version.

If a preservation check stops, record which step failed (settings, saved note or full flash). The application has already passed its write checks at that point. Avoid another write. Close the tab and verify the affected regions against the most recent pre-install dump using a separate read without resetting. Once the data matches, restart and confirm pairing.

## Optional automatic outfit updates

The browser currently provisions only the Muse SDK token. Once paired, select **My Muse** and follow the [private animation service guide](../services/animation-creator/README.md). The deployment saves a hostname and a separate device key under `%LOCALAPPDATA%\MuseGadget\AnimationSync` on Windows. With the browser disconnected, run `.\.venv\Scripts\python.exe animation_sync.py setup` from the repository root. This sends both settings over USB and starts a sync. A URL alone cannot authorise conversions. Keep the key and full device backups private. You can also [convert locally over USB](../README.md#updating-an-outfit).

## What the preview checks

- The preparation script uses the pinned, clean SDK and [existing package checks](../package_firmware.py) for the local `b18exp` build. It bundles the pinned Espressif library and SDK console helpers locally. Only allowlisted static files are served on loopback.
- The browser checks the chip, flash capacity and protection flags. It refuses unknown security information and protected devices. A nonempty audio queue on a matching layout blocks a normal installation.
- A full backup, device checksum, saved file SHA-256 and explicit consent are required for each session. The browser checks the flash contents and chip identity again before writing. Each firmware part is validated against its bundled SHA-256. These checks detect corruption. They cannot authenticate a compromised installer.
- A normal install writes the application at `0x20000`, initial OTA data at `0x1d000`, partition table at `0x10000` and bootloader at `0x0`. Each region is checked through the loader. There is no whole-chip erase. This is a USB reinstall, with no inactive-slot update or rollback guarantee.
- The token goes directly over USB. The app has no analytics, upload endpoint, external scripts or browser storage. The firmware uses the SDK development signing setup. Keep generated assets local until release signing, redistribution and hardware checks are complete.

## Tests

Run after preparation. Keep the loopback server running for the browser test. The latter requires Python Playwright and installed Chrome.

```powershell
npm --prefix flasher test
python flasher/tests/browser.py
```

The tests use fake flash and USB interfaces. Chromium exercises real image compression, a split USB checksum packet, both install modes, a mismatched boot, a successful retry and a synthetic token. The test harness is excluded from the generated site.

On a paired V2, an independent dump matched the browser backup. The app-only write passed its application checksum but the browser stopped during preservation checks. Independent checks before restart confirmed identical settings and voice storage and a matching full flash checksum. The board reconnected with pairing intact. The subsequent checksum packet handling change has passed simulation and still needs a hardware retest. Before public release, test a spare V2 over USB, including a factory install, a paired reinstall, interrupted recovery and restoration of a known backup. See the [release backlog](../BACKLOG.md#community-installer-and-releases).
