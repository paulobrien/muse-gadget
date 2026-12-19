# Muse on the Waveshare S3-18

Wi-Fi test build, 19 December 2026. The board is the 368 × 448 Waveshare ESP32-S3-Touch-AMOLED-1.8 with 16 MiB flash and 8 MiB PSRAM. This profile excludes the hybrid BLE voice experiment. Ordinary setup and pairing are unchanged.

## Hardware check on 19 December

The V2 board verified all four flash regions, kept its pairing and reconnected to Wi-Fi and Muse. Audio capture and playback initialised and the device answered `voice.metrics`. The updater installed all six animation clips. Decoded frames increased from 39 to 86 and the UI frame count rose from 27 to 61 with zero decoder errors. The physical call controls and live audio still need a user test.

The tested app has SHA-256 `37d61c20d71e54a9e5c592c3133c40868ca77b5f98a55b5ddbac5b1259adeafc`. It was built before the SDK changes were committed as `ac65fcd8`, so its embedded version is `1.0.0+g6823c8d2.dirty`. A fresh build from the commit will have different version metadata.

### Edge fade correction

Version `1.0.0+g683ee51b` fixes blue speckles along the bottom and sides. The previous RGB565 fade multiplied the packed red and blue channels together. Shifting the product by eight bits could move part of the red value into blue. The corrected renderer scales each channel separately, retaining the same fade widths and cached animation files. The host regression test covers all 65,536 colours at each of 257 weights.

App SHA-256 `1dcbe08ab77888967b8896a6410fb34c138c1db3fe14df8a4249c011c7a4baee`. Inspect the bottom of the sleeves and torso while the idle animation runs. They should fade smoothly to black without a bright blue line.

## Try the controls

1. With the screen awake, briefly tap BOOT to call hands-free. Tap the avatar while Muse is speaking to interrupt. Press BOOT to hang up.
2. In **Settings → Sound**, turn off **Call greeting**. The next hands-free call should let you speak without waiting for an introduction. The default is on.
3. Enable **Conversation** in Sound. Hold BOOT for over 250 ms, speak, release and wait for a response. Hold again to ask a follow-up on the same call. A short tap on the avatar ends this conversation. Test volume swipes separately. The existing 45-second idle timeout and 15-minute overall limit still apply.
4. Disable **Conversation** to restore hold-to-record voice notes. This is the default. Check that both settings survive a restart. Use the physical talk button for this test.

## Check the animation

With **My Muse** and animations enabled, leave the gadget awake, idle and online for sync. The existing Cloudflare setup is reused. All six poses are optional. An outfit without idle uses the breathing portrait between available poses. A corrupt or incomplete transfer must leave the previous validated file intact. The gadget rechecks partial catalogues after approximately 15 minutes. It can take longer during calls or sleep.

Wake the display and tap the idle avatar. Waking and celebration are one-shot actions. A thinking state starts with working, switches to making after three seconds and waiting after seven, when those clips are available. These cues reflect elapsed time. They do not identify a specific tool or web search. Edge fades soften cropping already present in source video.

## Read the measurements

After hanging up, run `./.venv/Scripts/python.exe voice_metrics.py` from the parent workspace with USB connected. The console command is `voice.metrics`. A reboot clears the latest 16 records. Each completed call stores its final turn, and earlier ones are saved as the next turn starts. A call with no detected turn has turn zero. No transcripts, audio, account identifiers or remote call IDs are retained by this history.

| Field | Meaning |
| --- | --- |
| call, turn, ptt | Local call and turn counters, with 1 for hold-to-talk |
| setup_ms | Call start to realtime admission |
| rx_ms, play_ms | End of input to first audible decoded packet and first successful non-quiet speaker write. Input ends at local release in Conversation or the first accepted server speech-stop or turn-start event in hands-free mode. A speaker write estimates audible start. |
| max_gap_ms | Longest interval between audible incoming packets for this turn, including natural pauses |
| empty_runs, write_errors | Runs of empty reads while the display indicates speaking, and failed output writes. Empty reads alone do not prove an underrun. |
| drops | Call-wide dropped output packets on the final record |
| rssi | Signal strength in dBm at start, 0 if unavailable |
| pct_in, pct_out, usb | Battery percentage at call start and at call end on the final record. USB indicates external power at either sample. Use longer unplugged comparisons for power measurements. |

A timing or percentage of -1 means unavailable. Use similar questions and compare several turns. Input pacing is unchanged. No watch relay is required for ESP32 calls.

## Build and check

Run in PowerShell 7 from the parent workspace with the current SDK changes and ESP-IDF 6.0.3 installed.

```powershell
./Build-Muse.ps1 -Experimental
./.venv/Scripts/python.exe flash_muse.py --experimental --check
```

The image lives under `$HOME/esp/b18exp`. The four flash regions, backup, profile and partition layout are checked before installation. To install the checked build, use `./.venv/Scripts/python.exe flash_muse.py --experimental`. This restarts the board. Follow the backup and rollback procedures in the Windows guide first. Do not flash this archive on a different board.
