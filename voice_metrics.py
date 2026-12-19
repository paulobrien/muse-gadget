"""Print only numeric, local ESP32 call counters. Does not place calls."""
import json
import time

from muse_usb import connect, port_name

FIELDS = "call turn ptt setup_ms rx_ms play_ms max_gap_ms empty_runs write_errors drops rssi pct_in pct_out usb".split()


def parse(line):
    _, found, payload = line.partition(b"@voice_metric ")
    if found:
        try:
            record = json.loads(payload)
            if isinstance(record, dict) and all(type(record.get(k)) is int for k in FIELDS):
                return {k: record[k] for k in FIELDS}
        except ValueError:
            pass


def read(port):
    port.write(b"\n>voice.metrics\n")
    end = time.monotonic() + 8
    while time.monotonic() < end:
        line = port.read_until(size=1024)
        if b"@voice_metrics_done" in line:
            return
        row = parse(line)
        if row:
            print(json.dumps(row))
    raise SystemExit("No complete report. Check the installed firmware and USB connection.")


if __name__ == "__main__":
    with connect(port_name()) as device:
        read(device)
