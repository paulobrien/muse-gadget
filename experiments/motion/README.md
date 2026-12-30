# Lift to wake in standby

The round 32 MiB board has a candidate interrupt pin. The rectangular board needs a different approach. These are findings from the published circuits and host replay against SDK revision `9a47fb3d`. The physical interrupt paths and energy savings still need bench tests.

## Wiring

| Board | Published route | First test |
| --- | --- | --- |
| [1.75C schematic, sheet 1](https://github.com/waveshareteam/ESP32-S3-Touch-AMOLED-1.75C/blob/c2f5ee1/hardware/schematic/ESP32-S3-Touch-AMOLED-1.75C-schematic.pdf) | U3 pin 4, QMI_INT1, connects to GPIO21 in the sensor block. The pin table appears to place it on the GPIO38 row. The BSP and vendor pin file use GPIO38 for the display clock. | Observe GPIO21 as an input only. Leave GPIO38 alone. Check that motion status and GPIO transitions agree. This finding applies to the 32 MiB C variant. |
| [1.8 schematic](https://files.waveshare.com/wiki/ESP32-S3-Touch-AMOLED-1.8/ESP32-S3-Touch-AMOLED-1.8.pdf) | U5 pin 4 goes to EXIO6, P6 of TCA9554 U7. U7 pin 13 ends at the R24 pull-up. No ESP32 connection or alternate QMI_INT2 destination is shown. GPIO21 is touch. | Assume no direct motion wake on the stock board. Check the actual V2 revision before concluding that a wiring modification is required. |

## Current cost

[The input task](../../sdk/esp32/components/muse/muse_input.c) replaces the 1 s rest or 10 s Wi-Fi nap timeout with the motion poll interval. With lift enabled, normal standby checks every 50 ms. [The driver](../../sdk/esp32/components/muse/boards/qmi8658_motion.c) reads status and then six bytes for each fresh acceleration sample. The round overnight run showed 39.9 I²C1 lock acquisitions per second, 24.5 light-sleep cycles per second and 87% in light sleep. These are whole-system counters. A lock acquisition is not a transaction count or a measurement of energy.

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

## Hardware trials

1. **Round board.** Use the [QMI8658C wake-on-motion function, section 9](https://files.waveshare.com/wiki/common/QMI8658C.pdf) with the gyro off. Arm only after a stable pose. First count edges with the CPU awake and check status, polarity, clearing and rearming. Exercise slow tilts as well as short lifts. The output can toggle repeatedly. Confirm an event before sleeping again, including a transition while arming. Reading STATUS1 clears the wake flag.
2. Integrate a separate motion notification alongside [the button wait](../../sdk/esp32/components/muse/muse_board.c) using [ESP-IDF light-sleep GPIO wake](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/system/sleep_modes.html#gpio-wakeup-from-light-sleep). The interrupt handler should only mask and notify. Resume normal sampling in the input task and let the classifier decide whether to light the screen. Preserve a confirmed resting reference only across deliberate sleep. Clear pending impulses and keep the current reset on true data gaps. Suspend the one-second no-data watchdog only while intentionally armed. Use timed health checks and revert to polling on stuck lines, missed motion or sensor errors.
3. **1.8 V2.** Try a 150 ms timed FIFO read, keeping the board's 200 ms maximum wait for the PMU button. Section 8 of the sensor datasheet describes the FIFO. Verify its operation at the actual accelerometer rate first. Do not mix ordinary output register reads with FIFO reads. Check command completion time, overflow and partial reads. Reconstruct monotonic sample times across batches and reset on lost history. Revert to ordinary reads for faults and while awake. Compare total bus and CPU cost because the FIFO command sequence adds work per batch.
4. Test manual sleep, false wakes on set-down, desk vibration, slow and quick lifts, quiet hours, face-down quiet, touch, buttons, rotation and USB reconnect. Compare with lift off and with the original detector on the same device and firmware settings. Record missed lifts, false wakes, pickup-to-display latency, bus locks, sleep residency and measured current when available. Keep the ordinary detector as a fallback until this is demonstrated on each board.
