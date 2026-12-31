# Muse Gadget for Waveshare S3 AMOLED

[Install signed Wi-Fi firmware 1.4.4 over USB](https://muse-gadget-flasher.pages.dev/) on the 1.8 V2 or [32 MiB 1.75C](https://muse-gadget-flasher.pages.dev/?board=s3-175c). For subsequent updates, connect USB power and open **Settings → About → Check for updates**. See [upgrading and recovery](docs/firmware-distribution.md#wi-fi-updates) before switching from a local build.

The Waveshare ESP32-S3-Touch-AMOLED-1.8 is the default. The [round 1.75C](docs/boards.md) has been paired and tested with touch and avatar playback on 32 MiB hardware. The 16 MiB 1.75 awaits physical testing. The experimental Wi-Fi build supports live voice, an opening greeting, personal avatars, pixel art and up to six personal animation clips. The progress ring sits behind cut-out avatars and stays visible over opaque, brightly coloured backgrounds. Tap the avatar during a hands-free reply to interrupt. The board's talk button ends the call. See [call controls and echo testing](docs/windows.md#interrupting-a-live-reply).

**Round board charging change.** On the 32 MiB 1.75C only, 1.4.4 automatically enables the existing 25 mA charge cutoff if the charger matches the tested 4.10 V, 200 mA configuration and passes the [power checks](docs/battery.md#round-charge-cutoff-in-144). Check your battery specification before installing. The change can survive rollback. We tested one fitted battery. The square board keeps its charger configuration.

## What's in 1.4.4

- **Settings → Sound → Speech** switches between **Original** and **Enhanced**. Enhanced uses the Smooth+ processing and is the default on both boards. Upgrades keep Original and map Clear, Boost, Smooth and Smooth+ to Enhanced. Use **Play sample** to compare at the same volume.
- **Voice Notes** saves up to eight recordings offline, sharing about 25 minutes. Swipe right from Home, tap **Choose note** to review a recording and swipe vertically during playback to set volume. [Choose when to send each note and customise the instructions](docs/voice-notes.md).
- **Settings → Appearance → Theme** offers six palettes. Outfit follows the portrait. Both displays have a moving edge light and a dedicated Latest Reply page one swipe beyond Voice Notes.

## Set a wake phrase

Listening is optional. For the built-in **Hey Muse**, start with **Settings → Sound → Hey Muse → Screen on**. To use your own phrase, update the gadget first, then follow these steps.

1. Set listening to **Off**. Connect the running, paired gadget by USB data cable.
2. In desktop Chrome open [Personal wake phrase for the 1.8 V2](https://muse-gadget-flasher.pages.dev/#wake) or [for the 1.75C](https://muse-gadget-flasher.pages.dev/?board=s3-175c#wake). Click **Record example**, allow microphone access and say the phrase once when prompted. Repeat for three examples and a practice check. Each take stops automatically after three seconds. You can also select four files. The browser checks the examples locally.
3. Choose **Install phrase via USB**, restart after confirmation and select **Settings → Sound → My phrase → Screen on**. Test on Home. **Screen or USB** also listens with the display asleep on USB power.

Leave **Wake to call** off until you're happy with recognition. Enabling it allows a false detection to start a call and stream microphone audio. See [recording limits and removal](flasher/README.md#install-a-personal-wake-phrase).

## Customise Voice Note instructions

Open [Voice Note instructions for the 1.8 V2](https://muse-gadget-flasher.pages.dev/#voice-notes) or [for the 1.75C](https://muse-gadget-flasher.pages.dev/?board=s3-175c#voice-notes). Enter up to 320 UTF-8 bytes and choose **Save instructions via USB**. They apply when you send a note, including one already recorded.

## Choose an avatar

Open **Settings → Avatar** and tap a mode. The selected row reads **On**. Voice, wake phrases and personal portraits work without an invitation. For automatic clips you can [deploy your own conversion service](services/animation-creator/README.md#deployment).

| Mode | What appears | What gets downloaded |
| --- | --- | --- |
| Built-in | The firmware character | No personal avatar refresh |
| Personal | Your current portrait with local reactions and outfit colours | The still image directly from Muse, with the last valid portrait available offline |
| Enhanced | Your portrait plus compatible animation clips | The same still and optional automatic clip conversion through [your own gateway or an invitation](flasher/README.md#optional-automatic-outfit-updates) |

Fresh installs start on Personal. Existing Built-in and My Muse settings carry over to Built-in and Enhanced respectively, including paused updates and locally installed clips. Personal hides saved clips and stops gateway requests. Returning to Enhanced can reuse matching clips. **Auto updates** controls the gateway in Enhanced. Switching it off keeps cached playback available. With no gateway or no matching pack, Enhanced uses the portrait. A new gateway setup via USB selects Enhanced. The gateway operator can see the clips sent for conversion.

## Project layout

| Path | Purpose |
| --- | --- |
| [Backlog](BACKLOG.md) | Hardware validation, power measurements and upstream work |
| [Board profiles](docs/boards.md) | Choose, build and check the correct Wi-Fi test package |
| [Open the USB installer](https://muse-gadget-flasher.pages.dev/) | Community preview for a spare Waveshare 1.8″ V2 or [round 1.75C (32 MiB)](https://muse-gadget-flasher.pages.dev/?board=s3-175c) in desktop Chrome or Edge. Read the [backup and setup guide](flasher/README.md#install) first. |
| [Voice Notes](docs/voice-notes.md) | Record offline, review, send to a separate Muse chat and manage the local copy |
| [sdk/](sdk) | Pinned [Waveshare SDK branch](https://github.com/paulobrien/muse-gadget-sdk/tree/waveshare-s3-18) with the [official SDK](https://github.com/facebookincubator/muse-gadget-sdk) history |
| [config/](config) | Device configuration example and the tested ESP-IDF dependency lock |
| [Wi-Fi conversation test](docs/wifi-conversation.md) | S3-18 controls, six animation cues, local timing report and build instructions |
| [Firmware distribution](docs/firmware-distribution.md) | Web flasher findings and proposed signed Wi-Fi update path |
| [docs/windows.md](docs/windows.md) | Setup, build profiles, deployment, pairing, avatar conversion and validation notes |
| [Build-Muse.ps1](Build-Muse.ps1) and `sdkconfig.*` | ESP-IDF builds and settings |
| [flash_muse.py](flash_muse.py) and [muse_usb.py](muse_usb.py) | Backup checks, targeted flashing, token prompt and filtered monitoring |
| [Install-AvatarPack.ps1](Install-AvatarPack.ps1) | USB avatar export, local conversion and installation |
| [Animation service](services/animation-creator/README.md) and [animation_sync.py](animation_sync.py) | Automatic Wi-Fi outfit updates, private Cloudflare deployment and USB controls |
| [tests/](tests) | Offline checks for board selection and invalid settings |

## Getting started

Run commands from this directory in PowerShell 7.4 or later. The [Windows guide](docs/windows.md#set-up-the-toolchain-again-if-needed) covers ESP-IDF v6.0.3, Python 3.13 and dependencies. Clip conversion also uses FFmpeg.

```powershell
git submodule update --init sdk
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

### Local board settings

Building requires no device settings. USB operations use an ignored `.local/device.json` file. Keep existing settings when redeploying. For a fresh setup, copy [the example](config/device.example.json) into that location and fill in the USB serial number without separators and the SHA-256 of a verified 16 MiB original flash backup.

Keep the original dump outside the repository under `$HOME\AppData\Local\MuseGadget\Backups\<suffix>-original\original.bin`. The suffix is the last six hex digits of the board serial in lowercase. Preserve the factory dump when reinstalling. Do not overwrite it with a dump of an already paired device. A fresh clone needs the original private settings and backup before flashing.

**Never put the Muse token in a file, command line or commit.** For initial provisioning use the local masked prompt in [Token and pairing](docs/windows.md#token-and-pairing). The device normally keeps the token through updates.

### Build and verify

The separate [Bluetooth audio investigation](docs/ble-investigation.md) covers the S3-18 hybrid build and its pairing reset risk. Keep the standard Wi-Fi build below for normal updates.

```powershell
.\Build-Muse.ps1 -Experimental
.\.venv\Scripts\python.exe flash_muse.py --experimental --check
```

The check validates local files without writing to the device. See [deployment options](docs/windows.md#live-voice-and-avatar-profiles) for flash commands, the standard build and the voice-only build.

### Updating an outfit

With [automatic updates](services/animation-creator/README.md) provisioned, leave the gadget online, awake and idle with **Enhanced** selected (**My Muse** on earlier releases). When the SDK sees a new avatar revision, the gadget fetches all available clips over Wi-Fi. A full pack shows coverage 63 in `avatar_status.py`. Older firmware fetches idle only. The PC can be off. Check the updater over USB with `.\.venv\Scripts\python.exe animation_sync.py status`.

To convert locally instead, disable cloud updates with `animation_sync.py off` and use the USB installer while the gadget is idle.

```powershell
.\Install-AvatarPack.ps1 -Kind Clips -Clips idle -Edge 192 -Quality 18 -SoftBlack
```

This updates only the animation. Use `-SoftBlack` with white-background source clips. Keep personal media, logs, recovery notes, SDK credentials and compiled firmware out of Git.

## Working with the SDK

Clone both repositories together to get the exact SDK revision used by these tools. The relative URL in [.gitmodules](.gitmodules) resolves to `paulobrien/muse-gadget-sdk`.

```powershell
git clone --recurse-submodules https://github.com/paulobrien/muse-gadget.git
Set-Location muse-gadget
git -C sdk remote add upstream https://github.com/facebookincubator/muse-gadget-sdk.git
```

The last command is only needed once per new clone. For builds, keep the SDK at the pinned commit. Before editing firmware, use `git -C sdk switch waveshare-s3-18`. Maintainers should push SDK changes to its `origin` first, then run `git add sdk` and commit the new pin in the parent. Keep Windows scripts and settings in the parent.

To contribute upstream, create a separate public GitHub fork, branch from the official main branch and cherry-pick only the reviewed changes. Check commit metadata before publishing. Follow the [SDK contribution guide](sdk/CONTRIBUTING.md).

Local archives under `firmware/`, the saved `baseline-*/` rollback image, `.local/` and `.venv/` are ignored. Back up any private files you need separately.
