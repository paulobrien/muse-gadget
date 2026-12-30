# Muse Gadget upstream review, 29 December 2026

The strongest new contribution is a check for the two easily confused round boards in the web installer. For firmware, start with a single animation frame per display refresh. Both can be demonstrated independently of our theme, hosting and release process.

## Follow-up on 30 December

The comparison below is a snapshot. [#986](https://github.com/meta/muse-gadget-sdk/pull/986) and [#987](https://github.com/meta/muse-gadget-sdk/pull/987) were promoted and merged on 30 December. New contributions use [ddc1e8f2](https://github.com/meta/muse-gadget-sdk/commit/ddc1e8f2) as their base.

* [#1016](https://github.com/meta/muse-gadget-sdk/pull/1016) checks round flash capacity. It stops on unknown capacity for those two profiles, since confirming the model without a reading would leave the original ambiguity.
* [#1017](https://github.com/meta/muse-gadget-sdk/pull/1017) checks the stub trailers against each other. Comparing an independently acquired full dump above 16 MiB is still a hardware follow-up.
* [#1018](https://github.com/meta/muse-gadget-sdk/pull/1018) keeps a single animation revision across the strips in one display refresh.
* [#1019](https://github.com/meta/muse-gadget-sdk/pull/1019) retains just the selected clip when the full validated pack leaves too little PSRAM for decoding.
* [#1020](https://github.com/meta/muse-gadget-sdk/pull/1020) reports live-call PCM arrival, audibility and zero buffers in bench builds.
* [#1021](https://github.com/meta/muse-gadget-sdk/pull/1021) pauses animation decoding while scrolling or adjusting volume.
* The design discussions cover [offline Voice Notes](https://github.com/meta/muse-gadget-sdk/discussions/1013), [wake word and quiet hours](https://github.com/meta/muse-gadget-sdk/discussions/1014) and [outfit colours and battery placement](https://github.com/meta/muse-gadget-sdk/discussions/1015).

Our firmware now incorporates upstream's withdrawn reply, hands-free pause and saved Wi-Fi changes. On portal recovery failure it delegates restart to the SDK. The upstream queued sound fix concerns the optional `sound.play` feature, which our firmware lacks. Our equivalent for personal audio stops local note playback when quiet mode takes effect. The change leaves recording, storage, manual send and active call routing alone.

### Build and verification record

* Our SDK at `9a47fb3d` passed 422 targeted host tests. The companion portal and journal suite passed 27. Local `1.3.0+g9a47fb3d` builds left 28% of the S3-18 app slot and 27% of the S3-175C slot free. Neither board was flashed.
* Each installer branch passed 203 Node and 18 Python tests. All four upstream firmware branches built for both boards, passed their targeted host tests and passed the 13 avatar simulator tests. The six patches together passed six motion runtime tests and built on both boards. The combined tree also passed a merge check against `78ae4c3d` after the two indicator changes landed.
* The full upstream verifier requires zero skips. Docker skipped three or four ThreadSanitizer checks per branch. On #1019 the attestation worker test also failed at sanitizer startup with an unexpected memory mapping. See the linked PRs for the GitHub runner results.

For an on-device regression pass, keep the release feeds unchanged and use local builds. Try the following on both screens.

1. Tap a saved network to join. Check that tapping the current network leaves it connected. Open Edit to confirm Forget remains a separate action.
2. In a hands-free call, request a reply with pauses. Check that Speaking stays visible through short pauses and the mic reopens when the reply finishes. Tap to interrupt a second reply.
3. Play a disposable saved note with face-down quiet enabled. Turn the screen down, then up. Playback should stay stopped until Play is tapped again. Check the saved duration.
4. Check Latest Reply while a response updates. The empty-final and portal driver failure paths are covered by host tests or code review and need no live account or forced network fault.

## Scope and evidence

I compared the local companion repository at `93bf035` and its pinned SDK at `dedded8d` with [upstream main at b09e6df2](https://github.com/meta/muse-gadget-sdk/tree/b09e6df2566593e463a9181512e1d3314ec480c9). This includes the local commits ahead of the tracking branches. The separate Amazfit repository is outside this comparison.

The SDK branches share [6a1630e3](https://github.com/meta/muse-gadget-sdk/commit/6a1630e38ee1444b648beea70b02a2ef10bc9ac1). Our branch has 53 commits since then, upstream has 215. Our changes from that base span 273 paths, with 25,705 lines added and 2,055 removed. Counting a rename as two paths gives the following breakdown.

| SDK paths | Count | Interpretation |
|---|---:|---|
| Only our branch changed | 56 | Includes new modules, test fixtures and community-specific code |
| Both changed and the tips differ | 166 | Review individual changes for overlap or newer upstream behaviour |
| Both changed and the tips agree | 51 | Already aligned |
| Only upstream changed | 1,119 | Exclude from our contribution list |

That leaves **222 paths** touched by us that still differ. Of these, 115 are ESP32 components, 34 application files under `main`, 58 tests, five simulator files, four other ESP32 paths and six protocol or shared link paths. The companion repo adds 121 tracked files excluding the SDK pointer. Its Windows tooling, packaging, installer, services, experiments, docs and tests were reviewed separately. There is no direct upstream counterpart to the whole companion repository.

For a repeatable comparison, run these from the companion root. The first two give branch changes from the common base. The third identifies remaining differences.

```sh
git -C sdk diff --no-renames --numstat 6a1630e3 dedded8d
git -C sdk diff --no-renames --numstat 6a1630e3 b09e6df2
git -C sdk diff --no-renames --numstat b09e6df2 dedded8d
git ls-tree -r --name-only 93bf035
```

I screened the 76 open pull requests, 86 open issues and 20 PRs from paulobrien at review time. Path coverage is exhaustive. The findings below are a source review with targeted tests, not a hardware qualification of every changed board.

## Existing submissions

All seven open PRs were mergeable with no failed checks. GitHub reported merge readiness as blocked. Each draft had 55 successful checks and one skip. Each review-ready PR had 53 successful checks and one skip. These are snapshot results.

| State | Work | Next step |
|---|---|---|
| Ready for review | [#890 1.8 installer](https://github.com/meta/muse-gadget-sdk/pull/890), [#906 download retries](https://github.com/meta/muse-gadget-sdk/pull/906), [#908 poses without idle](https://github.com/meta/muse-gadget-sdk/pull/908) | Keep these focused. Link [#904](https://github.com/meta/muse-gadget-sdk/issues/904) when discussing missing idle |
| Draft, first choices | [#987 microphone corners](https://github.com/meta/muse-gadget-sdk/pull/987), [#986 round arc layering](https://github.com/meta/muse-gadget-sdk/pull/986) | Advance first if only two review slots are available. Both have visible, narrow outcomes |
| Draft, next | [#989 Latest Reply](https://github.com/meta/muse-gadget-sdk/pull/989), [#988 round idle positioning](https://github.com/meta/muse-gadget-sdk/pull/988) | Recheck #989 against withdrawn replies. Check #988 with the newly merged orientation and long device names |

The previous five-PR ceiling is an observation. GitHub did not confirm a fixed limit.

Twelve PRs merged directly. They cover hang-up captions (#737), standby (#802), animation memory (#803), rectangular arc layering (#804), interrupt (#900), motion (#901), write verification and backup (#905, #907), phone Wi-Fi and orientation (#909, #910), [round rotation](https://github.com/meta/muse-gadget-sdk/pull/984) and [decoder yield during refresh](https://github.com/meta/muse-gadget-sdk/pull/985). The phone setup work from [#752](https://github.com/meta/muse-gadget-sdk/pull/752) landed through [#886](https://github.com/meta/muse-gadget-sdk/pull/886).

The maintainer deliberately kept the documented keys-right reference in #984, corrected the sensor default and fitted the device name between the indicators. Retain our preferred keys-at-top presentation locally. The orientation difference no longer warrants a PR.

## New PR candidates in recommended order

### 1. Catch a mismatched Waveshare 1.75 and 1.75C before erasing

Both [board entries](https://github.com/meta/muse-gadget-sdk/blob/b09e6df2/web-flasher/boards.json) use USB ID `303a:1001`. The models differ in wiring and have 16 and 32 MiB of flash respectively. The [manifest generator](https://github.com/meta/muse-gadget-sdk/blob/b09e6df2/web-flasher/make_manifest.py) uses the end of the [partition layout](https://github.com/meta/muse-gadget-sdk/blob/b09e6df2/esp32/partitions_muse.csv), 16 MiB, for the minimum. The [installer hook](https://github.com/meta/muse-gadget-sdk/blob/b09e6df2/web-flasher/flasher-hooks.js#L97-L126) checks that minimum. The board descriptions already warn users.

I exercised the upstream hook with the two board selections, no optional backup, a 16 MiB manifest minimum and a simulated loader. No serial port was opened. This isolates the erase guard from the rest of the browser flow.

| Reported capacity | 1.75 selected | 1.75C selected |
|---|---|---|
| 8 MiB | Blocked | Blocked |
| 16 MiB | Mock erase reached | **Mock erase reached on mismatch** |
| 32 MiB | **Mock erase reached on mismatch** | Mock erase reached |
| Unknown | Mock erase reached | Mock erase reached |

Adapt the [community installer](../flasher/installer.js) capacity check into optional board metadata. Reject known mismatches before erase and write, explain both model names and ask for explicit model verification if capacity is unknown. Preserve existing generic behaviour for unrelated boards. Test both wrong selections, both correct selections, unknown capacity, retries, switched selection, erase skipped and translations. Capacity alone cannot identify the model. Check [#411](https://github.com/meta/muse-gadget-sdk/pull/411) with maintainers before investing in a large UI change.

### 2. Keep a single animated avatar frame throughout each LVGL redraw

[Upstream opens the avatar separately for each drawing strip](https://github.com/meta/muse-gadget-sdk/blob/b09e6df2/esp32/components/muse/muse_ui.c#L944-L973). If the decoder publishes in between, two parts of the same redraw can show different animation frames. Extract the frame lifetime logic from `a39f3534` in `muse_ui.c` for all motion-enabled LVGL displays. Our implementation currently lives in the glass refresh callbacks.

Use a deterministic test that publishes a new frame between two strips. Both must use the first revision and the next refresh must see the new one. Test reference release after empty redraws, cancellation, unpair, avatar replacement and fallback. Preserve the stock masking and pixel avatar paths. [Our movie test](../tests/glass_movie.c) is a starting point. The [round performance measurements](boards.md) cover multiple changes together and do not establish an FPS gain from this fix alone.

### 3. Let swipe gestures temporarily pause animation decoding

Upstream already suspends decoding during sleep and after 200 ms without UI demand. Our `dedded8d` adds an explicit gesture gate in `muse_ui.c` and `muse_avatar_motion.c`. Keep the current frame visible while dragging and settling. Resume on cancellation or return to Home. Check rotation, volume gestures, tap to interrupt, microphone controls and approval prompts.

Scope this to touch displays with animated avatars. Measure gesture-to-paint time on stock firmware with animation enabled and the community light band disabled. Submit if it improves stock latency. A benefit limited to the light band belongs in our fork.

### 4. Diagnose silent voice replies with anonymous per-turn counters

[Upstream already logs gaps in speaker writes, empty buffers and errors](https://github.com/meta/muse-gadget-sdk/blob/b09e6df2/esp32/components/muse/muse_voice.c#L2769). Our `muse_s3_timings.h`, `muse_voice.c` and [local reader](../voice_metrics.py) add a 16-entry RAM history, time to first reply packet, time to first audible write and incoming packet gaps.

Propose an opt-in serial diagnostic for Wi-Fi voice. Add a new count of zero-only decoded buffers before speaker processing to separate packets that contain silence from missing packets and failed writes. That extension would help investigate [#508](https://github.com/meta/muse-gadget-sdk/issues/508), [#919](https://github.com/meta/muse-gadget-sdk/issues/919) and [#955](https://github.com/meta/muse-gadget-sdk/issues/955). It would not establish the cause of those reports. Exercise silent PCM, delayed packets, interruption, write failure and history rollover. Keep audio, text, identifiers and network uploads out.

### 5. Retain only the selected clip when a validated pack crowds out the decoder

Our `muse_avatar_motion.c` can compact a validated pack to its selected clip, then reload and revalidate for a pose change. This helps only if the full pack fits initially. It complements the sync yield in #985. Upstream already has a 512 KiB reserve, admission logic and pause handling. Preserve them.

Reproduce on upstream with a multi-pose pack and constrained PSRAM first. Test unavailable idle, failed realloc, frequent pose changes, pending refresh, existing frame ownership and corrupt data. Compare peak memory, pose switch latency and flash reads. Keep the separate wake model allocation experiment out of this patch. Avoid overlap with [#692](https://github.com/meta/muse-gadget-sdk/pull/692) and [#675](https://github.com/meta/muse-gadget-sdk/pull/675).

### 6. Strengthen the verified backup path for large flash

[Upstream backup](https://github.com/meta/muse-gadget-sdk/blob/b09e6df2/web-flasher/flash-backup.js#L21-L31) compares the saved file to a second read and checks the stub trailer length. Our installer also compares the trailer contents and configures the flash size before accessing the upper bank. Adapt [the simulated loader tests](../flasher/tests/install.test.mjs) for a 16-byte trailer with incorrect contents. Confirm the exact upstream loader version and stub contract.

Independently compare a 32 MiB device with distinct data above 16 MiB against a full reference dump. Two reads using the same addressing could agree even if the high bank aliases the low bank. This is a test hypothesis. No upstream data loss was established. Submit a size configuration change only if reproduced.

## Discuss with maintainers first

* **Offline Voice Notes** are the largest user-facing opportunity. [The recorded evidence](voice-notes.md) includes one 24 minute 44.8 second synthetic Ogg Opus attachment accepted on the 1.8, with all five spoken checkpoints returned. Start with an API and storage discussion and a small streaming Ogg writer from `ca870ffa`. Our recorder uses `mg_queue`, also used by BLE. Resolve storage ownership, power failure, unpair, manual send, retries and duplicate messages before offering a general recorder. Coordinate with [#881](https://github.com/meta/muse-gadget-sdk/pull/881), [#882](https://github.com/meta/muse-gadget-sdk/pull/882) and [#914](https://github.com/meta/muse-gadget-sdk/pull/914). This still creates an attachment, so it does not solve [#978](https://github.com/meta/muse-gadget-sdk/issues/978).
* **Wake word policy** could offer Off, Screen on and Screen or USB on boards with trustworthy power reporting. Preserve existing consent and never convert an old opt-in into screen-off listening. Test lock, mute, USB removal, sleep, recording and calls. Keep the separate wake-to-call feature from [#933](https://github.com/meta/muse-gadget-sdk/pull/933) intact.
* **Quiet hours** are independently useful for bedside devices. Agree which sounds, gestures and microphone modes the schedule affects. Test midnight, local time changes, invalid clocks and manual overrides. Avoid coupling this to Voice Notes.
* **Theme and readability** could start with a contrast test for pressed controls, then an optional battery badge on layouts with space. Check localisation, CJK glyphs, line wrapping and panel cutouts before porting the reply typography. Keep the outfit palette optional.

## Other differences and work to bring back

* Keep hosted avatar conversion, invitations, one-click installation policy, local signing, OTA channels, development scripts and training experiments in the companion project. The converter is relevant to [#719](https://github.com/meta/muse-gadget-sdk/issues/719), but requires a separate service and explicit consent. White-background removal can also remove light clothing. Avoid exporting it as a universal solution to [#718](https://github.com/meta/muse-gadget-sdk/issues/718).
* Keep the glass compositor, direct panel windows, per-board buffer sizes and refresh scheduling experimental. Measure scan overlap, voice concurrency, battery and memory before proposing any panel optimisation. Our RGB565 fringe correction concerned our own fade path. The stock blitter uses different arithmetic.
* Attribute earlier imported avatar, input, VM, transport and live-call work to its original contributors. Do not resubmit the large `6d891e34` integration or treat every board changed by a shared interface adjustment as a separate feature.
* **Bring [withdrawn reply handling](https://github.com/meta/muse-gadget-sdk/commit/3f2dcecc) into our firmware first.** The upstream Latest Reply view checks the withdrawal generation as well as the epoch. Our copy lacks that check. Test a partial answer followed by an empty final response, including when the page is already open.
* Reconcile upstream's deferred Wi-Fi portal failure restart and cancellation of queued sounds on face-down quiet. Also evaluate [holding a reply across pauses](https://github.com/meta/muse-gadget-sdk/pull/981) and [one-tap saved Wi-Fi](https://github.com/meta/muse-gadget-sdk/pull/1003). Preserve our existing local settings and offline recordings during any migration.

## Verification and submission

15 firmware host tests, one serial metrics reader test and 14 community installer tests passed. The installer tests used the existing staged profiles. The separate upstream simulation exercised the erase hook only. These checks do not test proposed patches on upstream hardware.

Start each PR on a clean branch from current upstream, follow its [contribution guide](https://github.com/meta/muse-gadget-sdk/blob/b09e6df2/CONTRIBUTING.md) and include the smallest reproducer. Use matched screenshots for visible changes, frame revision traces for the redraw fix, and timing distributions for the swipe change. Recheck the open work and review capacity before submission.
