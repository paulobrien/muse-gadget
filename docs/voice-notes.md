# Voice Notes on the AMOLED Wi-Fi firmware

**Firmware 1.1.7** sends a new recording as one Ogg Opus attachment, up to 24 minutes 44.8 seconds. The earlier 1.1.5 release and local 1.1.6 build send WAV parts up to 40 seconds each. This applies to the Voice Notes page on both boards. The physical talk button and live calls work as before.

## Record, review and send

1. Pair the device with Muse. On test builds from 1.1.3, **swipe right from Home** on either the 1.8 or the 1.75C. Swipe right again for Latest Reply on the 1.75C and, from the local 1.1.6 trial, on the 1.8. **Settings → Voice Notes** still opens the same recorder on both boards, including earlier builds. It works with Conversation either on or off. The physical talk button still starts its normal short note or call outside the recorder.
2. Tap **Record**. Watch the timer. The microphone records until you tap **Stop**, leave the page, or reach capacity. For the first test, use an ordinary sentence at the beginning, middle and end of a 90-second note. Avoid sensitive material.
3. Tap **Play** to check the recording. Use **Stop** to end playback. The local copy survives a restart. Reconnecting Wi-Fi never sends it automatically.
4. With Wi-Fi connected, tap **Send to Muse** and then **Confirm send** within six seconds. Stay on the page. Wait for the sent confirmation. This confirms that Muse accepted the message. A long transcript may take several more minutes. Look in the Muse app for the side conversation containing the note identifier. Muse determines the displayed chat title.
5. **Delete → Delete now?** (1.1.4) or **Delete → Confirm delete** (1.1.3) removes the local recording so another can be made. This does not remove anything already sent to Muse.

In 1.1.4 the bar shows the fraction of storage used while recording and when the note is saved. During playback or sending it shows progress through the saved note.

**From the 1.4.0 trial**, tap **+ New** to record another note without deleting the current one. Tap **Next** to cycle through occupied slots. The label shows the selected recording and remaining time. Play, Send and Delete apply only to that selection. Leaving the page or changing selection cancels a confirmation. Reconnecting never sends anything automatically.

Up to eight notes share the same 24 minutes 44.8 seconds on each board. Each clip uses whole 3.2-second sectors. If all slots or all sectors are in use, delete a note to record another. A sent note still occupies space. The first slot can read an older saved recording directly. Clear all local notes before downgrading. Earlier firmware supports a single note.

A paired gadget can record without a Wi-Fi connection. Leave a radio enabled for the random key generator. If no radio is running the gadget refuses to save unprotected audio.

In the flasher, **Gadget settings → Voice Note instructions** sets the request used at send time for every saved note. Choose **Restore transcript and summary** to return to the standard prompt.

The timer shows recorded or played time in minutes and seconds. During sending it shows the position reached in the source recording. Audio sent per second varies with connectivity.

## Delivery

A random session UUID is generated for this installation, retained after local deletion and cleared by the normal owner reset. The gadget posts to `/chat/stream` through its existing paired Wi-Fi connection. No additional server or token is needed. The request uses the [Linux SDK voice-note structure](../sdk/linux/src/musegadget/link_client.py) with a required session, device identity, text output and a text instruction preceding the audio file. It never falls back to the main chat. The [instruction](../sdk/esp32/components/muse/muse_journal_wire.h) asks for a faithful transcript in the original language, [unclear] for uncertain words, a summary and any stated actions, owners and dates.

From 1.1.7, the gadget reads the authenticated recording a sector at a time. The [Ogg writer](../sdk/esp32/components/muse/muse_journal_ogg.h) combines up to 50 original Opus packets per page. It writes per-page checksums and a final sample count at 48 kHz. The sender streams base64 within a single JSON request. Memory use stays bounded and there is no audio re-encoding. Playback still uses the original packets.

**If delivery is interrupted**, keep the local recording. Before sending the final bytes the gadget saves a pending flag. If the acknowledgement is lost, check the side chat before tapping **Retry send** and **Retry anyway**. Retrying an accepted note can create a duplicate. There is no automatic fallback upload or automatic deletion. Resolve a pending send before downgrading because older builds cannot interpret the whole-note pending flag.

An unsent recording from an earlier build also uses Ogg. A WAV transfer that was partly acknowledged or might already have posted a part stays on its original WAV path. A completed recording stays sent after upgrading.

Before deleting a saved recording, the USB console command `>notes.status` reports the clip length in 20 ms frames, the number of parts and how many were acknowledged. In 1.4.0 it also reports the selected position, note count and available frames. It does not keep a delivery history.

### Legacy multipart WAV delivery

The SDK Linux client limits each WAV to 2 MiB. The legacy sender divides longer recordings into numbered parts up to 40 seconds each (1,280,044 bytes of WAV at 16 kHz mono). Each part is a separate chat turn. A matching thread and message acknowledgement confirms submission. It cannot confirm transcription quality or whether Muse will remember every previous part.

The 1.1.3 recorder starts with equal lengths. For example, it aims for three 30-second parts for a 90-second recording. It looks up to 1.5 seconds either side of each boundary for 200 ms of quiet, keeping every part within 40 seconds. It keeps all the audio and saves the chosen positions for retries. A noisy room, uninterrupted speech or a recovered partial recording can still lead to a mid-word cut. Existing notes keep their original boundaries. **Finish and delete any saved recording before a downgrade.** Earlier firmware cannot read the extended metadata for a recording with shifted boundaries.

If a legacy transfer stops, **Resume send** continues at the first unacknowledged part. If the last request may have reached Muse, check the chat before choosing **Retry part → Retry anyway**. Retrying can duplicate a part. If that part is already there, keep the local recording until you have verified the result. No automatic retry or deletion occurs. An already accepted part cannot be recalled by using Stop.

### Could long notes appear as one message?

**Yes, in a live test.** On 28 December 2026 a temporary signed 1.8 build sent one 47.8-second synthetic English story to a fresh side chat through the paired gadget's normal `POST /chat/stream` connection. The normal 40-second WAV path would send two messages. At the time, both the 1.1.5 release and the standard 1.1.6 trial sent WAV.

The test used a single file item named `voice_note.ogg` with MIME type `audio/ogg`, a transcription-only text prompt and text output. The 10 kbps mono Opus file contained 2,389 packets of 25 bytes with 20 ms duration each. It took 63,547 bytes or 84,732 base64 characters. The board streamed the JSON in multiple writes within one request. Muse returned HTTP 200, a message ID, the matching session ID and a thread acknowledgement. The assistant reply on that session contained the expected words from the beginning, middle and end. The prompt contained none of those words.

This checks recognition past the 40-second boundary. It does not establish word-for-word accuracy, summary quality, support for every clip length or the server's maximum request size. The fixture was encoded on the PC. The 1.1.7 sender wraps the saved device packets in Ogg while reading them, preserves delivery state on interruption and avoids sending a duplicate WAV after an ambiguous acknowledgement.

An offline FFmpeg test encoded a synthetic 1,484.8-second signal as mono 16 kHz low-delay Opus with 20 ms frames, 10 kbps constant bitrate and one-second Ogg pages. The file decoded successfully. Its packets matched the recorder's 25-byte size and 0xB8 header. Including encoder padding, the file was 1,970,498 bytes, or 2,627,332 bytes after base64, before JSON. The Linux client's 2 MiB check applies to raw WAV data. That particular test file included FFmpeg headers and encoder padding.

A second test used a temporary 1.8 build to assemble **74,240 packets into one 24:44.8 file** with an on-device Ogg writer. Synthetic travel diary sentences were combined with five unique spoken word pairs about six minutes apart. The prompt requested the pairs without revealing their values. The same writer passed an independent full decode. The 1,970,430-byte file took 2,627,240 base64 characters. Muse acknowledged one matching side-chat message with HTTP 200 and recognised the duration. Its first reply said it was looking for a local transcription model. The final reply returned **all five word pairs in order** and an accurate summary, including recognition of the last checkpoint within the final eight seconds. This test confirmed recognition across the full duration. It did not request a verbatim 25-minute transcript. The real recorder and upload state machine have separate offline tests.

## Storage and limitations

The Wi-Fi profile uses the existing 1,856 KiB `mg_queue` partition, only at its known offset and size. Both OTA slots are unchanged. The recorder refuses unknown data and pending BLE clips. **Delete saved notes before changing to a BLE or older build.** The formats are incompatible. A fresh installation, a factory reset or changing the owner can destroy local audio.

Each 20 ms frame is 25 bytes of CELT-only Opus (10 kbps). There are 160 frames per 4 KiB sector, 464 sectors and 74,240 frames total. Capacity is 24 minutes 44.8 seconds at the nominal sample rate. An interrupted recording can lose the last 3.2 seconds. Complete authenticated sectors can be recovered. Severe corruption or an interrupted erase may require recovery. The device never auto-formats an unfamiliar queue.

Each recording gets a fresh AES-GCM key using the SDK's secure random source. Creating one needs an active radio, even when the network is offline. Sector indices are used once under each key. The metadata and key are held in normal NVS on this development board. Flash and NVS encryption are disabled, so a full flash dump can expose the key and audio. Local delete does not guarantee forensic erasure. Protect backups and avoid confidential recordings.

## Verification

On 28 December 2026, both devices booted the signed local candidate `1.1.3+gc43acd22`. A swipe injected through the display input handler opened the recorder on both. On the 1.75C a further swipe and return ran the readiness check again. The synthetic 20 ms Opus frame took about 5.2 ms on the 1.75C and 5.3 ms on the 1.8. Both had zero recorded frames. A separate host test encoded 130.02 seconds with the real codec, shifted the first boundary by 0.4 seconds and accounted for all 6,501 frames across four WAVs. No microphone or live delivery was used.

On 19 December 2026, the 1.8 V2 booted `1.0.0+gd8a1099c` after a verified four-region flash with a full protected backup. It retained pairing and reached Muse Online. Opening the empty page returned ready with zero recorded frames, zero sends and 5,267 µs per 20 ms frame in the short synthetic probe. The probe encoded 12 frames and verified an in-memory encryption, decryption and decode. No live note was recorded or sent during that check.

Build and package using the [board guide](boards.md). Check `CONFIG_MUSE_LONG_NOTES=y` and that BLE audio is disabled. Run `python3 -B -m unittest discover -s tests -p test_journal.py` with a C compiler. Set `MUSE_TEST_OPUS_SRC` to the SDK build's `_deps/mg_libopus-src` to use the actual Opus codec. With FFmpeg on the path, set `MUSE_TEST_FULL_NOTE=1` as well to encode all 74,240 frames, decode the single attachment independently and verify 23,756,800 samples per channel at 16 kHz, including signal in the final frame. Host tests use simulated flash, settings, authentication failures and acknowledgements. They do not exercise the ESP crypto driver, power loss on real flash or the live service.

For a direct offline comparison of the legacy WAV request with the SDK, set `PYTHONPATH=sdk/linux/src` and `MUSE_COMPARE_SDK=1` on Linux. The test substitutes an in-memory callback for the network. In the 130.02-second test, all four requests matched the SDK with the real 10 kbps codec enabled.

The 1.1.7 host tests independently verify the Ogg packet count, lacing, CRCs, sequence, sample positions and end marker. They cover a cancelled upload, a lost acknowledgement and resumption of legacy WAV transfers. With `MUSE_TEST_FULL_NOTE=1` and `MUSE_TEST_OPUS_SRC` set to the codec source directory, the full-length codec test exercised the production sender. FFmpeg decoded all 23,756,800 samples at 16 kHz.

On the gadget, opening an empty Voice Notes page checks the codec and the authenticated storage format using a synthetic signal in memory. It does not open a recording or contact Muse. The `>notes.status` command reports the current view, including frame counts, acknowledged parts, recovery status and the average encoding time per 20 ms frame in microseconds. It contains no audio or chat identifiers. Check offline recording and replay, a reboot before sending, manual delivery and deletion. Test interrupted multipart delivery only with a legacy WAV transfer. Use a second note to check reuse of the same conversation.
