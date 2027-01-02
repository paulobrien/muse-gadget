# Muse Gadget for Waveshare S3 AMOLED

Turn a Waveshare ESP32-S3 touchscreen into a voice companion for your Muse. Talk over Wi-Fi, see your avatar and record Voice Notes to send when you’re back online. Install from a browser without building firmware or running a server.

**Status** · [Signed community preview 1.4.4](https://github.com/paulobrien/muse-gadget/tree/v1.4.4). We use the rectangular 1.8 V2 and round 32 MiB 1.75C. Both have run Muse on hardware. We tested the 1.4.4 browser flows with simulated USB and audio. A fresh factory installation in Chrome still needs testing on real boards.

**Unofficial.** This project is independent of Meta and Waveshare. Installation replaces the factory firmware and can erase data. Use your own Muse account and token.

**Before installing on a 1.75C**, check the [battery requirements](docs/battery.md#round-charge-cutoff-in-144). The round firmware automatically enables 25 mA termination on chargers matching the tested 4.10 V, 200 mA configuration and other checks. Those checks cannot identify your cell. The change can survive rollback. Only one fitted battery has been tested. The 1.8 keeps its existing charger settings.

[Get started](#get-started) · [Use](#use) · [Privacy](#privacy-and-data) · [Troubleshooting](#troubleshooting) · [Develop](#develop) · [Deploy](#deploy) · [Known limits](#known-limits) · [Contributing](#contributing) · [Licence](#licence-and-credits)

![The USB installer showing the selected 1.8 V2, the 32 MiB 1.75C and the Pocket-Dongle-S3](docs/images/installer.png)

Using a **Pocket-Dongle-S3**? Follow the [experimental Home Link instructions](flasher/README.md#pocket-dongle-s3-home-link) for that USB stick. The voice features and setup below apply to the two Waveshare touchscreens.

## What it does

- Call Muse hands-free and tap the avatar to interrupt a reply.
- Use **Hey Muse** or record a personal wake phrase in your browser.
- Save up to eight [Voice Notes](docs/voice-notes.md) offline, sharing about 25 minutes. Choose which to play or send and give Muse your own instructions.
- Show your portrait, match the colours to your outfit or add animated poses through an optional conversion service.
- Update the signed firmware over Wi-Fi after the first USB installation.

## Get started

### 1. Check your board and prepare your phone

Use a computer with desktop Chrome or Edge, a USB **data** cable and a private local backup folder. Close serial monitors. Have a 2.4 GHz Wi-Fi network ready. Check the [exact board marking](docs/boards.md) before choosing a link. Several models share a USB ID.

| Board | Installer | Backup size |
| --- | --- | --- |
| Rectangular AMOLED 1.8 V2 | [Open the 1.8 V2 installer](https://muse-gadget-flasher.pages.dev/?board=s3-18) | 16 MiB |
| Round AMOLED 1.75C | [Open the 1.75C installer](https://muse-gadget-flasher.pages.dev/?board=s3-175c) | 32 MiB |

The round 16 MiB 1.75 has different wiring. Stop if the model or capacity differs.

Sign in to Muse on your phone, enable Bluetooth and turn on **Settings → Devices → Developer mode → Allow community devices**. Get your [Muse SDK token](https://gadgets.muse.ai/) and keep it private. You’ll use it after the gadget restarts.

### 2. Back up and install in the browser

1. Plug in one board, confirm the model and click **Connect via USB**. Select the gadget’s serial port. The board restarts.
2. Click **Choose backup folder** and allow the browser to write and reopen the backup. Wait for **Backup verified**. Keep the file somewhere private outside cloud sync.
3. Read the layout warning. The 1.75C may need separate permission to clear recognised factory demo assets. If the installer stops, [check the reason](flasher/README.md#install) before continuing.
4. Confirm the backup, click **Install on this board** and leave USB connected until verification and restart finish. If the port changes, choose **Check boot again**.

### 3. Pair and check the first reply

1. In the browser’s **Pair** step, paste the token into **SDK token** and click **Send to gadget**. Wait for **Token saved**.
2. On the phone, open **Muse → Settings → Devices → +**, select the nearby gadget, confirm the pairing prompts and join your Wi-Fi network. Keep the installer tab open.
3. Wait for **Ready** on the gadget. With the screen awake, briefly press the button marked by the microphone icon. Ask Muse to count to ten. When you hear the reply, press the same button to hang up. This makes a real call to Muse.

### 4. Personalise before you finish

Choose **Paired? Open gadget settings →** in the same tab. Keep the running gadget connected. Select its serial port again when asked. These steps are optional and need no second flash.

1. **Avatar** starts on **Personal**. Skip the service controls unless you want [animated outfits](#choose-an-avatar). A Cloudflare account or invitation is optional.
2. Expand **Voice Note instructions**, enter what Muse should do with each note and click **Save instructions via USB**. For example, “Transcribe in English, summarise decisions and list actions by owner.”
3. To replace **Hey Muse**, turn listening **Off** under **Settings → Sound** and expand **Personal wake phrase**. Record three examples and a fourth practice check. After it passes, click **Install phrase via USB**. Wait for confirmation before restarting, then choose **Settings → Sound → My phrase → Screen on**. Leave **Wake to call** off while testing recognition.

Happy with the defaults? Choose **Finish** on the Pair screen. Return any time with **Already installed? Gadget settings →** in the [installer](https://muse-gadget-flasher.pages.dev/) after selecting your board.

## Use

- **Updates** · Connect USB power and Wi-Fi. Choose **Settings → About → Check for updates**, then **Install and restart** when offered. Check the [signed app hashes](docs/firmware-distribution.md#hosted-144-preview) or see [updates and recovery](docs/firmware-distribution.md#wi-fi-updates).
- **Speech** · Compare **Original** and **Enhanced** with **Play sample** in **Settings → Sound**. Enhanced uses Smooth+ and is the default. Upgrades preserve Original.
- **Voice Notes** · Swipe right from Home. Tap **Choose note** to review saved recordings. Swipe up or down during playback for volume. [Manage and delete recordings](docs/voice-notes.md).
- **Away from home** · On 1.4.4, save a 2.4 GHz phone hotspot as another network. The gadget remembers up to eight networks. The [local 1.5.5 candidate](docs/ble-investigation.md#local-155-candidate) for the 1.8 V2 and 32 MiB 1.75C adds voice over a paired phone when Wi-Fi is unavailable.

### Set a wake phrase

Listening is optional. For the built-in **Hey Muse**, start with **Settings → Sound → Hey Muse → Screen on**. To use your own phrase, update the gadget first, then follow these steps.

1. Set listening to **Off**. Connect the running, paired gadget by USB data cable.
2. In desktop Chrome open [Personal wake phrase for the 1.8 V2](https://muse-gadget-flasher.pages.dev/#wake) or [for the 1.75C](https://muse-gadget-flasher.pages.dev/?board=s3-175c#wake). Click **Record example**, allow microphone access and say the phrase once when prompted. Repeat for three examples and a practice check. Each take stops automatically after three seconds. You can also select four files. The browser checks the examples locally.
3. Choose **Install phrase via USB**, restart after confirmation and select **Settings → Sound → My phrase → Screen on**. Test on Home. **Screen or USB** also listens with the display asleep on USB power.

Leave **Wake to call** off until you're happy with recognition. Enabling it allows a false detection to start a call and stream microphone audio. See [recording limits and removal](flasher/README.md#install-a-personal-wake-phrase).

### Customise Voice Note instructions

Open [Voice Note instructions for the 1.8 V2](https://muse-gadget-flasher.pages.dev/#voice-notes) or [for the 1.75C](https://muse-gadget-flasher.pages.dev/?board=s3-175c#voice-notes). Enter up to 320 UTF-8 bytes and choose **Save instructions via USB**. They apply when you send a note, including one already recorded.

### Choose an avatar

Open **Settings → Avatar** and tap a mode. The selected row reads **On**. Voice, wake phrases and personal portraits work without an invitation. For automatic clips you can [deploy your own conversion service](services/animation-creator/README.md#deployment).

| Mode | What appears | What gets downloaded |
| --- | --- | --- |
| Built-in | The firmware character | No personal avatar refresh |
| Personal | Your current portrait with local reactions and outfit colours | The still image directly from Muse, with the last valid portrait available offline |
| Enhanced | Your portrait plus compatible animation clips | The same still and optional automatic clip conversion through [your own gateway or an invitation](flasher/README.md#optional-automatic-outfit-updates) |

Fresh installs start on Personal. Existing Built-in and My Muse settings carry over to Built-in and Enhanced respectively, including paused updates and locally installed clips. Personal hides saved clips and stops gateway requests. Returning to Enhanced can reuse matching clips. **Auto updates** controls the gateway in Enhanced. Switching it off keeps cached playback available. With no gateway or no matching pack, Enhanced uses the portrait. A new gateway setup via USB selects Enhanced. The gateway operator can see the clips sent for conversion.

## How it works

The [firmware fork](https://github.com/paulobrien/muse-gadget-sdk/tree/waveshare-s3-18) runs on the board. On the public 1.4.4 build, Bluetooth handles phone setup. Calls and manual note sends go to Muse over Wi-Fi. The [local 1.5.5 candidate](docs/ble-investigation.md#what-works-away-from-wi-fi) adds phone-backed push-to-talk. You can switch the computer off once setup is complete. [Board details](docs/boards.md) cover the controls, display and power management.

## Privacy and data

USB access lets the installer back up, flash and configure your gadget. Browser microphone permission is only needed to record a phrase. Your browser processes examples locally. The gadget stores a voice pattern in unencrypted flash. Use **Restore Hey Muse** and restart to remove the custom phrase. Protect backups like passwords. They can include Wi-Fi details, keys and recordings.

Muse receives call audio and any notes and instructions you send. Deleting a local note does not delete a sent message. An optional animation service receives clips for conversion. Reinstalling firmware can preserve settings. Before giving a board away, remove the pairing and verify that personal data is cleared. Restoring the original demo requires your own factory backup and separate [USB tools](docs/windows.md).

## Troubleshooting

| Problem | What to try |
| --- | --- |
| No serial port | Close other serial tools, try a data cable and use **USB help** in the installer. |
| Interrupted installation | Keep the verified pre-install backup. Hold BOOT while reconnecting USB, release it and follow the [recovery guide](flasher/README.md#install). |
| No gadget in Muse | Check community devices, Bluetooth and the token confirmation. Start pairing inside Muse. |
| Only a still portrait | Personal shows a still. Check Enhanced, Auto updates and [clip availability](services/animation-creator/README.md#troubleshooting). |

## Develop

Use PowerShell 7.4+, Python 3.13 and Node.js 24. For firmware builds install [ESP-IDF v6.0.3](docs/windows.md#set-up-the-toolchain-again-if-needed). The SDK submodule pins the source. Use these commands for a fresh checkout and two hardware-free smoke tests.

```powershell
git clone --recurse-submodules https://github.com/paulobrien/muse-gadget.git
Set-Location muse-gadget
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_firmware_packages.py
npm --prefix flasher ci --ignore-scripts
node --test flasher/tests/personal.test.mjs
```

For the full firmware tests, run `python3 -m unittest discover -s tests` in Linux with the Python dependencies above, GCC (`cc`), G++ and Node.js available. The [full installer tests](flasher/README.md#tests) also require locally staged firmware.

See [local build and USB tools](docs/local-tools.md), [board profiles](docs/boards.md) and [installer development](flasher/README.md#run-locally-on-windows).

## Deploy

Publishing is manual. Follow the [signed firmware guide](docs/firmware-distribution.md) and [Pages deployment checks](flasher/README.md#publish-the-pages-preview). The optional [animation service](services/animation-creator/README.md#deployment) deploys separately.

## Known limits

The installer cannot restore raw backups. A firmware rollback cannot recover deleted data. Local builds may use a different signing key. See the [backlog](BACKLOG.md) for experiments and untested hardware.

## Contributing

Open a focused pull request against this repository for the installer, scripts or documentation. For firmware changes, start in the [SDK fork](https://github.com/paulobrien/muse-gadget-sdk/tree/waveshare-s3-18) and follow the [SDK contribution guide](https://github.com/paulobrien/muse-gadget-sdk/blob/waveshare-s3-18/CONTRIBUTING.md). Link the corresponding SDK change before updating the submodule pin. Include your board, firmware version, tests and any simulator limitations. Keep tokens, backups and personal artwork private.

## Licence and credits

This repository has no project-wide licence for its original code. Ask before reusing it. The [Muse Gadget SDK](https://github.com/paulobrien/muse-gadget-sdk) and bundled dependencies retain their own licences. See the [installer notices](https://muse-gadget-flasher.pages.dev/notices.txt). Muse and Waveshare names and artwork belong to their respective owners.
