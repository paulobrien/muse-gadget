"""Passive USB monitor for Wi-Fi + BLE lab builds. Never print raw console text."""
import argparse
import re
import time

import serial

from muse_usb import connect


def event(line):
    """Keep only recognised firmware events, fixed labels and bounded counters."""
    match = re.match(rb"^(?:\x1b\[[0-9;]*m)?(?:[IWE] \(\d+\) )?mg\.(ble|voice|call|play): (.*)", line)
    if not match:
        return None
    source, text = match.groups()
    if source == b"ble" and text.startswith(b"musegadgets BLE ready:"):
        return "Bluetooth audio service started"
    if source == b"voice":
        if text.startswith(b"direct Wi-Fi hold, no phone gesture"):
            return "Direct Wi-Fi hold, no phone gesture"
        if m := re.match(rb"direct end=(stop|closed|local|other) ms=(\d{1,10}) frames=(\d{1,10}) dropped=(\d{1,10})\b", text):
            return "Wi-Fi end %s, %s ms, %s frames, %s dropped" % tuple(x.decode() for x in m.groups())
        if m := re.match(rb"wifi reply: peak=(\d{1,5}) muted_chunks=(\d{1,10}) write_errors=(\d{1,10})\b", text):
            return "Wi-Fi reply peak %s, %s muted chunks, %s write errors" % tuple(x.decode() for x in m.groups())
        if m := re.match(rb"press goes to (wifi|ble|none|held|queue)\b", text):
            return "Talk route " + m[1].decode()
        if text.startswith((b"held live turn: the client is proven and ready: live",
                            b"held live turn: proven and ready as its clip was allocated: live")):
            return "Held audio routed to Bluetooth"
        if text.startswith(b"held live turn: not proven and ready in time and no clip queue: discarded"):
            return "Phone was not ready, turn discarded"
        if text.startswith(b"capture over, not kept:"):
            return "Capture stopped without saving"
        if m := re.match(rb"capture over: (\d{1,5}\.\d) s, (\d{1,9}) bytes, (\d{1,9}) still held\b", text):
            return "Captured %s s, %s bytes, %s pending" % tuple(x.decode() for x in m.groups())
    if source == b"call":
        if m := re.match(rb"(?:none|asked|connecting|live) -> (none|asked|connecting|live)\b", text):
            return "Live call " + m[1].decode()
    if source == b"play":
        if m := re.match(rb"buffer (live|reply) held=(\d{1,10}) wait=(\d{1,10}) gaps=(\d{1,10}) early=(\d{1,10})\b", text):
            return "Bluetooth %s, held %s ms, waited %s ms, gaps %s ms, %s early underruns" % tuple(
                x.decode() for x in m.groups())
        if m := re.match(rb"av play( end)?: t=(\d{1,10}) span=\d+ underruns=(\d{1,10})\b", text):
            label = "Playback ended" if m[1] else "Playback"
            return f"{label} at {int(m[2])} ms, {int(m[3])} underruns"
    return None


def monitor(port, seconds):
    start = time.monotonic()
    with connect(port) as usb:
        while time.monotonic() - start < seconds:
            line = usb.read_until(size=1024)
            if message := event(line):
                print(f"{time.monotonic() - start:6.1f}s  {message}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port", help="USB serial port for the test board")
    parser.add_argument("--seconds", type=int, default=90)
    args = parser.parse_args()
    if not 1 <= args.seconds <= 900:
        parser.error("choose 1 to 900 seconds")
    try:
        monitor(args.port, args.seconds)
    except serial.SerialException:
        parser.exit(1, "USB unavailable. Check the port and close other serial tools.\n")
    except KeyboardInterrupt:
        pass
