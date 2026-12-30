# Comparing standby battery use

The 1.3.8 trial adds a battery history to the Waveshare 1.8 and 1.75C Wi-Fi builds. It leaves charger settings, gauge readings and the boards' power rail policies unchanged.

## Run an overnight comparison

1. On each gadget, open **Settings → Battery**. Scroll to the two charts. The level comes from the AXP2101 gauge. Voltage is the chip's separate battery measurement. **Full** means the charger has reported completion, even if the gauge reads 95%. **USB idle** means the external supply is present without confirmed completion.
2. Use the same Wi-Fi network, sleep timeout, lift and quiet settings on both boards. Turn wake word off. Charge both until **Full**, or record the actual state if one never gets there. Save any earlier history you want to keep.
3. With both plugged in, tap **Start over** on each within a minute of the other. This clears battery history and the usage meter. It leaves the gauge calibration and other settings intact. Let each collect a plugged-in reading, then disconnect them together.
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

The [round board driver](../sdk/esp32/components/muse/boards/board_waveshare_s3_175c.c) already requests just DCDC1 and ALDO1 among software-controlled outputs. The [1.8 driver](../sdk/esp32/components/muse/boards/board_waveshare_s3_18.c) keeps its existing policy. A set bit cannot tell us the current drawn by that rail. If an extra output is enabled, confirm the wiring first. For a subsequent controlled test, change only one confirmed spare at a time and compare sleep and wake, touch, motion, Wi-Fi, audio, RTC and battery behaviour on that same board. If only the expected outputs are enabled, prioritise sleep residency, peripheral standby and cell condition.

## Read-only serial commands

Use the USB console at 115200 baud with one command per line. See the [AXP2101 register reference](https://files.waveshare.com/wiki/common/X-power-AXP2101_SWcharge_V1.0.pdf) and [power driver](../sdk/esp32/components/muse/muse_pmu.c).

* `>power.live` returns voltage, gauge percentage, USB, charging, completion, phase, target voltage, raw target code and enabled outputs. The target comes from register 0x64 bits 2–0. A reserved code gives 0 mV for unknown. DCDC1–5 use 0x80 bits 0–4. The LDO mask combines 0x90 and bit 0 of 0x91. The separate RTC supply is outside these masks.
* `>power` returns the usage and sleep summary. The export keeps any saved run separately. If no run has begun this boot, the report labels the last saved summary **Before restart**. That checkpoint may predate the actual shutdown.
* `>power.history` returns a header with count and storage status, indexed rows and a matching end count. Each row holds index, relative seconds, mV, percentage and flags. Flags are USB 1, charging 2, complete 4 and restart 8. Missing voltage is 0 and missing percentage is −1. The exported JSON omits the index after checking order.

Run `python -B -m unittest discover -s tests -p "test_battery*.py"` to check serial parsing and reporting. With GCC and the SDK checkout available, this also simulates both boards through an 18-hour discharge, USB reconnect, flash persistence, reset, rollover and cable bounce.
