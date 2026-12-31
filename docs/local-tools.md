# Local firmware tools

Run these commands from the project root. Complete the [developer setup](../README.md#develop) first.

## Local board settings

Building requires no device settings. USB operations use an ignored `.local/device.json` file. Keep existing settings when redeploying. For a fresh setup, copy [the example](../config/device.example.json) into that location and fill in the USB serial number without separators and the SHA-256 of a verified original flash backup for the selected board.

Keep the original dump outside the repository under `$HOME\AppData\Local\MuseGadget\Backups\<suffix>-original\original.bin`. The suffix is the last six hex digits of the board serial in lowercase. Preserve the factory dump when reinstalling. Do not overwrite it with a dump of an already paired device. A fresh clone needs the original private settings and backup before flashing.

**Never put the Muse token in a file, command line or commit.** For initial provisioning use the local masked prompt in [Token and pairing](windows.md#token-and-pairing). The device normally keeps the token through updates.

## Build and verify

The separate [Bluetooth audio investigation](ble-investigation.md) covers the S3-18 hybrid build and its pairing reset risk. Keep the standard Wi-Fi build below for normal updates.

```powershell
.\Build-Muse.ps1 -Experimental
.\.venv\Scripts\python.exe flash_muse.py --experimental --check
```

The check validates local files without writing to the device. See [deployment options](windows.md#live-voice-and-avatar-profiles) for flash commands, the standard build and the voice-only build.

## Updating an outfit

With [automatic updates](../services/animation-creator/README.md) provisioned, leave the gadget online, awake and idle with **Enhanced** selected (**My Muse** on earlier releases). When the SDK sees a new avatar revision, the gadget fetches all available clips over Wi-Fi. A full pack shows coverage 63 in `avatar_status.py`. Older firmware fetches idle only. The PC can be off. Check the updater over USB with `.\.venv\Scripts\python.exe animation_sync.py status`.

To convert locally instead, disable cloud updates with `animation_sync.py off` and use the USB installer while the gadget is idle.

```powershell
.\Install-AvatarPack.ps1 -Kind Clips -Clips idle -Edge 192 -Quality 18 -SoftBlack
```

This updates only the animation. Use `-SoftBlack` with white-background source clips. Keep personal media, logs, recovery notes, SDK credentials and compiled firmware out of Git.
