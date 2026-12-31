"""Read one or both Muse gadgets over USB and create a local comparison report."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import time

BOARDS = {"Waveshare ESP32-S3-Touch-AMOLED-1.75C": "Round 1.75C",
          "Waveshare ESP32-S3-Touch-AMOLED-1.8": "Square 1.8"}
LIVE = ("battery_pct", "battery_mv", "usb", "charging", "charge_done", "phase",
        "target_mv", "target_code", "dcdc_mask", "ldo_mask", "rails")
CHARGER = ("status1", "status2", "vindpm", "iin", "icc", "iterm", "timer")
RUN = ("started", "running", "secs", "battery_pct", "battery_mv", "screen_off", "resting",
       "slept", "sleeps", "busy", "battery_boots")


def request(port, command, timeout=3, *, saved=None):
    """Return only complete labelled replies. Never log the rest of the console."""
    prefix = b"@" + command.encode() + b" "
    for _ in range(2):
        port.write(f">{command}\n".encode())
        deadline = time.monotonic() + timeout
        header = None
        points = []
        while time.monotonic() < deadline:
            line = port.read_until(size=12288)
            try:
                if saved is not None and command == "power" and b"@power.saved " in line:
                    previous = json.loads(line.partition(b"@power.saved ")[2])
                    if isinstance(previous, dict) and previous.get("started"):
                        saved.update({k: previous.get(k) for k in RUN})
                elif prefix in line:
                    obj = json.loads(line.partition(prefix)[2])
                    if command != "power.history":
                        return obj
                    if "error" in obj:
                        raise RuntimeError("History unavailable")
                    header, points = obj, []
                elif header and b"@power.point " in line:
                    row = json.loads(line.partition(b"@power.point ")[2])
                    if (len(row) == 5 and all(type(v) is int for v in row) and
                            row[0] == len(points) and (not points or row[1] >= points[-1][0]) and
                            0 <= row[2] <= 8191 and -1 <= row[3] <= 100 and 0 <= row[4] < 16):
                        points.append(row[1:])
                elif header and b"@power.end " in line:
                    end = int(line.partition(b"@power.end ")[2])
                    if end == header["count"] == len(points) <= 300:
                        return points, header["storage_ok"]
                    break
            except (ValueError, KeyError, TypeError):
                continue
    raise RuntimeError(f"Incomplete {command} response. Check trial firmware and USB connection.")


def charger_settings(live):
    """Decode AXP2101 configuration separately from measured voltage and gauge data."""
    if not all(type(live.get(k)) is int and 0 <= live[k] <= 255 for k in CHARGER):
        return None  # Older firmware or incomplete snapshot
    s1, s2, vin, iin, cc, term, timer = (live[k] for k in CHARGER)
    cc &= 31
    threshold = term & 15
    return dict(
        registers={k: live[k] for k in CHARGER},
        input_current_limited=bool(s1 & 1), thermal_regulation=bool(s1 & 2),
        input_voltage_limited=bool(s2 & 8),
        input_limit_mv=3880 + 80 * (vin & 15),
        input_limit_ma=(100, 500, 900, 1000, 1500, 2000, None, None)[iin & 7],
        charge_limit_ma=(25 * cc if cc <= 8 else 200 + 100 * (cc - 8)) if cc <= 16 else None,
        termination_enabled=bool(term & 16),
        termination_ma=25 * threshold if threshold <= 8 else None,
        timer_enabled=bool(timer & 64), timer_hours=(5, 8, 12, 20)[(timer >> 4) & 3],
        timer_slows_in_regulation=bool(timer & 128),
        precharge_timer_enabled=bool(timer & 4), precharge_minutes=40 + 10 * (timer & 3))


def capture(port):
    status = request(port, "status")
    name = BOARDS.get(status.get("board"))
    fw = status.get("device", {}).get("fw", "")
    if not name or not re.fullmatch(r"\d+\.\d+\.\d+[-+.\w]*", fw):
        raise RuntimeError("Expected a Waveshare 1.75C or 1.8 running Muse")
    live = request(port, "power.live")
    if not all(k in live for k in LIVE):
        raise RuntimeError("Could not read the AXP2101")
    saved = {}
    run = request(port, "power", saved=saved)
    points, storage = request(port, "power.history", 8)
    return dict(name=name, fw=fw, when=datetime.now().astimezone().isoformat(timespec="seconds"),
                live={k: live[k] for k in LIVE}, charger=charger_settings(live),
                last_run={k: run.get(k) for k in RUN},
                saved_run=saved or None, points=points, storage=storage)


def read_device(name):
    from muse_usb import connect, comports
    ports = {p.device for p in comports() if (p.vid, p.pid) == (0x303A, 0x1001)}
    if name not in ports:
        raise RuntimeError("Select a connected ESP32 USB port")
    with connect(name) as port:
        port.write(b"\n")
        return capture(port)


def write_report(records, folder):
    folder.mkdir(parents=True, exist_ok=True)
    data = json.dumps(records, indent=2, allow_nan=False)
    template = Path(__file__).with_name("battery_report.html").read_text(encoding="utf8")
    (folder / "readings.json").write_text(data, encoding="utf8")
    report = folder / "battery.html"
    report.write_text(template.replace("/*READINGS*/[]", data.replace("<", r"\u003c")), encoding="utf8")
    return report.resolve()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ports", nargs="+", help="One or two local serial ports, e.g. COM18 COM8")
    args = parser.parse_args()
    if len(args.ports) > 2:
        parser.error("Specify up to two ports")
    folder = Path(__file__).parent / ".local" / datetime.now().strftime("battery-%Y%m%d-%H%M%S")
    records = []
    for name in args.ports:
        try:
            records.append(read_device(name))
        except (OSError, RuntimeError) as exc:
            raise SystemExit(f"{name}: {exc}") from None
        print(write_report(records, folder))
