# Muse Gadget for Waveshare S3 1.8

Windows tooling and firmware settings for the Waveshare ESP32-S3-Touch-AMOLED-1.8. The experimental build supports live voice, an opening greeting, personal avatars, pixel art and animation. The firmware draws the progress ring behind the avatar.

## Project layout

| Path | Purpose |
| --- | --- |
| [sdk/](sdk) | Pinned fork of the [Muse Gadget SDK](https://github.com/facebookincubator/muse-gadget-sdk) |
| [config/](config) | Device configuration example and the tested ESP-IDF dependency lock |
| [docs/windows.md](docs/windows.md) | Setup, build profiles, deployment, pairing, avatar conversion and validation notes |
| [Build-Muse.ps1](Build-Muse.ps1) and `sdkconfig.*` | ESP-IDF builds and settings |
| [flash_muse.py](flash_muse.py) and [muse_usb.py](muse_usb.py) | Backup checks, targeted flashing, token prompt and filtered monitoring |
| [Install-AvatarPack.ps1](Install-AvatarPack.ps1) | USB avatar export, local conversion and installation |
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

```powershell
.\Build-Muse.ps1 -Experimental
.\.venv\Scripts\python.exe flash_muse.py --experimental --check
```

The check validates local files without writing to the device. See [deployment options](docs/windows.md#live-voice-and-avatar-profiles) for flash commands, the standard build and the voice-only build.

### Updating an outfit

The still refreshes over Wi-Fi. When a new animation is available, connect the paired gadget over USB and run the following command while it is idle.

```powershell
.\Install-AvatarPack.ps1 -Kind Clips -Clips idle -Edge 192 -Quality 18 -SoftBlack
```

This updates only the animation. Use `-SoftBlack` with white-background source clips. Keep personal media, logs, recovery notes, SDK credentials and compiled firmware out of Git.

## Working with the SDK fork

The parent repo tracks the exact SDK commit. The relative URL in [.gitmodules](.gitmodules) expects a sibling fork named `muse-gadget-sdk` under the same GitHub owner. If using another location, change the submodule URL and commit the updated `.gitmodules` before sharing.

1. Publish the SDK branch `waveshare-s3-18` to the fork before publishing a parent commit pointing to it. The original checkout uses `upstream` for the official project. The parent and fork have separate remotes.
2. After configuring the remotes, run `git submodule sync -- sdk`. New clones can use `git clone --recurse-submodules` with the parent repository URL.
3. In a new clone, switch to a branch inside `sdk/` before editing. Commit firmware changes there first, then stage `sdk` in the parent to record the new version. Keep board settings and Windows helpers in the parent.
4. For upstream contributions, branch from the official main branch and cherry-pick the relevant firmware changes. Follow the [SDK contribution guide](sdk/CONTRIBUTING.md).

Local archives under `firmware/`, the saved `baseline-*/` rollback image, `.local/` and `.venv/` are ignored. Back up any private files you need separately.
