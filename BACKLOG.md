# ESP32 gadget backlog

The two daily Wi-Fi test boards are the Waveshare S3-18 V2 and the round 32 MiB S3-175C. The 16 MiB S3-175 awaits hardware. Keep Bluetooth voice experiments and the [Amazfit project](https://github.com/paulobrien/muse-gadget-amazfit) separate.

## Shared firmware and hardware

- [x] Share the Wi-Fi conversation, avatar, battery and phone setup features across the [three Waveshare profiles](docs/boards.md). Keep the BSP, physical buttons, motion, power and audio calibration specific to the hardware.
- [x] Identify the 32 MiB 1.75C and keep a verified private factory backup before the first USB installation.
- [x] Detect the known 1.75C factory overlap in the 1.1.5 installer. Require a verified backup and separate consent. Confirm refusal for other data, and replay the original factory dump in simulation.
- [ ] Test the 1.75 and 1.75C separately. Check display edges, pairing suffix, touch alignment, physical buttons, speaker, both microphone paths, QR setup, calls, avatar packs, battery reporting, sleep, wake, motion gestures and charging. Record which revisions pass.
- [ ] Measure free internal RAM and PSRAM during pairing, decoding and long calls on each model. Tune only where measurements show a need. Check the 4 MiB application budget for every build.
- [ ] Keep a short compatibility table with tested PCB revisions, known issues, recovery instructions and a photo for each board. Add another model only after verifying its hardware.

## Proposed device features

- [x] Add [rotation and lift controls](docs/boards.md#rotation-and-lift-to-wake) to the enhanced Wi-Fi build. Map touch and hardware hints to the new orientation.
- [ ] Check the sensor axes, lift, rotated touch, button alignment and orientation lock on each PCB. Compare battery life with and without lift wake.
- [ ] Validate [standby motion detection](experiments/motion/README.md) on hardware. Probe GPIO21 on the 32 MiB 1.75C, then test timestamped accelerometer batches on the 1.8 V2. Compare each with its own 50 ms baseline.
- [ ] Test the existing Wi-Fi voice note queue with Conversation off. A paired device can hold up to four 15-second notes in PSRAM, subject to available memory. Check reconnection, full queue, retries and owner changes.
- [x] Prototype [Voice Notes](docs/voice-notes.md) on Wi-Fi with 10 kbps local recording, review, delete and confirmed multipart sending to one side chat. Preserve both OTA slots and refuse foreign queue data.
- [ ] Verify offline capture, power interruption, recovery, deletion and unpairing on hardware. Check actual side-chat acknowledgements, continuity across parts, transcript quality and the final summary. Measure recording quality, codec speed, battery and flash wear on a full-length note.
- [x] Put Voice Notes immediately left of Home on both Wi-Fi boards. Show Latest Reply one page further left on the 1.75C and, from the local 1.1.6 build, on the 1.8.
- [ ] Check the local 1.4.2 [Voice Notes controls](docs/voice-notes.md) on both screens with multiple recordings. Confirm that selecting another note cancels a pending send or deletion, volume drags over Stop keep playback going and a horizontal swipe ends it.
- [ ] Evaluate switching between the community and upstream Wi-Fi builds in the USB flasher. Check the exact image, signing identity, board, pairing compatibility and shared storage. Keep saved notes safe from BLE queue use. The next OTA replaces the inactive app, so a permanent second build needs a separate update design.
- [x] Verify [one Ogg Opus message](docs/voice-notes.md#could-long-notes-appear-as-one-message) over 40 seconds on the 1.8. Muse acknowledged a 47.8-second synthetic clip and transcribed words from the beginning, middle and end.
- [x] Send 10 kbps recordings as one Ogg Opus file without re-encoding. At full capacity, the test returned all five spoken word pairs and a summary. Test lost acknowledgements, cancellation and legacy WAV resumption offline.
- [ ] Try a long microphone recording in the regular Voice Notes chat. Check transcript completeness and summary quality, especially when Muse has to start a local transcription model.
- [x] Add [opt-in Hey Muse](docs/boards.md#hey-muse-in-the-local-118-trial) to local 1.1.8 builds for both boards alongside long Voice Notes. Offer Off (default), Screen on and Screen or USB.
- [ ] Test recognition, false triggers, power use and the audio sent after activation on each board. Check dark-screen USB power changes, mute, quiet hours, lock and microphone handoff with calls and Voice Notes on hardware. Review model notices and release packaging before publishing or considering a custom "Hey Molly" model.
- [x] Prototype a [local Chrome wake-word trainer](experiments/wake-word/README.md) and measure recognition with synthetic speech, similar names and noise. Overlapping voices remain a problem.
- [x] Compare the original matcher and a [pretrained few-shot detector](experiments/wake-word/README.md#compare-a-pretrained-model) on identical clips in the offline Chrome lab. The latter caught more voices and produced more false matches.
- [ ] Prototype a [three-second Hey Muse score test](docs/echomuse.md) using the existing runner on both boards. Keep the trial local and suppress calls.
- [x] Add local wake template upload, USB reset and custom Voice Note instructions to the flasher.
- [ ] Test personal phrase recognition with real voices and room noise on both boards. Use the gadget microphone and measure false wakes in a detection-only mode. Keep training local, validate the profile on the device and allow reverting to the built-in model without sharing the signing key.
- [x] Choose multipart boundaries near quiet pauses and retain them for retries. Verify duration, confirmation expiry and cancellation with synthetic inputs.
- [x] Add optional quiet hours, USB clock sync and About diagnostics. Test hour boundaries and midnight wrap on the host.
- [ ] Check quiet hours across sleep, a real clock change and a cold boot. Measure lift wake battery impact with quiet hours enabled.
- [x] Share the existing outbox across eight offline recordings with individual delivery and deletion.
- [ ] Investigate stronger key protection and a separate 1.75C partition in the unused upper 16 MiB. Test migration and rollback before changing the shared map or sharing storage with BLE.

## Next hardware checks

- [ ] Reproduce the 1.75C accelerometer failing to start on the first boot after USB installation. Check reset timing and I2C errors, then test a bounded automatic retry. A normal restart recovered readings in the 1.1.6 trial.
- [x] Back up and install the signed 1.1.6 trial on the 1.8. Verify both left pages by USB swipe and confirm motion and pairing.
- [x] Lower the [round Wi-Fi avatar at idle](docs/boards.md#local-117-trial) by 16 px. Test transitions to captions, calls and replies on the host.
- [x] Add the [local 1.2.0 glass effects](docs/boards.md#glass-effects-in-the-local-120-trial) to both AMOLED boards, including tilt, voice levels and confirmation of a saved Voice Note.
- [ ] Check the top badges, page dots, all rotations and the transition to speaking on several outfits on the round screen.
- [x] Add a simulator and independent panel updates for [1.3.0](docs/boards.md#glass-motion-in-the-local-130-trial). Measure completed transfers separately from the avatar.
- [ ] Investigate intermittent inactive motion after USB flashing on the 1.75C. Check sensor initialization and interrupt arming across USB and software resets.
- [ ] Profile first and last strips and inter-strip stalls on the [1.3.7 round renderer](docs/boards.md#round-rendering-trials). Track settling latency separately from frame rate.
- [ ] Compare the 1.3.0 rim in daylight and low light. Check audio continuity during calls, the saved-note glow, and battery use with the screen awake against 1.1.8.
- [x] Adapt [#933](https://github.com/meta/muse-gadget-sdk/pull/933) for both Wi-Fi profiles with a separate [Wake to call](docs/boards.md#wake-to-call-in-the-local-121-trial) opt-in.
- [ ] On both boards check the default short message, switch persistence, wake-initiated call and physical hang-up. Confirm no wake on a locked device or during a long note, and no dark-screen listening on battery.
- [ ] Verify Latest Reply on glass, the New reply button and the four page dots. Confirm the round icon positions against the physical keys through all four turns.

- [ ] Verify the [Wi-Fi conversation build](docs/wifi-conversation.md) on the board. Check greeting on and off, tap to interrupt, hold to speak, follow-ups and the return to voice notes. Restart and confirm both settings persist.
- [ ] Test a new outfit with no idle clip. Verify the breathing portrait, available poses, later upgrade to idle and recovery after an interrupted download.
- [x] Add 1.8 and 1.75C charge state, power rail readback, voltage history and the offline [battery report](docs/battery.md).
- [ ] Follow the [1.75C charging issue #1034](https://github.com/meta/muse-gadget-sdk/issues/1034), [coherent voltage reads #1035](https://github.com/meta/muse-gadget-sdk/pull/1035), [charger logging #1036](https://github.com/meta/muse-gadget-sdk/pull/1036) and [opt-in termination draft #1037](https://github.com/meta/muse-gadget-sdk/pull/1037).
- [ ] Verify 1.75C cell specification, actual voltage and intended AXP2101 termination policy with the board supplier. See the [1.4.0 measurements](docs/battery.md#175c-diagnostic-result). The [supervised trial](docs/battery.md#supervised-175c-result-on-31-december-2026) completed twice on one round unit. Check discharge readings separately and keep the charger option out of public builds.
- [ ] Repeat the [overnight battery comparison](docs/battery.md) from a full charge. Record duration, battery percentage, screen state, wake count and firmware revision. Check touch to wake on battery and USB.
- [ ] Collect local turn timings before and after changes. Compare setup, first audible speech, interruptions and echo on the same Wi-Fi connection.

## Community installer and releases

- [x] Publish the Paul Design System installer with [Pocket-Dongle-S3 Home Link](flasher/README.md#pocket-dongle-s3-home-link) and preserve both signed Waveshare 1.4.4 releases.
- [ ] Test the combined installer on a physical Pocket-Dongle-S3, including the private backup, reboot, token entry and phone pairing.

- [x] Build a [loopback installer preview](flasher/README.md) for S3-18 V2 with a verified local backup, firmware checks, boot confirmation and USB token setup. Test the flow with simulated hardware in Chrome.
- [x] Verify the Chrome backup against an independent full flash read on the S3-18 V2. Both 16 MiB files matched byte for byte.
- [x] Retest the app-only install on a paired S3-18 V2 in Chrome. The note, settings and full flash checks passed before automatic restart. Muse reconnected with the personal animation running.
- [ ] Test a normal four-region browser install on a spare S3-18 V2 and confirm pairing survives reinstall. Validate each round board separately before enabling it.
- [x] Offer optional [avatar setup](flasher/README.md#optional-automatic-outfit-updates) after pairing and separately over USB. Support standard, self-hosted and invited use.
- [x] Isolate guest files and issue [revocable invitations](services/animation-creator/README.md#hosting-for-invited-friends) with conversion and storage limits.
- [ ] Choose a community name and domain. Make the distinction from the official Muse project clear and review redistribution licences, artwork and third-party notices before publication.
- [ ] Build a GitHub Actions matrix from pinned sources and dependencies. Run host checks, verify model, partition layout, image size and clean assets, then publish immutable versioned images, manifests, checksums and release notes after review.
- [x] Host the [1.8″ V2 USB preview](https://muse-gadget-flasher.pages.dev/) on Cloudflare Pages with explicit revision confirmation and chip and flash checks before writing.
- [ ] Validate the [round 1.75C USB preview](https://muse-gadget-flasher.pages.dev/?board=s3-175c) on hardware, including an independent 32 MiB dump comparison, preservation above 16 MiB, first boot, upright display without saved calibration and invitation setup.
- [ ] Add per-revision PCB photos before enabling more boards. Never choose a model from the shared USB ID.
- [ ] Keep backups, credentials and SDK token entry local. Offer explicit backup and restore, first install, settings-preserving update and USB recovery. Test cancellation, a wrong board and an interrupted write on spare hardware.
- [ ] Pilot with a small group on each verified board. Document factory recovery, issue reporting with redacted logs, supported browsers and an upgrade path from local development builds.

## Signed Wi-Fi updates

- [x] Establish separate protected release keys and a trusted USB installation on the 1.8 V2. Document [recovery and signing](docs/firmware-distribution.md#signing-and-recovery).
- [x] Implement a signed per-board preview feed and manual checks in About, with physical confirmation, power and idle checks, progress and inactive-slot installation.
- [x] Add opt-in daily checks while awake and USB powered. Keep installation manual. Verify the scheduler on the host.
- [ ] Test a daily notification against a newer signed feed and confirm the offer expires until checked again. Use an OTA version higher than the signed trial on each board.
- [ ] Validate an encrypted backup and recovery of the signing identity on a spare system. Plan a key rollover before any stable release.
- [ ] Decide when to split preview and stable feeds. Add minimum source versions for migrations, release notes and optional notifications.
- [x] Verify [a signed Wi-Fi update on the 1.8 V2](docs/firmware-distribution.md#hardware-test) preserves pairing and settings.
- [x] Verify [the signed 1.1.1 to 1.1.2 Wi-Fi update on the 32 MiB S3-175C](docs/firmware-distribution.md#hardware-test) preserves pairing, settings, calibration and cached animations.
- [ ] Practise bad signatures, stale manifests, loss of power or Wi-Fi, failed boots, rollback and USB rescue on spare hardware.

## Shared animation service

- [x] Give both boards one **Settings → Avatar** selector with **Built-in**, **Personal** and **Enhanced**. Personal follows the paired Muse's still directly and skips cached animation playback and gateway requests. Enhanced adds automatic animation packs through the user's own gateway or an invitation. Keep the still as fallback and retain existing setups on upgrade.
- [ ] Check 1.4.3 avatar switching offline, after reboot and with a previously cached pack on both boards.
- [ ] Choose self-hosting or a managed Cloudflare option. Replace single-owner provisioning with per-device enrolment, revocation and owner-isolated caches before inviting other users. Keep voice independent of the animation service.
- [ ] Set per-user conversion quotas, rate limits, budget alerts, minimal logging and media expiry. Document consent, data deletion, service outages and local fallback. Test cross-account isolation.

## Maintenance and contributions

- [ ] Follow up on [upstream installer PR #890](https://github.com/meta/muse-gadget-sdk/pull/890) and test the stock installer on a backed-up V2 board. See [firmware distribution](docs/firmware-distribution.md).
- [x] Upstream merged round rotation, avatar refresh, layering, mic corners and Latest Reply (#984-987 and #989). Fold the newer touch and charger guards from #1029, #1030 and #1037 into the local builds.
- [x] Adapt [animation memory recovery #1019](https://github.com/meta/muse-gadget-sdk/pull/1019) to the local decoder and Bluetooth frame cache on both boards.
- [ ] Track [live audio diagnostics #1020](https://github.com/meta/muse-gadget-sdk/pull/1020) and [round idle placement #988](https://github.com/meta/muse-gadget-sdk/pull/988) through review.
- [ ] Validate the [submitted SDK changes](docs/upstream.md#submitted-changes) on hardware. Check the low-memory white background mask, the first V2 swipe after idle and folding a question without selecting an answer.
- [ ] Review outstanding upstream comments and retest changes against the pinned SDK before refreshing the fork. Keep board-specific settings separate from reusable fixes.
- [ ] Verify the phone Wi-Fi setup portal, timeout, cancellation and recovery on a second network. Keep network details and screenshots private.
- [ ] Check that the parent repo pins the tested SDK commit and that a clean checkout reproduces the firmware.

## Parked

- [x] Demonstrate Wi-Fi → Bluetooth → Wi-Fi on the square, including a locked-phone Bluetooth test. Combine voice fallback with long Voice Notes in the [integrated candidate](docs/ble-investigation.md#local-155-candidate). Keep the BLE offline queue disabled.
- [ ] Run the [round USB checks](docs/ble-investigation.md#first-round-installation) and test both builds on cellular, after leaving and returning to phone range, and overnight. Verify pairing, voice opt-out, long notes, wake words, Wi-Fi calls and rollback. Plan the 1.4.4 updater transition from model-only flags before publishing. Phone setup that replaces an owner can still erase local data.

Keep test notes free of credentials, personal media and recordings. Move verified work to the relevant guide with the tested revision.
