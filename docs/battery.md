# Comparing standby battery use

The 1.3.8 trial adds a battery history to the Waveshare 1.8 and 1.75C Wi-Fi builds. It leaves charger settings, gauge readings and the boards' power rail policies unchanged.

## Square rail trial

Use the 1.3.9 trial on the 1.8 V2 and keep the 1.75C on 1.3.8. The [1.8 driver](../sdk/esp32/components/muse/boards/board_waveshare_s3_18.c) now checks for the [V2 touch controller](https://github.com/waveshareteam/ESP32-S3-Touch-AMOLED-1.8/blob/main/examples/factory/original/README.md) at 0x15, the ES8311 at 0x18 and the QMI8658 at 0x6B. If all three respond, it clears DCDC2–4, ALDO2–4, BLDO1–2, CPUSLDO and DLDO1–2. DCDC1, ALDO1, DCDC5, RTCLDO, the charger and the gauge keep their previous settings.

The firmware reads back the changed registers after 100 ms and probes all three devices again. On failure it attempts to restore the original enables. It skips the change if the initial probes or PMU reads fail. Verify the result with `>power.live` after boot and again with the screen asleep. The trial changes hardware registers. Reverting the app alone does not guarantee that the PMU resets to its factory state.

For the comparison, use **60 seconds**, **Hey Muse off**, **Lift to wake on**, **Face-down quiet off** and **Auto** orientation on both. The round gadget uses an interrupt for lift detection while the square polls the accelerometer. Keep the gadgets stationary to minimise accidental wakes. The square's previous run is the best reference for the effect of the new rail policy. The two boards have different cells, chargers and standby behaviour.

### USB checks on the 1.8 V2

The signed square trial `1.3.9+g45dc1f04` reported DCDC1 and ALDO1 awake, asleep on USB and awake again. The earlier 1.3.8 baseline had 13 outputs enabled. Its 4.20 V charge target remained unchanged. The round 1.3.8 reference still reported two outputs and a 4.10 V target. These are the regulator enable bits read on USB. They do not measure current or identify the cause of the standby loss.

The square booted online, passed the peripheral check, decoded and rendered the avatar, accepted an injected swipe, opened Battery, returned Home and cycled sleep and wake. The local speaker and microphone loopback returned tone levels above the measured noise floor at all eight gain settings. Volume and microphone gain were restored. A real voice call and an unplugged run are separate checks.

## 31 December 2026 baseline

Both gadgets ran on battery for about 9 h 38 min with no battery restarts.
They had a 60 s screen timeout, lift on, face-down quiet off, Auto rotation
and Hey Muse off when checked over USB.

| Board | Firmware | Gauge | Settled voltage | Screen off | Light sleep | I²C1 lock acquisitions/s |
| --- | --- | --- | --- | --- | --- | --- |
| Round 1.75C | 1.3.11 | 95 → 92% | 4090 → 4064 mV | 99.5% | 97.6% | 3.98 |
| Square 1.8 V2 | 1.3.15 | 100 → 53% | 4082 → 3788 mV | 99.4% | 89.4% | 57.88 |

Settled voltages are medians from 10–30 minutes after unplugging and
10–30 minutes before reconnecting. The square still polled its sensor
every 50 ms. For the [FIFO trial](../experiments/motion/README.md#18-local-1318-trial)
compare against the square's 4.88 percentage points per hour at similar
charge levels. Lock counts cover the shared bus. They cannot establish
which component drew current.

## Run an overnight comparison

1. On each gadget, open **Settings → Battery**. Scroll to the two charts. The level comes from the AXP2101 gauge. Voltage is the chip's separate battery measurement. **Full** means the charger has reported completion, even if the gauge reads 95%. **USB idle** means the external supply is present without confirmed completion.
2. Use the same Wi-Fi network, sleep timeout, lift and quiet settings on both boards. Turn wake word off. Charge both until **Full**, or record the actual state if one never gets there. Save any earlier history you want to keep.
3. Disconnect both together. Each unplug starts a new usage run automatically. For a clean timeline, you can optionally tap **Start over** before disconnecting. This clears past battery history and the usage meter while keeping gauge calibration and other settings intact.
4. Leave both face up, side by side and undisturbed for the same 12–16 hours. Keep them away from motion and avoid calls. Record the unplug and return times. Note any restarts or unexpected wakes.
5. Reconnect without pressing Reset. Wait a minute for the power monitor. Run the export from the repository root with the correct local ports. Either board also works alone.

```powershell
.\.venv\Scripts\python.exe -B .\battery_report.py COM18 COM8
```

Open the printed HTML file. The report and its `readings.json` stay under the ignored `.local` directory. The report works offline. It includes only selected board, version, power and timing fields. The capture checks for Espressif USB devices and recognised firmware before requesting power data. It never resets the usage meter.

## Read the graphs

On the device, blue means battery and green means USB. In the browser, colours distinguish boards and dashed lines indicate USB. Point at the graphs to read individual samples. The horizontal axis on each trace starts at its oldest retained sample. Select **Compare longest uninterrupted battery runs** to align the longest retained battery stretch on each device, excluding USB and splitting at restarts. Check the two stretches correspond to the same night. The summary cards always describe the latest readings.

Compare the first settled readings on battery with the last readings **before** reconnect, and check the screen-off and light-sleep fractions. Plugging in can lift voltage immediately. A small change in voltage alongside a big percentage drop suggests a gauge issue worth investigating. A large drop in both warrants checking load, sleep, cell capacity and condition. Voltage depends on load and the discharge curve. These measurements alone cannot establish current, usable capacity or which component used the energy.

The logger reuses existing samples about every five minutes, also capturing USB transitions and the start of charge completion. The newest 300 samples cover roughly 25 hours with fewer hours if there are many transitions. It checkpoints to flash hourly during discharge or charging and at transitions, with a one-minute debounce for bouncing connections. Idle USB power alone does not trigger hourly writes. A sudden shutdown can lose the most recent unsaved interval. A gap marks a restart or unavailable measurement. Time powered off is excluded. **RAM only** means export before restarting.

## Investigating power rails on the 1.8

The [published schematic](https://files.waveshare.com/wiki/ESP32-S3-Touch-AMOLED-1.8/ESP32-S3-Touch-AMOLED-1.8.pdf) predates the [V2 display and touch update](https://docs.waveshare.com/ESP32-S3-Touch-AMOLED-1.8). Use it to identify candidates and confirm against the actual PCB revision before changing any output. The [vendor example](https://github.com/waveshareteam/ESP32-S3-Touch-AMOLED-1.8/blob/main/examples/esp-idf/90_axp2101_pmu/main/port_axp2101.cpp) leaves the rail shutdown calls commented out.

| Output | What the schematic suggests | Trial policy |
| --- | --- | --- |
| DCDC1 | Main VCC3V3 supply | Keep on |
| ALDO1 | A3V3 for the audio circuit | Keep on |
| RTCLDO | VCC-RTC | Preserve separately |
| DCDC2–4 | No external converter paths shown | Check enable bits |
| DCDC5 | Listed as unused, with a shared switch node | Leave alone pending revision confirmation |
| ALDO2–4 | No matching loads identified | Check enable bits |
| BLDO1–2, CPUSLDO, DLDO1–2 | No loads apparent | Check enable bits |

The [round board driver](../sdk/esp32/components/muse/boards/board_waveshare_s3_175c.c) already requests just DCDC1 and ALDO1 among software-controlled outputs. The 1.8 baseline on 1.3.8 left all enables as found. A set bit cannot tell us the current drawn by that rail. The square trial tests the combined effect of the 11 spare outputs. If the difference is substantial, a follow-up on that board can isolate individual outputs. Otherwise prioritise sleep residency, peripheral standby and cell condition.

## Read-only serial commands

Use the USB console at 115200 baud with one command per line. See the [AXP2101 register reference](https://files.waveshare.com/wiki/common/X-power-AXP2101_SWcharge_V1.0.pdf) and [power driver](../sdk/esp32/components/muse/muse_pmu.c).

* `>power.live` returns voltage, gauge percentage, USB, charging, completion, phase, target voltage, raw target code and enabled outputs. The target comes from register 0x64 bits 2–0. A reserved code gives 0 mV for unknown. DCDC1–5 use 0x80 bits 0–4. The LDO mask combines 0x90 and bit 0 of 0x91. The separate RTC supply is outside these masks.
* `>power` returns the usage and sleep summary. The export keeps any saved run separately. If no run has begun this boot, the report labels the last saved summary **Before restart**. That checkpoint may predate the actual shutdown.
* `>power.history` returns a header with count and storage status, indexed rows and a matching end count. Each row holds index, relative seconds, mV, percentage and flags. Flags are USB 1, charging 2, complete 4 and restart 8. Missing voltage is 0 and missing percentage is −1. The exported JSON omits the index after checking order.

Run `python -B -m unittest discover -s tests -p "test_battery*.py"` to check serial parsing and reporting. With GCC and the SDK checkout available, this also simulates both boards through an 18-hour discharge, USB reconnect, flash persistence, reset, rollover and cable bounce.

## Round charge indicator in 1.4.0

The trial adds seven raw AXP2101 registers to `>power.live`. The report writes them and their decoded values to `charger` in the JSON export. Older firmware returns `null` for this section. The query takes a snapshot without writing registers or clearing interrupts.

| Registers | Interpretation |
| --- | --- |
| 0x00, 0x01 | Input current limiting, thermal regulation, input voltage limiting, direction and phase |
| 0x15, 0x16 | Input voltage and current limits |
| 0x62, 0x63 | Programmed constant current limit, current termination enable and threshold |
| 0x67 | Precharge and completion timer enables and nominal periods, plus slowdown during regulation |

In the [AXP2101 datasheet, section 6.7](https://files.waveshare.com/wiki/common/X-power-AXP2101_SWcharge_V1.0.pdf#page=21), charge completion depends on taper current and battery voltage. Input or thermal regulation can suspend termination. The timer setting gives no elapsed time. The current settings are limits. A sampled history cannot exclude a short completion or recharge between samples.

The 1.75C test unit reached 4.097 V and 95% while reporting constant-voltage charging against a 4.10 V target. The 1.8 reported 100% and charge complete at a 4.20 V target. The two raw percentages have different observed upper endpoints. These readings alone cannot establish capacity or actual current draw.

On a 1.75C reporting the 4.10 V target at boot, **Settings → Battery** shows **Near limit** when charging at or above 4.08 V and 94%. Only the charge-done flag displays **Full**. The optional **Scale to limit** switch maps the observed 95% ceiling to 100% on Home and the Settings summary. It keeps readings through 20% unchanged and rescales the range in between. The lightning bolt still indicates charging. This is a display estimate. The detailed Battery page, charts, USB reports, low-power handling, sleep policy and charger configuration stay unchanged.

### 1.75C diagnostic result

One unit recorded 102 consecutive charging samples at 95% over 8 hours 23 minutes. After installing 1.4.0, 31 observations over two minutes showed constant-voltage charging at 4.097–4.099 V. None showed input current, input voltage or thermal regulation. The relevant register values were identical throughout the two-minute check for 0x63 and 0x67.

| Setting | Readback |
| --- | --- |
| Charge target and constant current limit | 4.10 V and 200 mA |
| Termination control, 0x63 | 0x01. The 25 mA threshold is configured but bit 4 is clear, so current-based termination is disabled. |
| Timer, 0x67 | 0xE6. The nominal 12-hour safety timer is enabled. It can run more slowly in regulation or at low current. |

This can explain the prolonged charging indication. The 1.4.0 Muse PMU driver reads 0x63 without writing it. The [Waveshare example](https://github.com/waveshareteam/ESP32-S3-Touch-AMOLED-1.75C/blob/main/examples/esp-idf/01_AXP2101/main/port_axp2101.cpp#L347-L350) sets the low four bits and leaves the enable bit as found. Its other charging values differ from this unit. Do not copy them without checking the installed cell and board revision.

One earlier sample at USB removal reported 4.304 V, between 4.097 V on USB and 4.029 V on battery. The voltage driver reads the high and low bytes separately. Mixing the high byte of 4097 (0x1001) with the low byte of 4048 (0x0FD0) would give exactly 4304 (0x10D0). That is one possible explanation and cannot confirm the true cell voltage. The raw sample is preserved. Leave scaling off, pause charging and confirm the cell voltage and termination settings with the supplier before any changes. See [battery safety guidance](https://www.london-fire.gov.uk/safety/the-home/electrical-items/batteries-and-chargers/).

### What the original 1.75C factory firmware sets

We checked the SHA-256 of this unit’s 32 MiB backup against the checksum saved at capture and inspected the factory app at flash offset `0x200000` offline. The image reports version `v1.0.1-12-g198d6b9-dirty` dated 30 October 2026. Its `axp2101_power_manager` entry points to Xtensa code at `0x4201A7D4`. The following are virtual addresses in this build only. Each block stores a little-endian register and value pair and sends two bytes over I²C.

| Write block | Register | Value | [AXP2101 interpretation, pp. 38–39](https://files.waveshare.com/wiki/common/X-power-AXP2101_SWcharge_V1.0.pdf#page=38) |
| --- | --- | --- | --- |
| `0x4201AA49` | `0x64` | `0x02` | 4.10 V constant-voltage target |
| `0x4201AA80` | `0x61` | `0x02` | 50 mA precharge |
| `0x4201AAB8` | `0x62` | `0x08` | 200 mA constant-current limit |
| `0x4201AAEF` | `0x63` | `0x01` | 25 mA threshold with current termination disabled |

The factory error message says 400 mA. The actual payload at `0x42001AD8` is `62 08`, which selects 200 mA. The final write sets the threshold and clears bit 4 in one operation. The voltage, current limit and termination control match the pre-trial USB readings. This gives a likely origin for the observed settings. It cannot establish the vendor’s intent, the cell’s part number, capacity or rated voltage, or the actual voltage at USB removal.

### Round charge cutoff in 1.4.4

The 1.75C USB installer and Wi-Fi release both include the guarded boot check tested in 1.4.1. The first PMU attachment checks for a battery, compatible status flags, a 4.10 V target, a 200 mA current limit, timer register `0x67 = 0xE6` and the existing disabled 25 mA threshold. A write requires a consistent, nonzero battery reading at or below 4100 mV. Only register `0x63` changes, from `0x01` to `0x11`. The firmware verifies the result once. Already enabled thresholds stay as they are. An unexpected reading blocks a new write. An I²C error during or after the write leaves the result uncertain. The square build excludes this path.

The [AXP2101 register table](https://files.waveshare.com/wiki/common/X-power-AXP2101_SWcharge_V1.0.pdf#page=39) documents the threshold and enable bit. [Waveshare lists models with and without a battery](https://docs.waveshare.com/ESP32-S3-Touch-AMOLED-1.75C). These checks cannot identify the fitted cell. Confirm compatibility before installing, especially with a replacement cell. The setting can survive a firmware rollback. This feature does not rescale the fuel gauge or guarantee a 100% reading. Physical observations below are from one unit.

### Local 1.4.1 round termination trial

The original private 1.75C build used the `-RoundTermination25` build option and `--round-termination-25` signing option. The separate `build-iterm` directory keeps this profile isolated. From 1.4.4 the release process selects it explicitly for the 1.75C. Packaging rejects an unexpected charger profile.

On the first early power check during normal boot, the trial verifies the 4.10 V, 200 mA configuration, timer register 0xE6, battery presence, status and voltage. Only an existing 25 mA threshold with termination disabled qualifies. It sets bit 4 of register 0x63 once and checks for 0x11. It leaves other thresholds, voltage, current limit, timers and the fuel gauge alone. An inconsistent read, regulation flag, absent battery, unexpected phase or voltage above the target prevents a new write. A failed write or readback leaves the result uncertain. There is no retry within the boot. A firmware rollback may leave the PMU setting in effect.

The voltage reader now checks the upper byte on both sides of the low byte and retries up to two times if the upper byte changed. Three inconsistent samples give an unavailable reading. A stable high reading is preserved. This prevents the reproduced split read but does not validate the ADC against an independent measurement.

#### Supervised 1.75C result on 31 December 2026

One round unit running 1.4.0 reported 95% and constant-voltage charging at 4098 mV in all three preflight samples. The test enabled the existing 25 mA stop condition without increasing the voltage or current limits. The first USB sample after the signed local 1.4.1 build booted showed register 0x63 at 0x11, `charge_done=true`, `charging=false`, 4097 mV and a raw gauge of 100%. All 31 follow-up readings over 60.5 seconds stayed at 100% and done, ranging from 4091 to 4098 mV. The 4100 mV target, 200 mA limit and timer register 0xE6 were unchanged. The device reconnected and retained 1.4.0 in the other slot.

The local 1.5.4 build also requires the USB-present bit before enabling termination. If the first high-low-high voltage read changes across the sample, the firmware skips the write for this boot. The display may still retry a reading.

On reconnection the history showed 99% and charging at 4031 mV. It recorded 100% and done at 4090 mV 178 seconds later. A live check confirmed charge completion and the same 0x11 setting.

This verifies completion twice near the top of charge on one unit. We did not measure actual current, independently verify the sealed cell voltage or identify its part number. Confirm the cell specification and investigate the earlier voltage outlier before broader use. The result does not establish discharge accuracy or behaviour over repeated charging cycles.

After the local 1.4.2 upgrade the unit still reported 100%, charge done and 4092 mV, with 0x63 at 0x11, a 4.10 V target and a 200 mA limit.

Before the 1.4.3 upgrade the same unit was in constant-voltage charging at 96% and 4097–4098 mV with termination enabled. After the USB installation it reported 100% and charge done at 4087–4089 mV. The PMU settings were unchanged. The restart interrupted observation, so this does not establish the timing or cause of completion.

The [AXP2101 fuel gauge](https://files.waveshare.com/wiki/common/X-power-AXP2101_SWcharge_V1.0.pdf#page=23) has its own battery parameters and learning process. Leave **Scale to limit** off during evaluation. The 95% mapping can reach 100% before completion and cannot establish discharge accuracy.

### Battery specification and termination assessment

[Waveshare lists two 32 MB versions](https://docs.waveshare.com/ESP32-S3-Touch-AMOLED-1.75C). SKU 33691 includes a battery. SKU 33692 ships without one. Both accept a 3.7 V lithium cell through an MX1.25 connector. The board identifier and flash capacity cannot identify the fitted cell.

[BerryBase lists SKU 33691](https://b2b.berrybase.de/Dev-Boards/ESP8266-/-ESP32-/-D1-Mini/Module/Waveshare-ESP32-S3-Touch-AMOLED-Display-175-466x466-WLAN-Bluetooth-5-KI-Audio-I2C-QSPI/) with a 500 mAh, 1.85 Wh lithium polymer battery and 4.2 V end-of-charge voltage. An [independent test of 33691](https://github.com/sapochat/tiny/blob/main/docs/hardware-validation.md#waveshare-amoled-175c-physical-report) also reports 500 mAh and charge completion with a 200 mA current limit. Neither source specifies an approved termination current for the cell installed in this unit.

For a 500 mAh cell, 25 mA is 0.05C. It is a plausible end-of-charge threshold. The [Waveshare register definitions](https://github.com/waveshareteam/ESP32-S3-Touch-AMOLED-1.75C/blob/main/examples/esp-idf/01_AXP2101/main/axp2101_registers.h) and example select this threshold. The enable bit controls whether the charger acts on the falling current. Charger completion and the raw gauge percentage are separate observations.

The 1.8 comparison unit on the same 1.4.0 firmware reported 0x63 = 0x15 (125 mA termination enabled), a 200 mA charge limit, a 4.20 V target and charge done. Its settings are specific to that unit.

An offline test of the 1.4.0 `read_power_state` function simulated a change from 4097 to 4048 mV. With the change before the high-byte read the result was 4048 mV. With the change between the two reads the result was 4304 mV. A stable input returned 4097 mV. This provides a plausible explanation for the one high reading. The actual cell voltage at that instant remains unknown.

#### Suggested [Waveshare support request](https://docs.waveshare.com/ESP32-S3-Touch-AMOLED-1.75C/Technical-Support)

> On an ESP32-S3-Touch-AMOLED-1.75C with a fitted battery, the AXP2101 originally reported 0x62 = 0x08, 0x63 = 0x01, target voltage code 2 and 0x67 = 0xE6. The gauge stayed at 95% for over eight hours and the charger continued to report constant voltage around 4.098 V. No input or thermal regulation was flagged during a separate two-minute check. In a supervised trial we enabled the existing termination threshold (0x63 = 0x11) and observed charge done and 100%. Is current termination intentionally disabled on this revision? Can you confirm the supplied cell part number, datasheet, permitted charge voltage, current and termination threshold? Is enabling 25 mA termination while keeping 4.10 V and 200 mA supported? What voltage verification procedure do you recommend for a single anomalous 4.304 V sample at USB removal?
