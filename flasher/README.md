# Muse community USB installer

This unofficial browser tool backs up your gadget, installs firmware and helps you pair it with Muse. Choose a Waveshare voice gadget or an experimental Pocket-Dongle-S3 Home Link.

**Status** · Waveshare 1.4.4 and [Pocket-Dongle-S3 Home Link 1.0.0](#pocket-dongle-s3-home-link). [Supported boards and first-time instructions](../README.md#get-started).

[Open the community installer](https://muse-gadget-flasher.pages.dev/) in desktop Chrome or Edge with a USB data cable. Close serial monitors, then follow [Install](#install). No local build is required.

Already running 1.4.4? Open [personal wake phrase for the 1.8 V2](https://muse-gadget-flasher.pages.dev/#wake) or [for the 1.75C](https://muse-gadget-flasher.pages.dev/?board=s3-175c#wake). [Install your phrase](#install-a-personal-wake-phrase) without flashing again. **Settings → Sound → Speech** offers Original and Enhanced (the Smooth+ default).

**Before updating a 1.75C**, read the [25 mA cutoff checks](../docs/battery.md#round-charge-cutoff-in-144). On matching hardware, the round firmware enables charge termination automatically. The setting may survive rollback. Confirm your battery is compatible. The 1.8 uses its own unchanged charging policy.

Choose the exact model marked on the PCB. Check the vendor photos if in doubt. A shared USB identifier and flash size cannot identify the model.

| Installer | Display | Flash | Test status |
| --- | --- | --- | --- |
| [Waveshare 1.8 V2](https://muse-gadget-flasher.pages.dev/?board=s3-18) | Rectangular 368 × 448 | 16 MiB | Local backup and identical-app reinstall tested on hardware |
| [Waveshare 1.75C](https://muse-gadget-flasher.pages.dev/?board=s3-175c) | Round 466 × 466 | 32 MiB | Firmware tested by direct USB. Browser installation tested in simulation. [Compare board and button layout](https://www.waveshare.com/esp32-s3-touch-amoled-1.75c.htm) |
| [Pocket-Dongle-S3](https://muse-gadget-flasher.pages.dev/?board=pocket-dongle-s3) | 0.96-inch 160 × 80 LCD | 16 MiB | USB install tested in simulation. Requires 8 MiB PSRAM. |

The 16 MiB round 1.75 has different wiring and stays disabled. Changing model reloads the installer and clears confirmation. The 1.75C uses the common partition map in the lower 16 MiB. The installer backs up all 32 MiB, rejects identical halves because they can indicate repeated reads, and checks the upper half again after installation.

The factory demo on one 32 MiB 1.75C occupied Muse file and voice note storage. The 1.1.2 installer preserved that area. The 1.1.5 installer detects that exact factory layout and asset hash. It requires the verified full backup and a second checkbox before clearing the overlapping demo assets between `0xa30000` and `0x1000000` (exclusive). An unknown layout with data there blocks installation. This path passed a simulated install using a real factory backup. It still needs a fresh unit for a physical browser test.

The installer also offers **Gadget settings → Set clock only via USB** for paired boards. This copies local time and the current UTC offset without changing the avatar service or redeeming a code. See [quiet hours](../docs/boards.md#everyday-controls-in-the-113-test-build).

The hosted Wi-Fi preview uses a dedicated community release key. After the initial USB installation, see [Wi-Fi updates](../docs/firmware-distribution.md#wi-fi-updates). A fresh install can replace existing data and still needs validation on factory hardware. Keep the backup private. The hosted image is rebuilt separately and cannot replace a different local build in identical-app mode.

## Pocket-Dongle-S3 Home Link

[Open the Home Link installer](https://muse-gadget-flasher.pages.dev/?board=pocket-dongle-s3) in desktop Chrome or Edge. This experimental firmware connects Muse to your local network. Only pair it on a network you trust. The dongle has its own USB release. Waveshare voice features, gadget settings and Wi-Fi updates do not apply.

1. Check the model, display, 16 MiB flash and 8 MiB PSRAM. USB cannot identify the board by itself. Close other serial tools.
2. Unplug the stick, hold **BOOT**, plug it in, then release **BOOT**. Confirm the hardware in the installer and choose **Connect via USB**.
3. Save the complete backup in a private folder. Wait for verification, review the installation warning and confirm the write. Keep the backup even after a successful install.
4. After the restart, enter your [Muse SDK token](https://gadgets.muse.ai/) in the installer. In the Muse phone app, allow community devices under **Settings → Devices → Developer mode** and add the nearby gadget. Press **BOOT** once to confirm pairing, then choose Wi-Fi on your phone.

## Install

For a fresh gadget, follow the [first-time walkthrough](../README.md#get-started). The installer stays open through pairing and personalisation. For settings alone on a paired gadget, select the board and choose **Already installed? Gadget settings →**.

1. Review or send any voice notes first. Keep your original factory backup as well. Select and confirm **1.8 V2** or **1.75C** from the marking. Select **Connect via USB** and choose the gadget. This restarts the board in download mode.
2. Select **Choose backup folder** and grant the browser read and write access to a dedicated private folder outside Git and cloud sync. The installer creates a new 16 or 32 MiB file, skips filenames already in use and shows the verified filename after reopening it. The file can contain secrets, recordings and pairing data. Alternatively, use **Check an existing backup**. If the full device checksum has changed, save a new file and keep the earlier backup.
3. Read the layout warning and confirm **Install on this board** for a normal install. Keep the cable attached until writes and checks complete. A matching table leaves the settings region untouched, but does not guarantee pairing will survive. An unfamiliar layout can lose data. A normal install resets the boot slot. For **Reinstall app only**, see below.
4. Wait for the running firmware version to match. If the USB port changed, use **Check boot again**. If already paired, check Wi-Fi and skip token entry. Otherwise enter your own [Muse SDK token](https://gadgets.muse.ai/) in the masked field. Choose **Send to gadget** and wait for **Token saved**. Enable **Settings → Devices → Developer mode → Allow community devices** in Muse. Use **Devices → +** to pair, then join 2.4 GHz Wi-Fi. Make a short test call and hang up.
5. Choose **Finish** to accept the defaults, or **Paired? Open gadget settings →** to personalise the running gadget over USB. You can skip the avatar service. Save [Voice Note instructions](#change-the-voice-notes-request) first. Turn listening off and [record your personal wake phrase](#install-a-personal-wake-phrase) last, since installing the phrase needs a restart. You can return later using **Already installed? Gadget settings →** without repeating the flash.

If the board disconnects during a write, keep the verified pre-install backup. A backup taken after an interruption can already contain damaged firmware. Hold BOOT while reconnecting, release it, then use the [Windows USB instructions](../docs/windows.md). The browser does not yet restore raw backups. Do not flash a backup from another unit.

## Reinstall with a saved voice note

Open the [app-only test](http://127.0.0.1:8765/#reinstall) in a new tab and check for **App-only test**. This mode cannot fall back to a normal install. It requires a recognised voice note journal, the expected partition table and bootloader, a confirmed first application slot with no second OTA record and the identical sector-aligned application. If a check fails the installer stops after backup.

Confirm **Reinstall app only** to rewrite just the application at `0x20000`. Before restarting, the installer verifies the application, rereads settings and voice storage, compares their SHA-256 hashes with the backup and checks the whole flash checksum. If verification fails, it does not request a reset. Keep USB connected and retain the original backup for recovery. This test cannot upgrade to a different firmware version.

If a preservation check stops, record which step failed (settings, saved note or full flash). The application has already passed its write checks at that point. Avoid another write. Close the tab and verify the affected regions against the most recent pre-install dump using a separate read without resetting. Once the data matches, restart and confirm pairing.

## Optional automatic outfit updates

Finish pairing first. Choose **Paired? Open gadget settings →** after installation or open [hosted avatar setup](https://muse-gadget-flasher.pages.dev/#avatars) or [local setup](http://127.0.0.1:8765/#avatars) later. The setup screen talks to running firmware over USB and never invokes the flash loader. Choose **Finish** on the installer to leave the current settings alone.

| Option | What to do |
| --- | --- |
| Standard avatar | On a fresh board, skip setup. On a configured board, apply this option to remove the service setting. Your saved artwork stays on the gadget. You can still [convert locally over USB](../docs/local-tools.md#updating-an-outfit). |
| My own Worker | [Deploy your service](../services/animation-creator/README.md#deployment). Paste the hostname or HTTPS URL from `host.txt` and the 64-character `DEVICE_KEY` from `worker.json`. Both files are in `%LOCALAPPDATA%\MuseGadget\AnimationSync` on Windows. |
| Use an invitation | Paste the complete private code from your host. It already contains the destination. Check the displayed destination before confirming. Only trust hosts who may see your avatar clips. The code expires after seven days and enrols one key. |

For either automatic option, select **Enhanced** in **Settings → Avatar** (**My Muse** on older firmware) and wait for your avatar to appear. Confirm the change, click **Connect and apply** and choose the USB port. Keep the gadget awake on Wi-Fi for the first sync. The confirmation means the gadget accepted the settings. To check conversion progress, close the tab and run `.\.venv\Scripts\python.exe animation_sync.py status` from the repo root.

On both boards with 1.4.3 or later, select **Personal** for direct portrait sync without using the gateway or showing saved animations. This preserves gateway credentials. **Built-in** also stops portrait sync. Choosing **Standard avatar** in the web flasher removes the gateway credentials and keeps local artwork. Provisioning a gateway from Personal selects Enhanced.

On 1.75C firmware 1.1.2 through 1.4.2, choose **Settings → Avatar → Source → My Muse**. Tap **Auto updates** to switch automatic animation downloads on or off. **USB setup** means you still need to configure a Worker or invitation in the flasher. Turning updates off keeps the service key and cached animations. Still images can continue to refresh. Choose **Built-in** to stop displaying your personal avatar.

Invitations contain the service subdomain and a random secret. A dedicated browser worker redeems the secret and registers a hash of a new random device key. The browser sends the key to the gadget over USB. If the USB step fails after redemption, keep the tab open and retry on the same gadget with the same code. Closing the tab loses the pending key. In that case ask the host to revoke the old invitation and issue another. Keep full device backups private.

For a read-only diagnostic, open [Check USB](http://127.0.0.1:8765/#verify) in a **new tab**. Confirm the model and connect. This restarts the board and compares two reads of settings, voice storage and the full flash checksum without requesting a write. It does not compare against an earlier backup.

## Run locally on Windows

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

## What the preview checks

- The preparation script uses the pinned, clean SDK and [existing package checks](../package_firmware.py) for both builds. It bundles the pinned Espressif library and SDK console helpers locally. Only allowlisted static files are published.
- The browser checks the chip, flash capacity and protection flags. It refuses unknown security information and protected devices. A nonempty audio queue on a matching layout blocks a normal installation.
- A full backup, device checksum, saved file SHA-256 and explicit consent are required for each session. The browser checks the flash contents and chip identity again before writing. Each firmware part is validated against its bundled SHA-256. These checks detect corruption. They cannot authenticate a compromised installer.
- A normal install writes the application at `0x20000`, initial OTA data at `0x1d000`, partition table at `0x10000` and bootloader at `0x0`. Each region is checked through the loader. There is no whole-chip erase. This is a USB reinstall, with no inactive-slot update or rollback guarantee.
- The token goes directly over USB. The main page can only fetch from its own origin. The separate invitation script can contact the redemption route on workers.dev. The installer uses no analytics, external scripts or persistent browser storage. Local experimental builds still use the SDK development key. The public installer verifies a separate release signature and serves the same application as the OTA feed.

## Installer assets and USB releases

The site uses the Fun theme from the Paul Design System. The stylesheet, theme switcher and sample screen come from the [Pocket-Dongle installer](https://github.com/paulobrien/muse-gadget-sdk-upstream/tree/pocket-dongle-flasher/pocket-dongle-page). The build includes the [MIT notice](pds-LICENSE.txt). The browser saves an explicit light or dark preference locally. Auto follows the operating system.

Public staging downloads the five Home Link parts if missing and checks them against [the pinned manifest](pocket.json) before bundling. The browser checks layout, sizes and SHA-256 again. Only the two Waveshare releases have signed OTA feeds.

For a site-only change with both signed releases already staged, run `python flasher/prepare.py --public --refresh-site` with the project interpreter. Check that the staged Waveshare parts and feeds still match production before publishing. Run the preview and hosted tests below.

## Publish the Pages preview

Publishing requires the matching Windows release identity. Use the same prerequisites as the local build. The staged browser test loads files directly without a loopback server. The preview keeps its build under the SDK source root so IDF can remap compiler paths. Build both boards in sequence. Leave the local `b18exp` image and `flasher/dist` in place for identical-app tests.

```powershell
$release = '1.4.4'  # Increase this for every new release.
foreach ($board in 's3-18','s3-175c') {
    $power = @()
    $signPower = @()
    if ($board -eq 's3-175c') {
        $power = @('-RoundTermination25')
        $signPower = @('--round-termination-25')
    }
    pwsh -NoProfile -File .\Build-Muse.ps1 -Board $board -Experimental -PublicPreview -WakeWord -ReleaseVersion $release @power
    if ($LASTEXITCODE) { throw 'Build failed' }
    .\.venv\Scripts\python.exe -B flasher/release.py $board $release --wake-word @signPower
    if ($LASTEXITCODE) { throw 'Signature check failed' }
}
.\.venv\Scripts\python.exe -B flasher/tests/test_release.py
.\.venv\Scripts\python.exe flasher/prepare.py --public --wake-word --round-termination-25
$env:MUSE_TEST_PREVIEW = '1'
npm --prefix flasher test
Remove-Item Env:MUSE_TEST_PREVIEW
python flasher/tests/browser.py --preview --round-termination-25
.\.venv\Scripts\python.exe -B flasher/tests/test_preview.py
.\.venv\Scripts\python.exe -B flasher/preview.py
```

For a single-board release, start with a staged preview identical to the live deployment. Build and sign just that board, then run `flasher/prepare.py --public --wake-word --round-termination-25 --board s3-175c` with the project Python interpreter. For the square alone, use `--board s3-18` and omit `--round-termination-25`. This checks the live baseline before preserving the other board's installer parts and OTA feed. Run the same preview tests and publication checks.

Stop if any check fails. Review the notices and use the pinned Wrangler installation from the [animation service](../services/animation-creator/README.md#deployment). Confirm the account and project before publishing. Upload only the checked site directory. The Pages `--force` flag selects Pages in the agent CLI.

```powershell
$wrangler = (Resolve-Path '.\services\animation-creator\node_modules\.bin\wrangler.cmd').Path
# Keep Wrangler's temporary files under this package, even with a package.json in a parent directory.
Push-Location -LiteralPath .\flasher
try {
    & $wrangler whoami
    if ($LASTEXITCODE) { throw 'Check Cloudflare login' }
    & $wrangler pages deploy .stage/preview/site --project-name muse-gadget-flasher --branch main --force
    if ($LASTEXITCODE) { throw 'Publish failed' }
} finally { Pop-Location }
.\.venv\Scripts\python.exe -B flasher/preview.py --verify
python flasher/tests/browser.py --hosted --round-termination-25
```

If Chrome shows `ERR_NAME_NOT_RESOLVED` or verification reports `getaddrinfo failed`, check DNS before redeploying. On Windows, run `Resolve-DnsName muse-gadget-flasher.pages.dev -Type A` and compare with [Google Public DNS](https://dns.google/resolve?name=muse-gadget-flasher.pages.dev&type=A) or another network. A resolver can fail intermittently even after the installer page loads. Retry both hosted checks after resolution returns. Keep the HTTPS hostname and certificate checks intact.

## Tests

Run after preparation. Keep the loopback server running for the browser test. The latter requires Python Playwright and installed Chrome.

```powershell
npm --prefix flasher test
python flasher/tests/browser.py
```

The tests use fake flash and USB interfaces. Chromium exercises real image compression, a split USB checksum packet, both install modes, a mismatched boot, a successful retry and a synthetic token. The test harness is excluded from the generated site.

On a paired V2, an independent dump matched the browser backup. The app-only write passed its application checksum but the browser stopped during preservation checks. Independent checks before restart confirmed identical settings and voice storage and a matching full flash checksum.

The updated read-only checks passed twice on the physical V2 using the installer code through a local serial adapter. The initial reset left the RAM loader running. An explicit RTS pulse with BOOT released restored automatic restart.

The subsequent desktop Chrome Web Serial retest passed on the paired V2. The new backup's voice partition matched the original byte for byte. Chrome reinstalled the identical application, verified voice storage, settings and the whole flash checksum before restart, then confirmed the running version. An independent USB status check confirmed Wi-Fi, Muse pairing, unchanged audio and display settings and a running personal animation.

Before a stable release, test the normal four-region install on spare V2 and 1.75C hardware, including a factory install, a paired reinstall, interrupted recovery and restoration of a known backup. See the [release backlog](../BACKLOG.md#community-installer-and-releases).

## Personal settings

For local testing without firmware images, run these commands from the flasher directory after installing its npm dependencies.

```powershell
npm run build:settings
python serve.py --settings
```

Open the wake phrase panel for the [1.8 V2](http://127.0.0.1:8766/#wake) or [round 1.75C](http://127.0.0.1:8766/?board=s3-175c#wake) in Chrome on that PC. This mode serves no firmware and leaves the normal installer and OTA staging directories alone. Stop the server with Ctrl+C.

Voice, personal portraits and wake phrases require no animation service. Only configure the service if you want automatic animations. See the [self-hosting guide](../services/animation-creator/README.md#deployment).

Use the current flasher with firmware 1.4.0 or later. Select your board, choose **Already installed? Gadget settings** and connect the paired, unlocked gadget by USB. Close other serial tools. These controls use the running firmware and leave artwork, phone pairing and clock alone.

### Install a personal wake phrase

1. Turn listening **Off** in **Settings → Sound**. Finish any call or recording.
2. Open **Personal wake phrase**. In a quiet room, press **Record example**, allow microphone access and say the phrase once after **Speak now**. Try “Hey Molly”. Repeat for three examples and **Record practice check**. Each take stops after three seconds. Aim for 0.32 to 1.8 seconds of speech with quiet edges. Use **Redo last recording** or **Discard recordings** as needed. Alternatively, choose four files together in WAV or another format Chrome can decode, up to four seconds and 2 MiB each.
3. After a successful practice check or choosing your four files, select **Install phrase via USB**. Three examples form the template. The browser uses the fourth to check recognition. Processing runs locally. Only the compact voice pattern goes to the gadget. Treat that pattern and device backups as personal data. The flash is unencrypted.
4. After confirmation, restart the gadget. Go to **Settings → Sound → My phrase** and choose **Screen on**. Test on Home. Leave **Wake to call** off until satisfied with recognition. A false wake can send a voice message or start a real call. Speaker, microphone and environment changes can affect accuracy.
5. To undo it, switch listening off, choose **Restore Hey Muse** and restart. Removing USB or powering down preserves the installed phrase.

### Change the Voice Notes request

Open **Voice Note instructions** for the [1.8 V2](https://muse-gadget-flasher.pages.dev/#voice-notes) or [1.75C](https://muse-gadget-flasher.pages.dev/?board=s3-175c#voice-notes). Enter up to 320 UTF-8 bytes. For example, “Write a short meeting summary in French. List decisions and owners.” Choose **Save instructions via USB**. The new instructions apply at the next manual send, including previously saved recordings. They go to Muse with the audio. Avoid secrets. **Restore transcript and summary** restores the built-in request. No restart is needed.

### Stage both wake-enabled images locally

Build and sign both boards with wake support from the same pinned SDK commit. Run `python flasher/prepare.py --public --wake-word --round-termination-25` at the project root. This stages the files locally, including the two signed feeds. Deployment is separate. The original non-wake release path still requires its original profile.
