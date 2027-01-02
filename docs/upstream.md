# Candidates for the Muse Gadget SDK

Compared against [SDK 8b63a27d](https://github.com/meta/muse-gadget-sdk/tree/8b63a27d1fde7e272b6b047c7ad4b6eb77ac4991). Recheck the open queue and the current board drivers before submission. Each change below can stand alone without the community installer, animation gateway or theme.

## Submitted changes

Each branch starts from [SDK e937f7a1](https://github.com/meta/muse-gadget-sdk/tree/e937f7a1e5d025dd1ae85926de707501215a13fb). All three passed the full 371-module SDK suite locally with no skips. Each built for the default C5 and the relevant Waveshare target. Hardware checks on the upstream builds remain open.

1. [#1067](https://github.com/meta/muse-gadget-sdk/pull/1067) **Keep white-background removal working under memory pressure.** With the SDK's optional white matte enabled, a 466 by 466 image needs an 868,624-byte flood-fill queue. If that allocation fails, store parent directions in the one-byte-per-pixel alpha mask while walking the background. Keep the normal edge softening and colour correction. Keep the usual retry when the mask or final display copy cannot fit. This covers one cause of a white background on wake. A device trace would be needed to attribute a particular flash to it.

   A local prototype against the pinned SDK passed the seven matte and conformance tests. In 10,104 synthetic cases the queue and in-place paths agreed on every mask byte, removed and softened pixel counts, and whether the matte applied. The RGB source stayed unchanged. A 466 by 466 synthetic example took about 1.4 ms per mask in place versus 0.9 ms with the queue on the host. Keep the faster path when possible. Measure on the ESP32 before proposing a change to defaults.

2. [#1065](https://github.com/meta/muse-gadget-sdk/pull/1065) **Reduce first-touch latency on the square 1.8 V2.** [#1029](https://github.com/meta/muse-gadget-sdk/pull/1029) handles touch while drawing. The controller itself can still be asleep at first contact. The [V2 driver](../sdk/esp32/components/muse/boards/board_waveshare_s3_18.c) disables CST820 auto-sleep while the display is awake, reads the setting back and restores it for standby. Preserve an existing setting and retry a failed first read on a valid touch report. Limit this to the CST820. Check fast swipes after idle, failed reads, sleep current and wake by touch. Leave V1 and round boards alone.

3. [#1066](https://github.com/meta/muse-gadget-sdk/pull/1066) **Fold a question without answering.** A right swipe on the options panel or a choice folds it on release. Options reopens the question. LVGL tests cover dragging over an answer, vertical scrolling and reopening. Pairing and confirmation screens keep their existing controls.

## Smaller follow-ups and design questions

- Consider a physical Back action for the options panel on boards with a suitable key.
- **Offer a Wi-Fi-first voice policy.** Discuss with maintainers before changing routing. Keep existing policies available. Pin each press to one transport, including release, so a phone cannot start a second call while the direct session connects. Exercise a locked phone, Wi-Fi loss and reconnection.
- **Treat motion wake as two board contributions.** The 32 MiB round board uses the sensor interrupt on GPIO21. The square V2 batches readings in its FIFO. Verify routing, standby current, spurious wakes and missed lifts on each revision before making a power claim.

## Bluetooth playback experiment

[The host probe](../tests/upstream_repay.c) compares upstream's live catch-up behaviour with a 70 ms reserve while the player owes at most 640 samples (40 ms). Each run feeds the same schedule to both players. It sends 220 ordered 40 ms packets of synthetic 16 kHz mono PCM. All packets must drain without dropped writes. This measures the player's counters. It does not measure Bluetooth radio performance or audible silence.

| Packet delays | Runs | Total gap time in ms, current to candidate | Underruns, current to candidate | Largest extra finish time |
| --- | ---: | ---: | ---: | ---: |
| None | 1 | 0 to 0 | 0 to 0 | 0 ms |
| Two early delays, two later delays up to 80 ms | 279 | 19,760 to 15,810 | 776 to 713 | 20 ms |
| About 5% delayed by 10 to 80 ms | 1,000 | 102,220 to 99,200 | 3,519 to 3,503 | 20 ms |
| About 10% delayed by 10 to 160 ms | 1,000 | 183,480 to 183,060 | 4,115 to 4,122 | 10 ms |

Defer the playback rule. The burst schedule benefits most. Severe jitter adds seven underruns across 1,000 runs despite a small drop in total gap time. Replay real packet timings and check speech latency before suggesting a shared default.

To reproduce on Linux, start in this repository and set `upstream` to a separate SDK checkout at the revision above. Assertions must be enabled. The probe links the SDK's SBC library even though it uses PCM.

```sh
probe="$PWD/tests/upstream_repay.c"
upstream=/path/to/muse-gadget-sdk
cd "$upstream" || exit 1
src=esp32/components/muse_gadget_ble
out=$(mktemp -d) || exit 1
gcc -std=gnu11 -O2 -Wall -Wextra -ffunction-sections -fdata-sections -Wl,--gc-sections \
  -I"$src" -I"$src/include" -Iprotocols -Ixplat/libsbc/include -Ixplat/include \
  "$probe" "$src/mg_play.c" "$src/mg_resample.c" xplat/libsbc/src/*.c -lm -o "$out/probe" &&
  "$out/probe"
```
