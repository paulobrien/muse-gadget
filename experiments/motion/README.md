# Lift to wake in standby

The 32 MiB 1.75C trial uses GPIO21 for wake on motion. The rectangular board needs a different approach. The original replay used SDK revision `9a47fb3d`. Battery savings still need an unplugged comparison.

## Wiring

| Board | Published route | First test |
| --- | --- | --- |
| [1.75C schematic, sheet 1](https://github.com/waveshareteam/ESP32-S3-Touch-AMOLED-1.75C/blob/c2f5ee1/hardware/schematic/ESP32-S3-Touch-AMOLED-1.75C-schematic.pdf) | U3 pin 4, QMI_INT1, connects to GPIO21 in the sensor block. The pin table appears to place it on the GPIO38 row. The BSP and vendor pin file use GPIO38 for the display clock. | Observe GPIO21 as an input only. Leave GPIO38 alone. Check that motion status and GPIO transitions agree. This finding applies to the 32 MiB C variant. |
| [1.8 schematic](https://files.waveshare.com/wiki/ESP32-S3-Touch-AMOLED-1.8/ESP32-S3-Touch-AMOLED-1.8.pdf) | U5 pin 4 goes to EXIO6, P6 of TCA9554 U7. U7 pin 13 ends at the R24 pull-up. No ESP32 connection or alternate QMI_INT2 destination is shown. GPIO21 is touch. | Assume no direct motion wake on the stock board. Check the actual V2 revision before concluding that a wiring modification is required. |

## Polling baseline

[The input task](../../sdk/esp32/components/muse/muse_input.c) replaces the 1 s rest or 10 s Wi-Fi nap timeout with the motion poll interval. With lift enabled, normal standby checks every 50 ms. [The driver](../../sdk/esp32/components/muse/boards/qmi8658_motion.c) reads status and then six bytes for each fresh acceleration sample. The round overnight run showed 39.9 I²C1 lock acquisitions per second, 24.5 light-sleep cycles per second and 87% in light sleep. These are whole-system counters. A lock acquisition is not a transaction count or a measurement of energy.

## 1.8 local 1.3.18 trial

On 31 December 2026 the 1.8 V2 timed out twice during the first FIFO
reset on 1.3.17. The driver reported `fifo_error=1` and resumed 50 ms
polling. The signed local build `1.3.18+gaac676bc` allows up to 36 status
checks instead of six, returning on acknowledgement. Its SHA-256 is
`0a1295616151bb48cc1cd1079fae80fe3fa8de7a459ab6db1138943e7f52b5d9`.

With the board face up on USB, two sleep cycles collected 505 samples
in 152 batches. Waking the screen by USB stopped batching. Putting the
screen back to sleep restarted it with no reported errors. These checks
establish that the sensor returns data. Compare energy use on battery
against the [1.3.15 baseline](../../docs/battery.md#31-december-2026-baseline).

### Earlier 1.3.17 trial

The signed local build is `1.3.17+g06b2c4b5`. Its app is 3,084,288 bytes
and its SHA-256 is `0b3f78e4648c19b7298fc06fcd391329e2c57774d6fed8b890c19f6a4521a5b0`.
Use 1.3.18 for the unplugged trial.
Export both [battery histories](../../docs/battery.md#run-an-overnight-comparison)
before restarting either board.

This trial applies to the 1.8 Wi-Fi conversation profile with rotation and long
notes. It keeps the 20 ms awake path and the 50 ms fallback. Once asleep with
lift enabled and a resting reference, the input task starts the accelerometer's
16-sample FIFO. It wakes for a batch every 150 ms, within the existing 200 ms
power-button wait. The firmware follows sections 5.10 and 8 of the
[QMI8658A datasheet](https://files.waveshare.com/wiki/common/QMI8658A_Datasheet_Rev_A.pdf).
It replays XYZ samples in order through the existing axis conversion and lift
classifier, estimating their times at 21 Hz and ending at the poll time. The
IMU supplies sample order. The individual timestamps are estimates.

In the first simulation, dividing a 150 ms window by four samples could
put two readings only 37 ms apart, below the 40 ms lift threshold. Four
samples span three intervals. Preserving that spacing reduced the maximum
added detection delay from 252 to 149 ms across 150 simulated poll phases.
The five captures and two synthetic cases produced no missed or extra
wakes. These are replay results before hardware testing.

Run `>motion` while resting and after a lift. `fifo` reports current use,
`batches` and `samples` are cumulative successful reads since boot.
Expect roughly three samples per batch. A lift, button wake or quiet schedule
ends batching. A fault resets the sensor and disables batching for the rest
of that boot. If the reset itself fails, the existing motion fault handling
applies. `fifo_error` reports the reason.

| Value | Meaning |
| --- | --- |
| 0 | No fallback recorded |
| 1 | Sensor configuration or FIFO reset failed |
| 2 | No samples after 300 ms |
| 3 | Invalid length, overflow, read or handshake error, or timing discontinuity |
| 4 | Observed rate outside 16–26 samples per second over at least two seconds |

Run `python -m unittest discover -s tests -p test_round_standby.py` with a
host C compiler. The simulated buses exercise both drivers, including malformed
batches, timer wrap, controller timeouts and fault recovery. Confirm the
physical chip's command acknowledgements, data rate and orientation on USB
before an unplugged run. Check slow and quick lifts, set-downs, quiet hours,
button wake and repeat sleep. Keep the same timeout, gesture and wake word
settings as the baseline. Compare sleep time, I²C activity and voltage loss
per hour on this board. Fewer polls alone cannot establish a battery saving.

## Replay

Run `python3 experiments/motion/replay.py` with a host C compiler and the SDK checked out. The script builds [the production classifier](../../sdk/esp32/components/muse/muse_motion_core.c) in a temporary directory. It uses the five SDK captures and two synthetic cases. The synthetic cases use two 50 ms samples at 1.2 g, with or without a preceding 0.85 g lowering sample. Each policy is tested at every integer millisecond phase of a 100, 150 or 200 ms schedule. Phases reuse the same movements. They are not independent user trials.

| 200 ms policy | Pickup misses | Repickup misses | Short lift misses | False braking wakes |
| --- | ---: | ---: | ---: | ---: |
| Latest sample only | 100/200 | 119/200 | 200/200 | 0/200 |
| Burst at 50 ms for 1 s after a 50 mg change | 0/200 | 0/200 | 150/200 | 50/200 |
| Batch with one timestamp | 53/200 | 0/200 | 150/200 | 0/200 |
| Batch with original sample times | 0/200 | 0/200 | 0/200 | 0/200 |
| Batch with 21 Hz spacing estimated backwards from read time | 0/200 | 0/200 | 0/200 | 0/200 |

Both ordered batch policies preserved the five capture outcomes and two synthetic outcomes at all tested phases. Maximum additional detection delay on the captures was 99, 149 and 199 ms respectively. Original sample times are an ideal reference. The estimated clock assumes no FIFO loss or command delay. Hardware will add I²C, scheduling and display latency.

The second experiment removes samples from 12 s into the cycle capture until a simulated interrupt. At 16,546 ms the stock classifier lost its reference after a gap longer than 500 ms and missed the pickup. Preserving the settled state for this known rest interval recovered the wake at 16,604 ms. Resuming at 16,770 ms missed it even with the reference. This isolates classifier behaviour. The experiment does not predict when the real sensor will interrupt.

## Local 1.3.1 round trial

The enhanced 32 MiB 1.75C build uses the existing Lift to wake preference. Allow at least five seconds after the display goes dark with the gadget resting face up. Lift it without pressing either button or touching the screen. Try a quick vertical lift, a slower tilt towards you and a set-down. Check a manual button wake separately. Keep the 1.8 on its current firmware.

Read `>motion` over USB before and after. Counters start again on reboot.

| Field | Meaning |
| --- | --- |
| `armed`, `arms` | Whether the sensor currently watches for movement, and the number of times it has armed. |
| `irqs` | Input task saw a hardware interrupt. A bump may increase this without waking the display. |
| `wakes` | Classifier confirmed a pickup while asleep. |
| `checks`, `drift` | Timed health checks and returns to tracking after slow movement. |
| `fallback` | Zero is normal. Nonzero uses ordinary polling for this boot if the IMU is available. 1 indicates arming or pin verification failed, 2 a failed health read, 3 a discrepancy between the line and the sensor, 4 a failed shutdown command requiring a sensor reset. |

The sensor can suppress fresh accelerometer samples in wake-on-motion mode. Health checks verify wake status and the accelerometer enable bit. Drift is checked only when data is available. A wake flag makes the driver resume normal sampling even if there was no fresh sample in standby.

The sensor is eligible after 1.5 seconds of stable readings with a resting reference. When armed, the input task waits for interrupts alongside button input and checks the sensor once per second. The 45 mg threshold and three-sample blanking interval are trial values. With the display on, rotation uses the usual fast path. To exercise the host fakes run `python3 -m unittest discover -s tests -p test_round_standby.py` with a C compiler.

## Hardware checks

The round 1.3.1 trial at SDK revision `a557bce0` passed the GPIO21 polarity check on USB power. It stayed armed for 21 timed checks, disarmed on a console wake, then rearmed and reached 30 cumulative checks without a fallback. The first trials exposed two behaviours absent from the original host fakes. The command did not complete within the original 8 ms wait, and the first timed check could see no fresh sample. The tests cover both cases.

1. **Round board.** Check real events from [the QMI8658C, section 9](https://files.waveshare.com/wiki/common/QMI8658C.pdf) with slow and quick lifts. Verify interrupt delivery on battery with [ESP-IDF light sleep](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/system/sleep_modes.html#gpio-wakeup-from-light-sleep). The line can toggle repeatedly. Reading STATUS1 clears the wake flag.
2. Compare interrupt and wake counts before and after a pickup. A rise in `irqs` confirms the input task received a GPIO interrupt. A rise in `wakes` means the classifier accepted the motion. A fallback with code 3 suggests that the pin and the sensor flag disagreed.
3. **1.8 V2.** Try a 150 ms timed FIFO read, keeping the board's 200 ms maximum wait for the PMU button. Section 8 of the sensor datasheet describes the FIFO. Verify its operation at the actual accelerometer rate first. Do not mix ordinary output register reads with FIFO reads. Check command completion time, overflow and partial reads. Reconstruct monotonic sample times across batches and reset on lost history. Revert to ordinary reads for faults and while awake. Compare total bus and CPU cost because the FIFO command sequence adds work per batch.
4. Test manual sleep, false wakes on set-down, desk vibration, slow and quick lifts, quiet hours, face-down quiet, touch, buttons, rotation and USB reconnect. Compare with lift off and with the original detector on the same device and firmware settings. Record missed lifts, false wakes, pickup-to-display latency, bus locks, sleep residency and measured current when available. Keep the ordinary detector as a fallback until this is demonstrated on each board.
