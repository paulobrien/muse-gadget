# Waveshare AMOLED Wi-Fi builds

See [Comparing standby battery use](battery.md) for the 1.8 and 1.75C history graphs, USB export and power rail investigation.

Use the exact Waveshare part number printed on the board. Compare the PCB and vendor pinout as well, especially for a board sold under a generic name. Screen size, case style and USB ID 303A:1001 are insufficient. Stop if the board identity or detected flash capacity disagrees with the profile.

| Build target | Waveshare ESP32-S3-Touch-AMOLED | Display | Flash | Talk button | Test status |
| --- | --- | --- | --- | --- | --- |
| `s3-18` | 1.8 | 368 × 448 | 16 MiB | BOOT | Daily hardware, default |
| `s3-175` | 1.75 | Round 466 × 466 | 16 MiB | Lower BOOT | Awaiting hardware |
| `s3-175c` | 1.75C | Round 466 × 466 | 32 MiB | Upper PWR | Pairing, Wi-Fi, upright touch and animation playback verified |

Both round profiles use the [round driver](../sdk/esp32/components/muse/boards/board_waveshare_s3_175c.c). Their board support packages select different pins. They also have different button wiring. Both enable motion gestures in the Wi-Fi conversation build. The 32 MiB variant deliberately keeps the common [16 MiB partition map](../sdk/esp32/partitions_muse.csv), with two 4 MiB application slots. Leave the upper half alone.

## Build and package

Follow the [Windows toolchain guide](windows.md) for PowerShell 7, ESP-IDF 6.0.3 and the Python environment. Start from a clean SDK checkout. Run one build at a time because ESP-IDF manages components in the shared project directory. Run this loop from the repository root to build all three.

```powershell
git submodule update --init sdk
foreach ($board in 's3-175', 's3-175c', 's3-18') {
    pwsh -NoProfile -File .\Build-Muse.ps1 -Board $board -Experimental
    if ($LASTEXITCODE) { throw "Build failed for $board" }
    .\.venv\Scripts\python.exe -B package_firmware.py $board
    if ($LASTEXITCODE) { throw "Package failed for $board" }
}
```

Omitting `-Board` preserves the 1.8 workflow. Build directories are `$HOME/esp/b18exp`, `$HOME/esp/b175exp` and `$HOME/esp/b175cexp`. Each has its own sdkconfig. The script reconfigures an existing build when another model's dependencies were selected last. The shared `config/dependencies.lock` snapshot belongs to the 1.8. Use the corresponding `config/dependencies.<board>.lock` for a fresh round checkout if restoring a dependency snapshot. ESP-IDF may resolve the initial components again during configuration.

The offline packager checks the board IDs in the configuration and application, image headers and digests, SDK revision, Wi-Fi features, partition hash, region sizes and empty token and animation settings. Archives under `firmware/` contain only the four install regions, flash arguments, a local manifest, checksums and instructions. They are development builds with the SDK development signing setup. They are unsuitable for public OTA. Do not distribute full-device backups, configuration files, private animation keys or paired data.

## What is shared

`CONFIG_MUSE_ENHANCED_UI` is the opt-in switch in the live voice overlay. The SDK keeps the established default on the 1.8. The other SDK board defaults stay unchanged. The experimental overlay adds avatar sync, outfit colours and QR support. The Wi-Fi conversation path enables gesture interruption, follow-ups, local metrics, the breathing fallback and animation cues. The progress ring sits behind cut-out avatars and stays visible over opaque, brightly coloured backgrounds. The controls use the display shape and the board driver supplies the physical button locations. Calibration, echo probing and the separate hybrid BLE experiment remain 1.8-only in the wrapper.

## Comparing the 1.3.16 local trials

These trials target the 1.8 and 1.75C Wi-Fi builds. They share the Home,
Voice Notes, Latest Reply and Settings pages, outfit colours, personal
animations, tap to interrupt, QR Wi-Fi setup, long Ogg Opus notes, Hey Muse,
Wake to call and signed OTA verification. The 16 MiB round 1.75 uses another
board profile and is outside this comparison.

Both builds now give a new drag priority over idle animation. On an
interrupt-driven CST820 or CST9217 the adapter checks for the first point
between display strips, reads every 8 ms while awake and restores the usual
period at screen off. An old point cannot confirm a new pairing prompt.
The V1 FT3168 retains its normal input path. Both boards expose `drag_us`,
`drag_render_us`, `touch_down` and `touch_early` through `>glass`. The last
two count physical presses through the early capture adapter.

Both use the shorter fade near the hands, with the longer fade under the
torso. This preserves more of the source image. Pixels cut off in the original
clip remain missing. Local 1.4.2 uses the small red microphone glyph throughout capture on the enhanced display, including Voice Notes and call transitions. The border remains the fallback when the overlay is unavailable.

Live conversation audio uses three 160-frame DMA buffers per direction at
16 kHz. This gives 30 ms of capacity per direction and saves 7,680 bytes
of stereo sample storage across both directions on the 1.8 compared with
six 240-frame buffers. This is a buffer calculation. Measure real latency
and check for audio dropouts on hardware.

| Constraint | 1.8 | 1.75C |
| --- | --- | --- |
| Screen and animation | 368 × 448, 64-row strips, 312 px idle pose | 466 × 466, 76-row strips, 304 px idle pose, skip invisible corners |
| Panel and touch | V2 CO5300 with 16-column offset and CST820 power control. V1 SH8601 uses the vendor display path | CO5300 with 6-column offset, tearing-effect signal and mirrored CST9217 touch |
| Orientation and controls | Upright or inverted, side keys, BOOT talks | Four angles, rotated key hints, PWR talks |
| Audio | ES8311 for both paths, left microphone slot | ES8311 output and ES7210 dual microphones with separate gain steps |
| Lift detection | The [local 1.3.18 trial](../experiments/motion/README.md#18-local-1318-trial) reads batches every 150 ms in standby and falls back to 50 ms polling on error | GPIO21 motion interrupt during settled standby with polling fallback |
| Power and boot | Verify V2 peripherals before disabling spare rails. The PMU latches the power key | Direct power key, board-specific low-cell shutdown and charge-dark boot |
| Storage | 16 MiB | 32 MiB, upper half unused to preserve the current partition map |

Both use an AXP2101 and a QMI8658. The [sensor wiring](../experiments/motion/README.md#wiring)
and the power key connections differ. The [USB checks](battery.md#usb-checks-on-the-18-v2)
found the same two enabled outputs on both trial units after startup.
The percentage gauge and charge completion are separate readings.

### Comparing speech on the 1.75C and 1.8

In local trial 1.3.21, open **Settings → Sound**, turn the speaker on
and scroll below **Volume**. Tap **Speech** to cycle through the profiles.
Both boards start on **Smooth+** in 1.4.0 unless you saved another choice, including
Original, on an earlier build. Changes persist across restarts.

Tap **Play sample** after each change and wait for the sentence to finish.
Keep the volume and gadget position fixed for the first comparison. The
sample uses the SDK's built-in clip and makes no call. The same processing
applies to subsequent spoken replies. Beeps, microphone gain and voice
note recordings keep their existing paths.

| Setting | What to listen for | Sample loudness |
| --- | --- | --- |
| Original | Unprocessed speech for comparison | −19.4 LUFS |
| Clear | Less bass, clearer consonants and moderate compression | −16.6 LUFS |
| Boost | More even levels when the speaker is farther away | −15.0 LUFS |
| Smooth | Gentler consonants and more headroom for loud syllables | −17.4 LUFS |
| Smooth+ (default) | Brings quieter words forward with Smooth’s tone and peak limit | −15.6 LUFS |

These are digital measurements of the same mono 16 kHz sample processed
by the firmware code on a host. The enclosure and distance affect what
you hear. Clear and Boost lift frequencies around 3.1 kHz and limit peaks
to −2 dBFS. Smooth and Smooth+ use a smaller lift at 2.4 kHz, cut more
bass below 350 Hz and limit sample peaks to −5 dBFS. All four use 2 ms
of look-ahead. Smooth+ uses faster compression and recovery. Its measured
true peak on this sample was −4.2 dBTP. Live replies can differ.

If Boost sounds rough at full volume, compare **Boost at 95%** with
**Smooth at 100%**. The default codec volume curve makes the sample
loudness approximately equal at these settings.

Over USB, send `>speech.status` to read the selected profile. To preview
without saving, send `>speech.preview=N` while idle, replacing `N` with
0 for Original, 1 for Clear, 2 for Boost, 3 for Smooth or 4 for Smooth+. Wait for
`@speech.end` between clips.

### Questions from Muse

The header shows how many choices are available. The card uses the reply
font. In Automatic mode, its border, choice count and buttons follow the
avatar palette. Swipe up through a long question to see the answers.
Tap **Back** or swipe right to close the question
without choosing an answer. Tap **Options** on the home screen to reopen
it while it is still pending. The gadget only keeps the latest question
in memory, so a new question or a restart can replace it.

### Screen timeout and charging

On either touch device, scroll down in **Settings → Display → Screen timeout**.
Choose **Never**, **10 seconds**, **30 seconds**, **1 minute**, **2 minutes**
or **5 minutes**. This selection persists across restarts. **Sleep when
charged**, where available, controls the separate behaviour on external power.

Both expose **Display → Sleep when charged** using the AXP2101's charge-done
signal. The default keeps the normal screen timeout. **Never** keeps a lit
screen on once the charger reports completion until USB is unplugged. This
does not change the charging voltage, current or displayed percentage.

## Personal settings in the 1.4.0 trial

- **Settings → Appearance → Theme** cycles through Outfit, Purple, Ocean, Forest, Sunset and Rose. Outfit follows the avatar. The four new palettes use the same colour roles for controls and the edge light. The 1.8 light band uses 23 pixels of depth, down from 28. The round band stays at 21.
- **Settings → Sound** controls listening. The built-in phrase is Hey Muse. Install a [personal phrase](../flasher/README.md#personal-settings) to replace it. Choose Off, Screen on or Screen or USB. The last option also allows listening while asleep on USB power. Leave **Wake to call** off initially. A false match can send audio. Lock, mute, quiet mode, leaving Home or using Voice Notes pauses listening.
- **Bluetooth → Phone setup** handles pairing and provisioning. The Wi-Fi firmware uses Wi-Fi for Muse calls and sending notes. Save your phone's 2.4 GHz hotspot as another network for travel. Up to eight networks are remembered, most recently joined first. On reconnection the gadget can try the previous channel, then scan and try strong saved networks. It can stay on a working network even if another is stronger. Adding a ninth drops the oldest.
- [Voice Notes](voice-notes.md) can record offline after pairing and send your chosen recording later.

To reproduce, build one board at a time from the same clean SDK commit.
These commands compile and compare local images without signing, publishing
or flashing them.

```powershell
foreach ($board in 's3-18','s3-175c') {
    pwsh -NoProfile -File .\Build-Muse.ps1 -Board $board -Experimental -PublicPreview -WakeWord -ReleaseVersion 1.3.16
    if ($LASTEXITCODE) { throw "Build failed for $board" }
}
.\.venv\Scripts\python.exe -B check_amoled_builds.py
```

Both local images built at `1.3.16+g80062677`. The comparison verified
the board IDs, common partition map and 228 matching Muse, LVGL and PSRAM
settings. Each 4 MiB application slot has 1,110,016 bytes spare after
reserving the signature sector. All 64 project and 145 targeted SDK host
tests passed. The 1.3.15 timings below are the earlier square baseline.

For a physical comparison, wait for the personal idle animation on each
board before running `bench_swipe.py`. Check a quick swipe in each direction,
a tap and a long press. Check that both animations resume. On the square
also test a call, interrupt playback, record and replay a local note, and
repeat after sleep. On the round check the first touch after wake in each
orientation. Keep firmware and signature files specific to each board.

## Everyday controls in the 1.1.3 test build

From Home, swipe right for [Voice Notes](voice-notes.md) or left for Settings. On firmware 1.1.7, swipe right again from Voice Notes on either board for [Latest Reply](#local-116-trial). Swipe back towards Home to leave the recorder. This stops an active recording and keeps the local copy. Sending and deleting each need a separate confirmation.

**Settings → Display → Quiet hours** pauses speaker playback and lift wake. It starts disabled. Tap the start and end rows to advance by one hour. The suggested interval runs from 22:00 until 07:00 local time. A missing clock leaves quiet hours inactive. Check the local time shown under the hour rows.

Use **Avatar and clock → Set clock only via USB** in the matching local installer or run `.venv\Scripts\python.exe muse_usb.py clock --port COM8` from Windows, substituting the actual port. Repeat after losing power, travelling or changing daylight saving time. The device stores the offset and cannot predict the next time change.

**Settings → About** shows the link, Wi-Fi signal, uptime, lift wake count, free memory and lowest free memory since boot. **Battery** shows sleep and drain data. See [update checks](firmware-distribution.md#wi-fi-updates) for the optional daily check.

## AMOLED layout in 1.1.4

The red outline indicates an active microphone. The 1.8 draws a 4 px stroke inset 4 px with rounded corners. The 1.75C draws a 5 px stroke inset 3 px. The thinner progress arc inside the outline leaves the indicator visible while the avatar moves.

To check the fit on your own screen, start a local Voice Note, check the outline around all four corners or the full circle, then tap **Stop**. Check that the outline clears. The 1.8 uses an estimated 56 px glass radius. Check the fit in both orientations.

## Outfit colours in 1.1.5

Open **Settings → Appearance** and tap **Theme** to cycle through **Outfit** (default), **Purple** and, from 1.4.0, four additional presets. The choice is saved on the gadget. Use **My Muse** for personal colours. A new synced portrait updates the controls automatically, even with animations turned off. A built-in, missing or entirely neutral portrait uses cool grey-blue accents in Outfit mode.

The gadget samples a 24 × 24 grid from the portrait once per revision. It favours the clothing area and saturated colours, skips transparent and nearly grey pixels and reduces the weight of skin tones. As on the watch, the strongest hue supplies the primary accent and a contrasting hue supplies the secondary accent. The watch may sample a different pose, so the colours can differ slightly. No extra network requests or credentials are needed.

Both modes keep the background black. Recording, warnings and mute retain their status colours. The USB console command `>outfit?` reports the selected mode as `match` and the two sampled RGB colours as integers. Zeroes mean no usable pair. It does not export the picture.

## Rectangular page swipes on 1.3.14 and 1.3.15

On the 1.8 V2, the touch adapter checks for a pending CST820 interrupt between display strips while waiting for the first contact. It keeps that first point for LVGL and then reads the latest movement. A new pairing prompt, a sleep transition or a stale sample cancels the pending point. The driver reads the controller's original automatic sleep setting before requesting fast response and restores a changed setting at screen off. V1 uses the FT3168 and keeps the existing adapter path.

The first trial still allowed an idle redraw to start before a second pointer sample. In 1.3.15 the square gives a new drag up to 48 ms to cross the scroll threshold before scheduling an ordinary idle refresh. Once the scroll begins, the display timer is made ready immediately. The 312-pixel idle animation uses a repeating 8-to-13 pixel scaler, including partially visible strips.

Use `python bench_swipe.py --port COM8` on idle Home. The USB `start_ms` includes command and polling delay. On the square, `drag_us` and `drag_render_us` start at LVGL's first press and end at scroll recognition and the start of the first slide render respectively. Neither measures physical contact to visible pixels. The `glass` report also counts real presses in `touch_down` and presses caught between strips in `touch_early`. Scripted swipes bypass the touch controller. Check both directions by hand after several idle seconds, then let the screen sleep and verify `touch_override` returns to zero.

### Square measurements

The USB-powered V2 at 0° completed all ten scripted swipes on each build. The avatar and edge animation resumed on 1.3.14 and the display reported zero faults. For comparison, the first two columns after the version report the median time from the first LVGL press to recognition, grouped by scripted drag duration.

| Local firmware | 320 ms drag | 850 ms drag | Submitted FPS |
| --- | ---: | ---: | ---: |
| 1.3.13 | Unmeasured | Unmeasured | 24.74 |
| 1.3.14 | 137.8 ms | 146.5 ms | 24.36 |
| 1.3.15 | 23.2 ms | 53.2 ms | 28.38 |

The 1.3.15 row uses the run after the personal animation finished syncing.
Across all ten swipes, median recognition fell from 141.4 ms on 1.3.14 to
25.0 ms on 1.3.15. Both the avatar and glow resumed on Home with zero
display faults. A separate run during the download with a still image
measured 32.0 ms and 18.93 submitted FPS.

## Rectangular glow layout on 1.3.13

The enhanced 1.8 layout reserves the first 33 pixels for the glow and six more for clearance. Speaker and battery centres sit at (70, 70) and (298, 70) on the 368 by 448 screen. The two hardware key indicators swap sides and order at 180 degrees. The paging dots have their own row below the captions. Check the speaker in its expanded state and try swiping into Voice Notes in both orientations.

## Rectangular swipe trial on 1.3.12

The 1.8 shares the tile snap, deferred Voice Notes inspection, retained RGB565 strips and per-refresh avatar frame with the 1.75C. The 368 × 448 display uses seven 64-row strips. A swipe can temporarily retain up to 334,880 bytes of PSRAM, with a 288 KiB reserve. The two LVGL buffers together use 46 KiB more PSRAM than the old 32-row configuration. Internal DMA chunk sizes stay unchanged. The square sends every column. Direct CO5300 writes use the 16-column offset on confirmed V2 hardware. V1 and unidentified panels keep the BSP write path.

Start on idle Home in portrait or inverted portrait and run `python bench_swipe.py --port COM8` with the appropriate port. The benchmark uses a 236-pixel drag at the vertical centre and the same two destinations and durations as the round benchmark. Record the orientation, first entry to Voice Notes, subsequent entries, display faults and submitted FPS separately. Inspect for a horizontal offset, tearing and stale pixels at both edges. Check the glow and avatar resume on returning Home. The LVGL 9.6.0 comparison matched all 128 rectangular frames and reused 14,021,760 of 21,102,592 pixels.

The optional `--lines` parameter accepts even values from 16 to 64 on the 1.8 and up to 76 on the 1.75C. A non-default size disables retained strips for that run and subsequent swipes until reset to the default or rebooted. This changes both rendering strategy and strip height.

## Round swipe timing on both sides of Home

For a repeatable test, leave the 32 MiB 1.75C on Home at 90° with USB power, no call or recording and a looping avatar. Close any serial monitor. From the repository root run `python bench_swipe.py --port COM18` with the correct port. Leave the display untouched for the test. It wakes a sleeping unit, injects three 320 ms and two 850 ms swipes to Voice Notes, then repeats towards Settings. Each swipe travels 298 pixels and returns directly to Home after the timer stops. The script restores sleep on completion if needed. It never presses the Record or Send controls.

- `settled_ms` measures USB time from the gesture command through the first observation of the paused flag clearing. It includes the programmed drag, snap and polling delay. Allow about one USB poll of uncertainty (roughly 50 ms). This measures motion. The first storage check can still be completing after the page stops.
- Calculate submission FPS as `1,000,000 × sum(slide_intervals) / sum(slide_us)`. The first queued top strip starts each sample. Time between gestures is excluded. The measurement cannot detect tearing or time the panel's final scan.
- On 1.3.3 and later, `send_us` covers work from the start of sending a strip through queueing its last DMA piece, including scan waits (`te_us`). The final transfer can still be in flight. `wire_bytes` counts pixel payload. On 1.3.4, `wait_us` measures the UI's time in the display flush wait callback while sliding. Rendering and transfers overlap, so these durations cannot be added.

For the 1.3.5 and later trials, `render_us` covers LVGL refresh work including task preemption and waits. `passes` counts refreshes, `blit_us` measures the avatar scaling path and `copy_us` covers rotation and staging for the display. From 1.3.6, `reuse_px` counts saved pixels and `reuse_us` measures time in the reuse hooks. Use `--lines 76` for the shipping strip size. Smaller even values down to 16 are volatile profiling overrides that disable reuse. The setting persists until reboot or another override.

The 1.3.3 trial defers the initial Voice Notes storage and codec checks until a settled UI tick. Revisits use the ready state in memory. The journal still inspects flash before acting. It also transposes 2×2 blocks for quarter turns, keeps the fast avatar scaler for clipped rows and syncs at the start of a burst of moving frames. After a gap of 100 ms or more the next full frame synchronises again. The 1.3.4 trial also draws each moving strip as one LVGL tile, shares the tileview's black background and uses a 100–154 ms snap. Normal draw tiling resumes when the gesture ends.

### Results on the same USB-powered round unit

| Firmware | Notes 320 ms | Notes 850 ms | Settings 320 ms | Settings 850 ms | Submission FPS |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1.3.2+ged4a3ad1 | 818 ms | 1,327 ms | 651 ms | 1,192 ms | 13.26 |
| 1.3.3+g44643dd3 | 627 ms | 1,146 ms | 643 ms | 1,146 ms | 16.31 |
| 1.3.4+gb3ff4800 | 583 ms | 1,078 ms | 560 ms | 1,084 ms | 17.61 |
| 1.3.6+gea58a0e1 | 565 ms | 1,106 ms | 595 ms | 1,144 ms | 18.35 |
| 1.3.7+gc9766884 | 581 ms | 1,119 ms | 598 ms | 1,092 ms | 23.77 |

The baseline and first trial use one complete ten-gesture run each. The baseline includes one 401 ms stall towards Voice Notes. A repeat on 1.3.3 gave 16.24 FPS. The 1.3.4 row combines two complete runs (17.55 and 17.67 FPS, 198 intervals in 11.244 seconds of movement). A separate incomplete 1.3.4 run lost one serial status response and is excluded. The first post-boot swipe to Voice Notes in that run settled at 520 ms. The board stayed online. The harness retries status queries only.

The mean time beyond the programmed gesture went from 412 to 243 ms. The initial pause flag appeared at about 168 ms on 1.3.4 versus 143 ms on 1.3.2, within a polling interval of each other. The measurable gain was during motion and settling. Those two 1.3.4 runs averaged 56.8 ms per submitted interval. The sender accounted for 30.4 ms per frame but the UI waited just 0.95 ms per frame in the flush callback. Reaching 30 FPS takes a 33.3 ms interval. The following local trials kept the display clock unchanged.

### Round rendering trials

A strip-height sweep on 1.3.5 used one 850 ms drag per destination per size. The smallest strips incurred extra object traversal and transfer setup. At 16, 32, 48, 60 and 76 lines the combined rates were 8.89, 15.02, 16.44, 17.24 and 17.01 FPS. The 60 and 76 line results were too close to prefer a smaller buffer. In one ten-swipe run on 1.3.6, retaining pixels in a separate buffer reduced avatar scaling to 0.95 ms per refresh. Copying the retained area still occupied 26.94 ms of wall time, including preemption.

1.3.7 lends LVGL a shifted view into each retained strip until the display queues it. New columns are drawn into the space exposed by the shift. Fixed overlays exclude their entire strips. When memory is tight, the view is locked, or the swipe settles, the regular draw path takes over. Recheck the buffer lifecycle when updating LVGL. On Linux with GCC, Python 3 and the firmware's managed components installed, run `python3 tests/check_slide_lvgl.py`. This builds LVGL in a temporary directory and compares 128 full frames against ordinary redraws with two drawing threads, both directions and changing overlays. All 128 matched on LVGL 9.6.0.

Three ten-swipe runs gave 24.56, 22.12 and 24.52 FPS. Combined, 430 intervals in 18.093 seconds averaged 42.1 ms, a 35% increase in submission rate over 1.3.4. Voice Notes averaged 23.68 FPS and Settings 23.85. Mean time beyond the gesture was 264 ms versus 243 ms on 1.3.4. There is no measurable improvement in settling time. Each refresh reused about 141,000 pixels in 0.15 ms. Render time averaged 39.91 ms including 4.69 ms waiting on the display. The sender averaged 29.47 ms including 8.32 ms rotating and copying. Closing the remaining 8.8 ms to 30 FPS needs better overlap or less work per strip. Measure the delay between strips and the first and last strip separately next.

Afterwards, 12 seconds on Home produced 369 edge and 192 avatar updates with no display faults or gaps over 100 ms. On both 1.3.5 and 1.3.7 the motion sensor initially reported inactive after a USB install. A software restart recovered it. On 1.3.7 the sleeping unit then reported the lift interrupt armed with zero fallbacks. Check `>motion` after a USB install until the cause is understood.

After returning Home, a steady 12-second sample recorded 188 distinct avatar frames and 363 edge updates with zero avatar gaps over 100 ms, zero edge faults and lift detection rearmed during sleep. These were offline page gestures with an empty Voice Notes queue. Check for visual tearing and confirm touch response by hand.

## Round page swipes in the local 1.3.2 trial

On the 32 MiB 1.75C, horizontal page drags and their final snap pause the avatar and edge effects. The display sends consecutive full-width strips as a burst, synchronising with the panel scan on the first strip. Each strip uses one write window for its DMA pieces. The driver skips columns hidden behind the bezel with a two-pixel margin and retains the original source stride. At the configured 76-line buffer height this reduces an entire page from 434,312 to 389,688 bytes. The final snap takes 140–220 ms in LVGL before rendering and scheduling overhead. Vertical volume and Settings list gestures keep their existing behaviour.

To compare on USB, leave the round board at 90° on Home with a looping avatar. Send `>press=377,233,79,233,320` and poll `>glass` roughly every 30 ms. Measure from the command to the first `paused=0` following `paused=1`. Wait for Settings, return with `>page=face`, let Home animate for a second and repeat. Try 850 ms as well. On 1.3.1+ga557bce0 the three 320 ms runs settled in 901, 894 and 897 ms. The two 850 ms runs took 1,388 and 1,390 ms. These are approximate USB observations including polling and UI timer delays.

On 1.3.2 divide the increase in `slide_us` by the increase in `slide_intervals` for the mean time in microseconds between full-width top strips queued within a swipe. `slide_max_us` is the largest interval since boot. Holding still mid-gesture can increase the interval. These measure frame submission, not final panel scanout. Check visually for tearing, edge residue, missed taps and interrupted drags, and verify that the glow resumes on return to Home. Run `tests/test_glass.py` for the four turn mappings and the streaming, animation and pause checks.

### USB comparison on the 1.75C

The same board ran both builds at 90° on USB power with lift enabled and Hey Muse off. The three short swipes came first. Each swipe ran from Home to Settings, with a direct return to Home between runs. Times include the simulated gesture and the delay until the firmware reported that effects were no longer paused.

| Gesture | 1.3.1+ga557bce0 (ms) | 1.3.2+ged4a3ad1 (ms) | Mean time saved |
| --- | --- | --- | --- |
| 320 ms | 901, 894, 897 | 643, 650, 610 | 263 ms (29%) |
| 850 ms | 1,388, 1,390 | 1,166, 1,165 | 224 ms (16%) |

Across these five trials, the mean time beyond the programmed swipe fell from 562 to 315 ms (44%). The 47 measured frame intervals on 1.3.2 averaged 72.3 ms with a maximum of 92.8 ms. This is about 14 submitted frames per second during movement. The earlier build lacks those counters, so only settling times can be compared directly. After the test, Home resumed avatar and edge animation, the edge fault counter remained zero and motion wake rearmed. Check for tearing and uneven motion by eye.

## Glass motion in the local 1.3.0 trial

Swipe between Home, Voice Notes, Latest Reply and Settings. The light band
rests and the avatar holds its frame while the page moves, including the
snap after you lift your finger. On Home both resume when the page settles.
A vertical volume drag also pauses the effects while the volume bar updates.
The microphone, voice playback and note recording keep their usual behaviour.

Latest Reply and spoken replies use Montserrat 20. Read replies use the
chosen text size, from Montserrat 14 to 32. Check a long response at Extra
Large on both shapes and confirm the bottom line clears the light band.

Tilt either device on Home. A broad crescent rolls along the perimeter. Look for a warm tip, a cool blue trailing edge and a second reflection that opens and closes as the device moves. The colours from the outfit tint the spill. Setting the device down on battery slows the idle animation after 1.25 seconds. Picking it up or connecting USB restores the faster cadence. The effect stops on sleep.

[Aaron Ng’s ESP32 demo](https://x.com/localghost/status/2137408538947580364) is the visual reference. Compare the moving crescent around 6 seconds, the filled audio ribbon around 10 seconds and the crossing reflections around 20 seconds. Muse keeps the avatar, controls, captions and recording indicator visible. The ribbon sits below the avatar and responds to the existing level readings. The demo’s red rejection and central text transitions belong to a different interface.

### Reproduce the comparison

With GCC, Python 3 and FFmpeg installed, run these from the project root. Omit the output option to time the host code without encoding. Choose a new output filename on each run.

```sh
python3 experiments/glass/preview.py round --output round.mp4
python3 experiments/glass/preview.py rectangle --output rectangle.mp4
python3 -B -m unittest discover -s tests -p test_glass.py
```

The silent preview drives the C renderer at a simulated 30 Hz on a black background with synthetic tilt and voice levels. It cycles through Home, listening, thinking and speaking. It contains no personal artwork or audio. Host timings exclude the actual display, decoding and wireless work.

### Read the device counters

Use the [signed trial build steps](#building-and-checking-the-trial) with version `1.3.0` and the wake-word profile. Leave the gadget on Home for a few seconds so the idle clip is playing. Read `>glass` and `>avatar.motion` twice, at least ten seconds apart, keeping the same power source and screen orientation.

* Use `swipes` and `paused` to check the drag and snap. On an idle Home screen, send `>press=377,233,79,233,950` on the 1.75C or `>press=298,224,62,224,950` on the 1.8. Check that `edge` and `decoded_frames` stop advancing mid-drag. Return with `>page=face` and verify both increase again.
* Divide the increase in `edge` by elapsed seconds to get completed edge transfers per second. The counter advances after the last DMA transfer returns. Divide the increase in `edge_us` by the increase in `edge` to estimate average cost in microseconds. `late` counts long gaps over 50 ms during fast operation. `miss` should reach zero once the clean background is ready and `fault` should stay zero.
* Measure the avatar with the change in `ui_frames`. The avatar has its own cadence. To check for stalls, repeat while lifting the device, switching pages and returning from sleep.
* On the 1.75C, compare `frames` in `>avatar.motion` (decoder publications) with `movie` in `>glass` (distinct motion frames drawn on Home by the end of an LVGL refresh). The last strip can still be on the wire. `gaps100` counts intervals over 100 ms between new drawn poses. `free_kib` is available PSRAM at the instant of the query. Take differences within one uninterrupted view after startup. Changing pose, switching pages and syncing animations can add gaps outside a steady run.
* The LCD task keeps only the regions around the edge. On the 1.75C the 21 px band uses 41,744 pixels in 40 windows, each small enough for one DMA transfer. The first 1.3.0 trial used 56,304 pixels in 30 larger windows for a 28 px band. On the rectangle they cover 47,360 pixels in eight. Each session waits for fresh pixels before replaying any window. The driver reuses the existing two DMA buffers. A clean foreground pixel takes priority over the light.
* The renderer uses 63,136 bytes of PSRAM. The independent panel path uses another 158,452 bytes on the 1.75C and 198,952 bytes on the 1.8. If this allocation fails, or during a Voice Note and its save confirmation, LVGL paints the effect during ordinary display updates. While listening on Home, LVGL draws just the level ribbon and the panel worker animates the perimeter. The mic indicator paints last and takes priority. Use `drawn` and `draw_us` for LVGL updates. The last DMA transfer may still be pending at the end of an LVGL refresh. The classic meter remains available if the renderer allocation fails.

The panel cache stores a colour or an optical coordinate per pixel. Separate bitmaps identify foreground and pixels captured since the last page change. The 1.8 uses 32-row LVGL buffers. The 1.75C uses two 76-row buffers. That costs 52,192 bytes more than the earlier 48-row version and fits a 320 px square in three bands, including even alignment. The source clip cadence and the in-call decode limit stay unchanged. When memory is tight the decoder validates the full pack, retains the selected clip and revalidates on the next change of pose. It keeps the 512 KiB reserve. During a new outfit download the firmware can temporarily pause decoding at the 768 KiB memory guard. It retains the last frame and checks memory again before installing the pack. An optional pose that cannot fit alongside a cached idle animation leaves idle playing. The device can report `partial` and check for missing poses again after 15 minutes. A manual `>avatar.cloud.sync` overrides that preference and can briefly freeze the avatar. The decoder hold is released on success, timeout or cancellation. To check this on hardware, watch for increasing `ui_frames` through several pose changes, then check that `errors` and `fault` have stayed at zero.

### USB measurements on 1.3.0+gd8061ea1

Both gadgets were online on Home, running on USB with a personal idle animation. Each sample lasted 24.26 seconds. Hey Muse was off on the round board and enabled while awake on the rectangle. The earlier 1.2.0 Home effect refreshed roughly six times a second.

| Display | Completed rim updates | Updates/s | Mean panel time per update | Rim gaps over 50 ms | Avatar UI frames/s |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1.75C round | 732 | 30.17 | 16.86 ms | 0 | 8.49 |
| 1.8 rectangular | 785 | 32.36 | 15.99 ms | 0 | 6.06 |

The counters cover completed edge transfers and avatar revisions seen by the UI. They cannot establish how smooth the display looks on camera. In both samples the optional pose check reported partial coverage, the five installed poses remained available and the display and decoder fault counts stayed at zero. Settings and idle Voice Notes had no edge transfers. Returning to Home resumed updates. A forced refresh from Home successfully reinstalled the existing five-pose pack on each board. Both resumed playback and switched between working, making and idle. A manual refresh paused Molly during transfer and the round board recorded a long rim gap outside the measured interval. Live call performance, tearing during movement, visual fit in each orientation and battery use need separate checks.

### Round display refinement on 1.3.0+gd23762dd

The slimmer band keeps the bright outer lip and the tapered colour gradient. The connectivity icons, speaker and battery, key hints, captions and page dots sit farther inside the circle. The avatar keeps its resting height, and the speaker retains its original touch area. Check the two key hints with the buttons at the top, then turn through all four orientations. On each turn, look for a dark gap between the bright part of the band and the controls.

Two 24.26 second samples on each build used the same personal idle clip on the 1.75C, connected to USB, with the display turned one quarter turn and Hey Muse off. Before testing, the current still had no matching animation loaded. The configured sync installed five poses. The decoder supplied about 16 frames/s on both builds.

| Round build | Avatar UI frames/s | Rim updates/s | Mean time per rim update | Rim gaps over 50 ms |
| --- | ---: | ---: | ---: | ---: |
| `d8061ea1` | 8.53, 8.49 | 30.17, 30.17 | 16.84, 16.85 ms | 0 |
| `d23762dd` | 11.75, 11.71 | 30.18, 30.21 | 14.31, 14.32 ms | 0 |

The new build stopped edge transfers on Settings and idle Voice Notes and resumed them on Home. Working, making and idle previews all advanced without decoder or display faults. The decoder still reported some late frames and skipped six frames across the full session, including startup and pose changes. These tests measure display work on USB. Check live voice and battery use separately.

### Near-source-rate Home animation on the round 1.75C

The local `1.3.0+g6de28e67` trial holds one decoded picture for an entire Home redraw. This prevents LVGL's separate strips from picking up different revisions when the decoder advances. The existing 15 ms mode check nudges the UI timer when a new picture is waiting. The 16 FPS clip runs at its original speed. The in-call frame budget, the 1.8 display configuration and the light effect are unchanged.

The round driver sets the CO5300 window once per multi-piece band while the panel effect is active. It sends the pixels with Memory Write and Memory Write Continue, using the same commands as the existing video path. A failed transfer aborts the window and requests a redraw. When a queued band arrives, the driver checks whether the rim is due before waiting for the panel scan. Rotation tests check each destination pixel with both four-row and eight-row DMA buffers. The [refresh test](../tests/glass_movie.c) covers frame ownership and the [window test](../tests/glass_stream.c) checks coordinates, command sequence and errors.

All samples below used the same idle clip on Home over USB, turned one quarter turn with Hey Muse off. The first row counts revisions seen by the old UI tick. The other rows count distinct revisions drawn by LVGL. Each row is a separate interval after warm-up.

| Round build | Seconds | Avatar frames/s | Rim updates/s | Mean rim time | Rim gaps over 50 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| `d23762dd` five bands | 46.12 | 11.88 | 30.16 | 14.25 ms | 0 |
| `a39f3534` three bands | 55.19 | 13.46 | 29.95 | 14.25 ms | 4 |
| `6de28e67` streamed bands | 24.28 | 15.94 | 30.27 | 13.55 ms | 0 |
| `6de28e67` after pose changes | 79.08 | 15.96 | 30.34 | 13.53 ms | 0 |

The short interval counted 387 redraws and 388 source publications. The longer run drew 1,262 distinct frames for 1,265 decoder publications, with 2,399 rim updates. The decoder finished 185 frames late but skipped none during the sample. Neither interval recorded a gap over 100 ms between avatar redraws, a display fault or a decoder error. Pose changes and startup did cause longer gaps outside the samples. The panel timing model flagged potential scan overlaps on 46 of 3,000 UI bands between log samples, compared with 14 of 2,000 on the previous five-band build. This estimates possible tearing in UI transfers from timing, independently of the rim counters. Counter reads are sequential, so a single frame can fall on either side of the measurement boundary. Verify the actual image on the display, especially hands and seams during movement. These measurements do not cover live calls, background downloads or battery life.

### Round avatar fit and call indicator on 1.3.0+g111154af

On the 1.75C, the resting personal avatar fits a 304 px square centred in the original 320 px canvas. This adds 8 px of clearance on each side without moving the controls or changing touch targets. Animated frames fade out over the last five source rows near each hand. The fade blends into the existing twelve-row fade under the torso. The gadget cannot recover details outside the original video.

The [renderer test](../sdk/esp32/tests/avatar_render_harness.c) compares the fast 192 to 304 px scale with the general path and checks partial redraws. The [microphone test](../tests/glass_call.c) checks the indicator across page changes even when the microphone stays open.

On the glowing call screen, look for a small red microphone above the avatar while the mic is open. It should disappear when capture stops. The glow and voice ribbon show call activity. Leave the call and check that a Voice Note still shows the full red outline while recording. Other screens and the 1.8 retain their usual microphone indicator.

The 1.75C passed USB readback, rebooted and reconnected to Muse. Settings and idle Voice Notes stopped the edge transfers, which resumed on Home. Three sampled idle frames from the earlier build each had 8–14 bright source pixels in the lower corners projecting into the light. In three fresh samples the furthest bright pixels projected to radii of 202.2–203.4 px inside the 207 px boundary. These are estimates from decoded pixel centres on Home. Movement and outfit changes can affect the clearance.

In 24.28 seconds Home drew 386 distinct frames (15.90 FPS) with 735 rim updates (30.27/s). After working, making and idle previews, a 78.29 second run drew 1,247 frames (15.93 FPS) from 1,253 publications with 2,376 rim updates (30.35/s, 13.43 ms each). The decoder finished 276 frames late and skipped none in that run. Neither steady interval logged a 100 ms avatar gap, a 50 ms rim gap, a decoder error or a display fault. Longer avatar gaps occurred outside those intervals during testing. The timing model flagged 50 possible scan overlaps in 3,000 UI bands between samples. Live calls and a visual check of the new mic icon remain to be tested.

## Glass effects in the local 1.2.0 trial

On the 1.8 and 1.75C, tilt the awake gadget on Home and look for highlights moving along the edge of the glass. In **Settings → Appearance → Theme**, choose **Outfit** for colours from the current avatar. The rim uses a blue and warm fallback when outfit matching is off or no colours are available. Tilt uses the motion samples already available to the display. With the sensor inactive the highlights still drift.

| What you do | What to look for |
| --- | --- |
| Speak during a turn | A ribbon below the avatar responds to mic level. The separate red recording indicator remains visible. |
| Wait for a reply | A highlight moves around the perimeter while Muse thinks. |
| Listen to Muse | The light responds to speech level. |
| Record a Voice Note | A ribbon sits under the progress bar. A short green glow confirms the recording was saved locally. Sending still requires confirmation. |

The ribbon displays a level, not a waveform of the recorded samples. The effect reads the existing level measurements and stores no audio. With a 40 ms UI tick, idle reflections update at most once every 160 ms on USB and 480 ms on battery. They stop when the screen sleeps. If the 27,328-byte external RAM allocation fails, the original ring and meter remain available.

Build and sign using the [wake-word profile](#building-and-checking-the-trial) with version `1.2.0`. The USB command `>glass` reports the current mode (0 off, 1 Home, 2 listening, 3 thinking, 4 speaking, 5 recording a note, 6 saved), cumulative effect updates and cumulative microseconds spent painting during display flushes. Divide the change in `paint_us` by the change in `frames` over an interval for average painting cost per effect update. This excludes LVGL layout, rendering of other widgets and panel transfers.

Run `python3 -m unittest discover -s tests -p test_glass.py` with GCC available. The tests exercise the firmware renderer with both panel geometries, clipped rectangles and reversed pixel byte order. They also check the UI timing, capture indicator order and redraw coverage with simulated inputs.

## Wake to call in the local 1.2.1 trial

This adapts [upstream #933](https://github.com/meta/muse-gadget-sdk/pull/933) for both Wi-Fi AMOLED builds. It keeps the existing [Hey Muse listening choices](#hey-muse-in-the-local-118-trial) and adds a separate action in **Settings → Sound**.

1. Set **Hey Muse** to **Screen on** or **Screen or USB**. **Off** prevents both actions.
2. Leave **Wake to call** off for a short message, or enable it for a hands-free conversation. The switch starts off, including when upgrading an existing Hey Muse installation.
3. Return to Home and say **Hey Muse**. For a call, wait for the connection before asking your question. Press the physical Talk key to hang up.

**Privacy warning** — A live call can send mic audio as soon as it connects, even if the detection was accidental. The current builds use a 45-second idle timeout and a 15-minute call limit. For privacy, turn **Hey Muse** off. With **Screen or USB**, the dark screen alone does not stop listening while plugged in.

Changing the action or disabling listening invalidates a pending wake request and ends a call started by that wake. Manual calls are independent. If the call cannot start, the gadget drops the request without sending a note or retrying later. The separate long Voice Notes recorder still requires a manual start and explicit send.

Use the [signed trial build steps](#building-and-checking-the-trial) with version `1.2.1` and the same `-WakeWord` flag. The builds require both `CONFIG_MUSE_WAKEWORD_STARTS_CALL=y` and `CONFIG_MUSE_LONG_NOTES=y` for the switch.

## Hey Muse in the local 1.1.8 trial

On either Wi-Fi board, open **Settings → Sound**, scroll down and tap **Hey Muse** to cycle through three saved choices. Return to **Home** to use it. Try one gadget at a time so both do not send the same question.

| Setting | Screen awake | Screen asleep on USB | Screen asleep on battery |
| --- | --- | --- | --- |
| Off (default) | No | No | No |
| Screen on | Yes | No | No |
| Screen or USB | Yes | Yes | No |

The small microphone in the status line lights when listening and dims when paused. Detection pauses away from Home, while locked, during quiet hours, when face-down quiet is active, and when the speaker is muted or its volume is zero. It also pauses during calls, recorded message playback and use of Voice Notes. A plugged-in gadget can wake its display on detection in **Screen or USB** mode. Battery operation stops screen-off detection once the power monitor reports disconnection.

Say **Hey Muse**, wait for the prompt, then start speaking within 2.5 seconds. A pause of about 0.7 seconds or the 15-second limit ends the short message. The model runs locally. A detection alone times out without a message if no speech follows. Once speech starts the gadget can stream audio to Muse, including up to a second of pre-roll. False detections can send unintended speech. Use **Off** where privacy matters.

The physical call button still starts a call. Swipe right for [long Voice Notes](voice-notes.md) with local recording, playback and explicit send confirmation. The wake phrase does not open that recorder.

### Building and checking the trial

Add `-WakeWord` to the signed build command, for example `pwsh -NoProfile -File ./Build-Muse.ps1 -Board s3-18 -Experimental -PublicPreview -ReleaseVersion 1.1.8 -WakeWord`. Use `s3-175c` for the round board. This prepares a local build. Sign with the explicit profile flag, for example `.\.venv\Scripts\python.exe -B flasher/release.py s3-18 1.1.8 --wake-word`. The standard installer packaging step still expects the regular voice profile. Before any public deployment review the [model attribution](../sdk/esp32/components/muse_wakeword/models/ATTRIBUTION.md) and include the additional runtime and model notices.

With this feature compiled in, the USB command `>wake` reports runner readiness, selected mode (0, 1 or 2 in table order), current listening state and counters. `>screen.wake` wakes just the display. `>wake.off` clears the opt-in. Check each setting, unplug while asleep, reattach power, and verify the choice after restart. Test that a phrase during Voice Notes playback does not trigger a second message.

## Local 1.1.7 trial

The round Wi-Fi avatar moves down 16 pixels at idle. On a 466 px screen its 320 px frame is centred at y=224, nine pixels above the ring centre. The rendered artwork has some space above the head. Keeping a small offset leaves the bottom clear of the page dots. The meter, calls, captions and reply layouts retain their earlier positions. Check a transition from idle into listening and back, a temporary status caption and the return from a long reply. The rectangular layout is unchanged.

## Local 1.1.6 trial

Both enhanced Wi-Fi builds have four pages. From left to right they are **Latest Reply**, **Voice Notes**, **Home** and **Settings**. From Home, swipe right twice for Latest Reply. Scroll vertically to read a long answer. The page holds the latest text reply in memory and starts empty after a restart. Voice calls may have no text reply.

On the 1.75C, check the icons against the physical keys. With the keys across the top and the text upright, the microphone should be on the left and power on the right. Turn the device through each orientation and check that the icons follow the keys. This change leaves touch calibration and key functions alone.

## Rotation and lift to wake

On the 32 MiB 1.75C the default panel correction since 1.1.2 is 90°, including when the board boots flat. Existing saved calibration takes precedence. If text is already upright, leave the calibration alone.

During calibration the test board reported edge 2 and needed a 90° panel turn. Auto uses the stored reference of 1. Fixed orientation and the button icons use the enclosure as their reference. The USB console reports the absolute panel turn, so an upright 1.75C reads 90°. The 16 MiB round board retains its original defaults.

Open **Settings → Display**. On the Wi-Fi conversation build, **Orientation** starts at **Auto** and **Lift to wake** starts on. Tap the orientation row to cycle through the fixed choices and back to Auto. Upright and 180° work on the 1.8. The round profiles also offer 90° and 270°. The physical talk and power keys keep their functions. Their icons follow the keys while taps and swipes follow the picture.

Auto waits for half a second of steady tilt. Laying the gadget flat or holding it diagonally keeps the previous angle. The screen holds its angle during calls, replies, touches, confirmation cards, passcode entry and phone Wi-Fi setup. Once the screen is free, the current tilt or fixed setting applies. The speaker and battery stay opposite each other and clear of the button hints. Captions and reply pages adjust to the remaining space.

If the axes differ on a particular PCB, choose Auto, hold the gadget vertically in the desired upright position for a second, then tap **Set upright**. The orientation choice and calibration survive a restart. After a sensor fault, switch from Auto to a fixed angle and back to retry. You can also switch off both gestures and re-enable one.

To check lift, let the screen sleep face up, then pick the gadget up and tilt it towards you. It cannot wake after power-off. Lift uses the low-power accelerometer with the gyroscope off. It polls during sleep, so compare overnight battery use with lift on and off. With lift and face-down quiet disabled, Auto uses the accelerometer only while awake.

Over USB, the existing `>motion` command reports acceleration in milli-g, the stable upper edge, current angle, wake count, sleep status and preferences. Edge -1 means the direction is unsettled or too flat. `>motion.upright` calibrates the current stable edge against the panel mounting angle. The display uses the existing DMA buffers for rotation and retains the direct copy path at panel turn zero.

## Regression record

The signed local `1.2.1+gb9af8bf0` images passed signature verification on the build PC. The round image is 3,018,752 bytes and the 1.8 image is 2,953,216 bytes. Both contain the Wake to call control and retain long notes. Host tests covered opt-in, stale wake requests, cancellation during a live call and continued manual calls. Hardware testing is pending.

For the signed local `1.2.0+gb20d92a6` build, both gadgets booted from the first application slot with 1.1.8 preserved in the other. Both returned online with motion active, their avatar animations running and Hey Muse still off. Over six seconds on USB at Home, the 1.8 logged 36 overlay updates and 62 avatar frames. The 1.75C logged 37 and 60 respectively. Average overlay painting time per update was 6.47 ms on the 1.8 and 6.65 ms on the round panel. Both stopped overlay painting in Settings, on the idle Voice Notes page and after the screen timeout. The rim resumed on Home after waking. These are idle measurements. Calls, recording and visual inspection still need a hands-on check.

The [rotation backport](https://github.com/meta/muse-gadget-sdk/pull/910) at `a2bd63f9` adapts the upstream layout to the mirrored battery badge. The [host layout test](../tests/turned_face.c) exercises the firmware with simulated LVGL objects, including a face scrolled off screen in Settings, both round button arrangements and the rectangular display. It checks control clearance, caption width, reply visibility and rotation holds. The [AMOLED outline test](../tests/test_amoled.py) checks each pixel of the red band against the intended inset and curvature, then checks that partial redraws match a full frame. The SDK motion tests exercise recovery after a sensor fault. The 1.1.4 USB tests exercised both devices through simulated swipes, including re-entry from Latest Reply on the 1.75C. Both redrew Home, Settings, Display and About. These checks leave the fit against the actual glass and finger placement for visual and hands-on testing.

Run the UI regressions from the repository root on a Linux host with Python, a C compiler and the SDK submodule checked out.

```sh
cd tests
python3 -m unittest test_outfit test_amoled test_rotation test_journal.Journal.test_swipe_page_controls test_muse_mic_ring
```

The 1.8 V2 logged a lift wake after 51 ms and then rotated from 0° to 180° in the physical test. It retained 180° when laid flat and returned to sleep after 60 seconds. The first pickup after the axis correction did not register a lift, so sensitivity still needs testing. See the separate [Voice Notes test record](voice-notes.md#verification) for the later 1.8 build.

After the 1.75C trial restart, the owner confirmed pickup worked. With both devices reconnected, the 1.75C on 1.1.6 reported three lift wakes and the 1.8 on 1.1.5 reported two. The latest motion detections took 51 ms and 53 ms respectively. These counters measure motion detection while asleep, not time until the display lights up. Both sensors stayed active while the displays were asleep.

The rotation builds passed the package, board and partition checks on 19 December 2026. Both round builds used `f560d4b0` and were untested on hardware at that point. The 1.8 uses `bf7b84b4`, which adds only the 1.8 sensor correction to that revision. Both USB installs on the 1.8 had a matching full encrypted backup and all four flash regions verified. The final build retained pairing, reached Muse Online, reported 16,139 Hz capture and 16,159 Hz playback, and identified face-up while awake and asleep.

The 1.8 V2 reported about −1,060 mg on sensor Z when lying screen-up and +980 mg on X when held with the buttons on the right. The [1.8 axis mapping](../sdk/esp32/components/muse/boards/s3_18_motion.h) converts these to positive display Z and Y respectively. The [host test](../tests/rotation.c) repeats the two measured poses and simulates an inverted pose. For each new PCB, check that screen-up gives positive Z and that inversion moves the stable edge by two quarter turns. A different Z sign needs a driver change. Set upright only corrects rotation in the plane of the display.

On 19 December 2026 the 1.8 V2 reported firmware `1.0.0+g5a085e0d` after a verified four-region USB install. A full, protected pre-install backup matched the device and the prior working app. The device detected the 368 × 448 panel and V2 touch controller, retained pairing, connected to Wi-Fi and reached Muse Online. The codec self-test reported 16,139 Hz capture and 16,164 Hz playback against the nominal 16 kHz rate. The local voice metrics command responded.

The personal avatar loaded from cache. The local preview test requested all six poses and returned to idle with 160 additional decoded frames, 112 UI frames and zero decoder errors. The boot log included a duplicate GPIO interrupt-service registration message. The [board helper](../sdk/esp32/components/muse/muse_board.c) accepts an already installed service. No panic or reboot loop was observed. These checks do not exercise a real call, manual touch input, first pairing, provisioning on a new network or overnight battery use.

## Before powering a new target with this firmware

1. Verify model, revision, chip and flash size. Read the whole factory flash twice, compare hashes and store a protected copy privately. Do this independently for every unit.
2. Review the bootloader and partition map before the first USB install. The test bundle resets OTA selection. Installing over a factory demo can overwrite its storage. The existing `flash_muse.py` is restricted to the known 1.8. Never substitute a new serial number to force it to handle a round target.
3. Confirm display orientation, the visible pairing suffix and button hints. Pair with a locally entered SDK token. Test touch, volume, QR setup, wake, charging and both buttons.
4. Run the [conversation checks](wifi-conversation.md) using the talk button in the table. Test a still, idle and other poses, a call, reconnect and a cold boot. Check battery operation separately. Record outcomes in the [backlog](../BACKLOG.md).
