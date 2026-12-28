# Voice Notes on the AMOLED Wi-Fi firmware

## Record, review and send

1. Pair the device with Muse. On test builds from 1.1.3, **swipe right from Home** on either the 1.8 or the 1.75C. Swipe right again for Latest Reply on the 1.75C and, from the local 1.1.6 trial, on the 1.8. **Settings → Voice Notes** still opens the same recorder on both boards, including earlier builds. It works with Conversation either on or off. The physical talk button still starts its normal short note or call outside the recorder.
2. Tap **Record**. Watch the timer. The microphone records until you tap **Stop**, leave the page, or reach capacity. For the first test, use an ordinary sentence at the beginning, middle and end of a 90-second note. Avoid sensitive material.
3. Tap **Play** to check the recording. Use **Stop** to end playback. The local copy survives a restart. Reconnecting Wi-Fi never sends it automatically.
4. With Wi-Fi connected, tap **Send to Muse** and then **Confirm send** within six seconds. Stay on the page. Acknowledged parts are counted on screen. Look in the Muse app for the side conversation containing the note identifier. Muse determines the displayed chat title.
5. **Delete → Delete now?** (1.1.4) or **Delete → Confirm delete** (1.1.3) removes the local recording so another can be made. This does not remove anything already sent to Muse.

In 1.1.4 the bar shows the fraction of storage used while recording and when the note is saved. During playback or sending it shows progress through the saved note.

One recording fits at a time. A new recording never evicts the old one. The timer shows recorded or played time in minutes and seconds. During sending it shows the position reached in the source recording. Audio sent per second varies with connectivity.

## Delivery

A random session UUID is generated for this installation, retained after local deletion and cleared by the normal owner reset. The gadget posts to `/chat/stream` through its existing paired Wi-Fi connection. No additional server or token is needed. The request follows the [Linux SDK voice-note format](../sdk/linux/src/musegadget/link_client.py) with a required session, device identity, text output and a text instruction preceding the WAV. It never falls back to the main chat. The [instruction](../sdk/esp32/components/muse/muse_journal_wire.h) asks for a faithful transcript in the original language, [unclear] for uncertain words, and a summary and any stated actions, owners and dates on the last part.

The SDK Linux client limits each WAV to 2 MiB. The recorder divides longer recordings into numbered parts up to 40 seconds each (1,280,044 bytes of WAV at 16 kHz mono). Each part is a separate chat turn. A matching thread and message acknowledgement confirms submission. It cannot confirm transcription quality or whether Muse will remember every previous part.

The 1.1.3 recorder starts with equal lengths. For example, it aims for three 30-second parts for a 90-second recording. It looks up to 1.5 seconds either side of each boundary for 200 ms of quiet, keeping every part within 40 seconds. It keeps all the audio and saves the chosen positions for retries. A noisy room, uninterrupted speech or a recovered partial recording can still lead to a mid-word cut. Existing notes keep their original boundaries. **Finish and delete any saved recording before a downgrade.** Earlier firmware cannot read the extended metadata for a recording with shifted boundaries.

If sending stops, **Resume send** continues at the first unacknowledged part. If the last request may have reached Muse, check the chat before choosing **Retry part → Retry anyway**. Retrying can duplicate a part. If that part is already there, keep the local recording until you have verified the result. No automatic retry or deletion occurs. An already accepted part cannot be recalled by using Stop.

### Could long notes appear as one message?

The Wi-Fi link already sends a request in small pieces. The separate messages come from starting a new request for each WAV. A single request containing one Ogg Opus file would avoid those separate turns if Muse accepts it.

An offline FFmpeg test encoded a synthetic 1,484.8-second signal as mono 16 kHz low-delay Opus with 20 ms frames, 10 kbps constant bitrate and one-second Ogg pages. The file decoded successfully. Its packets matched the recorder's 25-byte size and 0xB8 header. Including encoder padding, the file was 1,970,498 bytes, or 2,627,332 bytes after base64, before JSON. The Linux client's 2 MiB check applies to raw WAV data. Neither support for Ogg Opus nor the maximum encoded request size is established by that check. Test ingestion and transcription with a synthetic short clip first. The firmware still sends WAV.

## Storage and limitations

The Wi-Fi profile uses the existing 1,856 KiB `mg_queue` partition, only at its known offset and size. Both OTA slots are unchanged. The recorder refuses unknown data and pending BLE clips. **Delete saved notes before changing to a BLE or older build.** The formats are incompatible. A fresh installation, a factory reset or changing the owner can destroy local audio.

Each 20 ms frame is 25 bytes of CELT-only Opus (10 kbps). There are 160 frames per 4 KiB sector, 464 sectors and 74,240 frames total. Capacity is 24 minutes 44.8 seconds at the nominal sample rate. An interrupted recording can lose the last 3.2 seconds. Complete authenticated sectors can be recovered. Severe corruption or an interrupted erase may require recovery. The device never auto-formats an unfamiliar queue.

Each recording gets a fresh AES-GCM key using the SDK's secure random source. Creating one needs an active radio, even when the network is offline. Sector indices are used once under each key. The metadata and key are held in normal NVS on this development board. Flash and NVS encryption are disabled, so a full flash dump can expose the key and audio. Local delete does not guarantee forensic erasure. Protect backups and avoid confidential recordings.

## Verification

On 28 December 2026, both devices booted the signed local candidate `1.1.3+gc43acd22`. A swipe injected through the display input handler opened the recorder on both. On the 1.75C a further swipe and return ran the readiness check again. The synthetic 20 ms Opus frame took about 5.2 ms on the 1.75C and 5.3 ms on the 1.8. Both had zero recorded frames. A separate host test encoded 130.02 seconds with the real codec, shifted the first boundary by 0.4 seconds and accounted for all 6,501 frames across four WAVs. No microphone or live delivery was used.

On 19 December 2026, the 1.8 V2 booted `1.0.0+gd8a1099c` after a verified four-region flash with a full protected backup. It retained pairing and reached Muse Online. Opening the empty page returned ready with zero recorded frames, zero sends and 5,267 µs per 20 ms frame in the short synthetic probe. The probe encoded 12 frames and verified an in-memory encryption, decryption and decode. No live note was recorded or sent during that check.

Build and package using the [board guide](boards.md). Check `CONFIG_MUSE_LONG_NOTES=y` and that BLE audio is disabled. Run `python3 -B -m unittest discover -s tests -p test_journal.py` with a C compiler. Set `MUSE_TEST_OPUS_SRC` to the SDK build's `_deps/mg_libopus-src` to use the actual Opus codec. Host tests use simulated flash, settings, authentication failures and acknowledgements. They do not exercise the ESP crypto driver, power loss on real flash or the live service.

For a direct offline comparison with the SDK request, set `PYTHONPATH=sdk/linux/src` and `MUSE_COMPARE_SDK=1` on Linux. The test substitutes an in-memory callback for the network. In the 130.02-second test, all four requests matched the SDK with the real 10 kbps codec enabled.

On the gadget, opening an empty Voice Notes page checks the codec and the authenticated storage format using a synthetic signal in memory. It does not open a recording or contact Muse. The `>notes.status` command reports the current view, including frame counts, acknowledged parts, recovery status and the average encoding time per 20 ms frame in microseconds. It contains no audio or chat identifiers. Check offline record and replay, a reboot before sending, manual delivery, interruption between parts, and deletion. Use a second note to check reuse of the same conversation.
